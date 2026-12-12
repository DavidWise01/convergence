import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {SignedCustodyV13,memoryChallengeStore,challengeResponse} from "./brace-challenge-v13.mjs";
import {AtomicConsumptionV14} from "./brace-atomic-v14.mjs";
import {sqliteCASStore,sqliteCommand} from "./brace-sqlite-v15.mjs";
globalThis.crypto??=webcrypto;
const H="a".repeat(64),hex=v=>Buffer.from(v).toString("hex");
const setup=()=>{const root=mkdtempSync(join(tmpdir(),"brace-v15-"));return {root,path:join(root,"test.sqlite"),cleanup:()=>rmSync(root,{recursive:true,force:true})};};
async function fixture(){
 const dir=setup(),anchors={},keys={};
 for(const w of ["administrator-a","administrator-b"]){
  keys[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[w].publicKey));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex)};
 }
 const sourceStore=memoryChallengeStore();
 const config={sourceTip:H,sourceVerify:async t=>t===H,anchors,store:sourceStore,
  fetchSigned:async(w,request)=>{
   const statement=challengeResponse({administrator:w,nonce:request.nonce,sourceTip:H,
    challengeReceipt:request.challengeReceipt,retainedTip:H});
   const signature=hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(statement)));
   return canonical({statement,signature});
  }};
 const source=new SignedCustodyV13({...config,trustedTip:null});
 const issue=await source.issue("administrator-a","test-sqlite-hard-exit-0001");
 await source.consume(issue.hash);
 const make=(over={})=>new AtomicConsumptionV14({v13Config:config,v13Tip:source.tip,
  store:sqliteCASStore(dir.path),trustedTip:null,...over});
 return {...dir,source,sourceStore,make,issue};
}
test("SQLite store initializes on disk",()=>{const d=setup();try{const s=sqliteCommand(d.path,{op:"read"});assert.equal(s.version,0);assert.equal(s.snapshot.trustedTip,null);}finally{d.cleanup();}});
test("SQLite compare-and-swap persists across fresh worker processes",()=>{
 const d=setup();try{
  const s=sqliteCommand(d.path,{op:"read"});const next={...s.snapshot,maxRecords:1311};
  assert.deepEqual(sqliteCommand(d.path,{op:"cas",version:0,snapshot:next}),{won:true});
  assert.equal(sqliteCommand(d.path,{op:"read"}).version,1);
 }finally{d.cleanup();}
});
test("stale CAS contenders fail without modifying bytes",()=>{
 const d=setup();try{
  const before=sqliteCommand(d.path,{op:"read"});
  sqliteCommand(d.path,{op:"cas",version:0,snapshot:before.snapshot});
  assert.equal(sqliteCommand(d.path,{op:"cas",version:0,snapshot:before.snapshot}).won,false);
  assert.equal(sqliteCommand(d.path,{op:"read"}).version,1);
 }finally{d.cleanup();}
});
test("hard exit BEFORE COMMIT rolls back",()=>{
 const d=setup();try{
  const s=sqliteCommand(d.path,{op:"read"});
  assert.throws(()=>sqliteCommand(d.path,{op:"crash_before_commit",version:0,
    snapshot:{...s.snapshot,maxRecords:91}}),BraceHold);
  const recovered=sqliteCommand(d.path,{op:"read"});
  assert.equal(recovered.version,0);assert.equal(recovered.snapshot.maxRecords,1311);
 }finally{d.cleanup();}
});
test("hard exit AFTER COMMIT persists without an acknowledgement",()=>{
 const d=setup();try{
  const s=sqliteCommand(d.path,{op:"read"});
  assert.throws(()=>sqliteCommand(d.path,{op:"crash_after_commit",version:0,
    snapshot:{...s.snapshot,maxRecords:91}}),BraceHold);
  const recovered=sqliteCommand(d.path,{op:"read"});
  assert.equal(recovered.version,1);assert.equal(recovered.snapshot.maxRecords,91);
 }finally{d.cleanup();}
});
test("v14 signed consumption commits to SQLite and survives new adapter",async()=>{
 const f=await fixture();try{
  const x=f.make(),r=await x.admit(f.issue.hash);
  assert.equal((await f.make({trustedTip:r.hash}).status()).admissions,1);
 }finally{f.cleanup();}
});
test("un-pinned reopen refuses retained disk highwater",async()=>{
 const f=await fixture();try{await f.make().admit(f.issue.hash);
  await assert.rejects(f.make().status(),BraceHold);
 }finally{f.cleanup();}
});
test("new process cannot consume signed issue a second time",async()=>{
 const f=await fixture();try{
  const r=await f.make().admit(f.issue.hash);
  await assert.rejects(f.make({trustedTip:r.hash}).admit(f.issue.hash),BraceHold);
 }finally{f.cleanup();}
});
test("hard exit after committed exact v14 snapshot reopens as one-use",async()=>{
 const f=await fixture();try{
  const initial=f.make();const admitted=await initial.admit(f.issue.hash);
  const state=sqliteCommand(f.path,{op:"read"});
  assert.equal(state.snapshot.trustedTip,admitted.hash);
  assert.throws(()=>sqliteCommand(f.path,{op:"crash_after_commit",
   version:state.version,snapshot:state.snapshot}),BraceHold);
  const reopened=f.make({trustedTip:admitted.hash});
  assert.equal((await reopened.status()).admissions,1);
  await assert.rejects(reopened.admit(f.issue.hash),BraceHold);
 }finally{f.cleanup();}
});
test("SQLite wrong persisted source tip is HOLD",async()=>{
 const f=await fixture();try{
  const r=await f.make().admit(f.issue.hash);
  await assert.rejects(f.make({v13Tip:"f".repeat(64),trustedTip:r.hash}).status(),BraceHold);
 }finally{f.cleanup();}
});
test("store rejects malformed CAS snapshot",()=>{
 const d=setup();try{
  assert.throws(()=>sqliteCommand(d.path,{op:"cas",version:0,snapshot:{wrong:true}}),BraceHold);
 }finally{d.cleanup();}
});
test("unknown SQLite operation fails closed",()=>{
 const d=setup();try{assert.throws(()=>sqliteCommand(d.path,{op:"overwrite"}),BraceHold);}
 finally{d.cleanup();}
});
test("source records remain unchanged after disk admission",async()=>{
 const f=await fixture();try{
  const before=await f.sourceStore.read();
  await f.make().admit(f.issue.hash);
  assert.equal(canonical(await f.sourceStore.read()),canonical(before));
 }finally{f.cleanup();}
});
test("SQLite operation is still NOT proof of power-loss or independent custody",async()=>{
 const f=await fixture();try{const r=await f.make().admit(f.issue.hash);
  const st=await f.make({trustedTip:r.hash}).status();
  assert.equal(st.crashSafeExternalCustodyProven,false);
  assert.equal(st.independentAdministrationProven,false);
  assert.equal(st.externalFinality,"HOLD");
 }finally{f.cleanup();}
});
