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
  databasePath,close:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}
test("dual service roots authorize two witness signing keys",()=>run(async f=>{
 const s=await f.make().status();assert.equal(s.signedServiceEnrollments,2);
 assert.equal(s.externalFinality,"HOLD");
}));
test("service enrollment qualifies actual v23 SQLite admission",()=>run(async f=>{
 const v=f.make(),r=await v.attest(f.checkpoint);
 assert.equal((await v.status()).crossOriginCheckpointPairs,1);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).snapshot.trustedTip,r.hash);
}));
test("caller pinned restart requalifies both service enrollments",()=>run(async f=>{
 const r=await f.make().attest(f.checkpoint);
 assert.equal((await f.make({retainedTip:r.hash}).status()).crossOriginCheckpointPairs,1);
}));
test("missing external highwater denies recovery",()=>run(async f=>{
 await f.make().attest(f.checkpoint);await assert.rejects(f.make().status(),BraceHold);
}));
test("changed signed issuer service original causes HOLD",()=>run(async f=>{
 const r=await f.make().attest(f.checkpoint);
 f.originals.set(f.entries["witness-a"].url,new TextEncoder().encode("changed"));
 await assert.rejects(f.make({retainedTip:r.hash}).status(),BraceHold);
}));
test("wrong service root fingerprint rejected",()=>run(async f=>{
 const roots=structuredClone(f.roots);roots["witness-a"].fingerprint="f".repeat(64);
 await assert.rejects(f.make({roots}).status(),BraceHold);
}));
test("wrong service root key rejected",()=>run(async f=>{
 const roots=structuredClone(f.roots);roots["witness-b"].publicHex="f".repeat(64);
 await assert.rejects(f.make({roots}).status(),BraceHold);
}));
test("wrong operator claim rejected",()=>run(async f=>{
 await assert.rejects(f.make({operators:{...f.operators,"witness-a":"operator-omega"}}).status(),BraceHold);
}));
test("changed pinned witness key denied",()=>run(async f=>{
 const cfg={...f.v23Config,anchors:structuredClone(f.anchors)};
 cfg.anchors["witness-a"].publicHex="f".repeat(64);
 await assert.rejects(f.make({v23Config:cfg}).status(),BraceHold);
}));
test("substituted checkpoint SHA in enrollment denied",()=>run(async f=>{
 const cfg={...f.v23Config,expectedSha:{...f.expectedSha,"witness-b":"f".repeat(64)}};
 await assert.rejects(f.make({v23Config:cfg}).status(),BraceHold);
}));
test("two service slots cannot reuse root key",()=>run(async f=>{
 const roots=structuredClone(f.roots);roots["witness-b"].publicHex=roots["witness-a"].publicHex;
 assert.throws(()=>f.make({roots}),BraceHold);
}));
test("two service slots cannot have one operator",()=>run(async f=>{
 const operators={...f.operators,"witness-b":f.operators["witness-a"]};
 assert.throws(()=>f.make({operators}),BraceHold);
}));
test("enrollment rejects moved hostname",()=>run(async f=>{
 const cfg={...f.v23Config,hosts:{...hosts,"witness-a":"moved.example.org"}};
 await assert.rejects(f.make({v23Config:cfg}).status(),BraceHold);
}));
test("revoked or unavailable service original is HOLD",()=>run(async f=>{
 f.originals.delete(f.entries["witness-b"].url);
 await assert.rejects(f.make().status(),BraceHold);
}));
test("distinct roots and hostnames do not prove independent custody",()=>run(async f=>{
 const s=await f.make().status();
 assert.equal(s.independentlyOperatedWitnessesProven,false);
 assert.equal(s.independentHighwaterRetentionProven,false);
}));
