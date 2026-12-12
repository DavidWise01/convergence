import {LiveOriginalGateV33,strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {OffhostHighwaterV32,offhostStatement} from "./brace-offhost-highwater-v32.mjs";
import {AdministratorEnrollmentV31,administratorStatement} from "./brace-administrator-v31.mjs";
import {ExternalCustodyIntakeV30,custodyReadbackStatement} from "./brace-external-custody-v30.mjs";
import {ColdStartRecoveryV29,coldStartChallenge,coldStartResponse} from "./brace-cold-start-v29.mjs";
import {ReciprocalEscrowV28,escrowStatement} from "./brace-reciprocal-escrow-v28.mjs";
import {RetainedRecoveryV27,retainedRecoveryStatement} from "./brace-retained-recovery-v27.mjs";
import {RecoveryChallengeV26,challengeStatement,recoveryStatement} from "./brace-recovery-challenge-v26.mjs";
import {OperatorCustodyV25,operatorCustodyStatement} from "./brace-operator-custody-v25.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {crossOriginStatement} from "./brace-cross-origin-v23.mjs";
import {ServiceEnrollmentV24,serviceEnrollmentStatement} from "./brace-service-enrollment-v24.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
globalThis.crypto??=webcrypto;
const TIP="a".repeat(64),SNAP="b".repeat(64),roles=["witness-a","witness-b"];
const hosts={"witness-a":"witness-a.example.org","witness-b":"witness-b.example.net"};
const hex=x=>Buffer.from(x).toString("hex");
async function key(){
 const pair=await crypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=hex(await crypto.subtle.exportKey("raw",pair.publicKey));
 return {pair,anchor:{publicHex,fingerprint:await sha256(publicHex)}};
}
async function sign(statement,k){
 const signature=hex(await crypto.subtle.sign("Ed25519",k.privateKey,new TextEncoder().encode(statement)));
 return canonical({statement,signature});
}
async function fixture(){
 const root=mkdtempSync(join(tmpdir(),"brace-v24-")),databasePath=join(root,"audit.sqlite");
 const keys={},rootKeys={},anchors={},roots={},originals=new Map(),expectedSha={},entries={};
 const operators={"witness-a":"operator-alpha","witness-b":"operator-beta"};
 for(const role of roles){const k=await key(),r=await key();
  keys[role]=k.pair;rootKeys[role]=r.pair;anchors[role]=k.anchor;roots[role]=r.anchor;
 }
 const fetchBytes=async(url,host)=>{
  assert.equal(new URL(url).hostname,host);
  return originals.get(url);
 };
 const checkpoint={};
 for(const role of roles){
  const statement=crossOriginStatement({role,sourceTip:TIP,sourceSnapshotSha:SNAP,
   retainedTip:TIP,epoch:1,previous:null,challenge:"v24-challenge-"+role+"-00001"});
  const original=await sign(statement,keys[role]);
  const url="https://"+hosts[role]+"/checkpoint/"+role+".json",sha=await sha256(original);
  originals.set(url,new TextEncoder().encode(original));checkpoint[role]={url,sha};expectedSha[role]=sha;
 }
 const v23Config={sourceVerify:async(t,s)=>t===TIP&&s===SNAP,sourceTip:TIP,
  sourceSnapshotSha:SNAP,anchors,hosts,fetchBytes,expectedSha,databasePath};
 for(const role of roles){
  const statement=serviceEnrollmentStatement({role,operator:operators[role],hostname:hosts[role],
   publicHex:anchors[role].publicHex,fingerprint:anchors[role].fingerprint,
   sourceTip:TIP,sourceSnapshotSha:SNAP,checkpointSha:expectedSha[role],epoch:1,predecessor:null});
  const original=await sign(statement,rootKeys[role]);
  const url="https://"+hosts[role]+"/service/enrollment.json",sha=await sha256(original);
  originals.set(url,new TextEncoder().encode(original));entries[role]={url,sha};
 }
 const make=(over={})=>new ServiceEnrollmentV24({v23Config,entries,roots,operators,...over});
 return {root,make,checkpoint,originals,entries,roots,operators,anchors,expectedSha,v23Config,
  databasePath,rootKeys,close:()=>rmSync(root,{recursive:true,force:true})};
}
async function run(fn){const f=await fixture();try{await fn(f);}finally{f.close();}}

async function custodyFixture(){
 const f=await fixture();
 const v24=f.make(),sourceTip=(await v24.attest(f.checkpoint)).hash;
 const custodyDatabase=join(f.root,"custody.sqlite");
 const v24Config={v23Config:f.v23Config,entries:f.entries,roots:f.roots,
  operators:f.operators,retainedTip:sourceTip};
 const make=(o={})=>new OperatorCustodyV25({v24Config,sourceTip,databasePath:custodyDatabase,...o});
 const state=sqliteCommand(f.databasePath,{op:"read"});
 const snapshotSha=await sha256(canonical(state.snapshot));
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const role of roles){
   const statement=operatorCustodyStatement({role,operator:over.operator?.[role]??f.operators[role],
    sourceTip:over.sourceTip??sourceTip,sourceVersion:over.version??state.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    challenge:over.challenge?.[role]??("custody-challenge-"+role+"-"+epoch+"-0001")});
   const original=await sign(statement,f.rootKeys[role]);
   const url="https://"+hosts[role]+"/custody/"+role+"-"+(++serial)+".json";
   f.originals.set(url,new TextEncoder().encode(original));
   entries[role]={url,sha:await sha256(original)};
  }
  return entries;
 }
 return {...f,make,pair,sourceTip,custodyDatabase,v24Config};
}
async function withCustody(fn){const f=await custodyFixture();try{await fn(f);}finally{f.close();}}

