import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,existsSync} from "node:fs";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {webcrypto,createHash} from "node:crypto";
import {BraceLedger,BraceHold,canonical} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {verifyTwoOriginRetainedTipV44,retainedTipClaimV44} from "./brace-crosshost-tip-v44.mjs";
import {verifySignedRetainedOriginsV45,signedRetentionStatementV45} from "./brace-signed-crosshost-v45.mjs";
globalThis.crypto??=webcrypto;
const sha=b=>createHash("sha256").update(b).digest("hex");
const u=s=>new TextEncoder().encode(s);
async function fixture(){
 const dir=mkdtempSync(join(tmpdir(),"brace-v44-")),databasePath=join(dir,"auditor.sqlite");
 const ledger=new BraceLedger();
 const record=await ledger.append({kind:"observe",note:canonical({
  epoch:2,previousCheckpoint:"b".repeat(64),retainedTip:"a".repeat(64),
  sourceASha:"c".repeat(64),sourceBSha:"d".repeat(64)})});
 const pre=sqliteCommand(databasePath,{op:"read"});
 assert.equal(sqliteCommand(databasePath,{op:"cas",version:pre.version,snapshot:ledger.snapshot()}).won,true);
 const expectedPreviousTip="b".repeat(64);
 const pinnedOriginals={},map=new Map();
 for(const role of ["source-a","source-b"]){
  const host=role==="source-a"?"retention-a.verified-claims.org":"retention-b.verified-claims.net";
  const issuer="issuer-"+role.replace("source-","");
  const url="https://"+host+"/highwater/current.json";
  const raw=retainedTipClaimV44({issuer,tip:record.hash,epoch:2,recordCount:1,
   previousTip:expectedPreviousTip});
  const bytes=u(raw);map.set(url,bytes);
  pinnedOriginals[role]={issuer,host,url,sha:sha(bytes)};
 }
 const fake=(url,options)=>{
  assert.equal(options.redirect,"error");
  const bytes=map.get(url);
  if(!bytes)throw Error("absent original");
  return {ok:true,status:200,url,redirected:false,type:"basic",
   headers:{get:()=>null},
   arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)};
 };
 const options={databasePath,trustedStoredTip:record.hash,expectedEpoch:2,
  expectedRecordCount:1,expectedPreviousTip,pinnedOriginals,
  fetchImpl:fake,allowInjectedTransport:true};
 const run=(more={})=>verifyTwoOriginRetainedTipV44({...options,...more});
 return {dir,databasePath,record,pinnedOriginals,map,fake,run,
  close:()=>rmSync(dir,{recursive:true,force:true})};
}
async function withFixture(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}

