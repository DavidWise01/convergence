import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,sha256,canonical} from "./brace-ledger.mjs";
import {EpochV9,epochStatement,memoryEpochStore} from "./brace-epoch-v9.mjs";
import {CrossWitnessV10,memoryComparisonStore,compareHistories} from "./brace-cross-witness-v10.mjs";
globalThis.crypto??=webcrypto;
const hex=b=>Buffer.from(b).toString("hex"),SRC="a".repeat(64);
const URL="https://raw.githubusercontent.com/DavidWise01/convergence/903016a23b57d25b2ec406af780222fe91ef5a3a/";
async function fixture(){
 const keys={},anchors={},originals={};
 for(const w of ["operator-a","operator-b"]){
  keys[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[w].publicKey));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex)};
 }
 const fetchBytes=async u=>originals[u];
 const opts={sourceTip:SRC,sourceVerify:async t=>t===SRC,anchors,fetchBytes};
 const storeL=memoryEpochStore(),storeR=memoryEpochStore(),audit=memoryComparisonStore();
 const left=new EpochV9({...opts,store:storeL,trustedTip:null});
 const right=new EpochV9({...opts,store:storeR,trustedTip:null});
 let serial=0;
 async function packet(w="operator-a",epoch=1,previous=null,nonce="nonce-for-cross-ledger-0001"){
  const st=epochStatement({operator:w,epoch,previous,nonce,sourceTip:SRC});
  const sig=hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(st)));
  const original=canonical({statement:st,signature:sig}),url=URL+(++serial)+".json";
  originals[url]=new TextEncoder().encode(original);
  return {operator:w,url,pin:await sha256(original)};
 }
 const maker=(extra={})=>new CrossWitnessV10({
  left:{...opts,store:storeL,trustedTip:left.tip},
  right:{...opts,store:storeR,trustedTip:right.tip},
  archive:audit,trustedTip:null,...extra});
 return {left,right,storeL,storeR,audit,opts,originals,packet,maker};
}
test("same empty histories cannot count as verified finality",async()=>{
 const f=await fixture();
 assert.throws(()=>f.maker(),BraceHold);
});
test("two signed equal histories compare exactly",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const s=await f.maker().status();assert.equal(s.common,1);assert.equal(s.fullyMatched,true);
});
test("equal signed original may have different publication URLs",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);
 const p2={...p,url:URL+"duplicate.json"};f.originals[p2.url]=f.originals[p.url];
 await f.right.admit(p2);
 assert.equal((await f.maker().status()).common,1);
});
test("unilateral view remains incomplete",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 await f.left.admit(await f.packet("operator-b",1,null,"unique-b-second-00001"));
 const s=await f.maker().status();assert.equal(s.common,1);assert.equal(s.unilateral,1);assert.equal(s.fullyMatched,false);
});
test("equivocation for same operator epoch is refused",async()=>{
 const f=await fixture();
 await f.left.admit(await f.packet("operator-a",1,null,"nonce-left-branch-0001"));
 await f.right.admit(await f.packet("operator-a",1,null,"nonce-right-branch-0001"));
 await assert.rejects(f.maker().status(),BraceHold);
});
test("signed agreement can be recorded as append only comparison",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const x=f.maker(),r=await x.attest();assert.equal(r.seq,1);
 assert.equal((await x.status()).common,1);
});
test("comparison restart requires retained comparison tip",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const x=f.maker(),r=await x.attest();
 assert.equal((await f.maker({trustedTip:r.hash}).status()).common,1);
 await assert.rejects(f.maker().status(),BraceHold);
});
test("replayed comparison denied",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const x=f.maker();await x.attest();await assert.rejects(x.attest(),BraceHold);
});
test("changed retained witness original causes HOLD",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 f.originals[p.url]=new TextEncoder().encode("mutated");
 await assert.rejects(f.maker().status(),BraceHold);
});
test("substituted signing key denied",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const fake=structuredClone(f.opts.anchors);fake["operator-a"].fingerprint="f".repeat(64);
 const x=f.maker({left:{...f.opts,store:f.storeL,trustedTip:f.left.tip,anchors:fake}});
 await assert.rejects(x.status(),BraceHold);
});
test("stale source tip cannot requalify v9",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const x=f.maker({right:{...f.opts,store:f.storeR,trustedTip:null}});
 await assert.rejects(x.status(),BraceHold);
});
test("audit receipt corruption denied after restart",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const x=f.maker(),r=await x.attest(),s=await f.audit.read();
 s.records[0].note="{}";await f.audit.write(s);
 await assert.rejects(f.maker({trustedTip:r.hash}).status(),BraceHold);
});
test("audit write/readback substitution causes HOLD",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 let saved=await f.audit.read();
 const bad={read:async()=>structuredClone(saved),write:async v=>{saved={...v,trustedTip:null}}};
 const x=f.maker({archive:bad});await assert.rejects(x.attest(),BraceHold);
 await assert.rejects(x.status(),BraceHold);
});
test("no self-certification of independent authority",async()=>{
 const f=await fixture(),p=await f.packet();await f.left.admit(p);await f.right.admit(p);
 const s=await f.maker().status();assert.equal(s.independentAdministrationProven,false);
 assert.equal(s.externalFinality,"HOLD");
});
test("different global receipts with same epoch signed content compare",async()=>{
 const f=await fixture(),a=await f.packet("operator-a"),b=await f.packet("operator-b",1,null,"nonce-for-operator-b-0002");
 await f.left.admit(a);await f.left.admit(b);await f.right.admit(b);await f.right.admit(a);
 const s=await f.maker().status();assert.equal(s.common,2);assert.equal(s.fullyMatched,true);
});
test("invalid event is not a signed history",()=>assert.throws(()=>compareHistories([{note:"{}",hash:"a".repeat(64)}],[]),BraceHold));
