import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {EpochV9,memoryEpochStore,epochStatement} from "./brace-epoch-v9.mjs";
globalThis.crypto ??= webcrypto;
const SRC="c".repeat(64),hex=b=>Buffer.from(b).toString("hex");
const BASE="https://raw.githubusercontent.com/DavidWise01/convergence/ff1d302ba407ee1309c0f04ea5acdfc28fdc3fd9/";
async function fixture(){
 const keys={},anchors={},originals={},store=memoryEpochStore();
 for(const w of ["operator-a","operator-b"]){
  keys[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[w].publicKey));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex)};
 }
 const sourceVerify=async t=>t===SRC;
 const fetchBytes=async url=>originals[url];
 const opts={sourceTip:SRC,sourceVerify,anchors,store,trustedTip:null,fetchBytes};
 const make=extra=>new EpochV9({...opts,...extra});
 async function packet(w,epoch=1,previous=null,nonce="unique-nonce-"+w+"-"+epoch+"-0000",suffix=w+"-"+epoch){
  const statement=epochStatement({operator:w,epoch,previous,nonce,sourceTip:SRC});
  const signature=hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(statement)));
  const original=canonical({statement,signature}),url=BASE+suffix+".json";
  originals[url]=new TextEncoder().encode(original);
  return {operator:w,url,pin:await sha256(original)};
 }
 return {keys,anchors,store,originals,sourceVerify,fetchBytes,make,packet,opts};
}
test("empty two-operator epoch chain",async()=>{const f=await fixture();assert.equal((await f.make().status()).epochs["operator-a"],0);});
test("first signed epoch",async()=>{const f=await fixture(),v=f.make();await v.admit(await f.packet("operator-a"));assert.equal((await v.status()).epochs["operator-a"],1);});
test("both operators independent sequence counters",async()=>{
 const f=await fixture(),v=f.make();await v.admit(await f.packet("operator-a"));
 await v.admit(await f.packet("operator-b"));assert.deepEqual((await v.status()).epochs,{"operator-a":1,"operator-b":1});
});
test("second epoch references exact prior original receipt",async()=>{
 const f=await fixture(),v=f.make();const r=await v.admit(await f.packet("operator-a"));
 await v.admit(await f.packet("operator-a",2,r.hash));
 assert.equal((await v.status()).epochs["operator-a"],2);
});
test("restart pinned highwater",async()=>{const f=await fixture(),v=f.make(),r=await v.admit(await f.packet("operator-a"));assert.equal((await f.make({trustedTip:r.hash}).status()).epochs["operator-a"],1);});
test("restart without highwater denied",async()=>{const f=await fixture(),v=f.make();await v.admit(await f.packet("operator-a"));await assert.rejects(f.make().status(),BraceHold);});
test("wrong predecessor rejected",async()=>{const f=await fixture(),v=f.make();await v.admit(await f.packet("operator-a"));await assert.rejects(v.admit(await f.packet("operator-a",2,null)),BraceHold);});
test("epoch gap rejected",async()=>{const f=await fixture(),v=f.make();await assert.rejects(v.admit(await f.packet("operator-a",2)),BraceHold);});
test("duplicate nonce across operators denied",async()=>{
 const f=await fixture(),v=f.make(),nonce="reused-cross-domain-nonce-0001";
 await v.admit(await f.packet("operator-a",1,null,nonce));
 await assert.rejects(v.admit(await f.packet("operator-b",1,null,nonce)),BraceHold);
});
test("same immutable URL replay refused",async()=>{const f=await fixture(),v=f.make(),p=await f.packet("operator-a");await v.admit(p);await assert.rejects(v.admit(p),BraceHold);});
test("competing signed history denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.packet("operator-a"));
 await assert.rejects(v.admit(await f.packet("operator-a",2,"e".repeat(64))),BraceHold);
});
test("changed remote bytes after restart rejected",async()=>{
 const f=await fixture(),v=f.make(),p=await f.packet("operator-a"),r=await v.admit(p);
 f.originals[p.url]=new TextEncoder().encode("changed");
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("two read publication equivocation denied",async()=>{
 const f=await fixture(),p=await f.packet("operator-a");let n=0;
 const v=f.make({fetchBytes:async url=>++n===1?f.originals[url]:new TextEncoder().encode("fork")});
 await assert.rejects(v.admit(p),BraceHold);
});
test("wrong out-of-band SHA denied",async()=>{const f=await fixture(),v=f.make(),p=await f.packet("operator-a");await assert.rejects(v.admit({...p,pin:"f".repeat(64)}),BraceHold);});
test("key substitution denied",async()=>{
 const f=await fixture(),a=structuredClone(f.anchors);a["operator-a"].fingerprint="a".repeat(64);
 await assert.rejects(f.make({anchors:a}).status(),BraceHold);
});
test("signature forgery denied",async()=>{
 const f=await fixture(),p=await f.packet("operator-a");
 const envelope=JSON.parse(new TextDecoder().decode(f.originals[p.url]));
 envelope.signature="00".repeat(64);
 const forged=canonical(envelope);f.originals[p.url]=new TextEncoder().encode(forged);
 await assert.rejects(f.make().admit({...p,pin:await sha256(forged)}),BraceHold);
});
test("source requalification cannot be skipped",async()=>{const f=await fixture();await assert.rejects(f.make({sourceVerify:async()=>false}).status(),BraceHold);});
test("retained history erasure denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.packet("operator-a"));
 await f.store.write({records:[],trustedTip:null,maxRecords:1311});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("retained signed receipt substitution denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(await f.packet("operator-a"));
 const snap=await f.store.read();snap.records[0].note="{}";await f.store.write(snap);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("mutable branch URL denied",async()=>{const f=await fixture(),v=f.make(),p=await f.packet("operator-a");await assert.rejects(v.admit({...p,url:p.url.replace("ff1d302ba407ee1309c0f04ea5acdfc28fdc3fd9","main")}),BraceHold);});
test("readback corruption causes permanent HOLD",async()=>{
 const f=await fixture();let snap=await f.store.read();
 const bad={read:async()=>structuredClone(snap),write:async s=>{snap={...s,trustedTip:null}}};
 const v=f.make({store:bad});
 await assert.rejects(v.admit(await f.packet("operator-a")),BraceHold);
 await assert.rejects(v.status(),BraceHold);
});
test("two keys never imply independent governance",async()=>{const f=await fixture(),v=f.make();await v.admit(await f.packet("operator-a"));assert.equal((await v.status()).independentAdministrationProven,false);});
