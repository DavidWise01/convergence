import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {qualifyAuditorOriginalV38,auditorStatement} from "./brace-auditor-v38.mjs";
import {verifySignedWitnessBundleV39} from "./brace-signed-bundle-v39.mjs";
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

test("missing both input artifacts emits explicit HOLD without network",async()=>{
 const s=await verifySignedWitnessBundleV39();
 assert.equal(s.status,"HOLD");assert.equal(s.missingManifest,true);
 assert.equal(s.missingAuditorRoot,true);assert.equal(s.externalFinality,"HOLD");
});
test("missing auditor pin returns HOLD even with manifest",async()=>{
 const f=await fixture(),s=await verifySignedWitnessBundleV39({manifest:f.manifest});
 assert.equal(s.missingAuditorRoot,true);
});
test("missing manifest returns HOLD even with pinned public auditor key",async()=>{
 const f=await fixture(),s=await verifySignedWitnessBundleV39({auditorRoot:f.auditorRoot});
 assert.equal(s.missingManifest,true);
});
test("fully signed seven-original bundle passes with synthetic transport, not independent custody",async()=>{
 const f=await fixture();
 const s=await verifySignedWitnessBundleV39({manifest:f.manifest,auditorRoot:f.auditorRoot,
  fetchImpl:f.fake,allowInjectedTransport:true});
 assert.equal(s.originalsVerified,7);
 assert.equal(s.auditorSignatureVerified,true);
 assert.equal(s.syntheticTestMode,true);
 assert.equal(s.externalFinality,"HOLD");
 assert.equal(s.independentAdministrationVerified,false);
});
test("unapproved transport injection is denied",async()=>{
 const f=await fixture();
 await assert.rejects(verifySignedWitnessBundleV39({
  manifest:f.manifest,auditorRoot:f.auditorRoot,fetchImpl:f.fake}),BraceHold);
});
test("corrupted auditor source original is denied",async()=>{
 const f=await fixture();
 f.map.set(f.originalUrl,utf8("corrupted"));
 await assert.rejects(verifySignedWitnessBundleV39({
  manifest:f.manifest,auditorRoot:f.auditorRoot,fetchImpl:f.fake,
  allowInjectedTransport:true}),BraceHold);
});
test("mismatched auditor key is denied",async()=>{
 const f=await fixture(),auditorRoot={...f.auditorRoot,publicHex:"e".repeat(64)};
 await assert.rejects(verifySignedWitnessBundleV39({
  manifest:f.manifest,auditorRoot,fetchImpl:f.fake,allowInjectedTransport:true}),BraceHold);
});
test("unexpected extra public auditor pin field is denied",async()=>{
 const f=await fixture();
 await assert.rejects(verifySignedWitnessBundleV39({
  manifest:f.manifest,auditorRoot:{...f.auditorRoot,privateHex:"0".repeat(64)},
  fetchImpl:f.fake,allowInjectedTransport:true}),BraceHold);
});
test("witness source byte mutation is denied",async()=>{
 const f=await fixture(),p=f.manifest.witnesses["anchor-a"].restartUrl;
 f.map.set(p,utf8("changed"));
 await assert.rejects(verifySignedWitnessBundleV39({
  manifest:f.manifest,auditorRoot:f.auditorRoot,fetchImpl:f.fake,
  allowInjectedTransport:true}),BraceHold);
});
test("explicit signed validation never asserts physical reboot",async()=>{
 const f=await fixture(),s=await verifySignedWitnessBundleV39({
  manifest:f.manifest,auditorRoot:f.auditorRoot,
  fetchImpl:f.fake,allowInjectedTransport:true});
 assert.equal(s.physicalRestartVerified,false);
 assert.equal(s.externalFinality,"HOLD");
});
