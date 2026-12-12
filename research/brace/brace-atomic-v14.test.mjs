import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {SignedCustodyV13,memoryChallengeStore,challengeResponse} from "./brace-challenge-v13.mjs";
import {AtomicConsumptionV14,memoryCASStore} from "./brace-atomic-v14.mjs";
globalThis.crypto??=webcrypto;
const SOURCE="b".repeat(64),hex=x=>Buffer.from(x).toString("hex");
async function fixture(){
 const pairs={},anchors={};
 for(const w of ["administrator-a","administrator-b"]){
  pairs[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",pairs[w].publicKey));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex)};
 }
 const srcStore=memoryChallengeStore(),fetchSigned=async(w,req)=>{
  const statement=challengeResponse({administrator:w,nonce:req.nonce,sourceTip:SOURCE,
   challengeReceipt:req.challengeReceipt,retainedTip:SOURCE});
  const signature=hex(await crypto.subtle.sign("Ed25519",pairs[w].privateKey,new TextEncoder().encode(statement)));
  return canonical({statement,signature});
 };
 const config={sourceTip:SOURCE,sourceVerify:async t=>t===SOURCE,anchors,store:srcStore,fetchSigned};
 const src=new SignedCustodyV13({...config,trustedTip:null});
 const issue=await src.issue("administrator-a","atomic-one-use-challenge-0001");
 await src.consume(issue.hash);
 const store=memoryCASStore();
 const make=(extra={})=>new AtomicConsumptionV14({
  v13Config:config,v13Tip:src.tip,store,trustedTip:null,...extra});
 return {src,srcStore,store,issue,config,make};
}
test("empty atomic audit is not external custody",async()=>{
 const f=await fixture(),s=await f.make().status();
 assert.equal(s.admissions,0);assert.equal(s.externalFinality,"HOLD");
});
test("signed consumption admitted via CAS",async()=>{
 const f=await fixture(),v=f.make();await v.admit(f.issue.hash);
 assert.equal((await v.status()).admissions,1);
});
test("restart requires caller-pinned admission highwater",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(f.issue.hash);
 assert.equal((await f.make({trustedTip:r.hash}).status()).admissions,1);
 await assert.rejects(f.make().status(),BraceHold);
});
test("source challenge cannot be admitted twice",async()=>{
 const f=await fixture(),v=f.make();await v.admit(f.issue.hash);
 await assert.rejects(v.admit(f.issue.hash),BraceHold);
});
test("unconsumed or unknown challenge is refused",async()=>{
 const f=await fixture(),v=f.make();
 await assert.rejects(v.admit("f".repeat(64)),BraceHold);
});
test("CAS rejection cannot acknowledge admission",async()=>{
 const f=await fixture(),actual=await f.store.read();
 const bad={read:()=>f.store.read(),compareAndSwap:async()=>false};
 const v=f.make({store:bad});await assert.rejects(v.admit(f.issue.hash),BraceHold);
 assert.deepEqual(await f.store.read(),actual);
});
test("commit-then-exception is HOLD until separately pinned recovery",async()=>{
 const f=await fixture();const store={
  read:()=>f.store.read(),
  compareAndSwap:async (v,x)=>{await f.store.compareAndSwap(v,x);throw Error("ack lost");}
 };
 const v=f.make({store});
 await assert.rejects(v.admit(f.issue.hash),BraceHold);
 const after=await f.store.read();
 assert.equal(after.version,1);
 assert.equal(after.snapshot.records.length,1);
 const recovered=f.make({trustedTip:after.snapshot.trustedTip});
 assert.equal((await recovered.status()).admissions,1);
 await assert.rejects(recovered.admit(f.issue.hash),BraceHold);
});
test("readback corruption after accepted CAS causes HOLD",async()=>{
 const f=await fixture();let stored=await f.store.read();
 const bad={read:async()=>structuredClone(stored),
  compareAndSwap:async(v,s)=>{stored={version:v+1,snapshot:{...s,trustedTip:null}};return true;}};
 const v=f.make({store:bad});
 await assert.rejects(v.admit(f.issue.hash),BraceHold);
 await assert.rejects(v.status(),BraceHold);
});
test("source rollback denied after recovery",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(f.issue.hash);
 await f.srcStore.write({records:[],trustedTip:null,maxRecords:1311});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("admission receipt mutation rejected",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(f.issue.hash);
 const state=await f.store.read(),forged=structuredClone(state.snapshot);
 forged.records[0].note="{}";
 const bad={read:async()=>({version:state.version,snapshot:forged}),
  compareAndSwap:async()=>false};
 await assert.rejects(f.make({store:bad,trustedTip:r.hash}).status(),BraceHold);
});
test("incorrect caller pinned source denied",async()=>{
 const f=await fixture();
 await assert.rejects(f.make({v13Tip:"f".repeat(64)}).status(),BraceHold);
});
test("adapter has to expose CAS, not blind write",async()=>{
 const f=await fixture();
 assert.throws(()=>f.make({store:{read:f.store.read,write:async()=>{}}}),BraceHold);
});
test("concurrent sessions cannot both admit same signed consumption",async()=>{
 const f=await fixture(),a=f.make(),b=f.make();
 const results=await Promise.allSettled([a.admit(f.issue.hash),b.admit(f.issue.hash)]);
 assert.equal(results.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(results.filter(x=>x.status==="rejected").length,1);
 assert.equal((await f.store.read()).snapshot.records.length,1);
});
test("CAS storage memory semantics do not establish independent custody",async()=>{
 const f=await fixture(),v=f.make();await v.admit(f.issue.hash);
 const s=await v.status();assert.equal(s.crashSafeExternalCustodyProven,false);
 assert.equal(s.independentAdministrationProven,false);
});
