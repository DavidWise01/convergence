import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,statSync,existsSync} from "node:fs";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {webcrypto} from "node:crypto";
import {BraceHold,BraceLedger,canonical} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {auditRetainedHighwaterV43} from "./brace-readonly-auditor-v43.mjs";
globalThis.crypto??=webcrypto;
const H="a".repeat(64),B="b".repeat(64),C="c".repeat(64);
async function fixture(){
 const dir=mkdtempSync(join(tmpdir(),"brace-v43-")),databasePath=join(dir,"audit.sqlite");
 const ledger=new BraceLedger();
 let previous=H;
 for(let epoch=2;epoch<=3;epoch++){
  const rec=await ledger.append({kind:"observe",note:canonical({
   epoch,previousCheckpoint:previous,retainedTip:H,
   sourceASha:B,sourceBSha:C})});
  previous=rec.hash;
 }
 const before=sqliteCommand(databasePath,{op:"read"});
 assert.equal(sqliteCommand(databasePath,{op:"cas",version:before.version,snapshot:ledger.snapshot()}).won,true);
 const options={databasePath,trustedStoredTip:ledger.trustedTip,expectedEpoch:3,expectedRecordCount:2};
 const verify=(changes={})=>auditRetainedHighwaterV43({...options,...changes});
 return {dir,databasePath,options,ledger,verify,close:()=>rmSync(dir,{recursive:true,force:true})};
}
async function withDb(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}
test("exact pinned SQLite highwater reopens in read-only worker",()=>withDb(async f=>{
 const result=await f.verify();
 assert.equal(result.recordCount,2);assert.equal(result.latestEpoch,3);
 assert.equal(result.readOnlySqlite,true);assert.equal(result.externalFinality,"HOLD");
}));
test("read-only audit does not advance SQLite version",()=>withDb(async f=>{
 const before=sqliteCommand(f.databasePath,{op:"read"});
 await f.verify();
 const after=sqliteCommand(f.databasePath,{op:"read"});
 assert.equal(before.version,after.version);
 assert.deepEqual(before.snapshot,after.snapshot);
}));
test("missing trusted tip refused",()=>withDb(async f=>{
 await assert.rejects(f.verify({trustedStoredTip:null}),BraceHold);
}));
test("incorrect trusted tip refused",()=>withDb(async f=>{
 await assert.rejects(f.verify({trustedStoredTip:"f".repeat(64)}),BraceHold);
}));
test("incorrect expected epoch refused",()=>withDb(async f=>{
 await assert.rejects(f.verify({expectedEpoch:4}),BraceHold);
}));
test("incorrect expected count refused",()=>withDb(async f=>{
 await assert.rejects(f.verify({expectedRecordCount:1}),BraceHold);
}));
test("missing SQLite database refuses without creating file",()=>withDb(async f=>{
 const missing=join(f.dir,"missing.sqlite");
 await assert.rejects(f.verify({databasePath:missing}),BraceHold);
 assert.equal(existsSync(missing),false);
}));
test("non-SQLite path refuses",()=>withDb(async f=>{
 await assert.rejects(f.verify({databasePath:join(f.dir,"bad.txt")}),BraceHold);
}));
test("tampered historical receipt note is HOLD",()=>withDb(async f=>{
 const s=sqliteCommand(f.databasePath,{op:"read"});
 s.snapshot.records[0].note="altered";
 assert.equal(sqliteCommand(f.databasePath,{op:"cas",version:s.version,snapshot:s.snapshot}).won,true);
 await assert.rejects(f.verify(),BraceHold);
}));
test("retained receipt sequence cannot skip epoch",()=>withDb(async f=>{
 const s=sqliteCommand(f.databasePath,{op:"read"});
 s.snapshot.records[1].note=canonical({...JSON.parse(s.snapshot.records[1].note),epoch:4});
 assert.equal(sqliteCommand(f.databasePath,{op:"cas",version:s.version,snapshot:s.snapshot}).won,true);
 await assert.rejects(f.verify(),BraceHold);
}));
test("missing read-only Python worker fails closed",()=>withDb(async f=>{
 await assert.rejects(f.verify({python:"missing-python-for-v43"}),BraceHold);
}));
test("read-only audit does not claim power loss or independent custody",()=>withDb(async f=>{
 const r=await f.verify();
 assert.equal(r.remoteSourceRequalified,false);
 assert.equal(r.physicalPowerLossProven,false);
 assert.equal(r.independentOffhostRetentionProven,false);
}));