async function recoveryFixture(){
 const f=await custodyFixture();
 const v25=f.make(),v25Tip=(await v25.attest(await f.pair())).hash;
 const recoveryDatabase=join(f.root,"recovery.sqlite");
 const issuer=await key(),issuerName="challenge-issuer-alpha",issuerHost="issuer.example.edu";
 const v25Config={v24Config:f.v24Config,sourceTip:f.sourceTip,
  databasePath:f.custodyDatabase};
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);return f.originals.get(url);};
 const cfg={v25Config,v25Tip,issuerAnchor:issuer.anchor,issuerName,issuerHost,fetchBytes,
  databasePath:recoveryDatabase,trustedTip:null};
 const make=(x={})=>new RecoveryChallengeV26({...cfg,...x});
 const source=sqliteCommand(f.custodyDatabase,{op:"read"});
 const snapshotSha=await sha256(canonical(source.snapshot));
 let serial=0;
 async function bundle(epoch=1,previous=null,over={}){
  const nonce=over.nonce??("fresh-recovery-challenge-"+epoch+"-000001");
  const issuerStmt=challengeStatement({issuer:issuerName,sourceTip:over.sourceTip??v25Tip,
    sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,nonce});
  const issuerRaw=await sign(issuerStmt,issuer.pair);
  const issue={url:"https://"+issuerHost+"/challenge/"+(++serial)+".json",sha:await sha256(issuerRaw)};
  f.originals.set(issue.url,new TextEncoder().encode(issuerRaw));
  const out={issue};
  for(const role of roles){
   const statement=recoveryStatement({role,operator:over.operator?.[role]??f.operators[role],
    issuerSha:over.issuerSha??issue.sha,issuer:issuerName,
    sourceTip:over.sourceTip??v25Tip,sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    nonce:over.responseNonce?.[role]??nonce});
   const raw=await sign(statement,f.rootKeys[role]);
   const url="https://"+hosts[role]+"/recovery/"+role+"-"+serial+".json";
   f.originals.set(url,new TextEncoder().encode(raw));
   out[role]={url,sha:await sha256(raw)};
  }
  return out;
 }
 return {...f,make,bundle,v25Tip,recoveryDatabase,issuer,issuerHost,cfg};
}
async function withRecovery(fn){const f=await recoveryFixture();try{await fn(f);}finally{f.close();}}

