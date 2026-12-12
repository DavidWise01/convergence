import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceMirror, demoStore} from "./brace-mirror-v2.mjs";
import {BraceLedger, BraceHold} from "./brace-ledger.mjs";
globalThis.crypto ??= webcrypto;
const make=()=>new BraceMirror({store:demoStore(),trustedTip:null});
async function prepared() {
  const m=make(); const a=await m.observe("clock recorded, untrusted"); return {m,a};
}
async function supported() {
  const {m,a}=await prepared();
  const r=await m.reflect(a.hash,{verdict:"support",alternative:"Clock may drift",uncertainty:"Cannot independently validate clock"});
  return {m,a,r};
}
test("empty retained store is reverified", async()=>{const m=make();assert.equal((await m.status()).count,0);});
test("observation produces retained receipt", async()=>{const {m}=await prepared();assert.equal((await m.status()).reads,1);});
test("supporting mirror permits refinement",async()=>{
 const {m,a,r}=await supported();
 await m.refine(a.hash,r.hash,"change proposed");
 const s=await m.status();assert.equal(s.approvedRefinements,1);assert.equal(s.tier,2);
});
test("question verdict cannot advance",async()=>{
 const {m,a}=await prepared();
 const r=await m.reflect(a.hash,{verdict:"question",alternative:"another reading",uncertainty:"source unknown"});
 await assert.rejects(m.refine(a.hash,r.hash,"change"),BraceHold);
});
test("rejection verdict cannot advance",async()=>{
 const {m,a}=await prepared();
 const r=await m.reflect(a.hash,{verdict:"reject",alternative:"contrary data",uncertainty:"cannot verify"});
 await assert.rejects(m.refine(a.hash,r.hash,"change"),BraceHold);
});
test("unobserved target denied",async()=>{const m=make();await assert.rejects(m.reflect("a".repeat(64),{verdict:"support",alternative:"other claim",uncertainty:"unclear origin"}),BraceHold);});
test("missing counter reading denied",async()=>{
 const {m,a}=await prepared();
 await assert.rejects(m.reflect(a.hash,{verdict:"support",alternative:"",uncertainty:"unknown"}),BraceHold);
});
test("missing uncertainty denied",async()=>{
 const {m,a}=await prepared();
 await assert.rejects(m.reflect(a.hash,{verdict:"support",alternative:"clock drift",uncertainty:""}),BraceHold);
});
test("cross-linked mirror denied",async()=>{
 const {m,a}=await prepared();
 const b=await m.observe("different input");
 const r=await m.reflect(b.hash,{verdict:"support",alternative:"another claim",uncertainty:"source unverified"});
 await assert.rejects(m.refine(a.hash,r.hash,"change"),BraceHold);
});
test("caller pin survives process reopen",async()=>{
 const store=demoStore(), first=new BraceMirror({store,trustedTip:null});
 const a=await first.observe("new reading");
 const second=new BraceMirror({store,trustedTip:a.hash});
 assert.equal((await second.status()).tip,a.hash);
});
test("rollback against caller pin denied",async()=>{
 const store=demoStore(), first=new BraceMirror({store,trustedTip:null});
 await first.observe("new reading");
 const stale=new BraceMirror({store,trustedTip:null});
 await assert.rejects(stale.status(),BraceHold);
});
test("write readback mismatch causes permanent HOLD",async()=>{
 let saved={records:[],trustedTip:null,maxRecords:1311};
 const store={async read(){return structuredClone(saved);},async write(x){saved={...structuredClone(x),trustedTip:null};}};
 const m=new BraceMirror({store,trustedTip:null});
 await assert.rejects(m.observe("first"),BraceHold);
 await assert.rejects(m.status(),BraceHold);
});
test("invalid stored digest denied",async()=>{
 const store=demoStore(), first=new BraceMirror({store,trustedTip:null});
 const a=await first.observe("first");
 const snapshot=await store.read();
 snapshot.records[0].note="mutated";
 await store.write(snapshot);
 const reopened=new BraceMirror({store,trustedTip:a.hash});
 await assert.rejects(reopened.status(),BraceHold);
});
test("future write is only queued",async()=>{const m=make();await m.proposeWrite("update code later");assert.equal((await m.status()).writes,1);});
test("capacity refuses successor",async()=>{
 const store=demoStore(1),m=new BraceMirror({store,trustedTip:null,maxRecords:1});
 await m.observe("first");await assert.rejects(m.observe("second"),BraceHold);
});
test("three tier ceiling remains",async()=>{
 const {m,a,r}=await supported();
 for(let i=0;i<3;i++)await m.refine(a.hash,r.hash,"proposed "+i);
 assert.equal((await m.status()).tier,3);
});
test("untrusted model output is not a witness signature",async()=>{
 const {m}=await supported();const s=await m.status();
 assert.equal(Object.hasOwn(s,"signature"),false);
});
test("injected direct v1 bypass is rejected at reopen",async()=>{
 const store=demoStore(),m=new BraceMirror({store,trustedTip:null});
 const a=await m.observe("reading");
 const raw=new BraceLedger(await store.read());
 await raw.append({kind:"refine",note:"unaudited",evidence:[a.hash]});
 await store.write(raw.snapshot());
 const reopened=new BraceMirror({store,trustedTip:raw.trustedTip});
 await assert.rejects(reopened.status(),BraceHold);
});
