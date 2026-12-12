import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,sha256} from "./brace-ledger.mjs";
import {CustodyV6,memoryCustodyStore,challengeStatement,checkpointStatement} from "./brace-custody-v6.mjs";
globalThis.crypto ??= webcrypto;
const SOURCE="b".repeat(64),hex=b=>Buffer.from(b).toString("hex");
async function fixture(){
 const keys={},anchors={};
 for(const w of ["witness-a","witness-b"]){
  keys[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[w].publicKey));
  const nonce="enrollment-challenge-"+w;
  const challenge=challengeStatement({witness:w,nonce,sourceTip:SOURCE});
  const challengeSignature=hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(challenge)));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex),challengeNonce:nonce,challengeSignature};
 }
 const store=memoryCustodyStore();
 const make=(override={})=>new CustodyV6({sourceTip:SOURCE,sourceVerify:async t=>t===SOURCE,
    store,trustedTip:null,anchors,...override});
 async function signed(v,w="witness-a",nonce="checkpoint-nonce-0000001"){
  const old=await v.reopen();
  const stmt=checkpointStatement({witness:w,nonce,sourceTip:SOURCE,
   ordinal:old.ordinal[w]+1,previous:old.heads[w]});
  return {witness:w,nonce,signature:hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(stmt)))};
 }
 return {keys,anchors,store,make,signed};
}
test("enrollment verifies both original challenge signatures",async()=>{const f=await fixture();assert.equal((await f.make().status()).ordinal["witness-a"],0);});
test("valid signed checkpoint A",async()=>{const f=await fixture(),v=f.make();await v.admit(await f.signed(v));assert.equal((await v.status()).ordinal["witness-a"],1);});
test("both witness checkpoints retain independent sequence counters",async()=>{
 const f=await fixture(),v=f.make();
 await v.admit(await f.signed(v));
 await v.admit(await f.signed(v,"witness-b","checkpoint-nonce-b-000001"));
 assert.deepEqual((await v.status()).ordinal,{"witness-a":1,"witness-b":1});
});
test("restart caller tip required",async()=>{
 const f=await fixture(),v=f.make();const r=await v.admit(await f.signed(v));
 assert.equal((await f.make({trustedTip:r.hash}).status()).ordinal["witness-a"],1);
 await assert.rejects(f.make().status(),BraceHold);
});
test("invalid enrollment signature denied",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);anchors["witness-a"].challengeSignature="00".repeat(64);
 await assert.rejects(f.make({anchors}).status(),BraceHold);
});
test("forged checkpoint signature denied",async()=>{
 const f=await fixture(),v=f.make(),p=await f.signed(v);p.signature="00".repeat(64);
 await assert.rejects(v.admit(p),BraceHold);
});
test("unknown witness denied",async()=>{
 const f=await fixture(),v=f.make();
 await assert.rejects(v.admit({witness:"witness-c",nonce:"long-unknown-nonce-123",signature:"00".repeat(64)}),BraceHold);
});
test("source requalification required",async()=>{
 const f=await fixture();await assert.rejects(f.make({sourceVerify:async()=>false}).status(),BraceHold);
});
test("same signing key twice denied",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);
 anchors["witness-b"].publicHex=anchors["witness-a"].publicHex;
 await assert.rejects(f.make({anchors}).status(),BraceHold);
});
test("wrong enrolled fingerprint denied",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);
 anchors["witness-a"].fingerprint="f".repeat(64);
 await assert.rejects(f.make({anchors}).status(),BraceHold);
});
test("one-use nonce cannot be replayed across witnesses",async()=>{
 const f=await fixture(),v=f.make(),nonce="same-one-use-nonce-001";
 await v.admit(await f.signed(v,"witness-a",nonce));
 await assert.rejects(v.admit(await f.signed(v,"witness-b",nonce)),BraceHold);
});
test("retained signed bytes tampering is detected",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.signed(v));
 const snap=await f.store.read();snap.records[0].note="{}";await f.store.write(snap);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("truncated retained history is detected",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.signed(v));
 await f.store.write({trustedTip:null,records:[],maxRecords:1311});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("reordered witness history is detected",async()=>{
 const f=await fixture(),v=f.make();await v.admit(await f.signed(v));
 await v.admit(await f.signed(v,"witness-b","other-unique-nonce-0002"));
 const snap=await f.store.read();snap.records.reverse();await f.store.write(snap);
 await assert.rejects(f.make({trustedTip:v.tip}).status(),BraceHold);
});
test("wrong source pinned history denied",async()=>{
 const f=await fixture();
 await assert.rejects(f.make({sourceTip:"e".repeat(64)}).status(),BraceHold);
});
test("retained readback corruption forces HOLD",async()=>{
 const f=await fixture(),v=f.make();
 let snapshot=await f.store.read();
 const bad={read:async()=>structuredClone(snapshot),write:async s=>{snapshot={...s,trustedTip:null}}};
 const other=f.make({store:bad});
 await assert.rejects(other.admit(await f.signed(other)),BraceHold);
 await assert.rejects(other.status(),BraceHold);
});
test("independent control never inferred from two synthetic keys",async()=>{
 const f=await fixture(),v=f.make();
 await v.admit(await f.signed(v));
 const s=await v.status();
 assert.equal(s.independentAdministrationProven,false);
 assert.equal(s.externalFinality,"HOLD");
});
test("wrong previous per-witness checkpoint cannot pass",async()=>{
 const f=await fixture(),v=f.make();
 await v.admit(await f.signed(v));
 const stmt=checkpointStatement({witness:"witness-a",ordinal:2,previous:null,
   nonce:"wrong-predecessor-000001",sourceTip:SOURCE});
 const signature=hex(await crypto.subtle.sign("Ed25519",f.keys["witness-a"].privateKey,new TextEncoder().encode(stmt)));
 await assert.rejects(v.admit({witness:"witness-a",nonce:"wrong-predecessor-000001",signature}),BraceHold);
});
