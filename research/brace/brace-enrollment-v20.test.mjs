import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {DualAuthorityV19,issuerStatement,responseStatement} from "./brace-dual-authority-v19.mjs";
import {AuthorityEnrollmentV20,enrollmentStatement} from "./brace-enrollment-v20.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
globalThis.crypto??=webcrypto;
const SRC="a".repeat(64);
const BASE="https://raw.githubusercontent.com/DavidWise01/convergence/90bd930f858279992f8dbbda118e72bdf1aa2b21/";
const hex=b=>Buffer.from(b).toString("hex");
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v20-")),
   sourceDb=join(root,"source.sqlite"),databasePath=join(root,"enrollment.sqlite");
 const names=["issuer","custodian"],keys={},roots={},anchors={},rootAnchors={},originals=new Map();
 for(const role of names){
  keys[role]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  roots[role]=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const pub=hex(await crypto.subtle.exportKey("raw",keys[role].publicKey));
  const rootPub=hex(await crypto.subtle.exportKey("raw",roots[role].publicKey));
  anchors[role]={publicHex:pub,fingerprint:await sha256(pub)};
  rootAnchors[role]={publicHex:rootPub,fingerprint:await sha256(rootPub)};
 }
 async function sign(st,key){
  const signature=hex(await crypto.subtle.sign("Ed25519",key.privateKey,new TextEncoder().encode(st)));
  return canonical({statement:st,signature});
 }
 const iss=await sign(issuerStatement({sourceTip:SRC,epoch:1,previous:null,
   nonce:"v20-source-challenge-00001",custodian:"custodian-alpha"}),keys.issuer);
 const issSha=await sha256(iss);
 const resp=await sign(responseStatement({sourceTip:SRC,epoch:1,previous:null,
  nonce:"v20-source-challenge-00001",issuerSha:issSha,retainedTip:SRC,
  custodian:"custodian-alpha"}),keys.custodian);
 const p={issuerUrl:BASE+"v19-issue.json",issuerSha:issSha,responseUrl:BASE+"v19-response.json",
  responseSha:await sha256(resp)};
 originals.set(p.issuerUrl,new TextEncoder().encode(iss));
 originals.set(p.responseUrl,new TextEncoder().encode(resp));
 const fetchBytes=async url=>originals.get(url);
 const v19Config={sourceTip:SRC,sourceVerify:async t=>t===SRC,
  databasePath:sourceDb,anchors,fetchBytes};
 const v19=new DualAuthorityV19({...v19Config,trustedTip:null});
 const r=await v19.admit(p),v19Tip=r.hash;
 const authorities={issuer:"issuer-admin-alpha",custodian:"custodian-admin-beta"};
 const entries={};
 for(const role of names){
  const statement=enrollmentStatement({role,authority:authorities[role],sourceTip:v19Tip,
   subjectPublicHex:anchors[role].publicHex,subjectFingerprint:anchors[role].fingerprint,
   epoch:1,previous:null,scope:role==="issuer"?"BRACE/v19/ISSUE":"BRACE/v19/RESPOND"});
  const original=await sign(statement,roots[role]);
  const url=BASE+"enroll-"+role+".json",sha=await sha256(original);
  originals.set(url,new TextEncoder().encode(original));
  entries[role]={url,sha};
 }
 const base={v19Config,v19Tip,rootAnchors,authorities,entries,fetchBytes,databasePath,trustedTip:null};
 const make=(o={})=>new AuthorityEnrollmentV20({...base,...o});
 return {make,base,root,sourceDb,databasePath,rootAnchors,authorities,entries,originals,v19Tip,
  close:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}
test("two root signatures qualify identities without asserting independence",()=>run(async f=>{
 const s=await f.make().status();assert.equal(s.signedRoleEnrollments,2);
 assert.equal(s.independentAdministrationProven,false);assert.equal(s.externalFinality,"HOLD");
}));
test("enrollment receipt uses SQLite CAS and exact post-commit readback",()=>run(async f=>{
 const v=f.make(),r=await v.attest();assert.equal((await v.status()).retainedEnrollmentReceipts,1);
 assert.equal(sqliteCommand(f.databasePath,{op:"read"}).snapshot.trustedTip,r.hash);
}));
test("caller pinned restart rereads source and both signed originals",()=>run(async f=>{
 const r=await f.make().attest();
 assert.equal((await f.make({trustedTip:r.hash}).status()).retainedEnrollmentReceipts,1);
}));
test("unpinned restart rejects retained ledger",()=>run(async f=>{
 await f.make().attest();await assert.rejects(f.make().status(),BraceHold);
}));
test("duplicate enrollment is refused",()=>run(async f=>{
 const v=f.make();await v.attest();await assert.rejects(v.attest(),BraceHold);
}));
test("issuer root fingerprint substitution rejected",()=>run(async f=>{
 const a=structuredClone(f.rootAnchors);a.issuer.fingerprint="f".repeat(64);
 await assert.rejects(f.make({rootAnchors:a}).status(),BraceHold);
}));
test("custodian root substitution rejected",()=>run(async f=>{
 const a=structuredClone(f.rootAnchors);a.custodian.publicHex="e".repeat(64);
 await assert.rejects(f.make({rootAnchors:a}).status(),BraceHold);
}));
test("changed issuer enrollment original rejected",()=>run(async f=>{
 f.originals.set(f.entries.issuer.url,new TextEncoder().encode("changed"));
 await assert.rejects(f.make().status(),BraceHold);
}));
test("changed remote original detected after retained restart",()=>run(async f=>{
 const r=await f.make().attest();
 f.originals.set(f.entries.custodian.url,new TextEncoder().encode("forked"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("wrong claimed authority identity rejected",()=>run(async f=>{
 await assert.rejects(f.make({authorities:{...f.authorities,issuer:"different-issuer"}}).status(),BraceHold);
}));
test("wrong pinned v19 source highwater denied",()=>run(async f=>{
 await assert.rejects(f.make({v19Tip:"f".repeat(64)}).status(),BraceHold);
}));
test("source v19 original mutation detected",()=>run(async f=>{
 const url=BASE+"v19-issue.json";f.originals.set(url,new TextEncoder().encode("mutated"));
 await assert.rejects(f.make().status(),BraceHold);
}));
test("issuer and custodian enrollment URLs cannot be shared",()=>run(async f=>{
 const entries={...f.entries,custodian:{...f.entries.custodian,url:f.entries.issuer.url}};
 await assert.rejects(f.make({entries}).status(),BraceHold);
}));
test("duplicate root key in distinct role slots refused",()=>run(async f=>{
 const a=structuredClone(f.rootAnchors);a.custodian.publicHex=a.issuer.publicHex;
 assert.throws(()=>f.make({rootAnchors:a}),BraceHold);
}));
test("tampered retained audit receipt is rejected",()=>run(async f=>{
 const r=await f.make().attest(),s=sqliteCommand(f.databasePath,{op:"read"});
 sqliteCommand(f.databasePath,{op:"cas",version:1,snapshot:{...s.snapshot,
  records:[{...s.snapshot.records[0],note:"{}"}]}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("competing enrollment CAS has one accepted writer",()=>run(async f=>{
 const result=await Promise.allSettled([f.make().attest(),f.make().attest()]);
 assert.equal(result.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(result.filter(x=>x.status==="rejected").length,1);
}));
test("enrollment signers are synthetic and external custody remains HOLD",()=>run(async f=>{
 const s=await f.make().status();
 assert.equal(s.independentlyRetainedWitnessHighwaterProven,false);
 assert.equal(s.externalFinality,"HOLD");
}));
