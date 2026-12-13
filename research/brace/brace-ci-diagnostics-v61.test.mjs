import test from "node:test";
import assert from "node:assert/strict";
import {BraceHold} from "./brace-ledger.mjs";
import {inspectPinnedCiJobsV61} from "./brace-ci-diagnostics-v61.mjs";
const SHA="a".repeat(40),id=49045900001,workflowPath=".github/workflows/brace-v60.yml";
function fixture(){
 const run={id,head_sha:SHA,path:workflowPath,repository:{full_name:"DavidWise01/convergence"},
  status:"completed",conclusion:"success"};
 const job={id:1234,run_id:id,head_sha:SHA,name:"Node 22",status:"completed",conclusion:"success",
  steps:[{name:"Checkout",status:"completed",conclusion:"success"},
         {name:"Qualification",status:"completed",conclusion:"success"}]};
 const jobs={total_count:1,jobs:[job]};
 const fetchImpl=async(url,options)=>{
  assert.equal(options.redirect,"error");
  return {ok:true,status:200,redirected:false,
   json:async()=>url.endsWith("/jobs?per_page=100")?jobs:run};
 };
 return {run,job,jobs,config:{pins:[{runId:id,headSha:SHA,workflowPath}],
   fetchImpl,allowSyntheticTransport:true}};
}
const reject=async c=>assert.rejects(inspectPinnedCiJobsV61(c),BraceHold);
test("missing run pins HOLD",async()=>{
 const r=await inspectPinnedCiJobsV61();
 assert.equal(r.fullyQualified,false);assert.equal(r.externalFinality,"HOLD");
});
test("finished jobs screen only software",async()=>{
 const {config}=fixture(),r=await inspectPinnedCiJobsV61(config);
 assert.equal(r.status,"SOFTWARE_JOBS_SCREENED_FINALITY_HOLD");
 assert.equal(r.fullyQualified,true);assert.equal(r.independentCustodyProven,false);
});
test("queued run and zero jobs HOLD",async()=>{
 const {config,run,jobs}=fixture();
 run.status="queued";run.conclusion=null;jobs.total_count=0;jobs.jobs=[];
 const r=await inspectPinnedCiJobsV61(config);
 assert.equal(r.status,"HOLD_INCOMPLETE_CI");
});
test("running job HOLD",async()=>{
 const {config,run,job}=fixture();run.status="in_progress";run.conclusion=null;
 job.status="in_progress";job.conclusion=null;
 job.steps[1].status="in_progress";job.steps[1].conclusion=null;
 const r=await inspectPinnedCiJobsV61(config);
 assert.equal(r.fullyQualified,false);
});
test("failed job causes STOP",async()=>{
 const {config,run,job}=fixture();run.conclusion="failure";job.conclusion="failure";
 job.steps[1].conclusion="failure";
 const r=await inspectPinnedCiJobsV61(config);
 assert.equal(r.status,"STOP_CI_FAILURES");
});
test("cancelled run causes STOP",async()=>{
 const {config,run,job}=fixture();run.conclusion="cancelled";job.conclusion="cancelled";
 const r=await inspectPinnedCiJobsV61(config);assert.equal(r.failures.length,1);
});
test("run says success but failed step rejected",async()=>{
 const {config,job}=fixture();job.steps[1].conclusion="failure";await reject(config);
});
test("wrong pinned commit rejected",async()=>{
 const {config,run}=fixture();run.head_sha="b".repeat(40);await reject(config);
});
test("wrong workflow rejected",async()=>{
 const {config,run}=fixture();run.path=".github/workflows/brace-v59.yml";await reject(config);
});
test("wrong repository rejected",async()=>{
 const {config,run}=fixture();run.repository.full_name="another/repo";await reject(config);
});
test("incomplete job pagination rejected",async()=>{
 const {config,jobs}=fixture();jobs.total_count=2;await reject(config);
});
test("duplicate job IDs rejected",async()=>{
 const {config,jobs}=fixture();jobs.jobs.push({...jobs.jobs[0]});jobs.total_count=2;await reject(config);
});
test("unauthorized synthetic transport rejected",async()=>{
 const {config}=fixture();await reject({...config,allowSyntheticTransport:false});
});
test("unfinished run with false conclusion rejected",async()=>{
 const {config,run}=fixture();run.status="queued";await reject(config);
});
test("duplicate run pins rejected",async()=>{
 const {config}=fixture();await reject({...config,pins:[...config.pins,...config.pins]});
});
