import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,sha256} from "./brace-ledger.mjs";
import {probeLiveWitnessManifest,absentExternalManifest} from "./brace-live-probe-v37.mjs";
globalThis.crypto??=webcrypto;
const digest=b=>createHash("sha256").update(b).digest("hex");
const literal=h=>new TextEncoder().encode(h);
async function fixture(){
 const responses=new Map(),h="a".repeat(64);
 function original(url,data){
  const bytes=literal(data);responses.set(url,bytes);
  return {url,sha:digest(bytes)};
 }
 const w=(host,operator,administrator,key,tag)=>{
  const cp=original("https://"+host+"/checkpoint/"+tag,"checkpoint-"+tag);
  const gov=original("https://"+host+"/governance/"+tag,"governance-"+tag);
  const restart=original("https://"+host+"/restart/"+tag,"restart-"+tag);
  return {host,operator,administrator,publicHex:key,
   fingerprint:null,checkpointUrl:cp.url,checkpointSha:cp.sha,
   governanceUrl:gov.url,governanceSha:gov.sha,
   restartUrl:restart.url,restartSha:restart.sha};
 };
 const wa=w("witness-a.probe-custody.org","operator-alpha","admin-alpha","a".repeat(64),"a");
 const wb=w("witness-b.probe-custody.net","operator-beta","admin-beta","b".repeat(64),"b");
 wa.fingerprint=await sha256(wa.publicHex);wb.fingerprint=await sha256(wb.publicHex);
 const auditor=original("https://auditor.probe-review.org/report.json","auditor-report");
 const manifest={schema:"BRACE/LIVE-WITNESS-ENROLLMENT/v36",retainedTip:h,
  witnesses:{"anchor-a":wa,"anchor-b":wb},
  externalAudit:{auditor:"third-party-review",auditUrl:auditor.url,
   auditSha:auditor.sha,independenceReviewed:false}};
 const fake=(url,options)=>{
  assert.equal(options.redirect,"error");assert.equal(options.credentials,"omit");
  const bytes=responses.get(url);
  if(!bytes)throw Error("not found");
  return {ok:true,status:200,url,redirected:false,type:"basic",
    headers:{get:()=>null},
    arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)};
 };
 return {manifest,responses,fake};
}
async function probe(f,over={}){return probeLiveWitnessManifest(f.manifest,
 {fetchImpl:f.fake,allowInjectedTransport:true,...over});}
test("absent witness manifest returns explicit HOLD",()=>{
 const r=absentExternalManifest();
 assert.equal(r.missingExternalWitnessEnrollment,true);
 assert.equal(r.externalFinality,"HOLD");
});
test("all seven originals and two pinned key fingerprints read back",async()=>{
 const f=await fixture(),r=await probe(f);
 assert.equal(r.originalsVerified,7);
 assert.equal(r.originalPinsVerified.length,7);
 assert.equal(r.readbackMode,"INJECTED_TEST");
 assert.equal(r.signaturesVerified,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("injected transports are not allowed in production mode",async()=>{
 const f=await fixture();
 await assert.rejects(probeLiveWitnessManifest(f.manifest,{fetchImpl:f.fake}),BraceHold);
});
test("tampered auditor byte original refused",async()=>{
 const f=await fixture();
 f.responses.set(f.manifest.externalAudit.auditUrl,literal("changed"));
 await assert.rejects(probe(f),BraceHold);
});
test("tampered governance original refused",async()=>{
 const f=await fixture();
 f.responses.set(f.manifest.witnesses["anchor-b"].governanceUrl,literal("changed"));
 await assert.rejects(probe(f),BraceHold);
});
test("tampered checkpoint original refused",async()=>{
 const f=await fixture();
 f.responses.set(f.manifest.witnesses["anchor-a"].checkpointUrl,literal("changed"));
 await assert.rejects(probe(f),BraceHold);
});
test("missing physical restart original refused",async()=>{
 const f=await fixture();
 f.responses.delete(f.manifest.witnesses["anchor-a"].restartUrl);
 await assert.rejects(probe(f),BraceHold);
});
test("wrong public signing fingerprint refused",async()=>{
 const f=await fixture();
 f.manifest.witnesses["anchor-a"].fingerprint="f".repeat(64);
 await assert.rejects(probe(f),BraceHold);
});
test("original byte equivocation between reads refused",async()=>{
 const f=await fixture();let reads=0;
 const fetchImpl=(url,opts)=>{
  const resp=f.fake(url,opts);
  if(url===f.manifest.externalAudit.auditUrl&&++reads===2){
   const arr=literal("different");
   return {...resp,arrayBuffer:async()=>arr.buffer};
  }
  return resp;
 };
 await assert.rejects(probe(f,{fetchImpl}),BraceHold);
});
test("HTTP redirect refused even if the payload is pinned",async()=>{
 const f=await fixture();
 const fetchImpl=(url,opts)=>({...f.fake(url,opts),redirected:true});
 await assert.rejects(probe(f,{fetchImpl}),BraceHold);
});
test("misleading changed final URL refused",async()=>{
 const f=await fixture();
 const fetchImpl=(url,opts)=>({...f.fake(url,opts),url:"https://attacker.test/original"});
 await assert.rejects(probe(f,{fetchImpl}),BraceHold);
});
test("self-certified independent administration refused",async()=>{
 const f=await fixture();
 f.manifest.externalAudit.independenceReviewed=true;
 await assert.rejects(probe(f),BraceHold);
});
test("placeholder or private hostname refused",async()=>{
 const f=await fixture();const w=f.manifest.witnesses["anchor-b"];
 w.host="witness.example.net";w.restartUrl="https://witness.example.net/restart/b";
 await assert.rejects(probe(f),BraceHold);
});
test("reused witness key refused",async()=>{
 const f=await fixture();
 f.manifest.witnesses["anchor-b"].publicHex=f.manifest.witnesses["anchor-a"].publicHex;
 await assert.rejects(probe(f),BraceHold);
});
test("probe never claims physical cold restart or independent custody",async()=>{
 const f=await fixture(),r=await probe(f);
 assert.equal(r.independentAdministratorsVerified,false);
 assert.equal(r.physicalColdRestartVerified,false);
 assert.equal(r.externalFinality,"HOLD");
});
