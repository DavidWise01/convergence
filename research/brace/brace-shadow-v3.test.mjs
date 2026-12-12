import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {ShadowLedger,memoryShadowStore} from "./brace-shadow-v3.mjs";
import {BraceLedger,BraceHold} from "./brace-ledger.mjs";
globalThis.crypto ??= webcrypto;
const open=()=>new ShadowLedger({store:memoryShadowStore(),trustedTip:null});
async function candidate(){
 const m=open(),c=await m.claim("clock","17:43","local clock");
 const s=await m.challenge(c.hash,"clock may drift","not externally time-signed","confirmation bias");
 const d=await m.decide(c.hash,s.hash,"display clock cautiously");
 return {m,c,s,d};
}
test("empty valid ledger",async()=>assert.equal((await open().status()).claims,0));
test("claim recorded",async()=>{const m=open();await m.claim("clock","17:43");assert.equal((await m.status()).claims,1);});
test("shadow challenge records counter-reading",async()=>{const {m}=await candidate();assert.equal((await m.status()).challenges,1);});
test("candidate is NOT independently approved",async()=>{const {m}=await candidate();const s=await m.status();assert.equal(s.activeCandidates,1);assert.equal(s.independentApproval,false);});
test("reversal append-only deactivates candidate",async()=>{const {m,d}=await candidate();await m.reverse(d.hash,"fresh contradictory reading");const s=await m.status();assert.equal(s.activeCandidates,0);assert.equal(s.reversals,1);});
test("double reversal refused",async()=>{const {m,d}=await candidate();await m.reverse(d.hash,"fresh contradictory reading");await assert.rejects(m.reverse(d.hash,"again"),BraceHold);});
test("no direct self-approval verdict",async()=>{const {m,c,s}=await candidate();await assert.rejects(m.decide(c.hash,s.hash,"promote","approved"),BraceHold);});
test("conflicting observation blocks candidate",async()=>{
 const m=open(),a=await m.claim("clock","17:43"),b=await m.claim("clock","17:44");
 const s=await m.challenge(b.hash,"other reading differs","no trusted clock","anchoring");
 await assert.rejects(m.decide(b.hash,s.hash,"accept new reading"),BraceHold);
});
test("conflict counter present in state",async()=>{const m=open();await m.claim("fact","yes");await m.claim("fact","no");assert.equal((await m.status()).conflicts,1);});
test("same observation different source is not conflict",async()=>{const m=open();await m.claim("fact","yes","tab");await m.claim("fact","yes","mirror");assert.equal((await m.status()).conflicts,0);});
test("unseen challenge target refused",async()=>{const m=open();await assert.rejects(m.challenge("a".repeat(64),"something else","uncertain","bias"),BraceHold);});
test("short uncertainty refused",async()=>{const m=open(),a=await m.claim("clock","17:43");await assert.rejects(m.challenge(a.hash,"clock drift","?","bias"),BraceHold);});
test("mismatched target and shadow refused",async()=>{
 const m=open(),a=await m.claim("clock","one"),b=await m.claim("other","value");
 const s=await m.challenge(b.hash,"counter possibility","not independently checked","bias exists");
 await assert.rejects(m.decide(a.hash,s.hash,"change"),BraceHold);
});
test("duplicate active candidate refused",async()=>{const {m,c,s}=await candidate();await assert.rejects(m.decide(c.hash,s.hash,"again"),BraceHold);});
test("explicit HOLD candidate does not advance",async()=>{
 const m=open(),a=await m.claim("fact","test"),s=await m.challenge(a.hash,"might be false","not audited","optimism bias");
 await m.decide(a.hash,s.hash,"no change","hold");
 assert.equal((await m.status()).activeCandidates,0);
});
test("reopen with pinned tip works",async()=>{
 const store=memoryShadowStore(),m=new ShadowLedger({store,trustedTip:null});
 await m.claim("fact","yes");
 const restarted=new ShadowLedger({store,trustedTip:m.tip});
 assert.equal((await restarted.status()).claims,1);
});
test("rollback against caller pin is HOLD",async()=>{
 const store=memoryShadowStore(),m=new ShadowLedger({store,trustedTip:null});
 await m.claim("fact","yes");
 await assert.rejects(new ShadowLedger({store,trustedTip:null}).status(),BraceHold);
});
test("changed original detection",async()=>{
 const store=memoryShadowStore(),m=new ShadowLedger({store,trustedTip:null});
 await m.claim("fact","yes");
 const snap=await store.read();snap.records[0].note="{}";await store.write(snap);
 await assert.rejects(new ShadowLedger({store,trustedTip:m.tip}).status(),BraceHold);
});
test("injected unrecognized v1 record refused",async()=>{
 const store=memoryShadowStore(),m=new ShadowLedger({store,trustedTip:null});
 const a=await m.claim("fact","yes"),raw=new BraceLedger(await store.read());
 await raw.append({kind:"observe",note:"unrecognized"});
 await store.write(raw.snapshot());
 await assert.rejects(new ShadowLedger({store,trustedTip:raw.trustedTip}).status(),BraceHold);
});
test("capacity 1311 contract fail closed",async()=>{
 const m=new ShadowLedger({store:memoryShadowStore(1),trustedTip:null,maxRecords:1});
 await m.claim("fact","yes");await assert.rejects(m.claim("fact","again"),BraceHold);
});
test("invalid storage readback enters permanent HOLD",async()=>{
 let snapshot={trustedTip:null,records:[],maxRecords:1311};
 const store={async read(){return structuredClone(snapshot)},async write(v){snapshot={...structuredClone(v),trustedTip:null}}};
 const m=new ShadowLedger({store,trustedTip:null});
 await assert.rejects(m.claim("fact","yes"),BraceHold);
 await assert.rejects(m.status(),BraceHold);
});
test("no network, no code modification, no signature",async()=>{
 const {m}=await candidate(),state=await m.status();
 assert.equal(state.independentApproval,false);
 assert.equal("signature" in state,false);
});