async function retentionFixture(){
 const f=await recoveryFixture();
 const v26=f.make(),v26Tip=(await v26.consume(await f.bundle())).hash;
 const retentionDatabase=join(f.root,"retained-v27.sqlite");
 const holderKeys={},keys={};
 const holderHosts={"holder-a":"holder-a.example.com","holder-b":"holder-b.example.net"};
 const holderOperators={"holder-a":"keeper-alpha","holder-b":"keeper-beta"};
 for(const holder of ["holder-a","holder-b"]){
  const k=await key();keys[holder]=k.pair;holderKeys[holder]=k.anchor;
 }
 const v26Config={...f.cfg,trustedTip:null};
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);return f.originals.get(url);};
 const cfg={v26Config,v26Tip,holderKeys,holderHosts,holderOperators,
  fetchBytes,databasePath:retentionDatabase};
 const make=(over={})=>new RetainedRecoveryV27({...cfg,...over});
 const source=sqliteCommand(f.recoveryDatabase,{op:"read"});
 const snapshotSha=await sha256(canonical(source.snapshot));
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const holder of ["holder-a","holder-b"]){
   const statement=retainedRecoveryStatement({holder,
    operator:over.operator?.[holder]??holderOperators[holder],
    sourceTip:over.sourceTip??v26Tip,sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    challenge:over.challenge?.[holder]??("retention-"+holder+"-"+epoch+"-challenge-0001")});
   const raw=await sign(statement,keys[holder]);
   const url="https://"+holderHosts[holder]+"/checkpoint/"+holder+"-"+(++serial)+".json";
   f.originals.set(url,new TextEncoder().encode(raw));
   entries[holder]={url,sha:await sha256(raw)};
  }
  return entries;
 }
 return {...f,make,pair,cfg,v26Tip,retentionDatabase,holderKeys,holderHosts,
  holderOperators,snapshotSha};
}
async function withRetention(fn){const f=await retentionFixture();try{await fn(f);}finally{f.close();}}

async function escrowFixture(){
 const f=await retentionFixture();
 const v27=f.make(),v27Tip=(await v27.attest(await f.pair())).hash;
 const escrowDatabase=join(f.root,"escrow-v28.sqlite");
 const keys={},escrowKeys={};
 const escrowHosts={"escrow-a":"escrow-a.example.com","escrow-b":"escrow-b.example.net"};
 const escrowOperators={"escrow-a":"escrow-alpha","escrow-b":"escrow-beta"};
 for(const role of ["escrow-a","escrow-b"]){
  const k=await key();keys[role]=k.pair;escrowKeys[role]=k.anchor;
 }
 const v27Config={...f.cfg,trustedTip:null};
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);return f.originals.get(url);};
 const config={v27Config,v27Tip,escrowKeys,escrowHosts,escrowOperators,fetchBytes,
  databasePath:escrowDatabase};
 const make=(extra={})=>new ReciprocalEscrowV28({...config,...extra});
 const source=sqliteCommand(f.retentionDatabase,{op:"read"});
 const snapshotSha=await sha256(canonical(source.snapshot));
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const role of ["escrow-a","escrow-b"]){
   const peer=role==="escrow-a"?"escrow-b":"escrow-a";
   const statement=escrowStatement({role,operator:over.operator?.[role]??escrowOperators[role],
    sourceTip:over.sourceTip??v27Tip,sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,
    peerFingerprint:over.peerFingerprint?.[role]??escrowKeys[peer].fingerprint,
    epoch,previous,nonce:over.nonce?.[role]??("escrow-"+role+"-"+epoch+"-nonce-0001")});
   const raw=await sign(statement,keys[role]);
   const url="https://"+escrowHosts[role]+"/escrow/"+role+"-"+(++serial)+".json";
   f.originals.set(url,new TextEncoder().encode(raw));
   entries[role]={url,sha:await sha256(raw)};
  }
  return entries;
 }
 return {...f,make,pair,config,v27Tip,escrowDatabase,escrowKeys,escrowHosts,escrowOperators,keys};
}
async function withEscrow(fn){const f=await escrowFixture();try{await fn(f);}finally{f.close();}}

