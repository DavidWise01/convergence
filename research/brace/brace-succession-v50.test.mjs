import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {screenWitnessSuccessionV50} from "./brace-succession-v50.mjs";
const sha=s=>createHash("sha256").update(s).digest("hex");
const A="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64),
 COMMIT="f".repeat(40),challenge49="retained-original-challenge-v49-0001",
 challenge50="fresh-next-challenge-v50-0002";
async function signStatement(privateKey,statement){
 return Buffer.from(await webcrypto.subtle.sign("Ed25519",privateKey,
  new TextEncoder().encode(statement))).toString("hex");
}
async function makeKey(identity){
 const key=await webcrypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=Buffer.from(await webcrypto.subtle.exportKey("raw",key.publicKey)).toString("hex");
 return {key,root:{identity,publicHex,fingerprint:sha(publicHex)}};
}
async function fixture(){
 const roles=["custodian-a","custodian-b"],attestations={},priorRoots={},priorKeys={};
 const witnessKeys={},successorRoots={},receiptTexts={},priorReceiptPins={};
 for(const [i,role] of roles.entries()){
  const prev=await makeKey("previous-administrator-"+i);
  priorRoots[role]=prev.root;priorKeys[role]=prev.key;
  const statement=canonical({domain:"BRACE/CUSTODY-WITNESS/v49",role,
   identity:prev.root.identity,challenge:challenge49,registryTip:A,recordCount:1,
   predecessorTip:null,retentionDigest:i===0?C:D,recoveryDigest:B});
  attestations[role]={statement,signature:await signStatement(prev.key.privateKey,statement)};
  const next=await makeKey("successor-administrator-"+i);
  successorRoots[role]=next.root;witnessKeys[role]=next.key;
  priorReceiptPins[role]=i===0?C:D;
  const receipt=canonical({domain:"BRACE/CHALLENGE-SUCCESSION/v50",role,
   identity:next.root.identity,epoch:2,registryTip:A,
   priorReceiptSha256:priorReceiptPins[role],challenge:challenge50,
   consumptionDigest:i===0?C:D,recoveryDigest:B});
  receiptTexts[role]=canonical({statement:receipt,
   signature:await signStatement(next.key.privateKey,receipt)});
 }
 const v49={manifestText:canonical({domain:"BRACE/INDEPENDENT-CUSTODY/v49",
  registryTip:A,recordCount:1,previousTip:null,subjectCommit:COMMIT,
  v48ReportSha256:B,challenge:challenge49,attestations}),
  expectedRegistryTip:A,expectedRecordCount:1,expectedPreviousTip:null,
  expectedSubjectCommit:COMMIT,expectedV48ReportSha:B,
  expectedChallenge:challenge49,pinnedWitnessRoots:priorRoots};
 return {config:{v49,receiptTexts,priorReceiptPins,expectedEpoch:2,
  expectedChallenge:challenge50,expectedRegistryTip:A,pinnedSuccessorRoots:successorRoots},
  witnessKeys};
}
const rejects=async c=>assert.rejects(screenWitnessSuccessionV50(c),BraceHold);
test("missing successive signed receipt material remains HOLD",async()=>{
 const x=await screenWitnessSuccessionV50();
 assert.equal(x.externalFinality,"HOLD");assert.equal(x.signedSuccessionScreened,false);
});
test("valid fixture signatures screen but do not certify offhost or physical finality",async()=>{
 const {config}=await fixture(),r=await screenWitnessSuccessionV50(config);
 assert.equal(r.validSuccessorSignatures,2);
 assert.equal(r.durableChallengeConsumptionProven,false);
 assert.equal(r.crossSessionReplayResistanceProven,false);
 assert.equal(r.physicalColdRecoveryProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("caller highwater rollback refused",async()=>{
 const {config}=await fixture();await rejects({...config,expectedRegistryTip:D});
});
test("stale v49 challenge refused as v50 fresh challenge",async()=>{
 const {config}=await fixture();await rejects({...config,expectedChallenge:challenge49});
});
test("wrong epoch refused",async()=>{
 const {config}=await fixture();await rejects({...config,expectedEpoch:3});
});
test("wrong successor root refused",async()=>{
 const {config}=await fixture();
 const roots=structuredClone(config.pinnedSuccessorRoots);
 roots["custodian-b"].publicHex="0".repeat(64);
 await rejects({...config,pinnedSuccessorRoots:roots});
});
test("duplicate successor identity and key refused",async()=>{
 const {config}=await fixture();const roots=structuredClone(config.pinnedSuccessorRoots);
 roots["custodian-b"]=roots["custodian-a"];
 await rejects({...config,pinnedSuccessorRoots:roots});
});
test("substituted predecessor pin refused",async()=>{
 const {config}=await fixture();const pins={...config.priorReceiptPins,"custodian-a":B};
 await rejects({...config,priorReceiptPins:pins});
});
test("modified signed receipt refused",async()=>{
 const {config}=await fixture();const receipts={...config.receiptTexts};
 const envelope=JSON.parse(receipts["custodian-a"]);
 const statement=JSON.parse(envelope.statement);statement.consumptionDigest=B;
 envelope.statement=canonical(statement);
 receipts["custodian-a"]=canonical(envelope);
 await rejects({...config,receiptTexts:receipts});
});
test("forged signature refused",async()=>{
 const {config}=await fixture();const receipts={...config.receiptTexts};
 const envelope=JSON.parse(receipts["custodian-b"]);envelope.signature="0".repeat(128);
 receipts["custodian-b"]=canonical(envelope);
 await rejects({...config,receiptTexts:receipts});
});
test("noncanonical signed envelope refused",async()=>{
 const {config}=await fixture();const receipts={...config.receiptTexts};
 receipts["custodian-a"]=JSON.stringify(JSON.parse(receipts["custodian-a"]));
 await rejects({...config,receiptTexts:receipts});
});
test("tampered prior v49 manifest refused",async()=>{
 const {config}=await fixture();const v49={...config.v49,expectedRegistryTip:B};
 await rejects({...config,v49});
});
