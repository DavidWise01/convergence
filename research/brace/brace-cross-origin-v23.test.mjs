import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {CrossOriginHighwaterV23,crossOriginStatement,strictWitnessUrl,strictHttpsBytes} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
globalThis.crypto??=webcrypto;
const TIP="a".repeat(64),SNAP="b".repeat(64),hosts={"witness-a":"witness-a.example.org","witness-b":"witness-b.example.net"};
const hex=b=>Buffer.from(b).toString("hex");
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v23-")),databasePath=join(root,"witness.sqlite"),
 anchors={},keys={},published=new Map(),expectedSha={"witness-a":"0".repeat(64),"witness-b":"0".repeat(64)};
 for(const role of ["witness-a","witness-b"]){
  keys[role]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[role].publicKey));
  anchors[role]={publicHex,fingerprint:await sha256(publicHex)};
 }
 let reads=0;
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);reads++;return published.get(url);};
 const make=(over={})=>new CrossOriginHighwaterV23({sourceVerify:async(t,s)=>t===TIP&&s===SNAP,
  sourceTip:TIP,sourceSnapshotSha:SNAP,anchors,hosts,fetchBytes,expectedSha,
  databasePath,trustedTip:null,...over});
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const role of ["witness-a","witness-b"]){
   const statement=crossOriginStatement({role,sourceTip:over.sourceTip??TIP,
     sourceSnapshotSha:over.snapshotSha??SNAP,retainedTip:over.retainedTip??TIP,
     epoch,previous,challenge:over.challenge?.[role]??("challenge-"+role+"-"+epoch+"-2026")});
   const signature=hex(await crypto.subtle.sign("Ed25519",keys[role].privateKey,new TextEncoder().encode(statement)));
   const original=canonical({statement,signature}),url="https://"+hosts[role]+"/original/"+role+"-"+epoch+".json";
   const sha=await sha256(original);published.set(url,new TextEncoder().encode(original));
   entries[role]={url,sha};expectedSha[role]=sha;
  }
  return entries;
 }
 return {root,databasePath,make,pair,anchors,hosts,expectedSha,published,keys,
  get reads(){return reads;},close:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}
test("strict origin accepts only designated TLS hostname",()=>{
 assert.equal(strictWitnessUrl("https://witness-a.example.org/original/a.json","witness-a.example.org"),
  "https://witness-a.example.org/original/a.json");
});
test("HTTP downgrade and wrong hostname denied",()=>{
 assert.throws(()=>strictWitnessUrl("http://witness-a.example.org/o","witness-a.example.org"),BraceHold);
 assert.throws(()=>strictWitnessUrl("https://elsewhere.example.org/o","witness-a.example.org"),BraceHold);
});
test("query, credentials and fragment denied",()=>{
 for(const u of ["https://x@y.example.org/o","https://y.example.org/o?v=2","https://y.example.org/o#p"])
  assert.throws(()=>strictWitnessUrl(u,"y.example.org"),BraceHold);
});
test("HTTPS redirect is rejected by transport adapter",async()=>{
 const fetchImpl=async()=>({ok:true,url:"https://bad.example.org/o",headers:{get:()=>null},arrayBuffer:async()=>new ArrayBuffer(0)});
 await assert.rejects(strictHttpsBytes("https://good.example.org/o",{allowedHost:"good.example.org",fetchImpl}),BraceHold);
});
test("fetch adapter uses redirect-error policy",async()=>{
 let opts;
 await strictHttpsBytes("https://good.example.org/o",{allowedHost:"good.example.org",
  fetchImpl:async(url,o)=>{opts=o;return {ok:true,url,headers:{get:()=>null},arrayBuffer:async()=>new ArrayBuffer(0)};}});
 assert.equal(opts.redirect,"error");assert.equal(opts.credentials,"omit");
});
test("two cross-origin signed originals append one SQLite checkpoint",()=>run(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 assert.match(r.hash,/^[a-f0-9]{64}$/);
 assert.equal((await v.status()).crossOriginCheckpointPairs,1);
 assert.ok(f.reads>=4);
}));
test("restart pins checkpoint tip and verifies both hosts again",()=>run(async f=>{
 const r=await f.make().attest(await f.pair());
 assert.equal((await f.make({trustedTip:r.hash}).status()).crossOriginCheckpointPairs,1);
 await assert.rejects(f.make().status(),BraceHold);
}));
test("different source snapshot hash is HOLD",()=>run(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{snapshotSha:"c".repeat(64)})),BraceHold);
}));
test("different retained source tip is HOLD",()=>run(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{retainedTip:"d".repeat(64)})),BraceHold);
}));
test("conflicting witness bytes at same URL are rejected",()=>run(async f=>{
 const p=await f.pair();f.published.set(p["witness-b"].url,new TextEncoder().encode("spoofed"));
 await assert.rejects(f.make().attest(p),BraceHold);
}));
test("same public key for both hosts is rejected",()=>run(async f=>{
 const anchors=structuredClone(f.anchors);
 anchors["witness-b"].publicHex=anchors["witness-a"].publicHex;
 assert.throws(()=>f.make({anchors}),BraceHold);
}));
test("source requalification false stops all readback",()=>run(async f=>{
 await assert.rejects(f.make({sourceVerify:async()=>false}).attest(await f.pair()),BraceHold);
}));
test("missing local original is HOLD",()=>run(async f=>{
 const p=await f.pair();f.published.delete(p["witness-a"].url);
 await assert.rejects(f.make().attest(p),BraceHold);
}));
test("mutated retained witness original detected on restart",()=>run(async f=>{
 const p=await f.pair(),r=await f.make().attest(p);
 f.published.set(p["witness-a"].url,new TextEncoder().encode("changed"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("stale witness CAS highwater is HOLD",()=>run(async f=>{
 const p=await f.pair();await f.make().attest(p);
 await assert.rejects(f.make().status(),BraceHold);
}));
test("concurrent witness CAS accepts only one",()=>run(async f=>{
 const p=await f.pair(),results=await Promise.allSettled([f.make().attest(p),f.make().attest(p)]);
 assert.equal(results.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).snapshot.records.length,1);
}));
test("two different hostnames still do not prove distinct administration",()=>run(async f=>{
 const v=f.make();await v.attest(await f.pair());
 const s=await v.status();assert.equal(s.independentAdministrationProven,false);
 assert.equal(s.independentHighwaterRetentionProven,false);assert.equal(s.externalFinality,"HOLD");
}));
