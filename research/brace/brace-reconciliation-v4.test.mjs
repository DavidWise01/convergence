import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {ShadowLedger,memoryShadowStore} from "./brace-shadow-v3.mjs";
import {BraceHold,sha256} from "./brace-ledger.mjs";
import {ReconciliationV4,memoryReceiptStore,evaluationStatement} from "./brace-reconciliation-v4.mjs";
globalThis.crypto ??= webcrypto;
const hex=b=>Buffer.from(b).toString("hex");
async function fixture(){
 const shadowStore=memoryShadowStore();
 const shadow=new ShadowLedger({store:shadowStore,trustedTip:null});
 const left=await shadow.claim("clock","17:43","local");
 const right=await shadow.claim("clock","17:44","local");
 const keypair=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const pubHex=hex(await crypto.subtle.exportKey("raw",keypair.publicKey));
 const fingerprint=await sha256(pubHex);
 const receiptStore=memoryReceiptStore();
 const make=(tip=null,source=shadow.tip)=>new ReconciliationV4({
   shadowStore,shadowTip:source,receiptStore,receiptTip:tip,
   evaluatorPublicHex:pubHex,evaluatorFingerprint:fingerprint});
 const signed=async({m=make(),a=left.hash,b=right.hash,decision="unresolved",reason="lack independent observation",nonce="once-0000000000001",ordinal=1,previous=null,source=shadow.tip}={})=>{
   const statement=evaluationStatement({sourceTip:source,left:a,right:b,subject:"clock",decision,reason,nonce,ordinal,previous});
   const signatureHex=hex(await crypto.subtle.sign("Ed25519",keypair.privateKey,new TextEncoder().encode(statement)));
   return {m,record:{left:a,right:b,decision,reason,nonce,signatureHex}};
 };
 return {shadow,shadowStore,left,right,keypair,pubHex,fingerprint,receiptStore,make,signed};
}
test("empty sidecar reopens against pinned v3 original",async()=>{const f=await fixture();assert.equal((await f.make().status()).adjudications,0);});
test("signed unresolved conflict admitted without promoting finality",async()=>{
 const f=await fixture(),s=await f.signed();
 await s.m.admit(s.record);
 const status=await s.m.status();
 assert.equal(status.adjudications,1);assert.equal(status.externalFinality,"HOLD");
});
test("two conflicting originals are retained unchanged",async()=>{
 const f=await fixture(),before=await f.shadowStore.read(),s=await f.signed();
 await s.m.admit(s.record);
 assert.deepEqual(await f.shadowStore.read(),before);
});
test("restart with caller-pinned receipt tip",async()=>{
 const f=await fixture(),s=await f.signed(),r=await s.m.admit(s.record);
 assert.equal((await f.make(r.hash).status()).adjudications,1);
});
test("reopen without retained tip denied",async()=>{
 const f=await fixture(),s=await f.signed();await s.m.admit(s.record);
 await assert.rejects(f.make().status(),BraceHold);
});
test("signature replacement denied",async()=>{
 const f=await fixture(),s=await f.signed();
 s.record.signatureHex="00".repeat(64);
 await assert.rejects(s.m.admit(s.record),BraceHold);
});
test("attestation for nonconflicting pointers denied",async()=>{
 const f=await fixture(),s=await f.signed({b:f.left.hash});
 await assert.rejects(s.m.admit(s.record),BraceHold);
});
test("source tip mismatch denied",async()=>{
 const f=await fixture(),s=await f.signed({source:"f".repeat(64)});
 await assert.rejects(s.m.admit(s.record),BraceHold);
});
test("enrolled public-key substitution denied",async()=>{
 const f=await fixture(),s=await f.signed();
 const other=new ReconciliationV4({shadowStore:f.shadowStore,shadowTip:f.shadow.tip,
   receiptStore:f.receiptStore,receiptTip:null,
   evaluatorPublicHex:"ab".repeat(32),evaluatorFingerprint:f.fingerprint});
 await assert.rejects(other.admit(s.record),BraceHold);
});
test("duplicate evaluation of same conflict denied",async()=>{
 const f=await fixture(),s=await f.signed(),r=await s.m.admit(s.record);
 const next=await f.signed({m:f.make(r.hash),nonce:"once-0000000000002",ordinal:2,previous:r.hash});
 await assert.rejects(next.m.admit(next.record),BraceHold);
});
test("modified retained original denied",async()=>{
 const f=await fixture(),s=await f.signed(),r=await s.m.admit(s.record);
 const copy=await f.receiptStore.read();copy.records[0].note="{}";
 await f.receiptStore.write(copy);
 await assert.rejects(f.make(r.hash).status(),BraceHold);
});
test("source history rollback denied",async()=>{
 const f=await fixture(),s=await f.signed(),r=await s.m.admit(s.record);
 const original=await f.shadowStore.read();original.records.pop();
 original.trustedTip=f.left.hash;
 await f.shadowStore.write(original);
 await assert.rejects(f.make(r.hash).status(),BraceHold);
});
test("replay nonce denied",async()=>{
 const f=await fixture(),s=await f.signed(),r=await s.m.admit(s.record);
 const next=await f.signed({m:f.make(r.hash),nonce:s.record.nonce,ordinal:2,previous:r.hash});
 await assert.rejects(next.m.admit(next.record),BraceHold);
});
test("untrusted adjudicator never receives independent custody status",async()=>{
 const f=await fixture(),s=await f.signed();await s.m.admit(s.record);
 const status=await s.m.status();
 assert.equal(status.independentAdministrationProven,false);
 assert.equal(status.automaticPromotion,false);
});
test("write/readback substitution causes HOLD",async()=>{
 const f=await fixture(),original=await f.receiptStore.read();
 const bad={read:()=>f.receiptStore.read(),write:async(v)=>f.receiptStore.write({...v,trustedTip:null})};
 const m=new ReconciliationV4({shadowStore:f.shadowStore,shadowTip:f.shadow.tip,receiptStore:bad,
   receiptTip:null,evaluatorPublicHex:f.pubHex,evaluatorFingerprint:f.fingerprint});
 const s=await f.signed({m});
 await assert.rejects(m.admit(s.record),BraceHold);
});
