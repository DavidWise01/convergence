import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {mkdtempSync,writeFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {canonical,BraceHold} from "./brace-ledger.mjs";
import {screenOfflineRecoveryV56} from "./brace-offline-recovery-v56.mjs";
const hash=s=>createHash("sha256").update(s).digest("hex");
const A="a".repeat(64),B="b".repeat(64);
async function fixture(){
 const dir=mkdtempSync(join(tmpdir(),"brace-v56-"));
 const callerPins={registryTip:A,consumptionTip:B,challenge:"fresh-offline-recovery-v56-0001",epoch:5};
 const rootPins={},evidence={},artifactPaths={};
 for(const [role,org,bytes] of [["witness-a","operator-alpha","original-a"],["witness-b","operator-beta","original-b"]]){
  const pair=await webcrypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=Buffer.from(await webcrypto.subtle.exportKey("raw",pair.publicKey)).toString("hex");
  const artifactSha256=hash(bytes),identity=role+"-identity",path=join(dir,role+".bin");
  writeFileSync(path,bytes);artifactPaths[role]=path;
  rootPins[role]={identity,organization:org,publicHex,fingerprint:hash(publicHex),artifactSha256};
  const statement=canonical({domain:"BRACE/OFFLINE-RECOVERY/v56",role,identity,organization:org,
   registryTip:A,consumptionTip:B,challenge:callerPins.challenge,epoch:5,
   artifactSha256,postRestartDigest:artifactSha256,replayResult:"REJECTED"});
  const signature=Buffer.from(await webcrypto.subtle.sign("Ed25519",pair.privateKey,
   new TextEncoder().encode(statement))).toString("hex");
  evidence[role]={statement,signature};
 }
 const config={callerPins,rootPins,evidence,artifactPaths};
 return {dir,config,close:()=>rmSync(dir,{recursive:true,force:true})};
}
async function withFixture(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}
const fail=async cfg=>assert.rejects(screenOfflineRecoveryV56(cfg),BraceHold);
test("missing evidence returns HOLD",async()=>{
 const r=await screenOfflineRecoveryV56();assert.equal(r.externalFinality,"HOLD");
});
test("two valid originals are candidate evidence only",()=>withFixture(async f=>{
 const r=await screenOfflineRecoveryV56(f.config);
 assert.equal(r.verifiedOriginals,2);assert.equal(r.externalFinality,"HOLD");
 assert.equal(r.physicalColdRecoveryProven,false);
}));
test("wrong registry highwater refused",()=>withFixture(async f=>{
 await fail({...f.config,callerPins:{...f.config.callerPins,registryTip:B}});
}));
test("wrong consumed highwater refused",()=>withFixture(async f=>{
 await fail({...f.config,callerPins:{...f.config.callerPins,consumptionTip:A}});
}));
test("stale challenge refused",()=>withFixture(async f=>{
 await fail({...f.config,callerPins:{...f.config.callerPins,challenge:"different-fresh-challenge-v56-0002"}});
}));
test("wrong epoch refused",()=>withFixture(async f=>{
 await fail({...f.config,callerPins:{...f.config.callerPins,epoch:6}});
}));
test("duplicate organization rejected",()=>withFixture(async f=>{
 const roots=structuredClone(f.config.rootPins);
 roots["witness-b"].organization=roots["witness-a"].organization;
 await fail({...f.config,rootPins:roots});
}));
test("duplicate signing key rejected",()=>withFixture(async f=>{
 const roots=structuredClone(f.config.rootPins);
 roots["witness-b"].publicHex=roots["witness-a"].publicHex;
 await fail({...f.config,rootPins:roots});
}));
test("tampered offline original rejected",()=>withFixture(async f=>{
 writeFileSync(f.config.artifactPaths["witness-b"],"mutated");
 await fail(f.config);
}));
test("forged witness signature rejected",()=>withFixture(async f=>{
 const evidence=structuredClone(f.config.evidence);
 evidence["witness-a"].signature="0".repeat(128);
 await fail({...f.config,evidence});
}));
test("changed signed claim rejected",()=>withFixture(async f=>{
 const evidence=structuredClone(f.config.evidence);
 const s=JSON.parse(evidence["witness-b"].statement);s.replayResult="ACCEPTED";
 evidence["witness-b"].statement=canonical(s);
 await fail({...f.config,evidence});
}));
test("missing artifact rejected",()=>withFixture(async f=>{
 const artifactPaths={...f.config.artifactPaths,"witness-a":join(f.dir,"missing")};
 await fail({...f.config,artifactPaths});
}));
test("same artifact path rejected",()=>withFixture(async f=>{
 const artifactPaths={...f.config.artifactPaths,"witness-b":f.config.artifactPaths["witness-a"]};
 await fail({...f.config,artifactPaths});
}));
