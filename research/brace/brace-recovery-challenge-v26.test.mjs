import {RecoveryChallengeV26,challengeStatement,recoveryStatement} from "./brace-recovery-challenge-v26.mjs";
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

async function recoveryFixture(){
 const f=await custodyFixture();
 const v25=f.make(),v25Tip=(await v25.attest(await f.pair())).hash;
 const recoveryDatabase=join(f.root,"recovery.sqlite");
 const issuer=await key(),issuerName="challenge-issuer-alpha",issuerHost="issuer.example.edu";
 const v25Config={v24Config:f.v24Config,sourceTip:f.sourceTip,
  databasePath:f.custodyDatabase};
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);return f.originals.get(url);};
 const cfg={v25Config,v25Tip,issuerAnchor:issuer.anchor,issuerName,issuerHost,fetchBytes,
  databasePath:recoveryDatabase,trustedTip:null};
 const make=(x={})=>new RecoveryChallengeV26({...cfg,...x});
 const source=sqliteCommand(f.custodyDatabase,{op:"read"});
 const snapshotSha=await sha256(canonical(source.snapshot));
 let serial=0;
 async function bundle(epoch=1,previous=null,over={}){
  const nonce=over.nonce??("fresh-recovery-challenge-"+epoch+"-000001");
  const issuerStmt=challengeStatement({issuer:issuerName,sourceTip:over.sourceTip??v25Tip,
    sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,nonce});
  const issuerRaw=await sign(issuerStmt,issuer.pair);
  const issue={url:"https://"+issuerHost+"/challenge/"+(++serial)+".json",sha:await sha256(issuerRaw)};
  f.originals.set(issue.url,new TextEncoder().encode(issuerRaw));
  const out={issue};
  for(const role of roles){
   const statement=recoveryStatement({role,operator:over.operator?.[role]??f.operators[role],
    issuerSha:over.issuerSha??issue.sha,issuer:issuerName,
    sourceTip:over.sourceTip??v25Tip,sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    nonce:over.responseNonce?.[role]??nonce});
   const raw=await sign(statement,f.rootKeys[role]);
   const url="https://"+hosts[role]+"/recovery/"+role+"-"+serial+".json";
   f.originals.set(url,new TextEncoder().encode(raw));
   out[role]={url,sha:await sha256(raw)};
  }
  return out;
 }
 return {...f,make,bundle,v25Tip,recoveryDatabase,issuer,issuerHost,cfg};
}
async function withRecovery(fn){const f=await recoveryFixture();try{await fn(f);}finally{f.close();}}
test("three signed roles consume an exact recovery challenge",()=>withRecovery(async f=>{
 const v=f.make(),r=await v.consume(await f.bundle());
 assert.match(r.hash,/^[a-f0-9]{64}$/);assert.equal((await v.status()).consumedChallenges,1);
}));
test("pinned restart requalifies v25 and three signed originals",()=>withRecovery(async f=>{
 const r=await f.make().consume(await f.bundle());
 assert.equal((await f.make({trustedTip:r.hash}).status()).consumedChallenges,1);
}));
test("unpinned restart rejects consumed challenge",()=>withRecovery(async f=>{
 await f.make().consume(await f.bundle());await assert.rejects(f.make().status(),BraceHold);
}));
test("replay original challenge denied even in new epoch",()=>withRecovery(async f=>{
 const v=f.make(),r=await v.consume(await f.bundle());
 await assert.rejects(v.consume(await f.bundle(2,r.hash,{nonce:"fresh-recovery-challenge-1-000001"})),BraceHold);
}));
test("second distinct challenge binds correct predecessor",()=>withRecovery(async f=>{
 const v=f.make(),r=await v.consume(await f.bundle());
 await v.consume(await f.bundle(2,r.hash));
 assert.equal((await v.status()).consumedChallenges,2);
}));
test("wrong predecessor cannot recover",()=>withRecovery(async f=>{
 const v=f.make();await v.consume(await f.bundle());
 await assert.rejects(v.consume(await f.bundle(2,"f".repeat(64))),BraceHold);
}));
test("wrong issuer signing key rejected",()=>withRecovery(async f=>{
 const issuerAnchor={...f.issuer.anchor,fingerprint:"f".repeat(64)};
 await assert.rejects(f.make({issuerAnchor}).consume(await f.bundle()),BraceHold);
}));
test("issuer key cannot be reused from operator authority",()=>withRecovery(async f=>{
 const issuerAnchor=f.roots["witness-a"];
 assert.throws(()=>f.make({issuerAnchor}),BraceHold);
}));
test("issuer origin cannot match witness host",()=>withRecovery(async f=>{
 assert.throws(()=>f.make({issuerHost:hosts["witness-a"]}),BraceHold);
}));
test("operator must bind exact issuer SHA",()=>withRecovery(async f=>{
 await assert.rejects(f.make().consume(await f.bundle(1,null,{issuerSha:"f".repeat(64)})),BraceHold);
}));
test("operator cannot change nonce after issuer signs",()=>withRecovery(async f=>{
 await assert.rejects(f.make().consume(await f.bundle(1,null,{
  responseNonce:{"witness-b":"substituted-recovery-nonce-0001"}})),BraceHold);
}));
test("source snapshot mismatch denied",()=>withRecovery(async f=>{
 await assert.rejects(f.make().consume(await f.bundle(1,null,{snapshotSha:"f".repeat(64)})),BraceHold);
}));
test("source version mismatch denied",()=>withRecovery(async f=>{
 await assert.rejects(f.make().consume(await f.bundle(1,null,{version:99})),BraceHold);
}));
test("signed operator substitution denied",()=>withRecovery(async f=>{
 await assert.rejects(f.make().consume(await f.bundle(1,null,{
  operator:{"witness-a":"rogue-operator"}})),BraceHold);
}));
test("mutated issuer original detected on restart",()=>withRecovery(async f=>{
 const b=await f.bundle(),r=await f.make().consume(b);
 f.originals.set(b.issue.url,new TextEncoder().encode("tampered"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("mutated operator original detected on restart",()=>withRecovery(async f=>{
 const b=await f.bundle(),r=await f.make().consume(b);
 f.originals.set(b["witness-b"].url,new TextEncoder().encode("changed"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("missing upstream signed v25 original blocks recovery",()=>withRecovery(async f=>{
 const b=await f.bundle(),r=await f.make().consume(b);
 for(const [url] of f.originals)if(url.includes("/custody/")){
  f.originals.delete(url);break;
 }
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("competing SQLite recovery consumption has one winner",()=>withRecovery(async f=>{
 const b=await f.bundle();
 const result=await Promise.allSettled([f.make().consume(b),f.make().consume(b)]);
 assert.equal(result.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(result.filter(x=>x.status==="rejected").length,1);
}));
test("altered retained recovery ledger is HOLD",()=>withRecovery(async f=>{
 const r=await f.make().consume(await f.bundle());
 const state=sqliteCommand(f.recoveryDatabase,{op:"read"});
 sqliteCommand(f.recoveryDatabase,{op:"cas",version:1,snapshot:{...state.snapshot,
  records:[{...state.snapshot.records[0],note:"{}"}]}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("synthetic three-role keys do not prove independent service control",()=>withRecovery(async f=>{
 const v=f.make();await v.consume(await f.bundle());
 const s=await v.status();assert.equal(s.independentlyOperatedServicesProven,false);
 assert.equal(s.externalFinality,"HOLD");
}));
