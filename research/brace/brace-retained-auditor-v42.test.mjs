import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {RetainedAuditorHighwaterV42} from "./brace-retained-auditor-v42.mjs";
globalThis.crypto??=webcrypto;
const H="a".repeat(64),B="b".repeat(64),C="c".repeat(64);
function fixture(){
 const dir=mkdtempSync(join(tmpdir(),"brace-v42-")),databasePath=join(dir,"retained-auditor.sqlite");
 const sourceArgs={manifest:{retainedTip:H},previousCheckpoint:B,expectedEpoch:2,
  successors:{"source-a":{sha:B},"source-b":{sha:C}}};
 let admitted=true;
 const sourceVerifier=async()=>admitted?{
  status:"SIGNED_AUDITOR_SUCCESSION_VERIFIED_FINALITY_HOLD",
  predecessorVerified:true,signedSuccessorOriginals:2,syntheticTestMode:true
 }:{status:"HOLD",externalFinality:"HOLD"};
 const make=(more={})=>new RetainedAuditorHighwaterV42({
  databasePath,trustedStoredTip:null,sourceArgs,sourceVerifier,allowInjectedVerifier:true,...more});
 return {dir,databasePath,sourceArgs,sourceVerifier,make,
  denySource:()=>{admitted=false;},close:()=>rmSync(dir,{recursive:true,force:true})};
}
async function run(fn){const f=fixture();try{await fn(f);}finally{f.close();}}
test("first source-verified v41 successor is committed to SQLite CAS",()=>run(async f=>{
 const r=await f.make().consume();
 assert.equal(r.epoch,2);assert.equal(r.syntheticSourceMode,true);
 assert.equal(r.externalFinality,"HOLD");
 const db=sqliteCommand(f.databasePath,{op:"read"});
 assert.equal(db.version,1);assert.equal(db.snapshot.trustedTip,r.retainedReceiptHash);
}));
test("fresh process-like verifier reopens exact caller-pinned highwater",()=>run(async f=>{
 const first=await f.make().consume();
 const reopened=await f.make({trustedStoredTip:first.retainedReceiptHash}).reopen();
 assert.equal(reopened.ledger.records.length,1);
 assert.equal(reopened.ledger.trustedTip,first.retainedReceiptHash);
}));
test("un-pinned reopen is refused once records exist",()=>run(async f=>{
 await f.make().consume();
 await assert.rejects(f.make().reopen(),BraceHold);
}));
test("wrong independent stored tip is refused",()=>run(async f=>{
 await f.make().consume();
 await assert.rejects(f.make({trustedStoredTip:"f".repeat(64)}).reopen(),BraceHold);
}));
test("replayed successor after reopen is denied",()=>run(async f=>{
 const first=await f.make().consume();
 await assert.rejects(f.make({trustedStoredTip:first.retainedReceiptHash}).consume(),BraceHold);
}));
test("stale epoch is denied before durable mutation",()=>run(async f=>{
 const sourceArgs={...f.sourceArgs,expectedEpoch:3};
 await assert.rejects(f.make({sourceArgs}).consume(),BraceHold);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).version,0);
}));
test("unqualified upstream v41 causes HOLD without commit",()=>run(async f=>{
 f.denySource();
 await assert.rejects(f.make().consume(),BraceHold);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).version,0);
}));
test("source verifier throwing causes HOLD without commit",()=>run(async f=>{
 await assert.rejects(f.make({sourceVerifier:async()=>{throw Error("signature rejected");}}).consume(),BraceHold);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).version,0);
}));
test("corrupted original ledger receipt is rejected on reopen",()=>run(async f=>{
 const first=await f.make().consume();
 const snap=sqliteCommand(f.databasePath,{op:"read"});
 snap.snapshot.records[0].note="changed";
 assert.equal(sqliteCommand(f.databasePath,{op:"cas",version:snap.version,snapshot:snap.snapshot}).won,true);
 await assert.rejects(f.make({trustedStoredTip:first.retainedReceiptHash}).reopen(),BraceHold);
}));
test("a competing external CAS version cannot acknowledge stale version",()=>run(async f=>{
 const s=sqliteCommand(f.databasePath,{op:"read"});
 const first=await f.make().consume();
 const won=sqliteCommand(f.databasePath,{op:"cas",version:s.version,snapshot:s.snapshot});
 assert.equal(won.won,false);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).snapshot.trustedTip,first.retainedReceiptHash);
}));
test("second epoch requires prior receipt hash as predecessor",()=>run(async f=>{
 const first=await f.make().consume();
 const sourceArgs={...f.sourceArgs,expectedEpoch:3,previousCheckpoint:B};
 await assert.rejects(f.make({trustedStoredTip:first.retainedReceiptHash,sourceArgs}).consume(),BraceHold);
}));
test("valid next epoch extends existing receipt chain without replacing history",()=>run(async f=>{
 const first=await f.make().consume();
 const sourceArgs={...f.sourceArgs,expectedEpoch:3,previousCheckpoint:first.retainedReceiptHash,
  successors:{"source-a":{sha:"d".repeat(64)},"source-b":{sha:"e".repeat(64)}}};
 const second=await f.make({trustedStoredTip:first.retainedReceiptHash,sourceArgs}).consume();
 assert.equal(second.epoch,3);
 const state=sqliteCommand(f.databasePath,{op:"read"});
 assert.equal(state.version,2);assert.equal(state.snapshot.records.length,2);
 assert.equal(state.snapshot.records[0].hash,first.retainedReceiptHash);
 assert.equal(state.snapshot.trustedTip,second.retainedReceiptHash);
}));
test("local SQLite process restart does not prove physical power-loss survival",()=>run(async f=>{
 const r=await f.make().consume();
 assert.equal(r.independentPhysicalRetentionProven,false);
 assert.equal(r.externalFinality,"HOLD");
}));
