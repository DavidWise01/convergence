import {OperatorCustodyV25,operatorCustodyStatement} from "./brace-operator-custody-v25.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {crossOriginStatement} from "./brace-cross-origin-v23.mjs";
import {ServiceEnrollmentV24,serviceEnrollmentStatement} from "./brace-service-enrollment-v24.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
globalThis.crypto??=webcrypto;
const TIP="a".repeat(64),SNAP="b".repeat(64),roles=["witness-a","witness-b"];
const hosts={"witness-a":"witness-a.example.org","witness-b":"witness-b.example.net"};
const hex=x=>Buffer.from(x).toString("hex");
async function key(){
 const pair=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=hex(await crypto.subtle.exportKey("raw",pair.publicKey));
 return {pair,anchor:{publicHex,fingerprint:await sha256(publicHex)}};
}
async function sign(statement,k){
 const signature=hex(await crypto.subtle.sign("Ed25519",k.privateKey,new TextEncoder().encode(statement)));
 return canonical({statement,signature});
}
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v24-")),databasePath=join(root,"audit.sqlite");
 const keys={},rootKeys={},anchors={},roots={},originals=new Map(),expectedSha={},entries={};
 const operators={"witness-a":"operator-alpha","witness-b":"operator-beta"};
 for(const role of roles){const k=await key(),r=await key();
  keys[role]=k.pair;rootKeys[role]=r.pair;anchors[role]=k.anchor;roots[role]=r.anchor;
 }
 const fetchBytes=async(url,host)=>{
  assert.equal(new URL(url).hostname,host);
  return originals.get(url);
 };
 const checkpoint={};
 for(const role of roles){
  const statement=crossOriginStatement({role,sourceTip:TIP,sourceSnapshotSha:SNAP,
   retainedTip:TIP,epoch:1,previous:null,challenge:"v24-challenge-"+role+"-00001"});
  const original=await sign(statement,keys[role]);
  const url="https://"+hosts[role]+"/checkpoint/"+role+".json",sha=await sha256(original);
  originals.set(url,new TextEncoder().encode(original));checkpoint[role]={url,sha};expectedSha[role]=sha;
 }
 const v23Config={sourceVerify:async(t,s)=>t===TIP&&s===SNAP,sourceTip:TIP,
  sourceSnapshotSha:SNAP,anchors,hosts,fetchBytes,expectedSha,databasePath};
 for(const role of roles){
  const statement=serviceEnrollmentStatement({role,operator:operators[role],hostname:hosts[role],
   publicHex:anchors[role].publicHex,fingerprint:anchors[role].fingerprint,
   sourceTip:TIP,sourceSnapshotSha:SNAP,checkpointSha:expectedSha[role],epoch:1,predecessor:null});
  const original=await sign(statement,rootKeys[role]);
  const url="https://"+hosts[role]+"/service/enrollment.json",sha=await sha256(original);
  originals.set(url,new TextEncoder().encode(original));entries[role]={url,sha};
 }
 const make=(over={})=>new ServiceEnrollmentV24({v23Config,entries,roots,operators,...over});
 return {root,make,checkpoint,originals,entries,roots,operators,anchors,expectedSha,v23Config,
  databasePath,rootKeys,close:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}

