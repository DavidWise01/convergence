import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,existsSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {spawnSync} from "node:child_process";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {createHash,webcrypto} from "node:crypto";
import {verifyExternallySignedRegistryV48,retainedRegistryStatementV48} from "./brace-signed-registry-v48.mjs";
globalThis.crypto??=webcrypto;
import {consumeSignedChallengesV46} from "./brace-challenge-consume-v46.mjs";
import {readbackConsumedRegistryV47} from "./brace-registry-recovery-v47.mjs";
const H="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64);
async function fixture(){
 const dir=mkdtempSync(join(tmpdir(),"brace-v47-"));
 const registryPath=join(dir,"consumed.sqlite");
 const src=(a,b)=>({trustedStoredTip:H,expectedEpoch:2,expectedRecordCount:1,
  expectedPreviousTip:B,
  signedOriginals:{"source-a":{sha:B},"source-b":{sha:C}},
  signerRoots:{"source-a":{fingerprint:C},"source-b":{fingerprint:D}},
  expectedChallenges:{"source-a":a,"source-b":b}});
 const verifier=async()=>({status:"SIGNED_CROSSHOST_HIGHWATER_VERIFIED_FINALITY_HOLD",
  validIssuerSignatures:2,localRecordsVerified:1,syntheticTestMode:true});
 const first=await consumeSignedChallengesV46({registryPath,expectedRegistryTip:null,
  sourceConfig:src("source-a-first-consumed-0001","source-b-first-consumed-0001"),
  verifier,allowInjectedVerifier:true});
 const read=(over={})=>readbackConsumedRegistryV47({registryPath,
  expectedRegistryTip:first.registryTip,expectedRecordCount:1,...over});
 return {dir,registryPath,first,src,verifier,read,
  close:()=>rmSync(dir,{recursive:true,force:true})};
}
async function withFixture(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}

