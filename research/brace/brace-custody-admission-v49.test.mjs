import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {screenCustodyEvidenceV49} from "./brace-custody-admission-v49.mjs";
const hash=s=>createHash("sha256").update(s).digest("hex");
const A="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64),COMMIT="f".repeat(40);
async function fixture(){
 const challenge="external-custody-challenge-2026-12-12";
 const keys={};const roots={},attestations={};
 for(const [role,identity,digest] of [
  ["custodian-a","administrator-alpha",C],["custodian-b","administrator-beta",D]]){
  const key=await webcrypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  keys[role]=key;
  const publicHex=Buffer.from(await webcrypto.subtle.exportKey("raw",key.publicKey)).toString("hex");
  roots[role]={publicHex,fingerprint:hash(publicHex),identity};
  const statement=canonical({domain:"BRACE/CUSTODY-WITNESS/v49",role,identity,
   challenge,registryTip:A,recordCount:1,predecessorTip:null,
   retentionDigest:digest,recoveryDigest:B});
  const signature=Buffer.from(await webcrypto.subtle.sign("Ed25519",
   key.privateKey,new TextEncoder().encode(statement))).toString("hex");
  attestations[role]={statement,signature};
 }
 const manifest={domain:"BRACE/INDEPENDENT-CUSTODY/v49",
  registryTip:A,recordCount:1,previousTip:null,subjectCommit:COMMIT,
  v48ReportSha256:B,challenge,attestations};
 const cfg={manifestText:canonical(manifest),expectedRegistryTip:A,expectedRecordCount:1,
  expectedPreviousTip:null,expectedSubjectCommit:COMMIT,expectedV48ReportSha:B,
  expectedChallenge:challenge,pinnedWitnessRoots:roots};
 return {cfg,manifest,keys,roots};
}
const fail=async cfg=>assert.rejects(screenCustodyEvidenceV49(cfg),BraceHold);
test("missing independent pins returns HOLD",async()=>{
 const r=await screenCustodyEvidenceV49();
 assert.equal(r.externalFinality,"HOLD");
 assert.equal(r.candidateEvidenceScreened,false);
});
test("valid candidate signatures do not certify custody",async()=>{
 const {cfg}=await fixture(),r=await screenCustodyEvidenceV49(cfg);
 assert.equal(r.validSignatures,2);
 assert.equal(r.independentCustodianControlProven,false);
 assert.equal(r.externalRetentionProven,false);
 assert.equal(r.physicalColdRecoveryProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("changed caller highwater refuses",async()=>{
 const {cfg}=await fixture();
 await fail({...cfg,expectedRegistryTip:C});
});
test("stale challenge refuses",async()=>{
 const {cfg}=await fixture();
 await fail({...cfg,expectedChallenge:"externally-new-custody-challenge-0002"});
});
test("changed subject commit refuses",async()=>{
 const {cfg}=await fixture();
 await fail({...cfg,expectedSubjectCommit:"e".repeat(40)});
});
test("altered report pin refuses",async()=>{
 const {cfg}=await fixture();
 await fail({...cfg,expectedV48ReportSha:D});
});
test("duplicate custodian key and identity refuses",async()=>{
 const {cfg}=await fixture();
 const roots=structuredClone(cfg.pinnedWitnessRoots);
 roots["custodian-b"]=roots["custodian-a"];
 await fail({...cfg,pinnedWitnessRoots:roots});
});
test("forged but repinned witness signature refuses",async()=>{
 const {cfg,manifest}=await fixture();
 manifest.attestations["custodian-b"].signature="0".repeat(128);
 await fail({...cfg,manifestText:canonical(manifest)});
});
test("changed original signed statement refuses",async()=>{
 const {cfg,manifest}=await fixture();
 const s=JSON.parse(manifest.attestations["custodian-a"].statement);
 s.recoveryDigest=D;manifest.attestations["custodian-a"].statement=canonical(s);
 await fail({...cfg,manifestText:canonical(manifest)});
});
test("malformed and extra manifest fields refuse",async()=>{
 const {cfg,manifest}=await fixture();
 await fail({...cfg,manifestText:"{not-json"});
 manifest.unexpected=true;
 await fail({...cfg,manifestText:canonical(manifest)});
});
test("noncanonical manifest bytes refuse",async()=>{
 const {cfg}=await fixture();
 await fail({...cfg,manifestText:JSON.stringify(JSON.parse(cfg.manifestText))});
});
test("duplicate receipt digest refuses even with signatures",async()=>{
 const {cfg,manifest,keys}=await fixture();
 const s=JSON.parse(manifest.attestations["custodian-b"].statement);
 s.retentionDigest=C;
 const statement=canonical(s);
 manifest.attestations["custodian-b"]={statement,
  signature:Buffer.from(await webcrypto.subtle.sign("Ed25519",
   keys["custodian-b"].privateKey,new TextEncoder().encode(statement))).toString("hex")};
 await fail({...cfg,manifestText:canonical(manifest)});
});
