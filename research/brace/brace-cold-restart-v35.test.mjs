import {ColdRestartEvidenceV35,coldRestartStatement} from "./brace-cold-restart-v35.mjs";
import {OperatorEvidenceV34,governanceStatement} from "./brace-governance-v34.mjs";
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

async function governanceFixture(){
 const f=await liveFixture();
 const governanceRoots={},keys={},govOriginals={"anchor-a":new Map(),"anchor-b":new Map()};
 const governanceHosts={"anchor-a":"governance-a.example.org","anchor-b":"governance-b.example.net"};
 const authorities={"anchor-a":"admin-a-independent-claim","anchor-b":"admin-b-independent-claim"};
 const governanceOriginals={};
 const governanceFetchImpls={};
 for(const role of ["anchor-a","anchor-b"]){
  const k=await key();keys[role]=k.pair;governanceRoots[role]=k.anchor;
 }
 for(const role of ["anchor-a","anchor-b"]){
  const statement=governanceStatement({
   role,authority:authorities[role],operator:f.operators[role],origin:f.sites[role],
   subjectKey:f.anchors[role].publicHex,subjectFingerprint:f.anchors[role].fingerprint,
   checkpointUrl:f.pair[role].url,checkpointSha:f.pair[role].sha,
   retainedTip:f.v32Tip,challenge:"governance-challenge-"+role+"-000001"
  });
  const raw=await sign(statement,keys[role]);
  const url="https://"+governanceHosts[role]+"/governance/"+role+".json";
  governanceOriginals[role]={url,sha:await sha256(raw)};
  govOriginals[role].set(url,new TextEncoder().encode(raw));
  governanceFetchImpls[role]=async(u)=>fakeResponse(u,govOriginals[role].get(u));
 }
 const config={v33Config:f.config,governanceRoots,authorities,governanceOriginals,
  governanceHosts,fetchImpls:governanceFetchImpls};
 const make=(changes={})=>new OperatorEvidenceV34({...config,...changes});
 return {...f,make,governanceConfig:config,governanceRoots,governanceHosts,
  governanceOriginals,governanceFetchImpls,govOriginals,authorities,governanceKeys:keys};
}
async function withGovernance(fn){const f=await governanceFixture();try{await fn(f);}finally{f.close();}}

async function restartFixture(){
 const f=await governanceFixture(),roots={},keys={};
 const readbackHosts={"anchor-a":"restart-a.example.org","anchor-b":"restart-b.example.net"};
 const readbackOriginals={},originalBytes={"anchor-a":new Map(),"anchor-b":new Map()};
 const fetchImpls={};
 for(const role of ["anchor-a","anchor-b"]){
  const k=await key();roots[role]=k.anchor;keys[role]=k.pair;
 }
 for(const role of ["anchor-a","anchor-b"]){
  const statement=coldRestartStatement({
   role,operator:f.operators[role],administrator:f.authorities[role],
   retainedTip:f.v32Tip,checkpointSha:f.pair[role].sha,
   governanceSha:f.governanceOriginals[role].sha,
   beforeBoot:"boot-before-"+role+"-00000001",afterBoot:"boot-after-"+role+"-00000001",
   sequence:1,challenge:"restart-challenge-"+role+"-00001"
  });
  const raw=await sign(statement,keys[role]);
  const url="https://"+readbackHosts[role]+"/recovery/"+role+".json";
  readbackOriginals[role]={url,sha:await sha256(raw)};
  originalBytes[role].set(url,new TextEncoder().encode(raw));
  fetchImpls[role]=async u=>fakeResponse(u,originalBytes[role].get(u));
 }
 const config={v34Config:f.governanceConfig,readbackOriginals,
  readbackRoots:roots,readbackHosts,fetchImpls};
 const make=(more={})=>new ColdRestartEvidenceV35({...config,...more});
 return {...f,make,restartConfig:config,readbackOriginals,readbackHosts,
  restartRoots:roots,restartKeys:keys,restartBytes:originalBytes,restartFetch:fetchImpls};
}
async function withRestart(fn){const f=await restartFixture();try{await fn(f);}finally{f.close();}}
test("missing real restart evidence explicitly remains HOLD",()=>withRestart(async f=>{
 const r=await f.make({readbackOriginals:null,readbackRoots:null,readbackHosts:null,fetchImpls:null}).qualify();
 assert.equal(r.missingIndependentEvidence,true);
 assert.equal(r.externalFinality,"HOLD");
}));
test("two signed restart observations bind v34 governance and v32 highwater",()=>withRestart(async f=>{
 const r=await f.make().qualify();
 assert.equal(r.signedRestartObservations,2);
 assert.equal(r.physicalRestartProven,false);
 assert.equal(r.externalFinality,"HOLD");
}));
test("missing original is refused",()=>withRestart(async f=>{
 f.restartBytes["anchor-b"].delete(f.readbackOriginals["anchor-b"].url);
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("altered original is refused",()=>withRestart(async f=>{
 f.restartBytes["anchor-a"].set(f.readbackOriginals["anchor-a"].url,new TextEncoder().encode("changed"));
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("pinned digest substitution is refused",()=>withRestart(async f=>{
 const readbackOriginals=structuredClone(f.readbackOriginals);
 readbackOriginals["anchor-b"].sha="f".repeat(64);
 await assert.rejects(f.make({readbackOriginals}).qualify(),BraceHold);
}));
test("shared restart transport is rejected",()=>withRestart(async f=>{
 const fetchImpls={...f.restartFetch,"anchor-b":f.restartFetch["anchor-a"]};
 assert.throws(()=>f.make({fetchImpls}),BraceHold);
}));
test("shared restart root is rejected",()=>withRestart(async f=>{
 const readbackRoots=structuredClone(f.restartRoots);
 readbackRoots["anchor-b"].publicHex=readbackRoots["anchor-a"].publicHex;
 assert.throws(()=>f.make({readbackRoots}),BraceHold);
}));
test("wrong hostname is rejected",()=>withRestart(async f=>{
 const readbackHosts={...f.readbackHosts,"anchor-a":"wrong.example.org"};
 assert.throws(()=>f.make({readbackHosts}),BraceHold);
}));
test("missing governance original blocks restart evidence",()=>withRestart(async f=>{
 f.govOriginals["anchor-b"].delete(f.governanceOriginals["anchor-b"].url);
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("changed historical v32 witness blocks restart evidence",()=>withRestart(async f=>{
 f.offhostOriginals["anchor-a"].set(f.pair["anchor-a"].url,new TextEncoder().encode("bad"));
 await assert.rejects(f.make().qualify(),BraceHold);
}));
test("changed remote bytes between reads is denied",()=>withRestart(async f=>{
 let n=0;const fetchImpls={...f.restartFetch,"anchor-b":async u=>{
  n++;return fakeResponse(u,n%2?f.restartBytes["anchor-b"].get(u):new TextEncoder().encode("fork"));
 }};
 await assert.rejects(f.make({fetchImpls}).qualify(),BraceHold);
}));
test("restart evidence never promotes independence or physical survival",()=>withRestart(async f=>{
 const r=await f.make().qualify();
 assert.equal(r.independentOperationProven,false);
 assert.equal(r.physicalRestartProven,false);
 assert.equal(r.externalFinality,"HOLD");
}));
