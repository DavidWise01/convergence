import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {CustodyV6,memoryCustodyStore,challengeStatement,checkpointStatement} from "./brace-custody-v6.mjs";
import {ExternalWitnessV7,memoryWitnessReceiptStore,verifyOriginalPublication} from "./brace-external-v7.mjs";
globalThis.crypto ??= webcrypto;
const SOURCE="b".repeat(64),hex=b=>Buffer.from(b).toString("hex");
const URL="https://raw.githubusercontent.com/DavidWise01/convergence/271beefb7c0cac739996f02caea42cc062b049f2/research/brace/brace-external-v7.mjs";
async function fixture(){
 const keys={},anchors={},store=memoryCustodyStore();
 for(const w of ["witness-a","witness-b"]){
  const k=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);keys[w]=k;
  const publicHex=hex(await crypto.subtle.exportKey("raw",k.publicKey));
  const challengeNonce="enrollment-nonce-"+w;
  const challenge=challengeStatement({witness:w,nonce:challengeNonce,sourceTip:SOURCE});
  const challengeSignature=hex(await crypto.subtle.sign("Ed25519",k.privateKey,new TextEncoder().encode(challenge)));
  anchors[w]={publicHex,fingerprint:await sha256(publicHex),challengeNonce,challengeSignature};
 }
 const v6Config={sourceTip:SOURCE,sourceVerify:async t=>t===SOURCE,store,anchors};
 const v6=new CustodyV6({...v6Config,trustedTip:null});
 async function addWitness(w,nonce){
  const reopened=await v6.reopen();
  const statement=checkpointStatement({witness:w,nonce,sourceTip:SOURCE,
   ordinal:reopened.ordinal[w]+1,previous:reopened.heads[w]});
  const signature=hex(await crypto.subtle.sign("Ed25519",keys[w].privateKey,new TextEncoder().encode(statement)));
  return v6.admit({witness:w,nonce,signature});
 }
 const a=await addWitness("witness-a","checkpoint-nonce-a-001");
 const b=await addWitness("witness-b","checkpoint-nonce-b-001");
 const receipts=memoryWitnessReceiptStore();
 let payload=canonical({receipt:a});
 const fetchOriginal=async()=>new TextEncoder().encode(payload);
 const config={v6Config,v6Tip:v6.tip,receiptStore:receipts,receiptTip:null,fetchOriginal};
 const make=(override={})=>new ExternalWitnessV7({...config,...override});
 const entry={url:URL,pin:await sha256(payload),original:a.hash};
 return {v6,v6Config,a,b,receipts,make,entry,config,store,setPayload:v=>{payload=v;}};
}
test("empty publication ledger verifies signed v6 source",async()=>{const f=await fixture();assert.equal((await f.make().status()).publishedWitnessOriginals,0);});
test("one exact source publication admitted",async()=>{const f=await fixture(),v=f.make();await v.admit(f.entry);assert.equal((await v.status()).publishedWitnessOriginals,1);});
test("caller-pinned restart verifies retained original",async()=>{const f=await fixture(),v=f.make(),r=await v.admit(f.entry);assert.equal((await f.make({receiptTip:r.hash}).status()).publishedWitnessOriginals,1);});
test("restart without retained tip fails closed",async()=>{const f=await fixture();await f.make().admit(f.entry);await assert.rejects(f.make().status(),BraceHold);});
test("second read equivocation rejected",async()=>{
 const f=await fixture();let i=0;const v=f.make({fetchOriginal:async()=>new TextEncoder().encode(++i===1?canonical({receipt:f.a}):"altered")});
 await assert.rejects(v.admit(f.entry),BraceHold);
});
test("digest substitution rejected",async()=>{const f=await fixture();await assert.rejects(f.make().admit({...f.entry,pin:"f".repeat(64)}),BraceHold);});
test("wrong source original rejected",async()=>{const f=await fixture();await assert.rejects(f.make().admit({...f.entry,original:"e".repeat(64)}),BraceHold);});
test("signed witness B cannot be substituted for A",async()=>{
 const f=await fixture();f.setPayload(canonical({receipt:f.b}));
 await assert.rejects(f.make().admit(f.entry),BraceHold);
});
test("duplicate original publication denied",async()=>{const f=await fixture(),v=f.make();await v.admit(f.entry);await assert.rejects(v.admit(f.entry),BraceHold);});
test("mutable URL rejected",async()=>{const f=await fixture();await assert.rejects(f.make().admit({...f.entry,url:URL.replace(/271beefb7c0cac739996f02caea42cc062b049f2/,"main")}),BraceHold);});
test("retained publication tampering rejected",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(f.entry);
 const snap=await f.receipts.read();snap.records[0].note="{}";await f.receipts.write(snap);
 await assert.rejects(f.make({receiptTip:r.hash}).status(),BraceHold);
});
test("source v6 rollback rejected",async()=>{
 const f=await fixture(),v=f.make(),r=await v.admit(f.entry);
 await f.store.write({trustedTip:null,records:[],maxRecords:1311});
 await assert.rejects(f.make({receiptTip:r.hash}).status(),BraceHold);
});
test("enrollment key substitution rejected",async()=>{
 const f=await fixture(),anchors=structuredClone(f.v6Config.anchors);
 anchors["witness-a"].fingerprint="a".repeat(64);
 await assert.rejects(f.make({v6Config:{...f.v6Config,anchors}}).status(),BraceHold);
});
test("incorrect v5 source verification causes HOLD",async()=>{
 const f=await fixture();
 await assert.rejects(f.make({v6Config:{...f.v6Config,sourceVerify:async()=>false}}).status(),BraceHold);
});
test("stored readback corruption causes HOLD",async()=>{
 const f=await fixture();let snap=await f.receipts.read();
 const bad={read:async()=>structuredClone(snap),write:async r=>{snap={...r,trustedTip:null}}};
 await assert.rejects(f.make({receiptStore:bad}).admit(f.entry),BraceHold);
});
test("invalid bytes rejected",async()=>{await assert.rejects(verifyOriginalPublication(URL,"a".repeat(64),async()=>"fake"),BraceHold);});
test("synthetic publishers never imply independent custody",async()=>{
 const f=await fixture(),v=f.make();await v.admit(f.entry);const s=await v.status();
 assert.equal(s.independentAdministrationProven,false);assert.equal(s.externalFinality,"HOLD");
});
