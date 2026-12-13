import test from "node:test";
import assert from "node:assert/strict";
import {BraceHold} from "./brace-ledger.mjs";
import {auditHistoricalCiV60} from "./brace-ci-admission-v60.mjs";
const versions=Array.from({length:17},(_,i)=>i+43),sha="a".repeat(40);
function fixture(){
 const callerPinnedRuns={},runs=new Map();
 for(const v of versions){
  const runId=49000000000+v;
  callerPinnedRuns[String(v)]={runId,headSha:sha};
  runs.set(runId,{id:runId,head_sha:sha,path:".github/workflows/brace-v"+v+".yml",
   repository:{full_name:"DavidWise01/convergence"},event:"push",
   status:"completed",conclusion:"success"});
 }
 const fetchImpl=async(url,options)=>{
  assert.equal(options.redirect,"error");
  const id=Number(url.split("/").at(-1));
  const run=runs.get(id);
  return {ok:true,status:200,redirected:false,json:async()=>run};
 };
 return {runs,config:{callerPinnedRuns,fetchImpl,allowSyntheticTransport:true}};
}
const rejects=async c=>assert.rejects(auditHistoricalCiV60(c),BraceHold);
test("missing caller run pins remains HOLD",async()=>{
 const r=await auditHistoricalCiV60();
 assert.equal(r.eligibleForSoftwareQualification,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("all 17 trusted workflow completions qualify software only",async()=>{
 const {config}=fixture(),r=await auditHistoricalCiV60(config);
 assert.equal(r.checkedRunCount,17);
 assert.equal(r.eligibleForSoftwareQualification,true);
 assert.equal(r.physicalColdRecoveryProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("queued prerequisite prevents software admission",async()=>{
 const {runs,config}=fixture(),v=runs.get(49000000059);
 v.status="queued";v.conclusion=null;
 const r=await auditHistoricalCiV60(config);
 assert.equal(r.status,"HOLD_CI_PREREQUISITES_PENDING");
 assert.equal(r.pending.length,1);
 assert.equal(r.eligibleForSoftwareQualification,false);
});
test("failed run triggers stop even when another run is queued",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000058).conclusion="failure";
 runs.get(49000000059).status="queued";
 runs.get(49000000059).conclusion=null;
 const r=await auditHistoricalCiV60(config);
 assert.equal(r.status,"STOP_FAILED_CI_PREREQUISITES");
 assert.equal(r.errors.length,1);
});
test("cancelled run stops qualification",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000050).conclusion="cancelled";
 const r=await auditHistoricalCiV60(config);
 assert.equal(r.errors.length,1);
});
test("stale commit pin refused",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000051).head_sha="b".repeat(40);
 await rejects(config);
});
test("substituted workflow path refused",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000057).path=".github/workflows/brace-v56.yml";
 await rejects(config);
});
test("wrong repository refused",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000053).repository.full_name="another/repository";
 await rejects(config);
});
test("duplicate runner ID pin refused",async()=>{
 const {config}=fixture(),pins=structuredClone(config.callerPinnedRuns);
 pins["59"].runId=pins["58"].runId;
 await rejects({...config,callerPinnedRuns:pins});
});
test("untrusted injected transport requires explicit opt-in",async()=>{
 const {config}=fixture();
 await rejects({...config,allowSyntheticTransport:false});
});
test("unexpected event refused",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000054).event="pull_request";
 await rejects(config);
});
test("unknown workflow status refused",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000048).status="unknown";
 await rejects(config);
});
test("queued run cannot contain success conclusion",async()=>{
 const {runs,config}=fixture();
 runs.get(49000000049).status="queued";
 await rejects(config);
});
test("unknown field in caller pins refused",async()=>{
 const {config}=fixture(),pins=structuredClone(config.callerPinnedRuns);
 pins["52"].approved=true;
 await rejects({...config,callerPinnedRuns:pins});
});
