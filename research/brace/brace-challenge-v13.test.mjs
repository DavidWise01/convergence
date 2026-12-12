import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {SignedCustodyV13,memoryChallengeStore,challengeResponse} from "./brace-challenge-v13.mjs";
globalThis.crypto??=webcrypto;
const TIP="a".repeat(64),hex=x=>Buffer.from(x).toString("hex");
async function fixture(){
 const keys={},anchors={};
 for(const w of ["administrator-a","administrator-b"]){
  keys[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[w].publicKey));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex)};
 }
 const store=memoryChallengeStore();
 let responder=async (w,req)=>{
  const statement=challengeResponse({administrator:w,nonce:req.nonce,sourceTip:TIP,
   challengeReceipt:req.challengeReceipt,retainedTip:TIP});
  const signature=hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(statement)));
  return canonical({statement,signature});
 };
 const make=(over={})=>new SignedCustodyV13({
  sourceTip:TIP,sourceVerify:async x=>x===TIP,anchors,store,
  trustedTip:null,fetchSigned:(...args)=>responder(...args),...over});
 return {make,store,anchors,keys,setResponder:fn=>{responder=fn;}};
}
test("empty register remains unapproved",async()=>{const f=await fixture(),s=await f.make().status();assert.equal(s.issued,0);assert.equal(s.externalFinality,"HOLD");});
test("issue and consume matching original",async()=>{
 const f=await fixture(),v=f.make();const r=await v.issue("administrator-a","challenge-a-000000000001");
 await v.consume(r.hash);const s=await v.status();assert.equal(s.issued,1);assert.equal(s.consumed,1);
});
test("two separate operator challenges",async()=>{
 const f=await fixture(),v=f.make();
 const a=await v.issue("administrator-a","challenge-a-000000000001");
 const b=await v.issue("administrator-b","challenge-b-000000000001");
 await v.consume(a.hash);await v.consume(b.hash);
 assert.equal((await v.status()).consumed,2);
});
test("pending challenge is not consumed",async()=>{
 const f=await fixture(),v=f.make();await v.issue("administrator-a","challenge-a-000000000001");
 assert.equal((await v.status()).pending,1);
});
test("restart with caller pinned highwater",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 assert.equal((await f.make({trustedTip:r.hash}).status()).issued,1);
});
test("restart without highwater rejects rollback",async()=>{
 const f=await fixture(),v=f.make();await v.issue("administrator-a","challenge-a-000000000001");
 await assert.rejects(f.make().status(),BraceHold);
});
test("challenge reused across operators is denied",async()=>{
 const f=await fixture(),v=f.make();await v.issue("administrator-a","shared-challenge-000000001");
 await assert.rejects(v.issue("administrator-b","shared-challenge-000000001"),BraceHold);
});
test("consumption cannot repeat",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 await v.consume(r.hash);await assert.rejects(v.consume(r.hash),BraceHold);
});
test("invalid signature is denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 f.setResponder(async()=>canonical({statement:challengeResponse({administrator:"administrator-a",nonce:"challenge-a-000000000001",sourceTip:TIP,challengeReceipt:r.hash,retainedTip:TIP}),signature:"00".repeat(64)}));
 await assert.rejects(v.consume(r.hash),BraceHold);
});
test("other challenge receipt cannot be substituted",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 f.setResponder(async()=>canonical({statement:challengeResponse({administrator:"administrator-a",nonce:"challenge-a-000000000001",sourceTip:TIP,challengeReceipt:"f".repeat(64),retainedTip:TIP}),signature:"00".repeat(64)}));
 await assert.rejects(v.consume(r.hash),BraceHold);
});
test("two sequential reads must match",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 let n=0;f.setResponder(async()=>++n===1?"first":"second");
 await assert.rejects(v.consume(r.hash),BraceHold);
});
test("substituted key fingerprint rejected",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);anchors["administrator-a"].fingerprint="e".repeat(64);
 await assert.rejects(f.make({anchors}).status(),BraceHold);
});
test("wrong source verification denied",async()=>{
 const f=await fixture();await assert.rejects(f.make({sourceVerify:async()=>false}).status(),BraceHold);
});
test("retained issue mutation denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 const x=await f.store.read();x.records[0].note="{}";await f.store.write(x);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("corrupt storage readback forces HOLD",async()=>{
 const f=await fixture(),v=f.make();let saved=await f.store.read();
 const bad={read:async()=>structuredClone(saved),write:async x=>{saved={...x,trustedTip:null}}};
 const other=f.make({store:bad});await assert.rejects(other.issue("administrator-a","challenge-a-000000000001"),BraceHold);
 await assert.rejects(other.status(),BraceHold);
});
test("same two locally held keys never certify independent custody",async()=>{
 const f=await fixture(),v=f.make(),r=await v.issue("administrator-a","challenge-a-000000000001");
 await v.consume(r.hash);const x=await v.status();
 assert.equal(x.independentAdministrationProven,false);assert.equal(x.crashSafeConsumptionProven,false);
});
