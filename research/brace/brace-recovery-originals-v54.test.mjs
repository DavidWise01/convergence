import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {verifyRecoveryOriginalsV54} from "./brace-recovery-originals-v54.mjs";
const A="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64);
const hash=x=>createHash("sha256").update(x).digest("hex");
async function fixture(){
 const map=new Map(),pinnedOrigins={},witnessRoots={};
 const callerPins={registryTip:A,localTip:B,epoch:4,
  challenge:"independently-pinned-v54-recovery-0001",predecessorTip:null};
 for(const [role,identity,host,original] of [
  ["custodian-a","recovery-alpha","recover-a.example.org",C],
  ["custodian-b","recovery-beta","recover-b.example.net",D]]){
  const pair=await webcrypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=Buffer.from(await webcrypto.subtle.exportKey("raw",pair.publicKey)).toString("hex");
  witnessRoots[role]={publicHex,fingerprint:hash(publicHex)};
  const statement=canonical({domain:"BRACE/RECOVERY-ORIGINAL/v54",role,identity,
   registryTip:A,localTip:B,epoch:4,challenge:callerPins.challenge,
   predecessorTip:null,retainedSha256:original,recoveredSha256:original});
  const signature=Buffer.from(await webcrypto.subtle.sign("Ed25519",pair.privateKey,
   new TextEncoder().encode(statement))).toString("hex");
  const payload=Buffer.from(canonical({statement,signature}));
  const url="https://"+host+"/recovery.json";
  map.set(url,payload);pinnedOrigins[role]={url,host,sha:hash(payload),identity};
 }
 const fetchImpl=(url,opts)=>{
  assert.equal(opts.redirect,"error");
  const payload=map.get(url);
  if(!payload)throw Error("missing original");
  return {ok:true,status:200,url,redirected:false,type:"basic",headers:{get:()=>null},
   arrayBuffer:async()=>payload.buffer.slice(payload.byteOffset,payload.byteOffset+payload.length)};
 };
 return {map,config:{pinnedOrigins,witnessRoots,callerPins,fetchImpl,allowSyntheticTransport:true}};
}
const rejects=async c=>assert.rejects(verifyRecoveryOriginalsV54(c),BraceHold);
test("missing originals returns HOLD",async()=>{
 const r=await verifyRecoveryOriginalsV54();assert.equal(r.externalFinality,"HOLD");
});
test("two signed originals never prove physical cold recovery",async()=>{
 const {config}=await fixture(),r=await verifyRecoveryOriginalsV54(config);
 assert.equal(r.verifiedRecoveryOriginals,2);
 assert.equal(r.actualOffhostRetentionProven,false);
 assert.equal(r.physicalColdStartProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("stale local highwater denied",async()=>{
 const {config}=await fixture();await rejects({...config,callerPins:{...config.callerPins,localTip:C}});
});
test("wrong registry tip denied",async()=>{
 const {config}=await fixture();await rejects({...config,callerPins:{...config.callerPins,registryTip:D}});
});
test("stale challenge denied",async()=>{
 const {config}=await fixture();await rejects({...config,callerPins:{...config.callerPins,challenge:"another-independent-v54-challenge-0002"}});
});
test("wrong epoch denied",async()=>{
 const {config}=await fixture();await rejects({...config,callerPins:{...config.callerPins,epoch:5}});
});
test("wrong predecessor denied",async()=>{
 const {config}=await fixture();await rejects({...config,callerPins:{...config.callerPins,predecessorTip:A}});
});
test("duplicate host denied",async()=>{
 const {config}=await fixture(),origins=structuredClone(config.pinnedOrigins);
 origins["custodian-b"].host=origins["custodian-a"].host;
 await rejects({...config,pinnedOrigins:origins});
});
test("duplicate root denied",async()=>{
 const {config}=await fixture(),roots=structuredClone(config.witnessRoots);
 roots["custodian-b"]={...roots["custodian-a"]};
 await rejects({...config,witnessRoots:roots});
});
test("tampered immutable bytes denied",async()=>{
 const {config,map}=await fixture();
 map.set(config.pinnedOrigins["custodian-a"].url,Buffer.from("tamper"));
 await rejects(config);
});
test("forged signature with repinned bytes denied",async()=>{
 const {config,map}=await fixture(),pins=structuredClone(config.pinnedOrigins);
 const url=pins["custodian-b"].url,env=JSON.parse(map.get(url).toString());
 env.signature="0".repeat(128);const content=Buffer.from(canonical(env));
 map.set(url,content);pins["custodian-b"].sha=hash(content);
 await rejects({...config,pinnedOrigins:pins});
});
test("test network injection without opt-in denied",async()=>{
 const {config}=await fixture();await rejects({...config,allowSyntheticTransport:false});
});
test("missing original denied",async()=>{
 const {config,map}=await fixture();map.delete(config.pinnedOrigins["custodian-a"].url);
 await assert.rejects(verifyRecoveryOriginalsV54(config));
});
