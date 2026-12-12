import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync,writeFileSync,readFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {signedPinStatement,verifySignedRecovery} from "./brace-signed-recovery-v17.mjs";
globalThis.crypto??=webcrypto;
const SRC="a".repeat(64),TIP="b".repeat(64),CUST="custodian-outside-test",NONCE="fresh-external-challenge-0001";
const hex=x=>Buffer.from(x).toString("hex");
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v17-")),db=join(root,"ledger.sqlite"),pin=join(root,"signed-pin.json");
 const initial=sqliteCommand(db,{op:"read"});
 sqliteCommand(db,{op:"cas",version:0,snapshot:{...initial.snapshot,trustedTip:TIP}});
 const state=sqliteCommand(db,{op:"read"});
 const pair=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=hex(await crypto.subtle.exportKey("raw",pair.publicKey));
 const anchor={publicHex,fingerprint:await sha256(publicHex)};
 const statement=signedPinStatement({custodian:CUST,sourceTip:SRC,trustedTip:TIP,version:state.version,
  snapshotSha:await sha256(canonical(state.snapshot)),nonce:NONCE});
 const signature=hex(await crypto.subtle.sign("Ed25519",pair.privateKey,new TextEncoder().encode(statement)));
 const original=canonical({statement,signature});writeFileSync(pin,original);
 const options={databasePath:db,pinPath:pin,anchor,sourceTip:SRC,
  expectedNonce:NONCE,expectedCustodian:CUST,expectedOriginalSha:await sha256(original)};
 return {root,db,pin,anchor,pair,original,options,state,close:()=>rmSync(root,{recursive:true,force:true})};
}
async function withFixture(fn){const f=await fixture();try{return await fn(f);}finally{f.close();}}
test("signed original binds exact SQLite snapshot and enrolled key",()=>withFixture(async f=>{
 const r=await verifySignedRecovery(f.options);assert.equal(r.authenticatedEnrolledKey,true);
 assert.equal(r.version,1);assert.equal(r.externalFinality,"HOLD");
}));
test("separate pin survives fresh database process read",()=>withFixture(async f=>{
 const r=await verifySignedRecovery(f.options);assert.equal(sqliteCommand(f.db,{op:"read"}).version,r.version);
}));
test("wrong challenge is denied",()=>withFixture(async f=>
 assert.rejects(verifySignedRecovery({...f.options,expectedNonce:"wrong-challenge-0000001"}),BraceHold)));
test("wrong custodian is denied",()=>withFixture(async f=>
 assert.rejects(verifySignedRecovery({...f.options,expectedCustodian:"different-custodian"}),BraceHold)));
test("wrong pinned source is denied",()=>withFixture(async f=>
 assert.rejects(verifySignedRecovery({...f.options,sourceTip:"f".repeat(64)}),BraceHold)));
test("out of band original pin cannot change",()=>withFixture(async f=>
 assert.rejects(verifySignedRecovery({...f.options,expectedOriginalSha:"f".repeat(64)}),BraceHold)));
test("signing key fingerprint substitution is rejected",()=>withFixture(async f=>
 assert.rejects(verifySignedRecovery({...f.options,anchor:{...f.anchor,fingerprint:"e".repeat(64)}}),BraceHold)));
test("enrollment key substitution is rejected",()=>withFixture(async f=>
 assert.rejects(verifySignedRecovery({...f.options,anchor:{...f.anchor,publicHex:"c".repeat(64)}}),BraceHold)));
test("modified original signature is rejected even if repinned",()=>withFixture(async f=>{
 const env=JSON.parse(f.original);env.signature="00".repeat(64);
 const forged=canonical(env);writeFileSync(f.pin,forged);
 await assert.rejects(verifySignedRecovery({...f.options,expectedOriginalSha:await sha256(forged)}),BraceHold);
}));
test("changed disk highwater rejected",()=>withFixture(async f=>{
 sqliteCommand(f.db,{op:"cas",version:1,snapshot:{...f.state.snapshot,trustedTip:"e".repeat(64)}});
 await assert.rejects(verifySignedRecovery(f.options),BraceHold);
}));
test("stale disk version rejected",()=>withFixture(async f=>{
 sqliteCommand(f.db,{op:"cas",version:1,snapshot:f.state.snapshot});
 await assert.rejects(verifySignedRecovery(f.options),BraceHold);
}));
test("same highwater with changed snapshot content rejected",()=>withFixture(async f=>{
 sqliteCommand(f.db,{op:"cas",version:1,snapshot:{...f.state.snapshot,maxRecords:999}});
 await assert.rejects(verifySignedRecovery(f.options),BraceHold);
}));
test("missing signed original rejected",()=>withFixture(async f=>{
 await assert.rejects(verifySignedRecovery({...f.options,pinPath:join(f.root,"missing.json")}),BraceHold);
}));
test("noncanonical original rejected",()=>withFixture(async f=>{
 writeFileSync(f.pin,JSON.stringify({signature:JSON.parse(f.original).signature,statement:JSON.parse(f.original).statement}));
 await assert.rejects(verifySignedRecovery({...f.options,expectedOriginalSha:await sha256(readFileSync(f.pin,"utf8"))}),BraceHold);
}));
test("extra original field rejected",()=>withFixture(async f=>{
 const newOriginal=canonical({...JSON.parse(f.original),independent:true});
 writeFileSync(f.pin,newOriginal);
 await assert.rejects(verifySignedRecovery({...f.options,expectedOriginalSha:await sha256(newOriginal)}),BraceHold);
}));
test("signatures do not establish separate administrative custody",()=>withFixture(async f=>{
 const r=await verifySignedRecovery(f.options);
 assert.equal(r.independentCustodyProven,false);assert.equal(r.powerLossDurabilityProven,false);
}));
