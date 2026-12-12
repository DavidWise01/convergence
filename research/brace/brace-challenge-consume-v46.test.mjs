import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {BraceHold} from "./brace-ledger.mjs";
import {consumeSignedChallengesV46} from "./brace-challenge-consume-v46.mjs";
const H="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64);
function fixture(){
 const dir=mkdtempSync(join(tmpdir(),"brace-v46-"));
 const registryPath=join(dir,"one-use.sqlite");
 const cfg=(a,b)=>({
  trustedStoredTip:H,expectedEpoch:2,expectedRecordCount:1,
  expectedPreviousTip:B,
  signedOriginals:{"source-a":{sha:B},"source-b":{sha:C}},
  signerRoots:{"source-a":{fingerprint:C},"source-b":{fingerprint:D}},
  expectedChallenges:{"source-a":a,"source-b":b}
 });
 const one="external-issuer-A-signed-nonce-00001",two="external-issuer-B-signed-nonce-00001";
 const sourceConfig=cfg(one,two);
 let authorized=true;
 const verifier=async()=>authorized?{
  status:"SIGNED_CROSSHOST_HIGHWATER_VERIFIED_FINALITY_HOLD",
  validIssuerSignatures:2,localRecordsVerified:1,syntheticTestMode:true
 }:{status:"HOLD",externalFinality:"HOLD"};
 const consume=(more={})=>consumeSignedChallengesV46({
  registryPath,expectedRegistryTip:null,sourceConfig,
  verifier,allowInjectedVerifier:true,...more});
 return {dir,registryPath,sourceConfig,cfg,consume,
  disallow:()=>{authorized=false;},
  close:()=>rmSync(dir,{recursive:true,force:true})};
}
async function withFixture(fn){const f=fixture();try{await fn(f);}finally{f.close();}}
test("valid source consumes exactly two challenges and returns pinned registry tip",()=>withFixture(async f=>{
 const r=await f.consume();assert.equal(r.consumedChallenges,2);
 assert.equal(r.registrySequence,1);assert.match(r.registryTip,/^[a-f0-9]{64}$/);
 assert.equal(r.externalFinality,"HOLD");
}));
test("same signed challenges replayed across independent invocation are refused",()=>withFixture(async f=>{
 const first=await f.consume();
 await assert.rejects(f.consume({expectedRegistryTip:first.registryTip}),BraceHold);
}));
test("missing independent pin after first commit refuses rollback",()=>withFixture(async f=>{
 await f.consume();
 await assert.rejects(f.consume({expectedRegistryTip:null}),BraceHold);
}));
test("caller substituted tip cannot admit successor",()=>withFixture(async f=>{
 await f.consume();
 await assert.rejects(f.consume({expectedRegistryTip:"f".repeat(64)}),BraceHold);
}));
test("different challenges admit exactly one next checkpoint",()=>withFixture(async f=>{
 const one=await f.consume();
 const sourceConfig=f.cfg("external-issuer-A-signed-nonce-00002",
  "external-issuer-B-signed-nonce-00002");
 const two=await f.consume({expectedRegistryTip:one.registryTip,sourceConfig});
 assert.equal(two.registrySequence,2);
 assert.equal(two.previousRegistryTip,one.registryTip);
 assert.notEqual(one.registryTip,two.registryTip);
}));
test("reuse of previous source A nonce in source B role is rejected globally",()=>withFixture(async f=>{
 const one=await f.consume();
 const sourceConfig=f.cfg("external-issuer-A-signed-nonce-00002",
  f.sourceConfig.expectedChallenges["source-a"]);
 await assert.rejects(f.consume({expectedRegistryTip:one.registryTip,sourceConfig}),BraceHold);
}));
test("same nonce in both roles refused before upstream call",()=>withFixture(async f=>{
 const sourceConfig=f.cfg("duplicate-challenge-for-both-0001","duplicate-challenge-for-both-0001");
 await assert.rejects(f.consume({sourceConfig}),BraceHold);
}));
test("upstream verifier must report two valid issuer signatures",()=>withFixture(async f=>{
 f.disallow();await assert.rejects(f.consume(),BraceHold);
}));
test("upstream verifier error refused without registry write",()=>withFixture(async f=>{
 await assert.rejects(f.consume({verifier:async()=>{throw Error("bad signature");}}),/bad signature/);
 const first=await f.consume();assert.equal(first.registrySequence,1);
}));
test("source verifier injection requires explicit test-only flag",()=>withFixture(async f=>{
 await assert.rejects(f.consume({allowInjectedVerifier:false}),BraceHold);
}));
test("absent pinned original signer root cannot consume",()=>withFixture(async f=>{
 const sourceConfig=structuredClone(f.sourceConfig);
 sourceConfig.signerRoots["source-b"].fingerprint="wrong";
 await assert.rejects(f.consume({sourceConfig}),BraceHold);
}));
test("fake Python worker is fail-closed, no acknowledgment",()=>withFixture(async f=>{
 await assert.rejects(f.consume({python:"python-missing-v46"}),BraceHold);
}));
test("exact committed replay status never asserts electrical power loss",()=>withFixture(async f=>{
 const r=await f.consume();
 assert.equal(r.independentRegistryHighwaterVerified,false);
 assert.equal(r.physicalPowerLossRecoveryProven,false);
}));
test("missing production source verifier data remains HOLD",()=>withFixture(async f=>{
 await assert.rejects(consumeSignedChallengesV46({
  registryPath:f.registryPath,expectedRegistryTip:null,sourceConfig:f.sourceConfig}),BraceHold);
}));
test("invalid independent registry tip rejected before source signature checks",()=>withFixture(async f=>{
 await assert.rejects(f.consume({expectedRegistryTip:"bad"}),BraceHold);
}));
