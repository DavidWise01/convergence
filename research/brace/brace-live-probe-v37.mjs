/* BRACE v37 — read-only live witness public-evidence probe.
 * No invented witnesses, no keys generated, no automatic enrollment or
 * finality. All seven originals must match caller-supplied immutable pins.
 * A URL, digest, or signature alone cannot prove independent administration.
 */
import {BraceHold,sha256} from "./brace-ledger.mjs";
import {createHash} from "node:crypto";
import {inspectWitnessManifest} from "./brace-real-witness-onboarding-v36.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
const ROLES=["anchor-a","anchor-b"];
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(ok,m)=>{if(!ok)stop(m);};
export async function probeLiveWitnessManifest(manifest,{fetchImpl=fetch,allowInjectedTransport=false}={}){
 const inspected=inspectWitnessManifest(manifest);
 ck(typeof fetchImpl==="function","fetch unavailable");
 // A supplied adapter is only for controlled tests: never call this a live verification.
 const synthetic=fetchImpl!==fetch;
 ck(!synthetic||allowInjectedTransport===true,"test transport forbidden in live mode");
 const verified=[];
 const audit=new URL(manifest.externalAudit.auditUrl);
 const requests=[{role:"auditor",kind:"audit",url:manifest.externalAudit.auditUrl,
   sha:manifest.externalAudit.auditSha,host:audit.hostname}];
 for(const role of ROLES){
  const w=manifest.witnesses[role];
  for(const [kind,urlField,shaField] of [
   ["checkpoint","checkpointUrl","checkpointSha"],
   ["governance","governanceUrl","governanceSha"],
   ["restart","restartUrl","restartSha"]
  ])requests.push({role,kind,url:w[urlField],sha:w[shaField],host:w.host});
 }
 for(const r of requests){
  // strictLiveOriginal forbids redirects, hostname changes, oversized bodies,
  // empty originals, non-200 responses and HTTP downgrade.
  const a=await strictLiveOriginal(r.url,r.host,{fetchImpl});
  const b=await strictLiveOriginal(r.url,r.host,{fetchImpl});
  ck(Buffer.from(a).equals(Buffer.from(b)),"readback equivocation "+r.role+"/"+r.kind);
  ck(createHash('sha256').update(a).digest('hex')===r.sha,"caller-pinned source SHA mismatch "+r.role+"/"+r.kind);
  verified.push({role:r.role,kind:r.kind,sha:r.sha,url:r.url});
 }
 for(const role of ROLES){
  const w=manifest.witnesses[role];
  ck(await sha256(w.publicHex)===w.fingerprint,
    "public-key fingerprint mismatch "+role);
 }
 return {...inspected,originalsVerified:verified.length,
  originalPinsVerified:verified,readbackMode:synthetic?"INJECTED_TEST":"NATIVE_HTTPS",
  signaturesVerified:false,independentAdministratorsVerified:false,
  physicalColdRestartVerified:false,externalFinality:"HOLD"};
}
export function absentExternalManifest(){
 return {missingExternalWitnessEnrollment:true,originalsVerified:0,
  independentAdministratorsVerified:false,externalFinality:"HOLD"};
}
