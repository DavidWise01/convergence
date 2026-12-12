/* BRACE v19 — two-role original issuer/response succession.
 * Two out-of-band pinned Ed25519 enrollment keys, exact signed original URLs,
 * caller-pinned source and audit tip, SQLite CAS and re-fetch on every reopen.
 * Different keys/URLs do NOT establish independent administration.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {originalReadback} from "./brace-published-v5.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/DUAL-AUTHORITY/v19",H=/^[0-9a-f]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ok=(v,m)=>{if(!v)stop(m);};
const exact=(v,ks)=>ok(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===ks.slice().sort().join("|"),"unexpected fields");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{stop("bad canonical JSON");}
 ok(canonical(x)===s,"noncanonical original");return x;};
const unhex=s=>{ok(typeof s==="string"&&/^(?:[0-9a-f]{2})+$/.test(s),"bad hex");
 return Uint8Array.from(s.match(/../g).map(h=>parseInt(h,16)));};
export function issuerStatement({sourceTip,epoch,previous,nonce,custodian}){
 ok(H.test(sourceTip)&&Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311,"issuer epoch/source");
 ok(previous===null||H.test(previous),"issuer predecessor");
 ok(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"issuer nonce");
 ok(typeof custodian==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(custodian),"custodian");
 return canonical({domain:D+"/ISSUE",sourceTip,epoch,previous,nonce,custodian});
}
export function responseStatement({sourceTip,epoch,previous,nonce,issuerSha,retainedTip,custodian}){
 issuerStatement({sourceTip,epoch,previous,nonce,custodian});
 ok(H.test(issuerSha)&&H.test(retainedTip),"response missing original/hash");
 return canonical({domain:D+"/RESPOND",sourceTip,epoch,previous,nonce,issuerSha,retainedTip,custodian});
}
async function signedOriginal({url,sha,anchor,expectedDomain,fetchBytes}){
 const original=await originalReadback(url,sha,fetchBytes);
 const envelope=parse(original);exact(envelope,["statement","signature"]);
 ok(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
 /^[0-9a-f]{128}$/.test(envelope.signature),"signature format");
 const statement=parse(envelope.statement);
 ok(statement.domain===expectedDomain,"signed domain substitution");
 exact(anchor,["publicHex","fingerprint"]);
 ok(/^[0-9a-f]{64}$/.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
 await sha256(anchor.publicHex)===anchor.fingerprint,"signer key substitution");
 let signed=false;
 try{
  const key=await crypto.subtle.importKey("raw",unhex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  signed=await crypto.subtle.verify("Ed25519",key,unhex(envelope.signature),
   new TextEncoder().encode(envelope.statement));
 }catch{stop("signature verification unavailable");}
 ok(signed,"signature invalid");
 return statement;
}
export class DualAuthorityV19{
 constructor({sourceTip,sourceVerify,databasePath,anchors,fetchBytes,trustedTip=null,maxRecords=1311}){
  ok(H.test(sourceTip)&&typeof sourceVerify==="function","pinned v18 source required");
  ok(anchors&&Object.keys(anchors).sort().join("|")==="custodian|issuer"&&
    anchors.custodian.publicHex!==anchors.issuer.publicHex,"two enrolled signing roles required");
  ok(typeof databasePath==="string"&&typeof fetchBytes==="function","storage/transport");
  ok(trustedTip===null||H.test(trustedTip),"audit pin");
  this.sourceTip=sourceTip;this.sourceVerify=sourceVerify;this.databasePath=databasePath;
  this.anchors=anchors;this.fetchBytes=fetchBytes;this.tip=trustedTip;
  this.maxRecords=maxRecords;this.hold=false;
 }
 async validate(pair,epoch,previous,seenNonces){
  exact(pair,["issuerUrl","issuerSha","responseUrl","responseSha"]);
  ok(pair.issuerUrl!==pair.responseUrl&&pair.issuerSha!==pair.responseSha,"same original or endpoint");
  const issuer=await signedOriginal({url:pair.issuerUrl,sha:pair.issuerSha,anchor:this.anchors.issuer,
   expectedDomain:D+"/ISSUE",fetchBytes:this.fetchBytes});
  const response=await signedOriginal({url:pair.responseUrl,sha:pair.responseSha,anchor:this.anchors.custodian,
   expectedDomain:D+"/RESPOND",fetchBytes:this.fetchBytes});
  exact(issuer,["domain","sourceTip","epoch","previous","nonce","custodian"]);
  exact(response,["domain","sourceTip","epoch","previous","nonce","issuerSha","retainedTip","custodian"]);
  ok(issuerStatement(issuer)===canonical(issuer)&&
    responseStatement(response)===canonical(response),"invalid issuer or response statement");
  ok(issuer.sourceTip===this.sourceTip&&response.sourceTip===this.sourceTip&&
    issuer.epoch===epoch&&response.epoch===epoch&&
    issuer.previous===previous&&response.previous===previous&&
    response.nonce===issuer.nonce&&response.custodian===issuer.custodian&&
    response.issuerSha===pair.issuerSha&&response.retainedTip===this.sourceTip,
    "signed issue/response succession mismatch");
  ok(!seenNonces.has(issuer.nonce),"challenge replay");
  return issuer.nonce;
 }
 async reopen(){
  ok(!this.hold,"session HOLD");
  try{
   ok(await this.sourceVerify(this.sourceTip)===true,"v18 source requalification failed");
   const state=sqliteCommand(this.databasePath,{op:"read"});
   ok(state.snapshot?.trustedTip===this.tip&&state.snapshot.maxRecords===this.maxRecords,
    "caller audit highwater mismatch");
   const ledger=new BraceLedger(state.snapshot);await ledger.verify();
   const used=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i];
    ok(r.kind==="observe"&&r.evidence.length===2,"invalid dual receipt");
    const note=parse(r.note);exact(note,["domain","issuerUrl","issuerSha","responseUrl","responseSha"]);
    ok(note.domain===D&&note.issuerSha===r.evidence[0]&&
      note.responseSha===r.evidence[1],"retained signed receipt mismatch");
    const nonce=await this.validate({
      issuerUrl:note.issuerUrl,issuerSha:note.issuerSha,
      responseUrl:note.responseUrl,responseSha:note.responseSha
    },i+1,r.previous,used);
    used.add(nonce);
   }
   return {ledger,version:state.version,used};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async admit(pair){
  const {ledger,version,used}=await this.reopen();
  try{
   const nonce=await this.validate(pair,ledger.records.length+1,ledger.trustedTip,used);
   ok(!used.has(nonce),"repeated challenge");
   const r=await ledger.append({kind:"observe",evidence:[pair.issuerSha,pair.responseSha],
    note:canonical({domain:D,...pair})});
   const snap=ledger.snapshot();
   ok(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,
    "competing atomic admission");
   const read=sqliteCommand(this.databasePath,{op:"read"});
   ok(read.version===version+1&&canonical(read.snapshot)===canonical(snap),
    "ambiguous CAS acknowledgement");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {dualSignedEpochs:ledger.records.length,independentAdministratorsProven:false,
    independentlyRetainedOriginalsProven:false,externalFinality:"HOLD"};
 }
}
