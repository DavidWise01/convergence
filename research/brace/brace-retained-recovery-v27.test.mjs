import {RetainedRecoveryV27,retainedRecoveryStatement} from "./brace-retained-recovery-v27.mjs";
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

async function retentionFixture(){
 const f=await recoveryFixture();
 const v26=f.make(),v26Tip=(await v26.consume(await f.bundle())).hash;
 const retentionDatabase=join(f.root,"retained-v27.sqlite");
 const holderKeys={},keys={};
 const holderHosts={"holder-a":"holder-a.example.com","holder-b":"holder-b.example.net"};
 const holderOperators={"holder-a":"keeper-alpha","holder-b":"keeper-beta"};
 for(const holder of ["holder-a","holder-b"]){
  const k=await key();keys[holder]=k.pair;holderKeys[holder]=k.anchor;
 }
 const v26Config={...f.cfg,trustedTip:null};
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);return f.originals.get(url);};
 const cfg={v26Config,v26Tip,holderKeys,holderHosts,holderOperators,
  fetchBytes,databasePath:retentionDatabase};
 const make=(over={})=>new RetainedRecoveryV27({...cfg,...over});
 const source=sqliteCommand(f.recoveryDatabase,{op:"read"});
 const snapshotSha=await sha256(canonical(source.snapshot));
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const holder of ["holder-a","holder-b"]){
   const statement=retainedRecoveryStatement({holder,
    operator:over.operator?.[holder]??holderOperators[holder],
    sourceTip:over.sourceTip??v26Tip,sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    challenge:over.challenge?.[holder]??("retention-"+holder+"-"+epoch+"-challenge-0001")});
   const raw=await sign(statement,keys[holder]);
   const url="https://"+holderHosts[holder]+"/checkpoint/"+holder+"-"+(++serial)+".json";
   f.originals.set(url,new TextEncoder().encode(raw));
   entries[holder]={url,sha:await sha256(raw)};
  }
  return entries;
 }
 return {...f,make,pair,cfg,v26Tip,retentionDatabase,holderKeys,holderHosts,
  holderOperators,snapshotSha};
}
async function withRetention(fn){const f=await retentionFixture();try{await fn(f);}finally{f.close();}}
test("two signed retention originals are checked against v26 source",()=>withRetention(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 assert.match(r.hash,/^[a-f0-9]{64}$/);assert.equal((await v.status()).retainedPairs,1);
}));
test("caller-pinned restart rechecks signed originals and v26 chain",()=>withRetention(async f=>{
 const r=await f.make().attest(await f.pair());
 assert.equal((await f.make({trustedTip:r.hash}).status()).retainedPairs,1);
}));
test("recovery without out-of-band retained pin is rejected",()=>withRetention(async f=>{
 await f.make().attest(await f.pair());
 await assert.rejects(f.make().status(),BraceHold);
}));
test("second checkpoint must link exact historical receipt",()=>withRetention(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await v.attest(await f.pair(2,r.hash));
 assert.equal((await v.status()).retainedPairs,2);
}));
test("stale predecessor must HOLD",()=>withRetention(async f=>{
 const v=f.make();await v.attest(await f.pair());
 await assert.rejects(v.attest(await f.pair(2,"f".repeat(64))),BraceHold);
}));
test("repeated challenge across epochs is denied",()=>withRetention(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await assert.rejects(v.attest(await f.pair(2,r.hash,{
  challenge:{"holder-a":"retention-holder-a-1-challenge-0001"}})),BraceHold);
}));
test("same nonce across holders denied",()=>withRetention(async f=>{
 const shared="shared-retention-challenge-000001";
 await assert.rejects(f.make().attest(await f.pair(1,null,{
  challenge:{"holder-a":shared,"holder-b":shared}})),BraceHold);
}));
test("incorrect source highwater is HOLD",()=>withRetention(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{sourceTip:"f".repeat(64)})),BraceHold);
}));
test("incorrect source full snapshot digest is HOLD",()=>withRetention(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{snapshotSha:"f".repeat(64)})),BraceHold);
}));
test("stale SQLite version claimed by signer denied",()=>withRetention(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{version:99})),BraceHold);
}));
test("unexpected holder operator denied",()=>withRetention(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{operator:{"holder-a":"operator-fork"}})),BraceHold);
}));
test("different hostnames are required",()=>withRetention(async f=>{
 const holderHosts={...f.holderHosts,"holder-a":f.holderHosts["holder-b"]};
 assert.throws(()=>f.make({holderHosts}),BraceHold);
}));
test("holder host cannot impersonate challenge issuer",()=>withRetention(async f=>{
 const holderHosts={...f.holderHosts,"holder-a":f.issuerHost};
 assert.throws(()=>f.make({holderHosts}),BraceHold);
}));
test("same signing key in both holder roles is rejected",()=>withRetention(async f=>{
 const holderKeys=structuredClone(f.holderKeys);
 holderKeys["holder-b"].publicHex=holderKeys["holder-a"].publicHex;
 assert.throws(()=>f.make({holderKeys}),BraceHold);
}));
test("tampered retained original is detected on fresh-process reopening",()=>withRetention(async f=>{
 const pair=await f.pair(),r=await f.make().attest(pair);
 f.originals.set(pair["holder-b"].url,new TextEncoder().encode("tampered"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("mutation of historical issuer original blocks recovery",()=>withRetention(async f=>{
 const r=await f.make().attest(await f.pair());
 for(const [url] of f.originals)if(url.includes("/challenge/")){
  f.originals.set(url,new TextEncoder().encode("mutated"));break;
 }
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("one of two competing CAS admissions must fail",()=>withRetention(async f=>{
 const p=await f.pair(),xs=await Promise.allSettled([f.make().attest(p),f.make().attest(p)]);
 assert.equal(xs.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(xs.filter(x=>x.status==="rejected").length,1);
}));
test("changed local SQLite receipt cannot defeat pinned readback",()=>withRetention(async f=>{
 const r=await f.make().attest(await f.pair()),x=sqliteCommand(f.retentionDatabase,{op:"read"});
 sqliteCommand(f.retentionDatabase,{op:"cas",version:1,snapshot:{...x.snapshot,
  records:[{...x.snapshot.records[0],note:"{}"}]}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("distinct simulated holders do not prove independent custody",()=>withRetention(async f=>{
 const v=f.make();await v.attest(await f.pair());const s=await v.status();
 assert.equal(s.independentAdministratorsProven,false);
 assert.equal(s.independentRetentionProven,false);
 assert.equal(s.externalFinality,"HOLD");
}));
