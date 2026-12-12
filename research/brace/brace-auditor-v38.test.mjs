import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {qualifyAuditorOriginalV38,auditorStatement} from "./brace-auditor-v38.mjs";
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
test("pinned Ed25519 auditor signature covers exact six source originals",async()=>{
 const f=await fixture(),r=await f.run();
 assert.equal(r.originalsVerified,7);assert.equal(r.auditSignatureValid,true);
 assert.equal(r.signedWitnessOriginalsBound,6);assert.equal(r.externalFinality,"HOLD");
});
test("signature and digest success cannot claim independent control",async()=>{
 const r=await (await fixture()).run();
 assert.equal(r.independentAdministratorControlProven,false);
 assert.equal(r.physicalColdRestartProven,false);
});
test("auditor root missing is HOLD",async()=>{
 const f=await fixture();
 await assert.rejects(f.run({auditorRoot:null}),BraceHold);
});
test("auditor public key substituted is HOLD",async()=>{
 const f=await fixture();
 const auditorRoot={...f.auditorRoot,publicHex:"f".repeat(64)};
 await assert.rejects(f.run({auditorRoot}),BraceHold);
});
test("auditor signature forged despite matching repinned digest is HOLD",async()=>{
 const f=await fixture(),raw=JSON.parse(new TextDecoder().decode(f.map.get(f.originalUrl)));
 raw.signature="0".repeat(128);
 const bytes=utf8(canonical(raw));f.map.set(f.originalUrl,bytes);
 f.manifest.externalAudit.auditSha=hash(bytes);
 await assert.rejects(f.run(),BraceHold);
});
test("auditor content modified with unchanged pin is HOLD",async()=>{
 const f=await fixture();f.map.set(f.originalUrl,utf8("bad"));
 await assert.rejects(f.run(),BraceHold);
});
test("auditor signed manifest different from caller pin is HOLD",async()=>{
 const f=await fixture();
 f.manifest.witnesses["anchor-a"].checkpointSha="f".repeat(64);
 await assert.rejects(f.run(),BraceHold);
});
test("changed checkpoint readback is HOLD",async()=>{
 const f=await fixture();const url=f.manifest.witnesses["anchor-b"].checkpointUrl;
 f.map.set(url,utf8("tamper"));await assert.rejects(f.run(),BraceHold);
});
test("missing audit original is HOLD",async()=>{
 const f=await fixture();f.map.delete(f.originalUrl);
 await assert.rejects(f.run(),BraceHold);
});
test("transport injection without explicit test flag denied",async()=>{
 const f=await fixture();
 await assert.rejects(qualifyAuditorOriginalV38(f.manifest,{
  auditorRoot:f.auditorRoot,fetchImpl:f.fake}),BraceHold);
});
test("independent witness operator labels cannot be duplicated",async()=>{
 const f=await fixture();
 f.manifest.witnesses["anchor-b"].operator=f.manifest.witnesses["anchor-a"].operator;
 await assert.rejects(f.run(),BraceHold);
});
test("misleading auditor root fingerprint denied",async()=>{
 const f=await fixture(),auditorRoot={...f.auditorRoot,fingerprint:"0".repeat(64)};
 await assert.rejects(f.run({auditorRoot}),BraceHold);
});
test("readback redirect denied",async()=>{
 const f=await fixture(),fake=(url,opts)=>({...f.fake(url,opts),redirected:true});
 await assert.rejects(f.run({fetchImpl:fake}),BraceHold);
});
