import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {HighwaterV11,memoryHighwaterStore,highwaterStatement} from "./brace-highwater-v11.mjs";
globalThis.crypto??=webcrypto;
const S="a".repeat(64),L="b".repeat(64),R="c".repeat(64),H="d".repeat(64);
const hex=x=>Buffer.from(x).toString("hex");
async function fixture(){
 const pairs={},anchors={},store=memoryHighwaterStore();
 for(const w of ["administrator-a","administrator-b"]){
  pairs[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",pairs[w].publicKey));
  anchors[w]={administrator:w,publicHex,fingerprint:await sha256(publicHex)};
 }
 const make=(extra={})=>new HighwaterV11({sourceVerify:async x=>x.sourceTip===S&&x.leftTip===L&&x.rightTip===R,
  sourceTip:S,leftTip:L,rightTip:R,anchors,store,trustedTip:null,...extra});
 async function signed(w="administrator-a",seq=1,prev=null,nonce="challenge-0000000000000001",overrides={}){
  const statement=highwaterStatement({administrator:w,challenge:nonce,sourceTip:S,
    leftTip:L,rightTip:R,ordinal:seq,previous:prev,retainedTip:H,...overrides});
  const signature=hex(await crypto.subtle.sign("Ed25519",pairs[w].privateKey,new TextEncoder().encode(statement)));
  return canonical({statement,signature});
 }
 return {pairs,anchors,store,make,signed};
}
test("empty challenge register has no independence promotion",async()=>{const f=await fixture();const s=await f.make().status();assert.equal(s.signedHighwaterResponses,0);assert.equal(s.independentAdministrationProven,false);});
test("first signed response admitted",async()=>{const f=await fixture(),v=f.make();await v.admit(await f.signed());assert.equal((await v.status()).signedHighwaterResponses,1);});
test("two administrator responses agree on highwater",async()=>{
 const f=await fixture(),v=f.make();
 await v.admit(await f.signed());await v.admit(await f.signed("administrator-b",1,null,"challenge-b-00000000000001"));
 assert.deepEqual((await v.status()).epochs,{"administrator-a":1,"administrator-b":1});
});
test("second epoch chains exact earlier receipt",async()=>{
 const f=await fixture(),v=f.make();const r=await v.admit(await f.signed());
 await v.admit(await f.signed("administrator-a",2,r.hash,"challenge-a-epoch2-000001"));
 assert.equal((await v.status()).epochs["administrator-a"],2);
});
test("caller highwater required on restart",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.signed());
 assert.equal((await f.make({trustedTip:r.hash}).status()).signedHighwaterResponses,1);
 await assert.rejects(f.make().status(),BraceHold);
});
test("two slot duplicate signing key denied",async()=>{
 const f=await fixture(),a=structuredClone(f.anchors);a["administrator-b"].publicHex=a["administrator-a"].publicHex;
 assert.throws(()=>f.make({anchors:a}),BraceHold);
});
test("key fingerprint substitution denied",async()=>{
 const f=await fixture(),a=structuredClone(f.anchors);a["administrator-a"].fingerprint="f".repeat(64);
 await assert.rejects(f.make({anchors:a}).status(),BraceHold);
});
test("forged challenge signature denied",async()=>{
 const f=await fixture(),raw=JSON.parse(await f.signed());raw.signature="00".repeat(64);
 await assert.rejects(f.make().admit(canonical(raw)),BraceHold);
});
test("wrong retained source highwater denied",async()=>{
 const f=await fixture(),original=await f.signed("administrator-a",1,null,"challenge-0000000000000001",{sourceTip:"f".repeat(64)});
 await assert.rejects(f.make().admit(original),BraceHold);
});
test("wrong predecessor signature refused",async()=>{
 const f=await fixture(),v=f.make();await v.admit(await f.signed());
 await assert.rejects(v.admit(await f.signed("administrator-a",2,"f".repeat(64),"challenge-a-epoch2-000001")),BraceHold);
});
test("cross-operator one-use challenge replay refused",async()=>{
 const f=await fixture(),v=f.make(),nonce="replay-across-operators-00001";
 await v.admit(await f.signed("administrator-a",1,null,nonce));
 await assert.rejects(v.admit(await f.signed("administrator-b",1,null,nonce)),BraceHold);
});
test("conflicting signed highwater refused",async()=>{
 const f=await fixture(),v=f.make();await v.admit(await f.signed());
 await assert.rejects(v.admit(await f.signed("administrator-b",1,null,"challenge-b-00000000000001",{retainedTip:"e".repeat(64)})),BraceHold);
});
test("unsigned challenge cannot be admitted",async()=>{
 const f=await fixture();await assert.rejects(f.make().admit("{}"),BraceHold);
});
test("changed retained signed original denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.signed());
 const snap=await f.store.read();snap.records[0].note="{}";await f.store.write(snap);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("erased retained highwater denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.signed());
 await f.store.write({records:[],trustedTip:null,maxRecords:1311});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("source callback failure cannot be bypassed",async()=>{
 const f=await fixture();await assert.rejects(f.make({sourceVerify:async()=>false}).status(),BraceHold);
});
test("post-write storage mismatch enters permanent HOLD",async()=>{
 const f=await fixture();let saved=await f.store.read();
 const bad={read:async()=>structuredClone(saved),write:async x=>{saved={...structuredClone(x),trustedTip:null}}};
 const v=f.make({store:bad});
 await assert.rejects(v.admit(await f.signed()),BraceHold);
 await assert.rejects(v.status(),BraceHold);
});
test("competing epoch after first signed successor refused",async()=>{
 const f=await fixture(),v=f.make();await v.admit(await f.signed());
 await assert.rejects(v.admit(await f.signed("administrator-a",1,null,"a-different-epoch1-nonce")),BraceHold);
});
test("distinct signatures never imply independently operated custodians",async()=>{
 const f=await fixture(),v=f.make();await v.admit(await f.signed());const s=await v.status();
 assert.equal(s.externalFinality,"HOLD");assert.equal(s.independentAdministrationProven,false);
});
