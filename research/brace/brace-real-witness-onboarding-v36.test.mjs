import test from "node:test";
import assert from "node:assert/strict";
import {BraceHold} from "./brace-ledger.mjs";
import {RealWitnessOnboardingV36,inspectWitnessManifest} from "./brace-real-witness-onboarding-v36.mjs";
const h="a".repeat(64),p="b".repeat(64),q="c".repeat(64);
function manifest(){
 const w=(host,operator,administrator,key,suffix)=>({
  operator,administrator,host,publicHex:key,fingerprint:p,
  checkpointUrl:"https://"+host+"/check-"+suffix+".json",checkpointSha:h,
  governanceUrl:"https://"+host+"/governance-"+suffix+".json",governanceSha:q,
  restartUrl:"https://"+host+"/restart-"+suffix+".json",restartSha:p
 });
 return {schema:"BRACE/LIVE-WITNESS-ENROLLMENT/v36",retainedTip:h,
  witnesses:{"anchor-a":w("witness-a.sample-custody.org","operator-alpha","admin-alpha",h,"a"),
             "anchor-b":w("witness-b.sample-custody.net","operator-beta","admin-beta",q,"b")},
  externalAudit:{auditor:"auditor-independent",auditUrl:"https://audit.sample-verifier.org/report.json",
    auditSha:h,independenceReviewed:false}};
}
test("no external enrollment returns explicit HOLD",async()=>{
 const r=await new RealWitnessOnboardingV36().qualify();
 assert.equal(r.missingExternalWitnessEnrollment,true);
 assert.equal(r.externalFinality,"HOLD");
});
test("complete public witness manifest is structurally acceptable but not independently verified",()=>{
 const r=inspectWitnessManifest(manifest());
 assert.equal(r.enrollmentShapeValid,true);
 assert.equal(r.independentAdministratorsVerified,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("placeholder domains are rejected",()=>{
 const m=manifest();m.witnesses["anchor-a"].host="a.example.org";
 m.witnesses["anchor-a"].checkpointUrl="https://a.example.org/a";
 m.witnesses["anchor-a"].governanceUrl="https://a.example.org/b";
 m.witnesses["anchor-a"].restartUrl="https://a.example.org/c";
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("duplicate operator denied",()=>{
 const m=manifest();m.witnesses["anchor-b"].operator=m.witnesses["anchor-a"].operator;
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("duplicate signing key denied",()=>{
 const m=manifest();m.witnesses["anchor-b"].publicHex=m.witnesses["anchor-a"].publicHex;
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("missing retained highwater denied",()=>{
 const m=manifest();m.retainedTip="";
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("unreviewed audit cannot be self-promoted to independently reviewed",()=>{
 const m=manifest();m.externalAudit.independenceReviewed=true;
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("fake auditor hostname denied",()=>{
 const m=manifest();m.externalAudit.auditUrl="https://audit.example.com/report";
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("audit and witness host cannot coincide",()=>{
 const m=manifest();m.externalAudit.auditUrl="https://witness-a.sample-custody.org/audit";
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("missing original digest denied",()=>{
 const m=manifest();m.witnesses["anchor-b"].restartSha="";
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("HTTP downgrade is denied",()=>{
 const m=manifest();m.witnesses["anchor-a"].governanceUrl="http://witness-a.sample-custody.org/a";
 assert.throws(()=>inspectWitnessManifest(m),BraceHold);
});
test("v35 source is mandatory even for a manifest with plausible remote hostnames",async()=>{
 const r=await new RealWitnessOnboardingV36({manifest:manifest()}).qualify();
 assert.equal(r.missingExternalWitnessEnrollment,true);
 assert.equal(r.externalFinality,"HOLD");
});
test("v35 source must match caller pinned highwater before any external promotion",async()=>{
 const m=manifest(),v35Config={v34Config:{v33Config:{v32Tip:q}}};
 await assert.rejects(new RealWitnessOnboardingV36({manifest:m,v35Config}).qualify(),BraceHold);
});