async function coldFixture(){
 const f=await escrowFixture();
 const v28=f.make(),v28Tip=(await v28.attest(await f.pair())).hash;
 const recoveryDatabase=join(f.root,"coldstart-v29.sqlite");
 const issuer=await key(),issuerName="coldstart-issuer-alpha",issuerHost="coldstart.example.edu";
 const v28Config={...f.config,trustedTip:null};
 const fetchBytes=async(url,host)=>{assert.equal(new URL(url).hostname,host);return f.originals.get(url);};
 const cfg={v28Config,v28Tip,issuerName,issuerHost,issuerAnchor:issuer.anchor,
   fetchBytes,databasePath:recoveryDatabase};
 const make=(x={})=>new ColdStartRecoveryV29({...cfg,...x});
 const state=sqliteCommand(f.escrowDatabase,{op:"read"});
 const snapshotSha=await sha256(canonical(state.snapshot));
 let serial=0;
 async function bundle(epoch=1,previous=null,over={}){
  const nonce=over.nonce??("cold-start-challenge-"+epoch+"-fresh-00001");
  const statement=coldStartChallenge({issuer:issuerName,tip:over.tip??v28Tip,
   version:over.version??state.version,snapshotSha:over.snapshotSha??snapshotSha,
   epoch,previous,nonce});
  const raw=await sign(statement,issuer.pair);
  const issue={url:"https://"+issuerHost+"/issue/"+(++serial)+".json",sha:await sha256(raw)};
  f.originals.set(issue.url,new TextEncoder().encode(raw));
  const out={issue};
  for(const role of ["escrow-a","escrow-b"]){
   const reply=coldStartResponse({role,operator:over.operator?.[role]??f.escrowOperators[role],
    issueSha:over.issueSha??issue.sha,issuer:issuerName,
    tip:over.tip??v28Tip,version:over.version??state.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    nonce:over.replyNonce?.[role]??nonce});
   const body=await sign(reply,f.keys[role]);
   const url="https://"+f.escrowHosts[role]+"/coldstart/"+role+"-"+serial+".json";
   f.originals.set(url,new TextEncoder().encode(body));
   out[role]={url,sha:await sha256(body)};
  }
  return out;
 }
 return {...f,make,bundle,issuer,issuerHost,v28Tip,recoveryDatabase,cfg};
}
async function withCold(fn){const f=await coldFixture();try{await fn(f);}finally{f.close();}}

async function intakeFixture(){
 const f=await coldFixture(),v29=f.make(),v29Tip=(await v29.consume(await f.bundle())).hash;
 const intakeDb=join(f.root,"external-v30.sqlite"),ks={},anchors={};
 const operators={"custody-a":"separate-alpha","custody-b":"separate-beta"};
 const sites={"custody-a":"custody-a.example.com","custody-b":"custody-b.example.net"};
 const distinct={"custody-a":new Map(),"custody-b":new Map()};
 for(const role of ["custody-a","custody-b"]){
  const k=await key();ks[role]=k.pair;anchors[role]=k.anchor;
 }
 const transports={
  "custody-a":async(url,host)=>{assert.equal(new URL(url).hostname,host);return distinct["custody-a"].get(url);},
  "custody-b":async(url,host)=>{assert.equal(new URL(url).hostname,host);return distinct["custody-b"].get(url);}
 };
 const v29Config={...f.cfg,trustedTip:null};
 const config={v29Config,v29Tip,anchors,hosts:sites,operators,transports,databasePath:intakeDb};
 const make=(extra={})=>new ExternalCustodyIntakeV30({...config,...extra});
 const source=sqliteCommand(f.recoveryDatabase,{op:"read"}),snapshotSha=await sha256(canonical(source.snapshot));
 let serial=0;
 async function pair(epoch=1,previous=null,over={}){
  const entries={};
  for(const role of ["custody-a","custody-b"]){
   const st=custodyReadbackStatement({role,operator:over.operator?.[role]??operators[role],
    tip:over.tip??v29Tip,version:over.version??source.version,snapshotSha:over.snapshotSha??snapshotSha,
    receiptSha:over.receiptSha??v29Tip,epoch,previous,
    challenge:over.challenge?.[role]??("custody-"+role+"-"+epoch+"-challenge-000001")});
   const body=await sign(st,ks[role]);
   const url="https://"+sites[role]+"/readback/"+role+"-"+(++serial)+".json";
   distinct[role].set(url,new TextEncoder().encode(body));entries[role]={url,sha:await sha256(body)};
  }
  return entries;
 }
 return {...f,make,pair,config,intakeDb,operators,sites,distinct,anchors};
}
async function withIntake(fn){const f=await intakeFixture();try{await fn(f);}finally{f.close();}}

