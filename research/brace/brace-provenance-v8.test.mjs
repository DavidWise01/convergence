import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {ProvenanceV8,memoryProvenanceStore,custodyStatement} from "./brace-provenance-v8.mjs";
globalThis.crypto ??= webcrypto;
const tip="b".repeat(64), a="a".repeat(64), b="c".repeat(64);
const hex=x=>Buffer.from(x).toString("hex");
const base="https://raw.githubusercontent.com/DavidWise01/convergence/96fca342e2e43a36305e870dcfcc7c2134556e87/";
async function fixture(){
 const keys={},anchors={},originals={};
 const pair=[["operator-a",a],["operator-b",b]];
 for(const [id,checkpoint] of pair){
  const keysFor=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);keys[id]=keysFor;
  const publicHex=hex(await crypto.subtle.exportKey("raw",keysFor.publicKey));
  const stmt=custodyStatement({operator:id,sourceTip:tip,ordinal:1,previous:null,
    nonce:"challenge-"+id+"-00000001",checkpoint});
  const signature=hex(await crypto.subtle.sign("Ed25519",keysFor.privateKey,new TextEncoder().encode(stmt)));
  const raw=canonical({statement:stmt,signature});
  const url=base+id+".json";
  originals[url]=new TextEncoder().encode(raw);
  anchors[id]={operator:id,publicHex,fingerprint:await sha256(publicHex),url,expectedSha:await sha256(raw)};
 }
 const store=memoryProvenanceStore();
 const opts={sourceTip:tip,sourceVerify:async x=>x===tip,sourceCheckpoints:[a,b],
   anchors,store,trustedTip:null,fetchOriginal:async url=>originals[url]};
 const make=change=>new ProvenanceV8({...opts,...change});
 return {keys,anchors,originals,store,make,opts};
}
test("empty custody archive is HOLD for independence",async()=>{
 const f=await fixture(),s=await f.make().status();
 assert.equal(s.attestedOperators,0);assert.equal(s.independentAdministrationProven,false);
});
test("first signed administrative claim retained",async()=>{
 const f=await fixture(),v=f.make();await v.admit("operator-a");
 assert.equal((await v.status()).attestedOperators,1);
});
test("two signed claims retained without independence promotion",async()=>{
 const f=await fixture(),v=f.make();
 await v.admit("operator-a");await v.admit("operator-b");
 const s=await v.status();assert.equal(s.attestedOperators,2);assert.equal(s.externalFinality,"HOLD");
});
test("restarted verifier requires caller retained highwater",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit("operator-a");
 assert.equal((await f.make({trustedTip:r.hash}).status()).attestedOperators,1);
 await assert.rejects(f.make().status(),BraceHold);
});
test("one operator cannot be admitted twice",async()=>{
 const f=await fixture(),v=f.make();await v.admit("operator-a");
 await assert.rejects(v.admit("operator-a"),BraceHold);
});
test("same public key under both operators denied",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);
 anchors["operator-b"].publicHex=anchors["operator-a"].publicHex;
 assert.throws(()=>f.make({anchors}),BraceHold);
});
test("same immutable URL for two actors denied",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);
 anchors["operator-b"].url=anchors["operator-a"].url;
 assert.throws(()=>f.make({anchors}),BraceHold);
});
test("substituted key fingerprint denied",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);
 anchors["operator-a"].fingerprint="f".repeat(64);
 await assert.rejects(f.make({anchors}).status(),BraceHold);
});
test("forged signed original rejected",async()=>{
 const f=await fixture();
 const url=f.anchors["operator-a"].url;
 const payload=JSON.parse(new TextDecoder().decode(f.originals[url]));
 payload.signature="00".repeat(64);
 const raw=canonical(payload);
 f.originals[url]=new TextEncoder().encode(raw);
 const anchors=structuredClone(f.anchors);anchors["operator-a"].expectedSha=await sha256(raw);
 await assert.rejects(f.make({anchors}).admit("operator-a"),BraceHold);
});
test("second read equivocation fails closed",async()=>{
 const f=await fixture();let count=0;
 const adapter=async url=>(++count%2)?f.originals[url]:new TextEncoder().encode("fork");
 await assert.rejects(f.make({fetchOriginal:adapter}).admit("operator-a"),BraceHold);
});
test("changed pinned original bytes denied",async()=>{
 const f=await fixture(),url=f.anchors["operator-a"].url;
 f.originals[url]=new TextEncoder().encode("replaced");
 await assert.rejects(f.make().admit("operator-a"),BraceHold);
});
test("wrong signed source checkpoint denied",async()=>{
 const f=await fixture();
 await assert.rejects(f.make({sourceCheckpoints:[b]}).admit("operator-a"),BraceHold);
});
test("stale source validation denied",async()=>{
 const f=await fixture();await assert.rejects(f.make({sourceVerify:async()=>false}).status(),BraceHold);
});
test("retained record substitution denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit("operator-a");
 const saved=await f.store.read();saved.records[0].note="{}";await f.store.write(saved);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("changed remote original after restart denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit("operator-a");
 f.originals[f.anchors["operator-a"].url]=new TextEncoder().encode("gone");
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("stale highwater and erased receipt denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit("operator-a");
 await f.store.write({trustedTip:null,records:[],maxRecords:1311});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("wrong signed predecessor denied",async()=>{
 const f=await fixture(),url=f.anchors["operator-a"].url;
 const stmt=custodyStatement({operator:"operator-a",sourceTip:tip,ordinal:2,previous:a,
   nonce:"challenge-operator-a-00000001",checkpoint:a});
 const signature=hex(await crypto.subtle.sign("Ed25519",f.keys["operator-a"].privateKey,new TextEncoder().encode(stmt)));
 const raw=canonical({statement:stmt,signature});
 f.originals[url]=new TextEncoder().encode(raw);
 const anchors=structuredClone(f.anchors);anchors["operator-a"].expectedSha=await sha256(raw);
 await assert.rejects(f.make({anchors}).admit("operator-a"),BraceHold);
});
test("corrupted storage readback causes HOLD",async()=>{
 const f=await fixture();let snap=await f.store.read();
 const bad={read:async()=>structuredClone(snap),write:async s=>{snap={...structuredClone(s),trustedTip:null};}};
 await assert.rejects(f.make({store:bad}).admit("operator-a"),BraceHold);
});
test("mutable branch URL rejected",async()=>{
 const f=await fixture(),anchors=structuredClone(f.anchors);
 anchors["operator-a"].url=anchors["operator-a"].url.replace(/96fca342e2e43a36305e870dcfcc7c2134556e87/,"main");
 await assert.rejects(f.make({anchors}).status(),BraceHold);
});
