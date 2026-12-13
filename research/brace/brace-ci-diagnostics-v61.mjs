/* BRACE v61 — pinned CI job diagnostics and fail-closed state classification.
 * Read-only GitHub API inspection. Never claims hosted qualification by itself.
 */
import {BraceHold} from "./brace-ledger.mjs";
const SHA=/^[a-f0-9]{40}$/;
const deny=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)deny(m);};
const exact=(v,keys)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"unexpected diagnostic pins");
const base="https://api.github.com/repos/DavidWise01/convergence/actions/runs/";
const RESULTS=new Set(["success","failure","cancelled","timed_out","action_required","neutral","skipped","stale","startup_failure"]);
const ACTIVE=new Set(["queued","pending","in_progress","requested","waiting"]);
export async function inspectPinnedCiJobsV61({pins=null,fetchImpl=fetch,allowSyntheticTransport=false}={}){
 if(pins===null)return {status:"HOLD_MISSING_CI_PINS",externalFinality:"HOLD",fullyQualified:false};
 ck(fetchImpl===fetch||allowSyntheticTransport===true,"injected transport not authorized");
 ck(Array.isArray(pins)&&pins.length>0&&pins.length<=64,"invalid pin inventory length");
 const seen=new Set(),observations=[],failures=[],pending=[],passed=[];
 for(const pin of pins){
  exact(pin,["runId","headSha","workflowPath"]);
  ck(Number.isSafeInteger(pin.runId)&&pin.runId>0&&SHA.test(pin.headSha)&&
    typeof pin.workflowPath==="string"&&
    /^\.github\/workflows\/brace-v(?:[1-9]|[1-5][0-9]|60|61)\.yml$/.test(pin.workflowPath),
    "missing independently retained run pin");
  ck(!seen.has(pin.runId),"duplicate run ID");seen.add(pin.runId);
  let run,jobs;
  async function get(url){
   let response;
   try{response=await fetchImpl(url,{redirect:"error",headers:{"Accept":"application/vnd.github+json"}});}
   catch{deny("GitHub Actions readback failed");}
   ck(response&&response.ok===true&&response.status===200&&response.redirected!==true,
    "GitHub Actions response unavailable");
   try{return await response.json();}catch{deny("invalid GitHub Actions JSON");}
  }
  run=await get(base+pin.runId);
  ck(run&&run.id===pin.runId&&run.head_sha===pin.headSha&&
   run.path===pin.workflowPath&&run.repository?.full_name==="DavidWise01/convergence",
   "workflow identity, repo or commit mismatch");
  ck(ACTIVE.has(run.status)||run.status==="completed","unrecognized run status");
  if(run.status==="completed")ck(RESULTS.has(run.conclusion),"unknown completed conclusion");
  else ck(run.conclusion===null,"unfinished run claims final outcome");
  jobs=await get(base+pin.runId+"/jobs?per_page=100");
  ck(jobs&&Number.isSafeInteger(jobs.total_count)&&
   jobs.total_count>=0&&jobs.total_count<=100&&
   Array.isArray(jobs.jobs)&&jobs.jobs.length===jobs.total_count,
   "job inventory incomplete; pagination or truncation");
  const seenJobs=new Set();let jobFail=false,jobPending=false;
  const steps=[];
  for(const job of jobs.jobs){
   ck(Number.isSafeInteger(job.id)&&!seenJobs.has(job.id)&&job.run_id===pin.runId&&
      [run.head_sha,null,undefined].includes(job.head_sha),
      "substituted or duplicated job");
   seenJobs.add(job.id);
   ck(ACTIVE.has(job.status)||job.status==="completed","unknown job status");
   if(job.status==="completed"){
    ck(RESULTS.has(job.conclusion),"invalid completed job conclusion");
    if(job.conclusion!=="success")jobFail=true;
   }else{
    ck(job.conclusion===null,"unfinished job claims final outcome");
    jobPending=true;
   }
   ck(Array.isArray(job.steps),"missing job steps");
   for(const step of job.steps){
    ck(typeof step.name==="string"&&step.name.length>0&&
      (ACTIVE.has(step.status)||step.status==="completed"),
      "invalid CI step");
    if(step.status==="completed"&&step.conclusion!==null&&
       step.conclusion!=="success")jobFail=true;
    if(step.status!=="completed")jobPending=true;
    steps.push({job:job.name,name:step.name,status:step.status,conclusion:step.conclusion});
   }
  }
  if(run.status==="completed"&&run.conclusion==="success")
   ck(jobs.total_count>0&&!jobFail&&!jobPending,"run success contradicted by jobs");
  const item={runId:pin.runId,commit:pin.headSha,status:run.status,
    conclusion:run.conclusion,totalJobs:jobs.total_count,steps};
  observations.push(item);
  if(jobFail||(run.status==="completed"&&run.conclusion!=="success"))failures.push(item);
  else if(run.status!=="completed"||jobPending||jobs.total_count===0)pending.push(item);
  else passed.push(item);
 }
 return {status:failures.length?"STOP_CI_FAILURES":
  pending.length?"HOLD_INCOMPLETE_CI":"SOFTWARE_JOBS_SCREENED_FINALITY_HOLD",
  fullyQualified:!failures.length&&!pending.length,observations,failures,pending,passed,
  independentCustodyProven:false,physicalRecoveryProven:false,externalFinality:"HOLD",
  syntheticTransport:fetchImpl!==fetch};
}
