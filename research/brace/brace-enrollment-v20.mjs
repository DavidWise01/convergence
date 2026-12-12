/* BRACE v20 — independently PINNED enrollment authorization originals.
 * Authoritative keys, signed-original URL and SHA must be supplied out of band.
 * Two different root keys do not prove distinct administrators.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {originalReadback} from "./brace-published-v5.mjs";
import {DualAuthorityV19} from "./brace-dual-authority-v19.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/ENROLLMENT/v20",H=/^[a-f0-9]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)stop(m);};
const strict=(v,fields)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===fields.slice().sort().join("|"),"unexpected enrollment fields");
const parse=s=>{let v;try{v=JSON.parse(s);}catch{stop("invalid enrollment JSON");}
 ck(canonical(v)===s,"noncanonical original");return v;};
const unhex=x=>{ck(typeof x==="string"&&/^(?:[a-f0-9]{2})+$/.test(x),"bad signature hex");
 return Uint8Array.from(x.match(/../g).map(y=>parseInt(y,16)));};
export function enrollmentStatement({role,authority,sourceTip,subjectPublicHex,subjectFingerprint,epoch,previous,scope}){
 ck(["issuer","custodian"].includes(role),"invalid role");
 ck(typeof authority==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(authority),"authority name");
 ck(H.test(sourceTip)&&/^[a-f0-9]{64}$/.test(subjectPublicHex)&&
  H.test(subjectFingerprint),"malformed enrollment hashes");
 ck(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311,"epoch");
 ck(previous===null||H.test(previous),"predecessor");
 ck(scope==="BRACE/v19/ISSUE"||scope==="BRACE/v19/RESPOND","unrecognized scope");
 ck(scope===(role==="issuer"?"BRACE/v19/ISSUE":"BRACE/v19/RESPOND"),"role/scope mismatch");
 return canonical({domain:D,role,authority,sourceTip,subjectPublicHex,subjectFingerprint,epoch,previous,scope});
}
async function validateOriginal({role,authority,sourceTip,subject,root,entry,fetchBytes}){
 strict(entry,["url","sha"]);
 const original=await originalReadback(entry.url,entry.sha,fetchBytes);
 const envelope=parse(original);strict(envelope,["statement","signature"]);
 ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
 /^[a-f0-9]{128}$/.test(envelope.signature),"malformed signed enrollment");
 const stmt=parse(envelope.statement);
 strict(stmt,["domain","role","authority","sourceTip","subjectPublicHex","subjectFingerprint","epoch","previous","scope"]);
 ck(stmt.domain===D&&enrollmentStatement(stmt)===envelope.statement,"invalid enrollment statement");
 strict(root,["publicHex","fingerprint"]);
 strict(subject,["publicHex","fingerprint"]);
 ck(stmt.role===role&&stmt.authority===authority&&stmt.sourceTip===sourceTip&&
  stmt.subjectPublicHex===subject.publicHex&&stmt.subjectFingerprint===subject.fingerprint,
  "signed enrollment does not match independently supplied identity");
 ck(/^[a-f0-9]{64}$/.test(root.publicHex)&&H.test(root.fingerprint)&&
  await sha256(root.publicHex)===root.fingerprint&&
  await sha256(subject.publicHex)===subject.fingerprint,"enrolled key substitution");
 let verified=false;
 try{
  const key=await crypto.subtle.importKey("raw",unhex(root.publicHex),{name:"Ed25519"},false,["verify"]);
  verified=await crypto.subtle.verify("Ed25519",key,unhex(envelope.signature),
   new TextEncoder().encode(envelope.statement));
 }catch{stop("Ed25519 verification unavailable");}
 ck(verified,"enrollment root signature invalid");
 return stmt;
}
export class AuthorityEnrollmentV20{
 constructor({v19Config,v19Tip,rootAnchors,authorities,entries,fetchBytes,
  databasePath,trustedTip=null,maxRecords=1311}){
  ck(v19Config&&H.test(v19Tip)&&typeof fetchBytes==="function","pinned v19 source required");
  ck(rootAnchors&&Object.keys(rootAnchors).sort().join("|")==="custodian|issuer"&&
    rootAnchors.issuer.publicHex!==rootAnchors.custodian.publicHex,"separate root enrollment keys required");
  ck(authorities&&Object.keys(authorities).sort().join("|")==="custodian|issuer","authority identities required");
  ck(entries&&Object.keys(entries).sort().join("|")==="custodian|issuer","two signed enrollments required");
  ck(v19Config.databasePath!==databasePath,"source and enrollment journals must differ");
  ck(trustedTip===null||H.test(trustedTip),"caller journal pin invalid");
  this.v19Config=v19Config;this.v19Tip=v19Tip;this.rootAnchors=rootAnchors;
  this.authorities=authorities;this.entries=entries;this.fetchBytes=fetchBytes;
  this.databasePath=databasePath;this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   const v19=await new DualAuthorityV19({...this.v19Config,trustedTip:this.v19Tip}).reopen();
   ck(v19.ledger.records.length>=1,"signed v19 succession is empty");
   ck(this.authorities.issuer!==this.authorities.custodian,"same authority identity");
   const signed={};
   for(const role of ["issuer","custodian"]){
    signed[role]=await validateOriginal({role,authority:this.authorities[role],
     sourceTip:this.v19Tip,subject:this.v19Config.anchors[role],
     root:this.rootAnchors[role],entry:this.entries[role],fetchBytes:this.fetchBytes});
    ck(signed[role].epoch===1&&signed[role].previous===null,
      "unapproved enrollment succession");
   }
   ck(this.entries.issuer.url!==this.entries.custodian.url&&
      this.entries.issuer.sha!==this.entries.custodian.sha,"shared original enrollment");
   const state=sqliteCommand(this.databasePath,{op:"read"});
   ck(state.snapshot?.trustedTip===this.tip&&state.snapshot.maxRecords===this.maxRecords,
     "retained enrollment highwater rollback");
   const ledger=new BraceLedger(state.snapshot);await ledger.verify();
   ck(ledger.records.length<=1,"unexpected enrollment journal succession");
   for(const r of ledger.records){
    ck(r.kind==="observe"&&r.evidence.length===2,"bad enrollment receipt shape");
    const note=parse(r.note);
    strict(note,["domain","sourceTip","issuerSha","custodianSha"]);
    ck(note.domain===D&&note.sourceTip===this.v19Tip&&
      note.issuerSha===this.entries.issuer.sha&&note.custodianSha===this.entries.custodian.sha&&
      r.evidence[0]===note.issuerSha&&r.evidence[1]===note.custodianSha,
      "enrollment historical original differs");
   }
   return {ledger,version:state.version,signed};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async attest(){
  const {ledger,version}=await this.reopen();
  try{
   ck(ledger.records.length===0,"same enrollment already consumed");
   const r=await ledger.append({kind:"observe",evidence:[this.entries.issuer.sha,this.entries.custodian.sha],
    note:canonical({domain:D,sourceTip:this.v19Tip,issuerSha:this.entries.issuer.sha,
      custodianSha:this.entries.custodian.sha})});
   const snapshot=ledger.snapshot();
   ck(await sqliteCASStore(this.databasePath).compareAndSwap(version,snapshot)===true,"competing enrollment CAS");
   const read=sqliteCommand(this.databasePath,{op:"read"});
   ck(read.version===version+1&&canonical(read.snapshot)===canonical(snapshot),
      "ambiguous enrollment readback");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const x=await this.reopen();
  return {signedRoleEnrollments:2,retainedEnrollmentReceipts:x.ledger.records.length,
    cryptographicRootAuthorizationVerified:true,independentAdministrationProven:false,
    independentlyRetainedWitnessHighwaterProven:false,externalFinality:"HOLD"};
 }
}