async function signedFixture(){
 const f=await fixture();
 const signerRoots={},signingKeys={},signedOriginals={},expectedChallenges={};
 for(const role of ["source-a","source-b"]){
  const key=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  signingKeys[role]=key;
  const publicHex=Buffer.from(await crypto.subtle.exportKey("raw",key.publicKey)).toString("hex");
  signerRoots[role]={publicHex,fingerprint:sha(publicHex)};
  const original=f.pinnedOriginals[role];
  const challenge="external-v45-"+role+"-challenge-00001";
  expectedChallenges[role]=challenge;
  const statement=signedRetentionStatementV45({
   role,issuer:original.issuer,originalUrl:original.url,originalSha:original.sha,
   tip:f.record.hash,epoch:2,recordCount:1,previousTip:"b".repeat(64),challenge
  });
  const signed=await crypto.subtle.sign("Ed25519",key.privateKey,u(statement));
  const data=u(canonical({statement,signature:Buffer.from(signed).toString("hex")}));
  const url="https://"+original.host+"/signed/retention-"+role+".json";
  f.map.set(url,data);
  signedOriginals[role]={url,host:original.host,sha:sha(data)};
 }
 const config={databasePath:f.databasePath,trustedStoredTip:f.record.hash,
  expectedEpoch:2,expectedRecordCount:1,expectedPreviousTip:"b".repeat(64),
  pinnedOriginals:f.pinnedOriginals,signerRoots,signedOriginals,expectedChallenges,
  fetchImpl:f.fake,allowInjectedTransport:true};
 const run=(changes={})=>verifySignedRetainedOriginsV45({...config,...changes});
 return {...f,signerRoots,signingKeys,signedOriginals,expectedChallenges,config,run};
}
async function withSigned(fn){const f=await signedFixture();try{await fn(f);}finally{f.close();}}
test("missing original signed evidence stays HOLD",async()=>{
 const r=await verifySignedRetainedOriginsV45();
 assert.equal(r.missingExternalSignedEvidence,true);assert.equal(r.externalFinality,"HOLD");
});
test("two signatures bind v44 pins, immutable local SQLite tip and challenges",()=>withSigned(async f=>{
 const r=await f.run();
 assert.equal(r.validIssuerSignatures,2);
 assert.equal(r.originalHighwaterClaimsVerified,2);
 assert.equal(r.localRecordsVerified,1);
 assert.equal(r.externalFinality,"HOLD");
}));
test("signed success explicitly refuses independent-control proof",()=>withSigned(async f=>{
 const r=await f.run();
 assert.equal(r.independentlyControlledSignersProven,false);
 assert.equal(r.physicalColdRecoveryProven,false);
 assert.match(r.replayProtection,/NO_DURABLE_CONSUMPTION/);
}));
test("one issuer root fingerprint substitution rejected",()=>withSigned(async f=>{
 const signerRoots=structuredClone(f.signerRoots);
 signerRoots["source-b"].fingerprint="f".repeat(64);
 await assert.rejects(f.run({signerRoots}),BraceHold);
}));
test("same Ed25519 public root at both origins rejected",()=>withSigned(async f=>{
 const signerRoots=structuredClone(f.signerRoots);
 signerRoots["source-b"]={...signerRoots["source-a"]};
 await assert.rejects(f.run({signerRoots}),BraceHold);
}));
test("changed signed original bytes rejected",()=>withSigned(async f=>{
 f.map.set(f.signedOriginals["source-a"].url,u("changed"));
 await assert.rejects(f.run(),BraceHold);
}));
test("forged signed envelope with caller-repinned SHA rejected",()=>withSigned(async f=>{
 const signedOriginals=structuredClone(f.signedOriginals),url=signedOriginals["source-b"].url;
 const env=JSON.parse(new TextDecoder().decode(f.map.get(url)));
 env.signature="0".repeat(128);
 const bytes=u(canonical(env));f.map.set(url,bytes);
 signedOriginals["source-b"].sha=sha(bytes);
 await assert.rejects(f.run({signedOriginals}),BraceHold);
}));
test("source-a challenge changed after issuance rejected",()=>withSigned(async f=>{
 const expectedChallenges={...f.expectedChallenges,"source-a":"fresh-caller-challenge-different"};
 await assert.rejects(f.run({expectedChallenges}),BraceHold);
}));
test("duplicate caller challenge rejected",()=>withSigned(async f=>{
 const expectedChallenges={...f.expectedChallenges,"source-b":f.expectedChallenges["source-a"]};
 await assert.rejects(f.run({expectedChallenges}),BraceHold);
}));
test("underlying v44 highwater SHA tampering rejected before signature",()=>withSigned(async f=>{
 f.map.set(f.pinnedOriginals["source-b"].url,u("changed"));
 await assert.rejects(f.run(),BraceHold);
}));
test("local retained SQLite tip substitution rejected",()=>withSigned(async f=>{
 await assert.rejects(f.run({trustedStoredTip:"f".repeat(64)}),BraceHold);
}));
test("caller changing upstream predecessor rejected",()=>withSigned(async f=>{
 await assert.rejects(f.run({expectedPreviousTip:"f".repeat(64)}),BraceHold);
}));
test("missing one signed source original rejected",()=>withSigned(async f=>{
 f.map.delete(f.signedOriginals["source-b"].url);
 await assert.rejects(f.run(),BraceHold);
}));
test("test fetch adapter refused in production mode",()=>withSigned(async f=>{
 await assert.rejects(f.run({allowInjectedTransport:false}),BraceHold);
}));
test("same signed URL cannot be reused by both issuers",()=>withSigned(async f=>{
 const signedOriginals=structuredClone(f.signedOriginals);
 signedOriginals["source-b"].url=signedOriginals["source-a"].url;
 await assert.rejects(f.run({signedOriginals}),BraceHold);
}));
