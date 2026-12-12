import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
import {DualAuthorityV19,issuerStatement,responseStatement} from "./brace-dual-authority-v19.mjs";
globalThis.crypto??=webcrypto;
const SOURCE="b".repeat(64);
const BASE="https://raw.githubusercontent.com/DavidWise01/convergence/1c23271d242b55624d7e5bde0dc47a8ed008c0c4/";
const hex=x=>Buffer.from(x).toString("hex");
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v19-")),databasePath=join(root,"audit.sqlite");
 const keys={},anchors={},originals=new Map();
 for(const role of ["issuer","custodian"]){
  keys[role]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=hex(await crypto.subtle.exportKey("raw",keys[role].publicKey));
  anchors[role]={publicHex,fingerprint:await sha256(publicHex)};
 }
 const fetchBytes=async url=>originals.get(url);
 const options={sourceTip:SOURCE,sourceVerify:async x=>x===SOURCE,
  anchors,databasePath,fetchBytes,trustedTip:null};
 const make=(extra={})=>new DualAuthorityV19({...options,...extra});
 let count=0;
 async function sign(statement,role){
  const signature=hex(await crypto.subtle.sign("Ed25519",keys[role].privateKey,
   new TextEncoder().encode(statement)));
  return canonical({statement,signature});
 }
 async function pair(epoch=1,previous=null,nonce="independently-issued-0001",over={}){
  const custodian=over.custodian??"test-independent-custodian";
  const iss=await sign(issuerStatement({sourceTip:SOURCE,epoch,previous,nonce,custodian}),"issuer");
  const issuerSha=await sha256(iss),issuerUrl=BASE+"issue-"+(++count)+".json";
  originals.set(issuerUrl,new TextEncoder().encode(iss));
  const response=await sign(responseStatement({sourceTip:SOURCE,epoch,previous,nonce,
   issuerSha,retainedTip:over.retainedTip??SOURCE,custodian}),"custodian");
  const responseSha=await sha256(response),responseUrl=BASE+"respond-"+count+".json";
  originals.set(responseUrl,new TextEncoder().encode(response));
  return {issuerUrl,issuerSha,responseUrl,responseSha};
 }
 return {root,make,pair,keys,anchors,originals,options,databasePath,
   cleanup:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.cleanup();}}
test("empty v19 chain remains HOLD",()=>run(async f=>{
 const x=await f.make().status();assert.equal(x.dualSignedEpochs,0);
 assert.equal(x.externalFinality,"HOLD");
}));
test("two different enrolled signatures admit first original pair",()=>run(async f=>{
 const v=f.make(),r=await v.admit(await f.pair());
 assert.match(r.hash,/^[a-f0-9]{64}$/);
 assert.equal((await v.status()).dualSignedEpochs,1);
}));
test("caller-pinned restart requalifies every remote original",()=>run(async f=>{
 const v=f.make(),r=await v.admit(await f.pair());
 assert.equal((await f.make({trustedTip:r.hash}).status()).dualSignedEpochs,1);
}));
test("rollback of caller-pinned receipt denied",()=>run(async f=>{
 await f.make().admit(await f.pair());
 await assert.rejects(f.make().status(),BraceHold);
}));
test("second epoch names exact predecessor",()=>run(async f=>{
 const v=f.make(),r=await v.admit(await f.pair());
 await v.admit(await f.pair(2,r.hash,"independently-issued-0002"));
 assert.equal((await v.status()).dualSignedEpochs,2);
}));
test("forked second epoch is denied",()=>run(async f=>{
 const v=f.make();await v.admit(await f.pair());
 await assert.rejects(v.admit(await f.pair(2,"f".repeat(64),"independently-issued-0002")),BraceHold);
}));
test("nonce reuse is rejected even with correctly signed second epoch",()=>run(async f=>{
 const v=f.make(),r=await v.admit(await f.pair());
 await assert.rejects(v.admit(await f.pair(2,r.hash,"independently-issued-0001")),BraceHold);
}));
test("malformed source or stale source tip is denied",()=>run(async f=>{
 await assert.rejects(f.make({sourceVerify:async()=>false}).status(),BraceHold);
}));
test("issuer key fingerprint substitution denied",()=>run(async f=>{
 const anchors=structuredClone(f.anchors);anchors.issuer.fingerprint="f".repeat(64);
 const v=f.make({anchors});await assert.rejects(v.admit(await f.pair()),BraceHold);
}));
test("custodian key substitution denied",()=>run(async f=>{
 const anchors=structuredClone(f.anchors);anchors.custodian.publicHex="a".repeat(64);
 const v=f.make({anchors});await assert.rejects(v.admit(await f.pair()),BraceHold);
}));
test("changed remote issuer bytes denied",()=>run(async f=>{
 const p=await f.pair();f.originals.set(p.issuerUrl,new TextEncoder().encode("wrong"));
 await assert.rejects(f.make().admit(p),BraceHold);
}));
test("issuer original cannot be replaced on reopening",()=>run(async f=>{
 const v=f.make(),p=await f.pair(),r=await v.admit(p);
 f.originals.set(p.issuerUrl,new TextEncoder().encode("changed"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("mutable branch URL rejected",()=>run(async f=>{
 const p=await f.pair();p.issuerUrl=p.issuerUrl.replace("1c23271d242b55624d7e5bde0dc47a8ed008c0c4","main");
 await assert.rejects(f.make().admit(p),BraceHold);
}));
test("wrong signed retained source highwater rejected",()=>run(async f=>{
 await assert.rejects(f.make().admit(await f.pair(1,null,"independently-issued-0001",
   {retainedTip:"f".repeat(64)})),BraceHold);
}));
test("same signing key in both roles fails enrollment",()=>run(async f=>{
 const anchors=structuredClone(f.anchors);anchors.custodian.publicHex=anchors.issuer.publicHex;
 assert.throws(()=>f.make({anchors}),BraceHold);
}));
test("duplicate pair cannot be admitted",()=>run(async f=>{
 const v=f.make(),p=await f.pair();await v.admit(p);await assert.rejects(v.admit(p),BraceHold);
}));
test("two concurrent admissions have one CAS winner",()=>run(async f=>{
 const pair=await f.pair();
 const results=await Promise.allSettled([f.make().admit(pair),f.make().admit(pair)]);
 assert.equal(results.filter(r=>r.status==="fulfilled").length,1);
 assert.equal(results.filter(r=>r.status==="rejected").length,1);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).snapshot.records.length,1);
}));
test("different keys and URLs do not certify separate custody",()=>run(async f=>{
 const v=f.make();await v.admit(await f.pair());
 const s=await v.status();
 assert.equal(s.independentAdministratorsProven,false);
 assert.equal(s.independentlyRetainedOriginalsProven,false);
}));
