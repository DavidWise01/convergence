import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {spawn} from "node:child_process";
import {fileURLToPath} from "node:url";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {recoveryPin,verifyPinnedRecovery} from "./brace-recovery-v16.mjs";
const script=join(fileURLToPath(new URL(".",import.meta.url)),"sqlite_cas_v15.py");
const SRC="a".repeat(64),TIP="b".repeat(64);
const dir=()=>{const root=mkdtempSync(join(tmpdir(),"brace-v16-"));
 return {db:join(root,"ledger.sqlite"),pin:join(root,"external-pin.json"),
 cleanup:()=>rmSync(root,{recursive:true,force:true})};};
function worker(db,req){
 return new Promise((resolve,reject)=>{
  const p=spawn("python3",[script,db],{stdio:["pipe","pipe","pipe"]});
  let out="",err="";
  p.stdout.on("data",d=>out+=d);p.stderr.on("data",d=>err+=d);
  p.on("error",reject);p.on("close",status=>resolve({status,out,err}));
  p.stdin.end(JSON.stringify(req));
 });
}
const pin=(d,version=1,trustedTip=TIP,sourceTip=SRC)=>
 writeFileSync(d.pin,canonical({version,trustedTip,sourceTip}),"utf8");
test("separate pinned file requalifies persisted SQLite state",()=>{
 const d=dir();try{
  const initial=sqliteCommand(d.db,{op:"read"});
  sqliteCommand(d.db,{op:"cas",version:0,snapshot:{...initial.snapshot,trustedTip:TIP}});
  pin(d);
  const r=verifyPinnedRecovery(d.db,d.pin,SRC);
  assert.equal(r.version,1);assert.equal(r.externalFinality,"HOLD");
 }finally{d.cleanup();}
});
test("untrusted or missing pin is HOLD",()=>{
 const d=dir();try{sqliteCommand(d.db,{op:"read"});
  assert.throws(()=>recoveryPin(d.pin),BraceHold);
 }finally{d.cleanup();}
});
test("pin requires caller declared source tip",()=>{
 const d=dir();try{
  const s=sqliteCommand(d.db,{op:"read"});
  sqliteCommand(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:TIP}});
  pin(d);assert.throws(()=>verifyPinnedRecovery(d.db,d.pin,"f".repeat(64)),BraceHold);
 }finally{d.cleanup();}
});
test("rollback even to an otherwise well-formed snapshot is HOLD",()=>{
 const d=dir();try{
  const s=sqliteCommand(d.db,{op:"read"});pin(d);
  assert.throws(()=>verifyPinnedRecovery(d.db,d.pin,SRC),BraceHold);
 }finally{d.cleanup();}
});
test("stale pin rejects newer committed version",()=>{
 const d=dir();try{
  let s=sqliteCommand(d.db,{op:"read"});
  sqliteCommand(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:TIP}});
  pin(d);
  s=sqliteCommand(d.db,{op:"read"});
  sqliteCommand(d.db,{op:"cas",version:1,snapshot:s.snapshot});
  assert.throws(()=>verifyPinnedRecovery(d.db,d.pin,SRC),BraceHold);
 }finally{d.cleanup();}
});
test("pin cannot silently follow altered disk highwater",()=>{
 const d=dir();try{
  const s=sqliteCommand(d.db,{op:"read"});
  sqliteCommand(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:"c".repeat(64)}});
  pin(d);assert.throws(()=>verifyPinnedRecovery(d.db,d.pin,SRC),BraceHold);
 }finally{d.cleanup();}
});
test("noncanonical pin and injected extra keys refused",()=>{
 const d=dir();try{
  writeFileSync(d.pin,JSON.stringify({version:1,trustedTip:TIP,sourceTip:SRC}));
  assert.throws(()=>recoveryPin(d.pin),BraceHold);
  writeFileSync(d.pin,canonical({sourceTip:SRC,trustedTip:TIP,version:1,approved:true}));
  assert.throws(()=>recoveryPin(d.pin),BraceHold);
 }finally{d.cleanup();}
});
test("actual independent Python writer processes yield exactly one CAS winner",async()=>{
 const d=dir();try{
  const s=sqliteCommand(d.db,{op:"read"});
  const [a,b]=await Promise.all([
   worker(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:TIP}}),
   worker(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:"c".repeat(64)}})
  ]);
  assert.equal(a.status,0);assert.equal(b.status,0);
  const wins=[JSON.parse(a.out).won,JSON.parse(b.out).won];
  assert.deepEqual(wins.sort(),[false,true]);
  const after=sqliteCommand(d.db,{op:"read"});
  assert.equal(after.version,1);
  assert.ok([TIP,"c".repeat(64)].includes(after.snapshot.trustedTip));
 }finally{d.cleanup();}
});
test("eight fresh database racing writer pairs each choose one winner",async()=>{
 for(let i=0;i<8;i++){
  const d=dir();try{
   const s=sqliteCommand(d.db,{op:"read"});
   const result=await Promise.all([
    worker(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:TIP}}),
    worker(d.db,{op:"cas",version:0,snapshot:{...s.snapshot,trustedTip:"c".repeat(64)}})]);
   assert.equal(result.filter(x=>x.status===0&&JSON.parse(x.out).won).length,1);
   assert.equal(sqliteCommand(d.db,{op:"read"}).version,1);
  }finally{d.cleanup();}
 }
});
test("process exits before commit, independently pinned pre-state is unchanged",async()=>{
 const d=dir();try{
  const s=sqliteCommand(d.db,{op:"read"});
  const r=await worker(d.db,{op:"crash_before_commit",version:0,
   snapshot:{...s.snapshot,trustedTip:TIP}});
  assert.equal(r.status,78);
  assert.equal(sqliteCommand(d.db,{op:"read"}).version,0);
 }finally{d.cleanup();}
});
test("process exits after commit; pin from distinct file verifies exact highwater",async()=>{
 const d=dir();try{
  const s=sqliteCommand(d.db,{op:"read"});
  const r=await worker(d.db,{op:"crash_after_commit",version:0,
   snapshot:{...s.snapshot,trustedTip:TIP}});
  assert.equal(r.status,77);
  pin(d);assert.equal(verifyPinnedRecovery(d.db,d.pin,SRC).version,1);
 }finally{d.cleanup();}
});
test("pin format cannot assert independent custody",()=>{
 const d=dir();try{pin(d);assert.deepEqual(recoveryPin(d.pin),{version:1,trustedTip:TIP,sourceTip:SRC});}
 finally{d.cleanup();}
});
