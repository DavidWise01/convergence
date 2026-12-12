import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {qualifyAuditorOriginalV38,auditorStatement} from "./brace-auditor-v38.mjs";
import {verifySignedWitnessBundleV39} from "./brace-signed-bundle-v39.mjs";
import {crossCheckAuditorRootV40} from "./brace-dual-root-v40.mjs";
import {verifyAuditorSuccessionV41,auditorSuccessionStatement} from "./brace-auditor-succession-v41.mjs";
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

async function successionFixture(){
 const f=await provenanceFixture();
 const previousCheckpoint="d".repeat(64),expectedEpoch=2,successors={};
 for(const role of ["source-a","source-b"]){
  const stmt=auditorSuccessionStatement({
   auditor:f.manifest.externalAudit.auditor,retainedTip:f.manifest.retainedTip,
   previousCheckpoint,epoch:2,
   nonce:"v41-successor-"+role+"-nonce-000001",
   sourceAuditSha:f.manifest.externalAudit.auditSha});
  const signature=await crypto.subtle.sign("Ed25519",f.signing.privateKey,utf8(stmt));
  const raw=canonical({statement:stmt,signature:hex(signature)});
  const url="https://"+f.provenance[role].host+"/succession/"+role+".json";
  f.map.set(url,utf8(raw));
  successors[role]={url,host:f.provenance[role].host,sha:hash(utf8(raw))};
 }
 const run=(over={})=>verifyAuditorSuccessionV41({
  manifest:f.manifest,provenance:f.provenance,successors,
  previousCheckpoint,expectedEpoch,fetchImpl:f.fake,allowInjectedTransport:true,...over});
 return {...f,successors,previousCheckpoint,expectedEpoch,run};
}
test("missing external successor returns HOLD",async()=>{
 const r=await verifyAuditorSuccessionV41();
 assert.equal(r.missingSuccessionEvidence,true);assert.equal(r.externalFinality,"HOLD");
});
test("two signed successors authenticate pinned predecessor, auditor root, epoch",async()=>{
 const f=await successionFixture(),r=await f.run();
 assert.equal(r.signedSuccessorOriginals,2);assert.equal(r.epoch,2);
 assert.equal(r.predecessorVerified,true);assert.equal(r.externalFinality,"HOLD");
});
test("signed successors cannot prove independent retention",async()=>{
 const r=await (await successionFixture()).run();
 assert.equal(r.independentlyRetainedAuditorHighwaterProven,false);
 assert.equal(r.independentlyOperatedOriginsProven,false);
});
test("unknown predecessor is HOLD",async()=>{
 const f=await successionFixture();
 await assert.rejects(f.run({previousCheckpoint:"f".repeat(64)}),BraceHold);
});
test("unknown epoch is HOLD",async()=>{
 const f=await successionFixture();
 await assert.rejects(f.run({expectedEpoch:3}),BraceHold);
});
test("missing second original is HOLD",async()=>{
 const f=await successionFixture();
 f.map.delete(f.successors["source-b"].url);
 await assert.rejects(f.run(),BraceHold);
});
test("mutated original with unchanged pin is HOLD",async()=>{
 const f=await successionFixture();
 f.map.set(f.successors["source-a"].url,utf8("tampered"));
 await assert.rejects(f.run(),BraceHold);
});
test("repinned forged signature is HOLD",async()=>{
 const f=await successionFixture(),successors=structuredClone(f.successors);
 const url=successors["source-b"].url,env=JSON.parse(new TextDecoder().decode(f.map.get(url)));
 env.signature="0".repeat(128);const data=utf8(canonical(env));
 f.map.set(url,data);successors["source-b"].sha=hash(data);
 await assert.rejects(f.run({successors}),BraceHold);
});
test("competing source root prevented by upstream v40",async()=>{
 const f=await successionFixture(),provenance=structuredClone(f.provenance);
 provenance["source-b"].sha="f".repeat(64);
 await assert.rejects(f.run({provenance}),BraceHold);
});
test("duplicate signed nonce across source roles rejected",async()=>{
 const f=await successionFixture(),successors=structuredClone(f.successors);
 const url=successors["source-b"].url,env=JSON.parse(new TextDecoder().decode(f.map.get(url)));
 const stmt=JSON.parse(env.statement);
 stmt.nonce="v41-successor-source-a-nonce-000001";
 const signed=auditorSuccessionStatement(stmt);
 const signature=await crypto.subtle.sign("Ed25519",f.signing.privateKey,utf8(signed));
 const data=utf8(canonical({statement:signed,signature:hex(signature)}));
 f.map.set(url,data);successors["source-b"].sha=hash(data);
 await assert.rejects(f.run({successors}),BraceHold);
});
test("changed witness source causes HOLD before successor promotion",async()=>{
 const f=await successionFixture();const url=f.manifest.witnesses["anchor-a"].checkpointUrl;
 f.map.set(url,utf8("changed"));
 await assert.rejects(f.run(),BraceHold);
});
test("injected transport must be explicitly opted in",async()=>{
 const f=await successionFixture();
 await assert.rejects(f.run({allowInjectedTransport:false}),BraceHold);
});