async function administratorFixture(){
 const f=await intakeFixture();
 const v30=f.make(),v30Tip=(await v30.admit(await f.pair())).hash;
 const adminDb=join(f.root,"admin-v31.sqlite"),roots={},keys={};
 const administrators={"custody-a":"admin-alpha","custody-b":"admin-beta"};
 const originals={"custody-a":new Map(),"custody-b":new Map()};
 for(const role of ["custody-a","custody-b"]){
  const k=await key();keys[role]=k.pair;roots[role]=k.anchor;
 }
 const transports={
  "custody-a":async(url,host)=>{assert.equal(new URL(url).hostname,host);return originals["custody-a"].get(url);},
  "custody-b":async(url,host)=>{assert.equal(new URL(url).hostname,host);return originals["custody-b"].get(url);}
 };
 const config={v30Config:f.config,v30Tip,roots,administrators,transports,databasePath:adminDb};
 const make=(changes={})=>new AdministratorEnrollmentV31({...config,...changes});
 const src=sqliteCommand(f.intakeDb,{op:"read"});
 const snapshotSha=await sha256(canonical(src.snapshot));
 let sequence=0;
 async function pair(epoch=1,previous=null,over={}){
  const result={};
  for(const role of ["custody-a","custody-b"]){
   const st=administratorStatement({
    role,administrator:over.administrator?.[role]??administrators[role],
    operator:over.operator?.[role]??f.operators[role],
    host:over.host?.[role]??f.sites[role],
    subjectHex:over.subjectHex?.[role]??f.anchors[role].publicHex,
    subjectFingerprint:over.subjectFingerprint?.[role]??f.anchors[role].fingerprint,
    sourceTip:over.sourceTip??v30Tip,sourceVersion:over.version??src.version,
    snapshotSha:over.snapshotSha??snapshotSha,epoch,previous,
    challenge:over.challenge?.[role]??("administrator-"+role+"-"+epoch+"-nonce-000001")});
   const body=await sign(st,keys[role]);
   const url="https://"+f.sites[role]+"/admin/"+role+"-"+(++sequence)+".json";
   originals[role].set(url,new TextEncoder().encode(body));
   result[role]={url,sha:await sha256(body)};
  }
  return result;
 }
 return {...f,make,pair,adminDb,config,originals,roots,administrators};
}
async function withAdmin(fn){const f=await administratorFixture();try{await fn(f);}finally{f.close();}}

