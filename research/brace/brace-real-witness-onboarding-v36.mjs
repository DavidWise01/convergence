/* BRACE v36 — external witness onboarding/readiness gate.
 * Verification of public metadata and v35 signed source is NOT proof of
 * independent physical custody. No placeholder domains or missing pins.
 */
import {BraceHold} from "./brace-ledger.mjs";
import {ColdRestartEvidenceV35} from "./brace-cold-restart-v35.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const H=/^[a-f0-9]{64}$/,K=/^[a-f0-9]{64}$/,ROLES=["anchor-a","anchor-b"];
const deny=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)deny(m);};
const fields=(o,keys)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===keys.slice().sort().join("|"),"manifest shape invalid");
const domains=["example.com","example.org","example.net","example.edu","localhost","test","invalid"];
function actualHost(host){
 ck(typeof host==="string"&&host.length>3&&host.length<=253,"invalid host");
 const lower=host.toLowerCase();
 ck(!domains.some(d=>lower===d||lower.endsWith("."+d))&&
  !/\.local$|\.internal$|\.localhost$/.test(lower)&&!/^\d+\.\d+\.\d+\.\d+$/.test(lower),
  "placeholder or private hostname is not external custody");
 ck(lower===host,"host must use canonical lowercase");
}
export function inspectWitnessManifest(manifest){
 fields(manifest,["schema","retainedTip","witnesses","externalAudit"]);
 ck(manifest.schema==="BRACE/LIVE-WITNESS-ENROLLMENT/v36"&&H.test(manifest.retainedTip),
   "missing trusted highwater");
 fields(manifest.witnesses,ROLES);
 fields(manifest.externalAudit,["auditor","auditUrl","auditSha","independenceReviewed"]);
 ck(manifest.externalAudit.independenceReviewed===false,
   "independence cannot be self-certified by this manifest");
 ck(typeof manifest.externalAudit.auditor==="string"&&
  manifest.externalAudit.auditor.length>=3,"external auditor identification required");
 ck(H.test(manifest.externalAudit.auditSha),"auditor document hash missing");
 const audit=new URL(manifest.externalAudit.auditUrl);
 actualHost(audit.hostname);strictWitnessUrl(manifest.externalAudit.auditUrl,audit.hostname);
 const operators=new Set(),hosts=new Set(),keys=new Set(),originals=new Set();
 for(const role of ROLES){
  const w=manifest.witnesses[role];
  fields(w,["operator","administrator","host","publicHex","fingerprint",
    "checkpointUrl","checkpointSha","governanceUrl","governanceSha",
    "restartUrl","restartSha"]);
  ck(typeof w.operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(w.operator)&&
     typeof w.administrator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(w.administrator),
     "invalid external operator label");
  actualHost(w.host);
  ck(K.test(w.publicHex)&&H.test(w.fingerprint)&&H.test(w.checkpointSha)&&
    H.test(w.governanceSha)&&H.test(w.restartSha),"untrusted public key or SHA pin");
  for(const field of ["checkpointUrl","governanceUrl","restartUrl"]){
   strictWitnessUrl(w[field],w.host);
   ck(!originals.has(w[field]),"original URL reused across enrolled hosts");
   originals.add(w[field]);
  }
  ck(!operators.has(w.operator)&&!hosts.has(w.host)&&!keys.has(w.publicHex),
    "duplicate operator, host or signing key");
  operators.add(w.operator);hosts.add(w.host);keys.add(w.publicHex);
 }
 ck(!hosts.has(audit.hostname),"auditor host must not be witness host");
 return {enrollmentShapeValid:true,publicSourcesConfigured:true,
  independentAdministratorsVerified:false,actualColdRestartVerified:false,
  externalFinality:"HOLD"};
}
export class RealWitnessOnboardingV36{
 constructor({manifest=null,v35Config=null}={}){
  this.manifest=manifest;this.v35Config=v35Config;this.held=false;
 }
 async qualify(){
  ck(!this.held,"session HOLD");
  if(this.manifest===null||this.v35Config===null)
   return {missingExternalWitnessEnrollment:true,independentAdministratorsVerified:false,
    actualColdRestartVerified:false,externalFinality:"HOLD"};
  try{
   const inspected=inspectWitnessManifest(this.manifest);
   const cfg=this.v35Config;
   ck(cfg.v34Config?.v33Config?.v32Tip===this.manifest.retainedTip,
    "caller-pinned source not identical to manifest");
   for(const role of ROLES){
    const w=this.manifest.witnesses[role];
    ck(cfg.readbackHosts?.[role]===w.host&&
      cfg.readbackOriginals?.[role]?.url===w.restartUrl&&
      cfg.readbackOriginals?.[role]?.sha===w.restartSha&&
      cfg.readbackRoots?.[role]?.publicHex===w.publicHex&&
      cfg.readbackRoots?.[role]?.fingerprint===w.fingerprint&&
      cfg.v34Config.v33Config.expectedOriginals[role].url===w.checkpointUrl&&
      cfg.v34Config.v33Config.expectedOriginals[role].sha===w.checkpointSha&&
      cfg.v34Config.governanceOriginals[role].url===w.governanceUrl&&
      cfg.v34Config.governanceOriginals[role].sha===w.governanceSha,
      "manifest not bound to exact signed historical originals");
   }
   const result=await new ColdRestartEvidenceV35(cfg).qualify();
   ck(result.signedRestartObservations===2,"real witness evidence missing");
   return {...inspected,missingExternalWitnessEnrollment:false,
    verifiedSignedRestartObservations:result.signedRestartObservations,
    independentAdministratorsVerified:false,actualColdRestartVerified:false,
    externalFinality:"HOLD"};
  }catch(e){this.held=true;deny(e.message);}
 }
}
