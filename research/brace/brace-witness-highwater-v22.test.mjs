import {WitnessHighwaterV22,checkpointStatement} from "./brace-witness-highwater-v22.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join,dirname} from "node:path";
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

async function v22fixture(){
 const f=await fixture(),v21=f.make(),change=await f.change("issuer","rotate");
 const v21Tip=(await v21.admit("issuer",change.item)).hash;
 const witnessDb=join(dirname(f.databasePath),"v22.sqlite");
 const keys={},anchors={};
 for(const role of ["witness-a","witness-b"]){
  const k=await keypair();keys[role]=k.keys;anchors[role]=k.anchor;
 }
 const config={v21Config:f.base,v21Tip,anchors,databasePath:witnessDb,
  fetchBytes:async url=>f.originals.get(url),trustedTip:null};
 const make=(over={})=>new WitnessHighwaterV22({...config,...over});
 const source=await make().source();
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const role of ["witness-a","witness-b"]){
   const witness=role,challenge=over.challenge?.[role]??("witness-"+role+"-nonce-"+epoch+"-000001");
   const statement=checkpointStatement({witness,sourceTip:over.sourceTip??v21Tip,
    snapshotSha:over.snapshotSha??source.snapshotSha,
    rootStatesSha:over.rootStatesSha??source.rootStatesSha,
    epoch,previous,challenge});
   const original=await sign(statement,keys[role]);
   const url=BASE+"v22-"+role+"-"+(++serial)+".json";
   f.originals.set(url,new TextEncoder().encode(original));
   entries[role]={url,sha:await sha256(original)};
  }
  return entries;
 }
 return {...f,witnessDb,v21Tip,source,keys,anchors,make,pair};
}
async function withV22(fn){const f=await v22fixture();try{await fn(f);}finally{f.cleanup();}}
test("two signed checkpoints bind full v21 root state",()=>withV22(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 assert.match(r.hash,/^[a-f0-9]{64}$/);
 assert.equal((await v.status()).checkpointPairs,1);
}));
test("restart with independently provided journal pin requalifies originals",()=>withV22(async f=>{
 const r=await f.make().attest(await f.pair());
 assert.equal((await f.make({trustedTip:r.hash}).status()).checkpointPairs,1);
}));
test("missing journal pin rejects retained checkpoints",()=>withV22(async f=>{
 await f.make().attest(await f.pair());
 await assert.rejects(f.make().status(),BraceHold);
}));
test("second checkpoint must name exact immediate predecessor",()=>withV22(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await v.attest(await f.pair(2,r.hash));
 assert.equal((await v.status()).checkpointPairs,2);
}));
test("wrong signed predecessor is rejected",()=>withV22(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 await assert.rejects(v.attest(await f.pair(2,"f".repeat(64))),BraceHold);
}));
test("same witness challenge across epochs rejected",()=>withV22(async f=>{
 const v=f.make(),r=await v.attest(await f.pair());
 const same=await f.pair(2,r.hash,{challenge:{
  "witness-a":"witness-witness-a-nonce-1-000001",
  "witness-b":"witness-witness-b-nonce-2-000001"}});
 await assert.rejects(v.attest(same),BraceHold);
}));
test("same challenge across two witness roles rejected",()=>withV22(async f=>{
 const both="same-cross-witness-nonce-0001";
 await assert.rejects(f.make().attest(await f.pair(1,null,{challenge:{
  "witness-a":both,"witness-b":both}})),BraceHold);
}));
test("different claimed signed snapshot checkpoint is rejected",()=>withV22(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{snapshotSha:"f".repeat(64)})),BraceHold);
}));
test("different claimed root revocation state rejected",()=>withV22(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{rootStatesSha:"f".repeat(64)})),BraceHold);
}));
test("different claimed v21 source tip rejected",()=>withV22(async f=>{
 await assert.rejects(f.make().attest(await f.pair(1,null,{sourceTip:"f".repeat(64)})),BraceHold);
}));
test("witness key fingerprint substitution rejected",()=>withV22(async f=>{
 const anchors=structuredClone(f.anchors);anchors["witness-a"].fingerprint="f".repeat(64);
 await assert.rejects(f.make({anchors}).attest(await f.pair()),BraceHold);
}));
test("witness key substitution rejected",()=>withV22(async f=>{
 const anchors=structuredClone(f.anchors);anchors["witness-b"].publicHex="c".repeat(64);
 await assert.rejects(f.make({anchors}).attest(await f.pair()),BraceHold);
}));
test("same witness key in both slots rejected",()=>withV22(async f=>{
 const anchors=structuredClone(f.anchors);anchors["witness-b"].publicHex=anchors["witness-a"].publicHex;
 assert.throws(()=>f.make({anchors}),BraceHold);
}));
test("mutated published witness original rejected after restart",()=>withV22(async f=>{
 const pair=await f.pair(),r=await f.make().attest(pair);
 f.originals.set(pair["witness-b"].url,new TextEncoder().encode("tampered"));
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("mutated original v21 rotation rejected after witness attestation",()=>withV22(async f=>{
 const r=await f.make().attest(await f.pair());
 for(const [url] of f.originals)if(url.includes("root-change")){
   f.originals.set(url,new TextEncoder().encode("tampered"));break;
 }
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("mutable witness URL rejected",()=>withV22(async f=>{
 const pair=await f.pair();pair["witness-a"].url=pair["witness-a"].url.replace(
 "d5ed26ce4c09de841df3f18548cb51706429b969","main");
 await assert.rejects(f.make().attest(pair),BraceHold);
}));
test("duplicate checkpoint pair cannot be admitted",()=>withV22(async f=>{
 const v=f.make(),pair=await f.pair();await v.attest(pair);
 await assert.rejects(v.attest(pair),BraceHold);
}));
test("two competing CAS writers yield at most one acknowledgment",()=>withV22(async f=>{
 const pair=await f.pair();
 const results=await Promise.allSettled([f.make().attest(pair),f.make().attest(pair)]);
 assert.equal(results.filter(x=>x.status==="fulfilled").length,1);
 assert.equal(results.filter(x=>x.status==="rejected").length,1);
 assert.equal(sqliteCommand(f.witnessDb,{op:"read"}).snapshot.records.length,1);
}));
test("tampered retained SQLite witness receipt rejected",()=>withV22(async f=>{
 const r=await f.make().attest(await f.pair());
 const state=sqliteCommand(f.witnessDb,{op:"read"});
 sqliteCommand(f.witnessDb,{op:"cas",version:1,snapshot:{...state.snapshot,
  records:[{...state.snapshot.records[0],note:"{}"}]}});
 await assert.rejects(f.make({trustedTip:r.hash}).status(),BraceHold);
}));
test("two local witness keys still do not demonstrate independence",()=>withV22(async f=>{
 const v=f.make();await v.attest(await f.pair());
 const x=await v.status();
 assert.equal(x.independentAdministrationProven,false);
 assert.equal(x.independentlyRetainedHighwaterProven,false);
 assert.equal(x.externalFinality,"HOLD");
}));