async function offhostFixture(){
 const f=await administratorFixture();
 const v31=f.make(),v31Tip=(await v31.enroll(await f.pair())).hash;
 const offhostDb=join(f.root,"offhost-v32.sqlite");
 const anchors={},keys={},originals={"anchor-a":new Map(),"anchor-b":new Map()};
 const operators={"anchor-a":"archivist-alpha","anchor-b":"archivist-beta"};
 const sites={"anchor-a":"highwater-a.example.org","anchor-b":"highwater-b.example.net"};
 for(const role of ["anchor-a","anchor-b"]){
  const k=await key();anchors[role]=k.anchor;keys[role]=k.pair;
 }
 const transports={
  "anchor-a":async(url,host)=>{assert.equal(new URL(url).hostname,host);return originals["anchor-a"].get(url);},
  "anchor-b":async(url,host)=>{assert.equal(new URL(url).hostname,host);return originals["anchor-b"].get(url);}
 };
 const config={v31Config:f.config,v31Tip,anchors,hosts:sites,operators,
  transports,databasePath:offhostDb};
 const make=(over={})=>new OffhostHighwaterV32({...config,...over});
 const source=sqliteCommand(f.adminDb,{op:"read"});
 const snapshotSha=await sha256(canonical(source.snapshot));let seq=0;
 async function pair(epoch=1,previous=null,over={}){
  const out={};
  for(const role of ["anchor-a","anchor-b"]){
   const peer=role==="anchor-a"?"anchor-b":"anchor-a";
   const st=offhostStatement({role,operator:over.operator?.[role]??operators[role],
    sourceTip:over.sourceTip??v31Tip,sourceVersion:over.version??source.version,
    snapshotSha:over.snapshotSha??snapshotSha,
    peerFingerprint:over.peerFingerprint?.[role]??anchors[peer].fingerprint,
    epoch,previous,nonce:over.nonce?.[role]??("offhost-"+role+"-"+epoch+"-nonce-000001")});
   const raw=await sign(st,keys[role]);
   const url="https://"+sites[role]+"/highwater/"+role+"-"+(++seq)+".json";
   originals[role].set(url,new TextEncoder().encode(raw));out[role]={url,sha:await sha256(raw)};
  }
  return out;
 }
 return {...f,make,pair,config,offhostDb,anchors,sites,operators,offhostOriginals:originals};
}
async function withOffhost(fn){const f=await offhostFixture();try{await fn(f);}finally{f.close();}}

