import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,existsSync} from "node:fs";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {webcrypto,createHash} from "node:crypto";
import {BraceLedger,BraceHold,canonical} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {verifyTwoOriginRetainedTipV44,retainedTipClaimV44} from "./brace-crosshost-tip-v44.mjs";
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
test("absent externally pinned original returns explicit HOLD",async()=>{
 const r=await verifyTwoOriginRetainedTipV44();
 assert.equal(r.missingExternalEvidence,true);assert.equal(r.externalFinality,"HOLD");
});
test("two HTTPS highwater originals must match read-only local ledger",()=>withFixture(async f=>{
 const r=await f.run();
 assert.equal(r.remoteOriginalsVerified,2);
 assert.equal(r.localRecordsVerified,1);
 assert.equal(r.externalFinality,"HOLD");
}));
test("two matching remote claims cannot prove administrators or physical reboot",()=>withFixture(async f=>{
 const r=await f.run();
 assert.equal(r.independentOperatorsProven,false);
 assert.equal(r.physicalPowerLossProven,false);
 assert.equal(r.signaturesVerified,false);
}));
test("second remote original missing rejected",()=>withFixture(async f=>{
 f.map.delete(f.pinnedOriginals["source-b"].url);
 await assert.rejects(f.run(),BraceHold);
}));
test("tampered remote content rejected",()=>withFixture(async f=>{
 f.map.set(f.pinnedOriginals["source-a"].url,u("tamper"));
 await assert.rejects(f.run(),BraceHold);
}));
test("wrong caller pinned SHA denied",()=>withFixture(async f=>{
 const pinnedOriginals=structuredClone(f.pinnedOriginals);
 pinnedOriginals["source-a"].sha="f".repeat(64);
 await assert.rejects(f.run({pinnedOriginals}),BraceHold);
}));
test("same host is rejected",()=>withFixture(async f=>{
 const pinnedOriginals=structuredClone(f.pinnedOriginals);
 pinnedOriginals["source-b"].host=pinnedOriginals["source-a"].host;
 await assert.rejects(f.run({pinnedOriginals}),BraceHold);
}));
test("untrusted changed retained local tip denied",()=>withFixture(async f=>{
 await assert.rejects(f.run({trustedStoredTip:"f".repeat(64)}),BraceHold);
}));
test("wrong expected epoch rejected",()=>withFixture(async f=>{
 await assert.rejects(f.run({expectedEpoch:3}),BraceHold);
}));
test("changed remote predecessor pin rejected",()=>withFixture(async f=>{
 await assert.rejects(f.run({expectedPreviousTip:"f".repeat(64)}),BraceHold);
}));
test("no injected transport accepted without test opt-in",()=>withFixture(async f=>{
 await assert.rejects(f.run({allowInjectedTransport:false}),BraceHold);
}));
test("remote readback equivocation fails closed",()=>withFixture(async f=>{
 let n=0;
 const url=f.pinnedOriginals["source-a"].url;
 const fetchImpl=(requested,opts)=>{
  const response=f.fake(requested,opts);
  if(requested===url&&++n===2){
   const bytes=u("fork");return {...response,arrayBuffer:async()=>bytes.buffer};
  }return response;
 };
 await assert.rejects(f.run({fetchImpl}),BraceHold);
}));
test("missing SQLite never created by remote-readback verifier",()=>withFixture(async f=>{
 const databasePath=join(f.dir,"missing.sqlite");
 await assert.rejects(f.run({databasePath}),BraceHold);
 assert.equal(existsSync(databasePath),false);
}));
