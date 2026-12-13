/* BRACE v60 — fail-closed historical CI qualification admission.
 * GitHub workflow success is a SOFTWARE prerequisite, never physical custody.
 * Source-level and synthetic tests cannot prove the authenticity of a caller pin.
 */
import {BraceHold} from "./brace-ledger.mjs";
const VERSIONS=Array.from({length:17},(_,i)=>i+43);
const SHA=/^[0-9a-f]{40}$/;
const stop=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const ck=(v,why)=>{if(!v)stop(why);};
const exact=(v,keys)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"unexpected admission fields");
const expectedName=n=>".github/workflows/brace-v"+n+".yml";
const expectedUrl=id=>"https://api.github.com/repos/DavidWise01/convergence/actions/runs/"+id;
export async function auditHistoricalCiV60({
 callerPinnedRuns=null,fetchImpl=fetch,allowSyntheticTransport=false
}={}){
 if(callerPinnedRuns===null)return {
  status:"HOLD_NO_EXTERNAL_RUN_PINS",eligibleForSoftwareQualification:false,
  externalFinality:"HOLD"};
 ck(fetchImpl===fetch||allowSyntheticTransport===true,
  "test transport requires explicit synthetic mode");
 const keys=VERSIONS.map(String);exact(callerPinnedRuns,keys);
 const ids=new Set(),checked=[],pending=[],errors=[];
 for(const version of VERSIONS){
  const pin=callerPinnedRuns[String(version)];
  exact(pin,["runId","headSha"]);
  ck(Number.isSafeInteger(pin.runId)&&pin.runId>0&&SHA.test(pin.headSha),
   "missing trusted workflow run and commit pins");
  ck(!ids.has(pin.runId),"duplicated workflow run pin");
  ids.add(pin.runId);
  let response,run;
  try{
   response=await fetchImpl(expectedUrl(pin.runId),{
    redirect:"error",headers:{"Accept":"application/vnd.github+json"}
   });
   ck(response&&response.ok===true&&response.status===200&&
      response.redirected!==true,"GitHub Actions readback unavailable");
   run=await response.json();
  }catch(e){if(e instanceof BraceHold)throw e;stop("GitHub Actions evidence unavailable");}
  ck(run&&typeof run==="object"&&!Array.isArray(run)&&run.id===pin.runId&&
    run.head_sha===pin.headSha&&
    run.path===expectedName(version)&&
    run.repository?.full_name==="DavidWise01/convergence"&&
    ["push","workflow_dispatch"].includes(run.event),
   "workflow run identity or pinned commit mismatch");
  ck(["queued","in_progress","pending","requested","waiting","completed"].includes(run.status),
   "unrecognized workflow state");
  const result={version,runId:pin.runId,headSha:pin.headSha,
    status:run.status,conclusion:run.conclusion};
  checked.push(result);
  if(run.status!=="completed"){
   ck(run.conclusion===null,"nonfinal workflow has a conclusion");
   pending.push(result);
  }else if(run.conclusion!=="success"){
   errors.push(result);
  }
 }
 // STOP on any completed failure, regardless of how many other workflows are queued.
 const status=errors.length?"STOP_FAILED_CI_PREREQUISITES":
   pending.length?"HOLD_CI_PREREQUISITES_PENDING":"CI_PREREQUISITES_SCREENED_FINALITY_HOLD";
 return {status,checkedRunCount:checked.length,pending,errors,checked,
  eligibleForSoftwareQualification:!errors.length&&!pending.length,
  independentWitnessControlProven:false,physicalColdRecoveryProven:false,
  externalFinality:"HOLD",
  syntheticTransport:fetchImpl!==fetch};
}
