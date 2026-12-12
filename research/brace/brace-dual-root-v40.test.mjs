import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {qualifyAuditorOriginalV38,auditorStatement} from "./brace-auditor-v38.mjs";
import {verifySignedWitnessBundleV39} from "./brace-signed-bundle-v39.mjs";
import {crossCheckAuditorRootV40} from "./brace-dual-root-v40.mjs";
globalThis.crypto??=webcrypto;
const hash=b=>createHash("sha256").update(b).digest("hex"),utf8=s=>new TextEncoder().encode(s);
const hex=b=>Buffer.from(b).toString("hex");
async function fixture(){
 const map=new Map(),signing=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=hex(await crypto.subtle.exportKey("raw",signing.publicKey));
 const auditorRoot={publicHex,fingerprint:await sha256(publicHex)};
 const pin=(url,text)=>{const data=utf8(text);map.set(url,data);return {url,sha:hash(data)};};
 const mk=(role,host,key)=>{
  const a=pin("https://"+host+"/checkpoint.json","checkpoint "+role);
  const b=pin("https://"+host+"/governance.json","governance "+role);
  const c=pin("https://"+host+"/restart.json","restart "+role);
  return {host,operator:"operator-"+role,administrator:"administrator-"+role,
   publicHex:key,fingerprint:null,
   checkpointUrl:a.url,checkpointSha:a.sha,
   governanceUrl:b.url,governanceSha:b.sha,
   restartUrl:c.url,restartSha:c.sha};
 };
 const witnesses={
  "anchor-a":mk("a","witness-a.audit-verified.org","a".repeat(64)),
  "anchor-b":mk("b","witness-b.audit-verified.net","b".repeat(64))
 };
 for(const role of ["anchor-a","anchor-b"])
  witnesses[role].fingerprint=await sha256(witnesses[role].publicHex);
 const originalUrl="https://audit.audit-verified.org/independent-report.json";
 const manifest={schema:"BRACE/LIVE-WITNESS-ENROLLMENT/v36",retainedTip:"c".repeat(64),
  witnesses,externalAudit:{auditor:"auditor-third-party",auditUrl:originalUrl,
   auditSha:null,independenceReviewed:false}};
 const source={};
 for(const role of ["anchor-a","anchor-b"]){
  const w=witnesses[role];
  source[role]={checkpointUrl:w.checkpointUrl,checkpointSha:w.checkpointSha,
   governanceUrl:w.governanceUrl,governanceSha:w.governanceSha,
   restartUrl:w.restartUrl,restartSha:w.restartSha,
   publicHex:w.publicHex,fingerprint:w.fingerprint};
 }
 const signedText=auditorStatement({auditor:"auditor-third-party",
  retainedTip:manifest.retainedTip,originals:source,challenge:"fresh-auditor-challenge-00001"});
 const signed=await crypto.subtle.sign("Ed25519",signing.privateKey,utf8(signedText));
 const raw=canonical({statement:signedText,signature:hex(signed)});
 manifest.externalAudit.auditSha=pin(originalUrl,raw).sha;
 const fake=(url,opts)=>{
  assert.equal(opts.redirect,"error");
  const data=map.get(url);if(!data)throw Error("missing original");
  return {ok:true,status:200,redirected:false,type:"basic",url,
   headers:{get:()=>null},arrayBuffer:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.length)};
 };
 const run=(over={})=>qualifyAuditorOriginalV38(manifest,{
   auditorRoot,fetchImpl:fake,allowInjectedTransport:true,...over});
 return {manifest,auditorRoot,map,run,fake,originalUrl,source,signing};
}


async function provenanceFixture(){
 const f=await fixture();
 const data=utf8(canonical({auditor:f.manifest.externalAudit.auditor,root:f.auditorRoot}));
 const paths={"source-a":"https://root-a.public-evidence.org/auditor-root.json",
  "source-b":"https://root-b.public-evidence.net/auditor-root.json"};
 const provenance={};
 for(const [role,url] of Object.entries(paths)){
  f.map.set(url,data);
  provenance[role]={url,sha:hash(data),host:new URL(url).hostname};
 }
 const run=(changes={})=>crossCheckAuditorRootV40({
  manifest:f.manifest,provenance,fetchImpl:f.fake,allowInjectedTransport:true,...changes
 });
 return {...f,provenance,run,paths};
}
test("absent source evidence returns HOLD",async()=>{
 const r=await crossCheckAuditorRootV40();
 assert.equal(r.status,"HOLD");assert.equal(r.externalFinality,"HOLD");
});
test("two separate root source hosts agree on exact public root and full signed bundle",async()=>{
 const f=await provenanceFixture(),r=await f.run();
 assert.equal(r.externalRootSources,2);assert.equal(r.originalsVerified,7);
 assert.equal(r.auditorRootSignatureVerified,true);
 assert.equal(r.externalFinality,"HOLD");
});
test("two source signatures do not establish independent administration",async()=>{
 const f=await provenanceFixture(),r=await f.run();
 assert.equal(r.independentlyAdministeredOriginsProven,false);
 assert.equal(r.physicalColdRestartProven,false);
});
test("missing second origin is denied",async()=>{
 const f=await provenanceFixture(),provenance=structuredClone(f.provenance);
 provenance["source-b"].url=provenance["source-a"].url;
 await assert.rejects(f.run({provenance}),BraceHold);
});
test("same hostname for two originals denied",async()=>{
 const f=await provenanceFixture(),provenance=structuredClone(f.provenance);
 provenance["source-b"].host=provenance["source-a"].host;
 await assert.rejects(f.run({provenance}),BraceHold);
});
test("public root original removed is HOLD",async()=>{
 const f=await provenanceFixture();
 f.map.delete(f.paths["source-b"]);
 await assert.rejects(f.run(),BraceHold);
});
test("root SHA mismatch is HOLD",async()=>{
 const f=await provenanceFixture(),provenance=structuredClone(f.provenance);
 provenance["source-a"].sha="f".repeat(64);
 await assert.rejects(f.run({provenance}),BraceHold);
});
test("one source asserts competing auditor key and repins original, HOLD",async()=>{
 const f=await provenanceFixture(),provenance=structuredClone(f.provenance);
 const data=utf8(canonical({auditor:f.manifest.externalAudit.auditor,
  root:{...f.auditorRoot,publicHex:"f".repeat(64)}}));
 f.map.set(f.paths["source-b"],data);
 provenance["source-b"].sha=hash(data);
 await assert.rejects(f.run({provenance}),BraceHold);
});
test("changed root bytes between the two fetches is HOLD",async()=>{
 const f=await provenanceFixture();let n=0;
 const fetchImpl=(url,opts)=>{
  const response=f.fake(url,opts);
  if(url===f.paths["source-a"]&&++n===2){
   const data=utf8("changed");
   return {...response,arrayBuffer:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.length)};
  }return response;
 };
 await assert.rejects(f.run({fetchImpl}),BraceHold);
});
test("transport injection without test opt-in denied",async()=>{
 const f=await provenanceFixture();
 await assert.rejects(f.run({allowInjectedTransport:false}),BraceHold);
});
test("signed auditor original mutation refuses source-consistent root",async()=>{
 const f=await provenanceFixture();
 f.map.set(f.originalUrl,utf8("tampered"));
 await assert.rejects(f.run(),BraceHold);
});
test("wrong witness highwater bound by auditor signature is HOLD",async()=>{
 const f=await provenanceFixture();
 f.manifest.retainedTip="f".repeat(64);
 await assert.rejects(f.run(),BraceHold);
});
