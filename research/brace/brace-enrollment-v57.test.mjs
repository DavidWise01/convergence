import test from "node:test";
import assert from "node:assert/strict";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {assessEnrollmentReadinessV57} from "./brace-enrollment-v57.mjs";
const H=c=>c.repeat(64);
const challenge="independent-ceremony-v57-nonce-0001";
function fixture(){
 const custodians={};
 for(const [role,suffix] of [["custodian-a","alpha"],["custodian-b","beta"]]){
  const a=suffix==="alpha";
  custodians[role]={administrator:"admin-"+suffix,organization:"organization-"+suffix,
   publicKeySha256:H(a?"a":"b"),storageNamespace:"storage-"+suffix,
   identityEvidenceSha256:H("1"),retentionEvidenceSha256:H("2"),
   recoveryEvidenceSha256:H("3"),powerCycleEvidenceSha256:H("4"),
   challengeConsumptionEvidenceSha256:H("5"),externalAttestor:"auditor-"+suffix,
   attestorEvidenceSha256:H("6")};
 }
 const intake={domain:"BRACE/CUSTODIAN-ENROLLMENT/v57",registryTip:H("a"),
  consumptionTip:H("b"),challenge,epoch:5,custodians};
 const config={intakeText:canonical(intake),callerRegistryTip:H("a"),
  callerConsumptionTip:H("b"),expectedChallenge:challenge,expectedEpoch:5};
 return {intake,config};
}
const denies=async c=>assert.throws(()=>assessEnrollmentReadinessV57(c),BraceHold);
test("empty intake remains HOLD",()=>{
 const r=assessEnrollmentReadinessV57();
 assert.equal(r.externalFinality,"HOLD");assert.equal(r.enrollmentReady,false);
});
test("complete but unverified metadata never constitutes identity proof",()=>{
 const {config}=fixture(),r=assessEnrollmentReadinessV57(config);
 assert.equal(r.candidateIntakes,2);
 assert.equal(r.enrollmentApproved,false);
 assert.equal(r.identityExternallyVerified,false);
 assert.equal(r.physicalColdRestartProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("caller pin rollback rejected",()=>{
 const {config}=fixture();denies({...config,callerRegistryTip:H("c")});
});
test("wrong local consumption tip rejected",()=>{
 const {config}=fixture();denies({...config,callerConsumptionTip:H("c")});
});
test("wrong challenge rejected",()=>{
 const {config}=fixture();denies({...config,expectedChallenge:"fresh-unmatched-v57-challenge-0002"});
});
test("wrong epoch rejected",()=>{
 const {config}=fixture();denies({...config,expectedEpoch:6});
});
test("duplicate administrators rejected",()=>{
 const {config,intake}=fixture();
 intake.custodians["custodian-b"].administrator="admin-alpha";
 denies({...config,intakeText:canonical(intake)});
});
test("shared organization rejected",()=>{
 const {config,intake}=fixture();
 intake.custodians["custodian-b"].organization="organization-alpha";
 denies({...config,intakeText:canonical(intake)});
});
test("duplicate root fingerprint rejected",()=>{
 const {config,intake}=fixture();
 intake.custodians["custodian-b"].publicKeySha256=H("a");
 denies({...config,intakeText:canonical(intake)});
});
test("shared storage namespace rejected",()=>{
 const {config,intake}=fixture();
 intake.custodians["custodian-b"].storageNamespace="storage-alpha";
 denies({...config,intakeText:canonical(intake)});
});
test("missing power loss evidence pointer rejected",()=>{
 const {config,intake}=fixture();
 intake.custodians["custodian-a"].powerCycleEvidenceSha256="";
 denies({...config,intakeText:canonical(intake)});
});
test("self-attestation rejected",()=>{
 const {config,intake}=fixture();
 intake.custodians["custodian-a"].externalAttestor="admin-alpha";
 denies({...config,intakeText:canonical(intake)});
});
test("noncanonical JSON rejected",()=>{
 const {config}=fixture();denies({...config,intakeText:JSON.stringify(JSON.parse(config.intakeText))});
});
test("unrecognized candidate fields rejected",()=>{
 const {config,intake}=fixture();intake.custodians["custodian-b"].selfApproved=true;
 denies({...config,intakeText:canonical(intake)});
});
