/* BRACE v57 — operator enrollment readiness, no auto-enrollment.
 * Read-only intake validator; never upgrades claims into independent custody.
 */
import {BraceHold,canonical} from "./brace-ledger.mjs";
const H=/^[a-f0-9]{64}$/,ROLES=["custodian-a","custodian-b"];
const stop=msg=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+msg);};
const ck=(x,msg)=>{if(!x)stop(msg);};
const fields=(o,ks)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===ks.slice().sort().join("|"),"unexpected enrollment fields");
const slug=s=>typeof s==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(s);
export function assessEnrollmentReadinessV57({
 intakeText=null,callerRegistryTip=null,callerConsumptionTip=null,
 expectedChallenge=null,expectedEpoch=null
}={}){
 if(intakeText===null)return {status:"HOLD",enrollmentReady:false,externalFinality:"HOLD"};
 ck(H.test(callerRegistryTip)&&H.test(callerConsumptionTip),
  "missing separately retained highwater pins");
 ck(typeof expectedChallenge==="string"&&expectedChallenge.length>=24&&
  expectedChallenge.length<=128&&Number.isSafeInteger(expectedEpoch)&&
  expectedEpoch>=1&&expectedEpoch<=1311,"missing caller-generated ceremony parameters");
 ck(typeof intakeText==="string"&&Buffer.byteLength(intakeText,"utf8")<=32768,
  "invalid intake size");
 let intake;try{intake=JSON.parse(intakeText);}catch{stop("invalid intake JSON");}
 ck(canonical(intake)===intakeText,"noncanonical intake");
 fields(intake,["domain","registryTip","consumptionTip","challenge","epoch","custodians"]);
 ck(intake.domain==="BRACE/CUSTODIAN-ENROLLMENT/v57"&&
  intake.registryTip===callerRegistryTip&&
  intake.consumptionTip===callerConsumptionTip&&
  intake.challenge===expectedChallenge&&intake.epoch===expectedEpoch,
  "intake differs from caller-controlled anchors");
 fields(intake.custodians,ROLES);
 const orgs=new Set(),keys=new Set(),administrators=new Set(),stores=new Set();
 const checks=[];
 for(const role of ROLES){
  const c=intake.custodians[role];
  fields(c,["administrator","organization","publicKeySha256","storageNamespace",
   "identityEvidenceSha256","retentionEvidenceSha256","recoveryEvidenceSha256",
   "powerCycleEvidenceSha256","challengeConsumptionEvidenceSha256",
   "externalAttestor","attestorEvidenceSha256"]);
  ck(slug(c.administrator)&&slug(c.organization)&&slug(c.storageNamespace)&&
   slug(c.externalAttestor)&&
   [c.publicKeySha256,c.identityEvidenceSha256,c.retentionEvidenceSha256,
    c.recoveryEvidenceSha256,c.powerCycleEvidenceSha256,
    c.challengeConsumptionEvidenceSha256,c.attestorEvidenceSha256].every(h=>H.test(h)),
   "candidate evidence pointers missing or malformed");
  ck(!orgs.has(c.organization)&&!keys.has(c.publicKeySha256)&&
   !administrators.has(c.administrator)&&!stores.has(c.storageNamespace),
   "overlapping candidate control or storage metadata");
  orgs.add(c.organization);keys.add(c.publicKeySha256);
  administrators.add(c.administrator);stores.add(c.storageNamespace);
  ck(c.externalAttestor!==c.administrator&&
   c.externalAttestor!==c.organization,"self-attested independence");
  checks.push({role,administrator:c.administrator,organization:c.organization,
   evidencePointers:6});
 }
 return {status:"TWO_INTAKES_STRUCTURALLY_COMPLETE_FINALITY_HOLD",
  enrollmentReadyForHumanReview:true,candidateIntakes:2,checks,
  // Hex digests prove neither availability nor authenticity of the actual evidence.
  evidenceFilesRetrieved:false,identityExternallyVerified:false,
  administratorSeparationProven:false,offhostRetentionProven:false,
  physicalColdRestartProven:false,durableRemoteConsumptionProven:false,
  enrollmentApproved:false,externalFinality:"HOLD"};
}
