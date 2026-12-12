import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {signedPinStatement} from "./brace-signed-recovery-v17.mjs";
import {RemoteRecoveryV18} from "./brace-remote-recovery-v18.mjs";
globalThis.crypto??=webcrypto;
const SRC="a".repeat(64),TIP="b".repeat(64),CUST="test-custodian-v18",NONCE="external-challenge-test-00001";
const URL="https://raw.githubusercontent.com/DavidWise01/convergence/8c0e4ad188c6bcfc6e6beaa62f1b537f173cfad0/remote.json";
const hex=x=>Buffer.from(x).toString("hex");
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v18-")),databasePath=join(root,"source.sqlite"),
   auditDatabasePath=join(root,"audit.sqlite");
 const initial=sqliteCommand(databasePath,{op:"read"});
 sqliteCommand(databasePath,{op:"cas",version:0,snapshot:{...initial.snapshot,trustedTip:TIP}});
 const disk=sqliteCommand(databasePath,{op:"read"});
 const pair=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=hex(await crypto.subtle.exportKey("raw",pair.publicKey));
 const anchor={publicHex,fingerprint:await sha256(publicHex)};
 const stmt=signedPinStatement({custodian:CUST,sourceTip:SRC,trustedTip:TIP,
  version:disk.version,snapshotSha:await sha256(canonical(disk.snapshot)),nonce:NONCE});
 const signature=hex(await crypto.subtle.sign("Ed25519",pair.privateKey,new TextEncoder().encode(stmt)));
 let original=canonical({statement:stmt,signature}),counter=0;
 const expectedOriginalSha=await sha256(original);
 const base={databasePath,auditDatabasePath,sourceTip:SRC,anchor,custodian:CUST,nonce:NONCE,
  url:URL,expectedOriginalSha,fetchBytes:async()=>{counter++;return new TextEncoder().encode(original);}};
 const make=(override={})=>new RemoteRecoveryV18({...base,...override});
 return {make,base,root,databasePath,auditDatabasePath,get original(){return original;},
  setOriginal:s=>{original=s;},get reads(){return counter;},close:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}
test("signed original matches two remote byte fetches and real disk",()=>run(async f=>{
 const v=f.make(),s=await v.status();assert.equal(s.remoteOriginals,0);assert.ok(f.reads>=2);
}));
test("single original attestation persisted using SQLite CAS",()=>run(async f=>{
 const v=f.make(),r=await v.attest();assert.equal((await v.status()).remoteOriginals,1);
 assert.equal(sqliteCommand(f.auditDatabasePath,{op:"read"}).snapshot.trustedTip,r.hash);
}));
test("restart requires caller-pinned audit highwater",()=>run(async f=>{
 const r=await f.make().attest();
 assert.equal((await f.make({auditTip:r.hash}).status()).remoteOriginals,1);
 await assert.rejects(f.make().status(),BraceHold);
}));
test("duplicate remote original cannot be attested",()=>run(async f=>{
 const v=f.make();await v.attest();await assert.rejects(v.attest(),BraceHold);
}));
test("changed bytes between fetches stops",()=>run(async f=>{
 let n=0;const v=f.make({fetchBytes:async()=>new TextEncoder().encode(++n===1?f.original:"fork")});
 await assert.rejects(v.status(),BraceHold);
}));
test("substituted caller original digest denied",()=>run(async f=>{
 await assert.rejects(f.make({expectedOriginalSha:"f".repeat(64)}).status(),BraceHold);
}));
test("wrong caller nonce denied",()=>run(async f=>{
 await assert.rejects(f.make({nonce:"wrong-nonce-challenge-00001"}).status(),BraceHold);
}));
test("wrong enrolled custodian denied",()=>run(async f=>{
 await assert.rejects(f.make({custodian:"wrong-custodian"}).status(),BraceHold);
}));
test("wrong caller source tip denied",()=>run(async f=>{
 await assert.rejects(f.make({sourceTip:"f".repeat(64)}).status(),BraceHold);
}));
test("changed public key fingerprint denied",()=>run(async f=>{
 await assert.rejects(f.make({anchor:{...f.base.anchor,fingerprint:"f".repeat(64)}}).status(),BraceHold);
}));
test("forged signature fails despite matching caller pin",()=>run(async f=>{
 const env=JSON.parse(f.original);env.signature="00".repeat(64);
 const changed=canonical(env);f.setOriginal(changed);
 await assert.rejects(f.make({expectedOriginalSha:await sha256(changed)}).status(),BraceHold);
}));
test("altered SQLite version rejected",()=>run(async f=>{
 const s=sqliteCommand(f.databasePath,{op:"read"});
 sqliteCommand(f.databasePath,{op:"cas",version:1,snapshot:s.snapshot});
 await assert.rejects(f.make().status(),BraceHold);
}));
test("altered SQLite snapshot bytes rejected",()=>run(async f=>{
 const s=sqliteCommand(f.databasePath,{op:"read"});
 sqliteCommand(f.databasePath,{op:"cas",version:1,snapshot:{...s.snapshot,maxRecords:999}});
 await assert.rejects(f.make().status(),BraceHold);
}));
test("mutable branch original URL rejected",()=>run(async f=>{
 await assert.rejects(f.make({url:URL.replace("8c0e4ad188c6bcfc6e6beaa62f1b537f173cfad0","main")}).status(),BraceHold);
}));
test("retained SQLite audit tampering refused on pinned restart",()=>run(async f=>{
 const r=await f.make().attest(),s=sqliteCommand(f.auditDatabasePath,{op:"read"});
 const altered={...s.snapshot,records:[{...s.snapshot.records[0],note:"{}"}]};
 sqliteCommand(f.auditDatabasePath,{op:"cas",version:1,snapshot:altered});
 await assert.rejects(f.make({auditTip:r.hash}).status(),BraceHold);
}));
test("two identical audit adapters cannot conceal duplicate commit",()=>run(async f=>{
 const a=f.make(),b=f.make();
 const results=await Promise.allSettled([a.attest(),b.attest()]);
 assert.equal(results.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(results.filter(x=>x.status==="rejected").length,1);
}));
test("signed original does not prove independent administration",()=>run(async f=>{
 const r=await f.make().status();assert.equal(r.separatelyAdministeredCustodyProven,false);
 assert.equal(r.externalFinality,"HOLD");
}));
