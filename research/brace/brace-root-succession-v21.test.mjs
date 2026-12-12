import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {DualAuthorityV19,issuerStatement,responseStatement} from "./brace-dual-authority-v19.mjs";
import {AuthorityEnrollmentV20,enrollmentStatement} from "./brace-enrollment-v20.mjs";
import {RootSuccessionV21,rootChangeStatement,successorAcceptance} from "./brace-root-succession-v21.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
globalThis.crypto??=webcrypto;
const SRC="a".repeat(64);
const BASE="https://raw.githubusercontent.com/DavidWise01/convergence/d5ed26ce4c09de841df3f18548cb51706429b969/";
const hex=b=>Buffer.from(b).toString("hex");
async function keypair(){
 const keys=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=hex(await crypto.subtle.exportKey("raw",keys.publicKey));
 return {keys,anchor:{publicHex,fingerprint:await sha256(publicHex)}};
}
async function sign(st,keys){
 const signature=hex(await crypto.subtle.sign("Ed25519",keys.privateKey,new TextEncoder().encode(st)));
 return canonical({statement:st,signature});
}
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v21-"));
 const sourceDb=join(root,"v19.sqlite"),enrollDb=join(root,"v20.sqlite"),databasePath=join(root,"v21.sqlite");
 const roles=["issuer","custodian"],originals=new Map(),keys={},roots={},anchors={},rootAnchors={};
 let serial=0;
 async function publish(st,key,label){
  const original=await sign(st,key),url=BASE+label+"-"+(++serial)+".json";
  originals.set(url,new TextEncoder().encode(original));
  return {url,sha:await sha256(original)};
 }
 for(const role of roles){
  const k=await keypair(),p=await keypair();
  keys[role]=k.keys;roots[role]=p.keys;
  anchors[role]=k.anchor;rootAnchors[role]=p.anchor;
 }
 const issue=issuerStatement({sourceTip:SRC,epoch:1,previous:null,
  nonce:"v21-upstream-nonce-000001",custodian:"custodian-alpha"});
 const issueOriginal=await publish(issue,keys.issuer,"v19-issue");
 const response=responseStatement({sourceTip:SRC,epoch:1,previous:null,
  nonce:"v21-upstream-nonce-000001",custodian:"custodian-alpha",issuerSha:issueOriginal.sha,retainedTip:SRC});
 const responseOriginal=await publish(response,keys.custodian,"v19-response");
 const fetchBytes=async url=>originals.get(url);
 const v19Config={sourceTip:SRC,sourceVerify:async t=>t===SRC,
  databasePath:sourceDb,anchors,fetchBytes};
 const v19=new DualAuthorityV19({...v19Config,trustedTip:null});
 const v19Receipt=await v19.admit({issuerUrl:issueOriginal.url,issuerSha:issueOriginal.sha,
  responseUrl:responseOriginal.url,responseSha:responseOriginal.sha});
 const v19Tip=v19Receipt.hash;
 const authorities={issuer:"issuer-admin-alpha",custodian:"custodian-admin-beta"};
 const entries={};
 for(const role of roles){
  const st=enrollmentStatement({role,authority:authorities[role],sourceTip:v19Tip,
   subjectPublicHex:anchors[role].publicHex,subjectFingerprint:anchors[role].fingerprint,
   epoch:1,previous:null,scope:role==="issuer"?"BRACE/v19/ISSUE":"BRACE/v19/RESPOND"});
  entries[role]=await publish(st,roots[role],"v20-"+role);
 }
 const v20Config={v19Config,v19Tip,rootAnchors,authorities,entries,fetchBytes,databasePath:enrollDb};
 const v20=new AuthorityEnrollmentV20({...v20Config,trustedTip:null});
 const v20Tip=(await v20.attest()).hash;
 const base={v20Config,v20Tip,roots:rootAnchors,authorities,fetchBytes,databasePath,trustedTip:null};
 const make=(x={})=>new RootSuccessionV21({...base,...x});
 async function change(role,action,epoch=1,previous=null,nonce="root-change-nonce-0000001",over={}){
  const oldKeys=over.oldKeys||roots[role];
  const oldAnchor=over.oldAnchor||rootAnchors[role];
  const next=action==="rotate"?(over.next||await keypair()):null;
  const stmt=rootChangeStatement({role,authority:authorities[role],sourceTip:v20Tip,
    action,epoch,previous,nonce,oldFingerprint:oldAnchor.fingerprint,
    newPublicHex:next?.anchor.publicHex??null,newFingerprint:next?.anchor.fingerprint??null});
  const first=await publish(stmt,oldKeys,"root-change");
  let second={url:null,sha:null};
  if(next){
   const acceptance=successorAcceptance({role,authority:authorities[role],sourceTip:v20Tip,
    epoch,previous,nonce,changeSha:first.sha,newFingerprint:next.anchor.fingerprint});
   second=await publish(acceptance,next.keys,"root-accept");
  }
  return {item:{changeUrl:first.url,changeSha:first.sha,acceptUrl:second.url,acceptSha:second.sha},next};
 }
 return {make,change,rootAnchors,roots,originals,base,sourceDb,enrollDb,databasePath,v20Tip,
   cleanup:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.cleanup();}}