const fakeResponse=(url,bytes,over={})=>({
 ok:true,status:200,url,redirected:false,type:"basic",
 headers:{get:()=>null},arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),
 ...over
});
async function liveFixture(){
 const f=await offhostFixture(),v32=f.make();
 const pair=await f.pair(),v32Tip=(await v32.attest(pair)).hash;
 const readFor=role=>async(url,opts)=>{
  assert.equal(opts.redirect,"error");
  assert.equal(opts.credentials,"omit");
  return fakeResponse(url,f.offhostOriginals[role].get(url));
 };
 const fetchImpls={"anchor-a":readFor("anchor-a"),"anchor-b":readFor("anchor-b")};
 const config={v32Config:f.config,v32Tip,fetchImpls,expectedOriginals:pair};
 const make=(over={})=>new LiveOriginalGateV33({...config,...over});
 return {...f,make,config,pair,v32Tip,fetchImpls};
}
async function withLive(fn){const f=await liveFixture();try{await fn(f);}finally{f.close();}}
test("live transport rejects HTTP downgrade",async()=>{
 await assert.rejects(strictLiveOriginal("http://x.example.org/o","x.example.org"),BraceHold);
});
test("live transport rejects unexpected URL and hostname",async()=>{
 await assert.rejects(strictLiveOriginal("https://x.example.net/o","x.example.org"),BraceHold);
});
test("live transport uses redirect error and credential omit",async()=>{
 let options;
 const url="https://x.example.org/o";
 const bytes=new TextEncoder().encode("one");
 const ret=await strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async(u,o)=>{options=o;return fakeResponse(u,bytes);}
 });
 assert.equal(options.redirect,"error");assert.equal(options.credentials,"omit");
 assert.deepEqual(ret,bytes);
});
test("live transport blocks redirects and different final URL",async()=>{
 const url="https://x.example.org/o",bytes=new TextEncoder().encode("hello");
 await assert.rejects(strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async()=>fakeResponse("https://evil.example.org/o",bytes)
 }),BraceHold);
 await assert.rejects(strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async()=>fakeResponse(url,bytes,{redirected:true})
 }),BraceHold);
});
test("live transport blocks failed status and opaque response",async()=>{
 const url="https://x.example.org/o",bytes=new TextEncoder().encode("hello");
 await assert.rejects(strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async()=>fakeResponse(url,bytes,{status:404,ok:false})
 }),BraceHold);
 await assert.rejects(strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async()=>fakeResponse(url,bytes,{type:"opaque"})
 }),BraceHold);
});
test("live transport denies huge content length",async()=>{
 const url="https://x.example.org/o";
 await assert.rejects(strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async()=>fakeResponse(url,new Uint8Array([1]),{
   headers:{get:()=>String(65537)}
  })
 }),BraceHold);
});
test("live transport denies body exceeding ceiling",async()=>{
 const url="https://x.example.org/o";
 await assert.rejects(strictLiveOriginal(url,"x.example.org",{
  fetchImpl:async()=>fakeResponse(url,new Uint8Array(65537))
 }),BraceHold);
});
test("live transport denies network failure",async()=>{
 await assert.rejects(strictLiveOriginal("https://x.example.org/o","x.example.org",{
  fetchImpl:async()=>{throw new Error("TLS failed");}
 }),BraceHold);
});
test("signed v32 originals qualify through two independent fetch adapters",()=>withLive(async f=>{
 const r=await f.make().qualify();
 assert.equal(r.historicalPairs,1);assert.equal(r.liveOriginalReadbackVerified,true);
 assert.equal(r.syntheticTestMode,true);assert.equal(r.externalFinality,"HOLD");
}));
test("caller missing pinned v32 tip is denied",()=>withLive(async f=>{
 assert.throws(()=>f.make({v32Tip:null}),BraceHold);
}));
test("caller pinned digest conflict blocks qualification",()=>withLive(async f=>{
 const expectedOriginals=structuredClone(f.pair);
 expectedOriginals["anchor-b"].sha="f".repeat(64);
 await assert.rejects(f.make({expectedOriginals}).qualify(),BraceHold);
}));
test("same fetch function for two hosts is denied",()=>withLive(async f=>{
 const fn=f.fetchImpls["anchor-a"];
 assert.throws(()=>f.make({fetchImpls:{"anchor-a":fn,"anchor-b":fn}}),BraceHold);
}));
test("remote original mutation blocks full historical requalification",()=>withLive(async f=>{
 f.offhostOriginals["anchor-a"].set(f.pair["anchor-a"].url,new TextEncoder().encode("mutated"));
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("missing witness original blocks qualification",()=>withLive(async f=>{
 f.offhostOriginals["anchor-b"].delete(f.pair["anchor-b"].url);
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("historical administrator original mutation blocks live qualification",()=>withLive(async f=>{
 for(const [url] of f.originals["custody-a"]){
  f.originals["custody-a"].set(url,new TextEncoder().encode("mutated"));break;
 }
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("wrong hostname within independently pinned last-original pair is denied",()=>withLive(async f=>{
 const expectedOriginals=structuredClone(f.pair);
 expectedOriginals["anchor-a"].url="https://forged.example.net/witness.json";
 assert.throws(()=>f.make({expectedOriginals}),BraceHold);
}));
test("mutating original between two reads is detected",()=>withLive(async f=>{
 let count=0;
 const fetchImpls={...f.fetchImpls,
  "anchor-a":async url=>{
    count++;
    const data=f.offhostOriginals["anchor-a"].get(url);
    return fakeResponse(url,count%2===0?new TextEncoder().encode("changed"):data);
  }};
 await assert.rejects(f.make({fetchImpls}).qualify(),BraceHold);
}));
test("freshly constructed verifier still requires exact externally pinned original",()=>withLive(async f=>{
 const expectedOriginals=structuredClone(f.pair);
 expectedOriginals["anchor-a"].url="https://highwater-a.example.org/highwater/alternate-original.json";
 await assert.rejects(f.make({expectedOriginals}).qualify(),BraceHold);
}));
test("strict transport simulated success does not assert independent custody",()=>withLive(async f=>{
 const s=await f.make().qualify();
 assert.equal(s.independentAdministratorsProven,false);
 assert.equal(s.offHostPowerLossProven,false);
 assert.equal(s.externalFinality,"HOLD");
}));