const hash=b=>createHash("sha256").update(b).digest("hex"),utf8=x=>new TextEncoder().encode(x);
async function signedFixture(){
 const f=await fixture(), map=new Map(),pinnedCheckpoints={},signerRoots={},expectedChallenges={};
 const signing={};
 for(const role of ["source-a","source-b"]){
  const key=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  signing[role]=key;
  const publicHex=Buffer.from(await crypto.subtle.exportKey("raw",key.publicKey)).toString("hex");
  signerRoots[role]={publicHex,fingerprint:hash(publicHex)};
  const host=role==="source-a"?"registry-a.verified-pins.org":"registry-b.verified-pins.net";
  const issuer=role==="source-a"?"operator-alpha":"operator-beta";
  const nonce="externally-pinned-v48-"+role+"-nonce-0001";
  expectedChallenges[role]=nonce;
  const statement=retainedRegistryStatementV48({role,issuer,registryTip:f.first.registryTip,
   recordCount:1,previousTip:null,challenge:nonce});
  const signature=Buffer.from(await crypto.subtle.sign("Ed25519",key.privateKey,utf8(statement))).toString("hex");
  const data=utf8(canonical({statement,signature}));
  const url="https://"+host+"/checkpoint/v48.json";
  map.set(url,data);pinnedCheckpoints[role]={url,host,issuer,sha:hash(data)};
 }
 const fetchImpl=(url,opts)=>{
  assert.equal(opts.redirect,"error");
  const data=map.get(url);if(!data)throw Error("missing original");
  return {ok:true,status:200,url,redirected:false,type:"basic",
   headers:{get:()=>null},arrayBuffer:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.length)};
 };
 const config={registryPath:f.registryPath,expectedRegistryTip:f.first.registryTip,
  expectedRecordCount:1,expectedPreviousTip:null,
  pinnedCheckpoints,signerRoots,expectedChallenges,fetchImpl,allowInjectedTransport:true};
 const run=(over={})=>verifyExternallySignedRegistryV48({...config,...over});
 return {...f,map,signing,config,fetchImpl,pinnedCheckpoints,signerRoots,expectedChallenges,run};
}
async function withSigned(fn){const f=await signedFixture();try{await fn(f);}finally{f.close();}}
test("absent external checkpoints returns HOLD",async()=>{
 const r=await verifyExternallySignedRegistryV48();
 assert.equal(r.missingExternallyPinnedCheckpoints,true);
 assert.equal(r.externalFinality,"HOLD");
});
test("two signed originals and read-only retained registry tip agree",()=>withSigned(async f=>{
 const r=await f.run();
 assert.equal(r.signedCheckpointsVerified,2);
 assert.equal(r.localRegistryRecordsVerified,1);
 assert.equal(r.externalFinality,"HOLD");
}));
test("signed sources never certify physically independent administration",()=>withSigned(async f=>{
 const r=await f.run();
 assert.equal(r.independentSourceAdministrationProven,false);
 assert.equal(r.genuineOffhostRetentionProven,false);
 assert.equal(r.physicalColdRestartProven,false);
}));
test("wrong local caller highwater refused",()=>withSigned(async f=>{
 await assert.rejects(f.run({expectedRegistryTip:"f".repeat(64)}),BraceHold);
}));
test("wrong local caller record count refused",()=>withSigned(async f=>{
 await assert.rejects(f.run({expectedRecordCount:2}),BraceHold);
}));
test("source A original changed without repin refused",()=>withSigned(async f=>{
 f.map.set(f.pinnedCheckpoints["source-a"].url,utf8("tamper"));
 await assert.rejects(f.run(),BraceHold);
}));
test("forged signature with repinned original refused",()=>withSigned(async f=>{
 const pinnedCheckpoints=structuredClone(f.pinnedCheckpoints);
 const url=pinnedCheckpoints["source-b"].url,env=JSON.parse(new TextDecoder().decode(f.map.get(url)));
 env.signature="0".repeat(128);
 const data=utf8(canonical(env));f.map.set(url,data);pinnedCheckpoints["source-b"].sha=hash(data);
 await assert.rejects(f.run({pinnedCheckpoints}),BraceHold);
}));
test("swapped root signing key refused",()=>withSigned(async f=>{
 const signerRoots=structuredClone(f.signerRoots);
 signerRoots["source-b"].publicHex="f".repeat(64);
 await assert.rejects(f.run({signerRoots}),BraceHold);
}));
test("duplicate signer root across source roles refused",()=>withSigned(async f=>{
 const signerRoots=structuredClone(f.signerRoots);
 signerRoots["source-b"]={...signerRoots["source-a"]};
 await assert.rejects(f.run({signerRoots}),BraceHold);
}));
test("duplicate challenge across source roles refused",()=>withSigned(async f=>{
 const expectedChallenges={...f.expectedChallenges,"source-b":f.expectedChallenges["source-a"]};
 await assert.rejects(f.run({expectedChallenges}),BraceHold);
}));
test("caller challenge changed after signing refused",()=>withSigned(async f=>{
 const expectedChallenges={...f.expectedChallenges,"source-a":"replaced-external-challenge-0001"};
 await assert.rejects(f.run({expectedChallenges}),BraceHold);
}));
test("caller substituted predecessor refused",()=>withSigned(async f=>{
 await assert.rejects(f.run({expectedPreviousTip:"a".repeat(64)}),BraceHold);
}));
test("duplicate hostnames refused",()=>withSigned(async f=>{
 const pinnedCheckpoints=structuredClone(f.pinnedCheckpoints);
 pinnedCheckpoints["source-b"].host=pinnedCheckpoints["source-a"].host;
 await assert.rejects(f.run({pinnedCheckpoints}),BraceHold);
}));
test("native verifier forbids injected test fetch",()=>withSigned(async f=>{
 await assert.rejects(f.run({allowInjectedTransport:false}),BraceHold);
}));
test("missing signed source original refused",()=>withSigned(async f=>{
 f.map.delete(f.pinnedCheckpoints["source-b"].url);
 await assert.rejects(f.run(),BraceHold);
}));
test("missing local registry refused without creating a file",()=>withSigned(async f=>{
 const registryPath=join(f.dir,"missing.sqlite");
 await assert.rejects(f.run({registryPath}),BraceHold);
 assert.equal(existsSync(registryPath),false);
}));
