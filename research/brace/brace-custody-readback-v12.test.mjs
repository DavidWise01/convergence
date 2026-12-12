import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {HighwaterV11,memoryHighwaterStore,highwaterStatement} from "./brace-highwater-v11.mjs";
import {CustodyReadbackV12,memoryReadbackStore} from "./brace-custody-readback-v12.mjs";
globalThis.crypto??=webcrypto;
const SRC="a".repeat(64),L="b".repeat(64),R="c".repeat(64),TIP="d".repeat(64);
const hex=b=>Buffer.from(b).toString("hex");
async function fixture(){
 const pairs={},anchors={},s=memoryHighwaterStore(),last={};
 for(const w of ["administrator-a","administrator-b"]){
  pairs[w]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",pairs[w].publicKey));
  anchors[w]={administrator:w,publicHex,fingerprint:await sha256(publicHex)};
 }
 const v11Config={sourceVerify:async({sourceTip,leftTip,rightTip})=>sourceTip===SRC&&leftTip===L&&rightTip===R,
    sourceTip:SRC,leftTip:L,rightTip:R,anchors,store:s};
 const v11=new HighwaterV11({...v11Config,trustedTip:null});
 for(const w of ["administrator-a","administrator-b"]){
   const stmt=highwaterStatement({administrator:w,challenge:"fresh-challenge-"+w+"-0001",
    sourceTip:SRC,leftTip:L,rightTip:R,ordinal:1,previous:null,retainedTip:TIP});
   const signature=hex(await crypto.subtle.sign("Ed25519",pairs[w].privateKey,new TextEncoder().encode(stmt)));
   last[w]=canonical({statement:stmt,signature});
   await v11.admit(last[w]);
 }
 const ends={},currentEpoch={"administrator-a":1,"administrator-b":1};
 for(const w of ["administrator-a","administrator-b"]){
   ends[w]={fetchOriginal:async()=>new TextEncoder().encode(last[w]),
    fetchHighwater:async()=>({operator:w,epoch:currentEpoch[w],tip:v11.tip})};
 }
 const archive=memoryReadbackStore();
 const make=(over={})=>new CustodyReadbackV12({v11Config,v11Tip:v11.tip,ends,store:archive,trustedTip:null,...over});
 return {make,ends,last,v11,v11Config,archive,s};
}
test("dual signed source and remote reads accepted as synthetic",async()=>{
 const f=await fixture(),x=f.make(),st=await x.status();
 assert.equal(st.originalClaims,2);assert.equal(st.independentAdministrationProven,false);
});
test("two external originals can be audited",async()=>{const f=await fixture(),v=f.make();await v.attest();assert.equal((await v.status()).attested,1);});
test("audited restart requires caller-pinned tip",async()=>{
 const f=await fixture(),v=f.make(),r=await v.attest();
 assert.equal((await f.make({trustedTip:r.hash}).status()).attested,1);
 await assert.rejects(f.make().status(),BraceHold);
});
test("repeated audit not accepted",async()=>{const f=await fixture(),v=f.make();await v.attest();await assert.rejects(v.attest(),BraceHold);});
test("missing second operator evidence refused",async()=>{
 const f=await fixture(),ends={...f.ends};
 ends["administrator-b"]={...ends["administrator-b"],fetchOriginal:async()=>new Uint8Array()};
 await assert.rejects(f.make({ends}).status(),BraceHold);
});
test("remote readback changes after first read",async()=>{
 const f=await fixture();let i=0;
 const ends={...f.ends,"administrator-a":{...f.ends["administrator-a"],
    fetchOriginal:async()=>new TextEncoder().encode(++i===1?f.last["administrator-a"]:"changed")}};
 await assert.rejects(f.make({ends}).status(),BraceHold);
});
test("remote highwater rollback rejected",async()=>{
 const f=await fixture();
 const ends={...f.ends,"administrator-a":{...f.ends["administrator-a"],
   fetchHighwater:async()=>({operator:"administrator-a",epoch:1,tip:"f".repeat(64)})}};
 await assert.rejects(f.make({ends}).status(),BraceHold);
});
test("remote highwater disagreement across two reads denied",async()=>{
 const f=await fixture();let i=0;
 const ends={...f.ends,"administrator-b":{...f.ends["administrator-b"],
   fetchHighwater:async()=>({operator:"administrator-b",epoch:1,tip:++i%2?f.v11.tip:"e".repeat(64)})}};
 await assert.rejects(f.make({ends}).status(),BraceHold);
});
test("remote epoch mismatch denied",async()=>{
 const f=await fixture();
 const ends={...f.ends,"administrator-b":{...f.ends["administrator-b"],
   fetchHighwater:async()=>({operator:"administrator-b",epoch:0,tip:f.v11.tip})}};
 await assert.rejects(f.make({ends}).status(),BraceHold);
});
test("source v11 is requalified after restart",async()=>{
 const f=await fixture(),v=f.make(),r=await v.attest();
 const snap=await f.s.read();snap.records[0].note="{}";await f.s.write(snap);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("missing externally pinned v11 source rejected",async()=>{
 const f=await fixture();assert.throws(()=>f.make({v11Tip:null}),BraceHold);
});
test("same endpoint adapter rejected",async()=>{
 const f=await fixture();assert.throws(()=>f.make({ends:{"administrator-a":f.ends["administrator-a"],"administrator-b":f.ends["administrator-a"]}}),BraceHold);
});
test("audit receipt tampering denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.attest(),snap=await f.archive.read();
 snap.records[0].note="{}";await f.archive.write(snap);
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
});
test("external original changes after restart denied",async()=>{
 const f=await fixture(),v=f.make(),r=await v.attest();
 const ends={...f.ends,"administrator-b":{...f.ends["administrator-b"],
   fetchOriginal:async()=>new TextEncoder().encode("counterfeit")}};
 await assert.rejects(f.make({ends,trustedTip:r.hash}).status(),BraceHold);
});
test("audit storage readback corruption holds",async()=>{
 const f=await fixture();let snap=await f.archive.read();
 const bad={read:async()=>structuredClone(snap),write:async next=>{snap={...next,trustedTip:null}}};
 const v=f.make({store:bad});
 await assert.rejects(v.attest(),BraceHold);
 await assert.rejects(v.status(),BraceHold);
});
test("coadministered adapters do not prove separate custody",async()=>{
 const f=await fixture(),v=f.make();await v.attest();
 const s=await v.status();
 assert.equal(s.independentAdministrationProven,false);
 assert.equal(s.crashSafeExternalCustodyProven,false);
 assert.equal(s.externalFinality,"HOLD");
});