test("root succession starts empty without independent custody claims",()=>run(async f=>{
 const s=await f.make().status();assert.equal(s.rotationsAndRevocations,0);
 assert.equal(s.independentAdministrationProven,false);assert.equal(s.externalFinality,"HOLD");
}));
test("old-root authorization and new-root acceptance rotate issuer",()=>run(async f=>{
 const v=f.make(),p=await f.change("issuer","rotate");
 await v.admit("issuer",p.item);
 const s=await v.status();assert.equal(s.rotationsAndRevocations,1);assert.equal(s.issuerRevoked,false);
}));
test("rotation chain requires newly enrolled root for next rotation",()=>run(async f=>{
 const v=f.make(),first=await f.change("issuer","rotate");
 const r=await v.admit("issuer",first.item);
 const next=await f.change("issuer","rotate",2,r.hash,"root-change-nonce-0000002",
  {oldKeys:first.next.keys,oldAnchor:first.next.anchor});
 await v.admit("issuer",next.item);
 assert.equal((await v.status()).rotationsAndRevocations,2);
}));
test("attempt to use old root after rotation is refused",()=>run(async f=>{
 const v=f.make(),first=await f.change("issuer","rotate");
 const r=await v.admit("issuer",first.item);
 const old=await f.change("issuer","rotate",2,r.hash,"root-change-nonce-0000002");
 await assert.rejects(v.admit("issuer",old.item),BraceHold);
}));
test("revocation is terminal and cannot be silently undone",()=>run(async f=>{
 const v=f.make(),p=await f.change("custodian","revoke");
 const r=await v.admit("custodian",p.item);
 assert.equal((await v.status()).custodianRevoked,true);
 const next=await f.change("custodian","rotate",2,r.hash,"root-change-nonce-0000002");
 await assert.rejects(v.admit("custodian",next.item),BraceHold);
}));
test("caller-pinned restart requalifies all signed originals",()=>run(async f=>{
 const v=f.make(),p=await f.change("issuer","rotate"),r=await v.admit("issuer",p.item);
 assert.equal((await f.make({trustedTip:r.hash}).status()).rotationsAndRevocations,1);
}));
test("missing recovery pin rejects retained root history",()=>run(async f=>{
 const v=f.make(),p=await f.change("issuer","rotate");
 await v.admit("issuer",p.item);
 await assert.rejects(f.make().status(),BraceHold);
}));
test("mutated published old-root original rejected after restart",()=>run(async f=>{
 const v=f.make(),p=await f.change("issuer","rotate"),r=await v.admit("issuer",p.item);
 f.originals.set(p.item.changeUrl,new TextEncoder().encode("tampered"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("mutated new-root signed acceptance rejected after restart",()=>run(async f=>{
 const v=f.make(),p=await f.change("issuer","rotate"),r=await v.admit("issuer",p.item);
 f.originals.set(p.item.acceptUrl,new TextEncoder().encode("tampered"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("same global nonce reused by other role rejected",()=>run(async f=>{
 const v=f.make(),a=await f.change("issuer","rotate"),r=await v.admit("issuer",a.item);
 const b=await f.change("custodian","revoke",1,r.hash,"root-change-nonce-0000001");
 await assert.rejects(v.admit("custodian",b.item),BraceHold);
}));
test("wrong predecessor signed by correct root is rejected",()=>run(async f=>{
 const v=f.make(),a=await f.change("issuer","rotate"),r=await v.admit("issuer",a.item);
 const b=await f.change("custodian","revoke",1,"f".repeat(64),"root-change-nonce-0000002");
 await assert.rejects(v.admit("custodian",b.item),BraceHold);
}));
test("new root cannot be identical to retired root",()=>run(async f=>{
 const v=f.make(),next={keys:f.roots.issuer,anchor:f.rootAnchors.issuer};
 const a=await f.change("issuer","rotate",1,null,"root-change-nonce-0000001",{next});
 await assert.rejects(v.admit("issuer",a.item),BraceHold);
}));
test("revocation cannot include fake successor acceptance",()=>run(async f=>{
 const v=f.make(),p=await f.change("issuer","revoke");
 const changed={...p.item,acceptUrl:p.item.changeUrl,acceptSha:p.item.changeSha};
 await assert.rejects(v.admit("issuer",changed),BraceHold);
}));
test("different roles are allowed to revoke in historical order",()=>run(async f=>{
 const v=f.make(),a=await f.change("issuer","revoke"),r=await v.admit("issuer",a.item);
 const b=await f.change("custodian","revoke",1,r.hash,"root-change-nonce-0000002");
 await v.admit("custodian",b.item);
 const s=await v.status();assert.equal(s.issuerRevoked,true);assert.equal(s.custodianRevoked,true);
}));
test("corrupted SQLite root receipt rejected after restart",()=>run(async f=>{
 const v=f.make(),a=await f.change("issuer","revoke"),r=await v.admit("issuer",a.item);
 const state=sqliteCommand(f.databasePath,{op:"read"});
 sqliteCommand(f.databasePath,{op:"cas",version:1,snapshot:{...state.snapshot,
  records:[{...state.snapshot.records[0],note:"{}"}]}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("competing SQLite admissions permit only one writer",()=>run(async f=>{
 const p=await f.change("issuer","rotate");
 const results=await Promise.allSettled([f.make().admit("issuer",p.item),f.make().admit("issuer",p.item)]);
 assert.equal(results.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(results.filter(x=>x.status==="rejected").length,1);
}));
test("revocation and root succession do not prove external independence",()=>run(async f=>{
 const v=f.make(),a=await f.change("issuer","revoke");await v.admit("issuer",a.item);
 const s=await v.status();assert.equal(s.independentAdministrationProven,false);
 assert.equal(s.externalFinality,"HOLD");
}));