async function custodyFixture(){
 const f=await fixture();
 const v24=f.make(),sourceTip=(await v24.attest(f.checkpoint)).hash;
 const custodyDatabase=join(f.root,"custody.sqlite");
 const v24Config={v23Config:f.v23Config,entries:f.entries,roots:f.roots,
  operators:f.operators,retainedTip:sourceTip};
 const make=(o={})=>new OperatorCustodyV25({v24Config,sourceTip,databasePath:custodyDatabase,...o});
 const state=sqliteCommand(f.databasePath,{op:"read"});
 const snapshotSha=await sha256(canonical(state.snapshot));
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const role of roles){
   const statement=operatorCustodyStatement({role,operator:over.operator?.[role]??f.operators[role],
    sourceTip:over.sourceTip??sourceTip,sourceVersion:over.version??state.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    challenge:over.challenge?.[role]??("custody-challenge-"+role+"-"+epoch+"-0001")});
   const original=await sign(statement,f.rootKeys[role]);
   const url="https://"+hosts[role]+"/custody/"+role+"-"+(++serial)+".json";
   f.originals.set(url,new TextEncoder().encode(original));
   entries[role]={url,sha:await sha256(original)};
  }
  return entries;
 }
 return {...f,make,pair,sourceTip,custodyDatabase,v24Config};
}
async function withCustody(fn){const f=await custodyFixture();try{await fn(f);}finally{f.close();}}
test("two operator-signed custody originals bind a retained v24 checkpoint",()=>withCustody(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 assert.match(r.hash,/^[0-9a-f]{64}$/);
 assert.equal((await v.status()).operatorCustodyPairs,1);
}));
test("caller-pinned restart requalifies custody and service enrollments",()=>withCustody(async f=>{
 const r=await f.make().attest(await f.pair());
 assert.equal((await f.make({trustedTip:r.hash}).status()).operatorCustodyPairs,1);
}));
test("unpinned restart refuses retained custody",()=>withCustody(async f=>{
 await f.make().attest(await f.pair());
 await assert.rejects(f.make().status(),BraceHold);
}));
test("second operator epoch names exact predecessor",()=>withCustody(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await v.attest(await f.pair(2,r.hash));
 assert.equal((await v.status()).operatorCustodyPairs,2);
}));
test("stale signed custody predecessor is rejected",()=>withCustody(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await assert.rejects(v.attest(await f.pair(2,"f".repeat(64))),BraceHold);
}));
test("wrong signed source highwater rejected",()=>withCustody(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{sourceTip:"f".repeat(64)})),BraceHold);
}));
test("different retained snapshot digest rejected",()=>withCustody(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{snapshotSha:"f".repeat(64)})),BraceHold);
}));
test("stale signed source version rejected",()=>withCustody(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{version:99})),BraceHold);
}));
test("wrong signed operator identity rejected",()=>withCustody(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{
  operator:{"witness-a":"operator-rogue"}})),BraceHold);
}));
test("same challenge in two roles rejected",()=>withCustody(async f=>{
 const same="duplicate-operator-challenge-0001";
 await assert.rejects(f.make().attest(await f.pair(1,null,{
  challenge:{"witness-a":same,"witness-b":same}})),BraceHold);
}));
test("reused challenge in later epoch rejected",()=>withCustody(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await assert.rejects(v.attest(await f.pair(2,r.hash,{
  challenge:{"witness-a":"custody-challenge-witness-a-1-0001"}})),BraceHold);
}));
test("changed operator original rejected after pinned restart",()=>withCustody(async f=>{
 const p=await f.pair(),r=await f.make().attest(p);
 f.originals.set(p["witness-a"].url,new TextEncoder().encode("tampered"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("missing service enrollment original denies custody recovery",()=>withCustody(async f=>{
 const p=await f.pair(),r=await f.make().attest(p);
 f.originals.delete(f.entries["witness-b"].url);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("changed v24 checkpoint snapshot rejected",()=>withCustody(async f=>{
 const p=await f.pair(),r=await f.make().attest(p);
 const state=sqliteCommand(f.databasePath,{op:"read"});
 sqliteCommand(f.databasePath,{op:"cas",version:1,snapshot:{...state.snapshot,maxRecords:999}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("missing v24 pin rejected",()=>withCustody(async f=>{
 const config={...f.v24Config,retainedTip:null};
 await assert.rejects(f.make({v24Config:config}).status(),BraceHold);
}));
test("witness root key substitution rejected",()=>withCustody(async f=>{
 const roots=structuredClone(f.roots);roots["witness-a"].fingerprint="f".repeat(64);
 const config={...f.v24Config,roots};
 await assert.rejects(f.make({v24Config:config}).status(),BraceHold);
}));
test("competing SQLite custody CAS only acknowledges one",()=>withCustody(async f=>{
 const p=await f.pair(),results=await Promise.allSettled([f.make().attest(p),f.make().attest(p)]);
 assert.equal(results.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(results.filter(x=>x.status==="rejected").length,1);
 assert.equal(sqliteCommand(f.custodyDatabase,{op:"read"}).snapshot.records.length,1);
}));
test("corrupted retained custody journal cannot reopen",()=>withCustody(async f=>{
 const p=await f.pair(),r=await f.make().attest(p);
 const s=sqliteCommand(f.custodyDatabase,{op:"read"});
 sqliteCommand(f.custodyDatabase,{op:"cas",version:1,snapshot:{...s.snapshot,
  records:[{...s.snapshot.records[0],note:"{}"}]}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("two synthetic operator keys cannot prove independent custody",()=>withCustody(async f=>{
 const v=f.make();await v.attest(await f.pair());
 const s=await v.status();
 assert.equal(s.independentlyAdministeredOperatorsProven,false);
 assert.equal(s.independentRetainedHighwaterProven,false);
 assert.equal(s.externalFinality,"HOLD");
}));
