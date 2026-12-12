import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {ShadowLedger,memoryShadowStore} from "./brace-shadow-v3.mjs";
import {ReconciliationV4,memoryReceiptStore,evaluationStatement} from "./brace-reconciliation-v4.mjs";
import {PublishedEvaluationV5,memoryPublicationStore,pinnedUrl,originalReadback} from "./brace-published-v5.mjs";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
globalThis.crypto ??= webcrypto;
const hex=b=>Buffer.from(b).toString("hex");
const URL="https://raw.githubusercontent.com/DavidWise01/convergence/0c41fae454e5022cd0b589993e1d02a17a5aa9f4/research/brace/brace-published-v5.mjs";
async function fixture(){
 const shadowStore=memoryShadowStore(),shadow=new ShadowLedger({store:shadowStore,trustedTip:null});
 const a=await shadow.claim("clock","17:43"),b=await shadow.claim("clock","17:44");
 const pair=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const pub=hex(await crypto.subtle.exportKey("raw",pair.publicKey)),fingerprint=await sha256(pub);
 const v4Store=memoryReceiptStore(),v4=new ReconciliationV4({shadowStore,shadowTip:shadow.tip,receiptStore:v4Store,
   receiptTip:null,evaluatorPublicHex:pub,evaluatorFingerprint:fingerprint});
 const statement=evaluationStatement({sourceTip:shadow.tip,left:a.hash,right:b.hash,subject:"clock",
   decision:"unresolved",reason:"clock disagreement",nonce:"nonce-at-least-16-chars",ordinal:1,previous:null});
 const signatureHex=hex(await crypto.subtle.sign("Ed25519",pair.privateKey,new TextEncoder().encode(statement)));
 const signed=await v4.admit({left:a.hash,right:b.hash,decision:"unresolved",reason:"clock disagreement",
   nonce:"nonce-at-least-16-chars",signatureHex});
 const original=canonical({receipt:signed});
 const originalSha=await sha256(original), enc=new TextEncoder();
 const store=memoryPublicationStore();
 const params={shadowStore,shadowTip:shadow.tip,v4Store,v4Tip:signed.hash,
   evaluatorPublicHex:pub,evaluatorFingerprint:fingerprint,
   publicationStore:store,publicationTip:null,fetchBytes:async()=>enc.encode(original)};
 const make=(extra={})=>new PublishedEvaluationV5({...params,...extra});
 const entry={url:URL,originalSha,sourceReceipt:signed.hash};
 return {make,entry,original,store,params,shadowStore,v4Store,signed,enc};
}
test("immutable URL required",()=>{assert.equal(pinnedUrl(URL),URL);});
test("branch URL is denied",()=>assert.throws(()=>pinnedUrl(URL.replace(/0c41fae454e5022cd0b589993e1d02a17a5aa9f4/,"main")),BraceHold));
test("wrong origin denied",()=>assert.throws(()=>pinnedUrl(URL.replace("raw.githubusercontent.com","evil.invalid")),BraceHold));
test("query parameter denied",()=>assert.throws(()=>pinnedUrl(URL+"?v=2"),BraceHold));
test("unsigned hash guess rejected",async()=>{const f=await fixture();await assert.rejects(f.make().admit({...f.entry,originalSha:"f".repeat(64)}),BraceHold);});
test("original signed receipt archived",async()=>{const f=await fixture(),v=f.make();await v.admit(f.entry);assert.equal((await v.status()).publishedEvidence,1);});
test("restart with pinned retained publication tip",async()=>{const f=await fixture(),v=f.make(),r=await v.admit(f.entry);assert.equal((await f.make({publicationTip:r.hash}).status()).publishedEvidence,1);});
test("restart with stale trusted highwater rejected",async()=>{const f=await fixture(),v=f.make();await v.admit(f.entry);await assert.rejects(f.make().status(),BraceHold);});
test("same-origin two reads mismatch rejected",async()=>{const f=await fixture();let n=0;const v=f.make({fetchBytes:async()=>f.enc.encode((++n===1)?f.original:"changed")});await assert.rejects(v.admit(f.entry),BraceHold);});
test("noncanonical original wrapper rejected",async()=>{const f=await fixture(),v=f.make({fetchBytes:async()=>f.enc.encode(f.original+" ")});await assert.rejects(v.admit(f.entry),BraceHold);});
test("substituted evaluator key rejected",async()=>{const f=await fixture(),v=f.make({evaluatorPublicHex:"ab".repeat(32)});await assert.rejects(v.status(),BraceHold);});
test("changed v4 source receipt is held",async()=>{const f=await fixture(),r=await f.v4Store.read();r.records[0].note="{}";await f.v4Store.write(r);await assert.rejects(f.make().status(),BraceHold);});
test("changed Shadow source history is held",async()=>{const f=await fixture(),r=await f.shadowStore.read();r.records.pop();r.trustedTip=null;await f.shadowStore.write(r);await assert.rejects(f.make().status(),BraceHold);});
test("duplicate source publication is rejected",async()=>{const f=await fixture(),v=f.make();await v.admit(f.entry);await assert.rejects(v.admit(f.entry),BraceHold);});
test("retained publication tampering is held",async()=>{const f=await fixture(),v=f.make(),r=await v.admit(f.entry);const snap=await f.store.read();snap.records[0].note="{}";await f.store.write(snap);await assert.rejects(f.make({publicationTip:r.hash}).status(),BraceHold);});
test("fake readback store produces HOLD",async()=>{const f=await fixture();let snap=await f.store.read();const bad={read:async()=>structuredClone(snap),write:async r=>{snap={...r,trustedTip:null}}};await assert.rejects(f.make({publicationStore:bad}).admit(f.entry),BraceHold);});
test("external finality is never inferred",async()=>{const f=await fixture(),v=f.make();await v.admit(f.entry);const s=await v.status();assert.equal(s.externalFinality,"HOLD");assert.equal(s.independentAdministrationProven,false);});
test("non-byte original rejected",async()=>{await assert.rejects(originalReadback(URL,"a".repeat(64),async()=>"string"),BraceHold);});
