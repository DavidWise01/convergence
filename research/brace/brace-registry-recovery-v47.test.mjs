import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,existsSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {spawnSync} from "node:child_process";
import {BraceHold} from "./brace-ledger.mjs";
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
test("new process read-only recovery verifies consumed v46 registry",()=>withFixture(async f=>{
 const r=await f.read();
 assert.equal(r.recordCount,1);assert.equal(r.challengesConsumed,2);
 assert.equal(r.registryTip,f.first.registryTip);assert.equal(r.externalFinality,"HOLD");
}));
test("exact out-of-band tip must be supplied",()=>withFixture(async f=>{
 await assert.rejects(f.read({expectedRegistryTip:null}),BraceHold);
}));
test("wrong independent registry tip must be refused",()=>withFixture(async f=>{
 await assert.rejects(f.read({expectedRegistryTip:"f".repeat(64)}),BraceHold);
}));
test("caller count cannot be forged",()=>withFixture(async f=>{
 await assert.rejects(f.read({expectedRecordCount:2}),BraceHold);
}));
test("missing SQLite registry is never created",()=>withFixture(async f=>{
 const registryPath=join(f.dir,"missing.sqlite");
 await assert.rejects(f.read({registryPath}),BraceHold);
 assert.equal(existsSync(registryPath),false);
}));
test("non-SQLite path refused",()=>withFixture(async f=>{
 await assert.rejects(f.read({registryPath:join(f.dir,"untrusted.txt")}),BraceHold);
}));
test("unavailable independent Python reader fails closed",()=>withFixture(async f=>{
 await assert.rejects(f.read({python:"missing-python-v47"}),BraceHold);
}));
test("second session append survives fresh-process readback",()=>withFixture(async f=>{
 const next=await consumeSignedChallengesV46({registryPath:f.registryPath,
  expectedRegistryTip:f.first.registryTip,
  sourceConfig:f.src("source-a-second-consumed-0002","source-b-second-consumed-0002"),
  verifier:f.verifier,allowInjectedVerifier:true});
 const r=await f.read({expectedRegistryTip:next.registryTip,expectedRecordCount:2});
 assert.equal(r.challengesConsumed,4);
 assert.equal(r.recordCount,2);
}));
test("stale caller tip refused after subsequent admission",()=>withFixture(async f=>{
 await consumeSignedChallengesV46({registryPath:f.registryPath,
  expectedRegistryTip:f.first.registryTip,
  sourceConfig:f.src("source-a-second-consumed-0002","source-b-second-consumed-0002"),
  verifier:f.verifier,allowInjectedVerifier:true});
 await assert.rejects(f.read(),BraceHold);
}));
test("tampered historical receipt detected by fresh reader",()=>withFixture(async f=>{
 const py="import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);c.execute(\"UPDATE consumed SET source_digest=? WHERE seq=1\",(\"f\"*64,));c.commit();c.close()";
 const p=spawnSync("python3",["-c",py,f.registryPath],{encoding:"utf8"});
 assert.equal(p.status,0);
 await assert.rejects(f.read(),BraceHold);
}));
test("deleted historical checkpoint refused against retained tip",()=>withFixture(async f=>{
 const py="import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);c.execute(\"DELETE FROM consumed WHERE seq=1\");c.commit();c.close()";
 const p=spawnSync("python3",["-c",py,f.registryPath],{encoding:"utf8"});
 assert.equal(p.status,0);
 await assert.rejects(f.read(),BraceHold);
}));
test("read-only recovery never promotes independent physical finality",()=>withFixture(async f=>{
 const r=await f.read();
 assert.equal(r.crossHostRecoveryProven,false);
 assert.equal(r.independentCustodyProven,false);
 assert.equal(r.physicalPowerLossRecoveryProven,false);
 assert.equal(r.externalOriginalsReverified,false);
}));
