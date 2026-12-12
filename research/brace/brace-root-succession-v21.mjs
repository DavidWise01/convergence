/* BRACE v21 — root rotation and revocation bound to enrolled v20 history.
 * Initial root anchors are out-of-band pinned; each change is signed by
 * the currently active root. Rotation additionally requires new-root
 * counter-signature. Revocation is terminal. All originals re-fetched
 * and verified across restarts. Distinct keys are not independent custody.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {AuthorityEnrollmentV20} from "./brace-enrollment-v20.mjs";
import {originalReadback} from "./brace-published-v5.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/ROOT-SUCCESSION/v21",H=/^[a-f0-9]{64}$/;
const roles=["issuer","custodian"];
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const check=(v,m)=>{if(!v)fail(m);};
const exact=(x,ks)=>check(x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join("|")===
 ks.slice().sort().join("|"),"unexpected succession fields");
const parse=s=>{let a;try{a=JSON.parse(s);}catch{fail("malformed original");}
 check(canonical(a)===s,"noncanonical original");return a;};
const unhex=h=>{check(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"bad hex");
 return Uint8Array.from(h.match(/../g).map(v=>parseInt(v,16)));};
async function checkAnchor(a) {
 exact(a,["publicHex","fingerprint"]);
 check(/^[a-f0-9]{64}$/.test(a.publicHex)&&H.test(a.fingerprint)&&
   await sha256(a.publicHex)===a.fingerprint,"invalid pinned root key");
}
export function rootChangeStatement({role,authority,sourceTip,action,epoch,previous,nonce,oldFingerprint,newPublicHex,newFingerprint}){
 check(roles.includes(role)&&typeof authority==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(authority),"invalid role/authority");
 check(H.test(sourceTip)&&H.test(oldFingerprint),"invalid historical root");
 check(["rotate","revoke"].includes(action)&&Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311,"invalid action/epoch");
 check(previous===null||H.test(previous),"invalid predecessor");
 check(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"invalid nonce");
 check((action==="rotate"&&typeof newPublicHex==="string"&&/^[a-f0-9]{64}$/.test(newPublicHex)&&
    H.test(newFingerprint))||(action==="revoke"&&newPublicHex===null&&newFingerprint===null),
    "invalid successor root");
 return canonical({domain:D,role,authority,sourceTip,action,epoch,previous,nonce,
   oldFingerprint,newPublicHex,newFingerprint});
}
export function successorAcceptance({role,authority,sourceTip,epoch,previous,nonce,changeSha,newFingerprint}){
 check(roles.includes(role)&&typeof authority==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(authority),"invalid successor identity");
 check(H.test(sourceTip)&&H.test(changeSha)&&H.test(newFingerprint)&&
   Number.isSafeInteger(epoch)&&epoch>=1,"invalid successor pointers");
 check(previous===null||H.test(previous),"invalid predecessor");
 check(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"invalid nonce");
 return canonical({domain:D+"/ACCEPT",role,authority,sourceTip,epoch,previous,nonce,
  changeSha,newFingerprint});
}
async function verifyOriginal(url,sha,anchor,fetchBytes,domain){
 await checkAnchor(anchor);
 const original=await originalReadback(url,sha,fetchBytes);
 const env=parse(original);exact(env,["statement","signature"]);
 check(typeof env.statement==="string"&&typeof env.signature==="string"&&
  /^[a-f0-9]{128}$/.test(env.signature),"invalid signature");
 const statement=parse(env.statement);
 check(statement.domain===domain,"signed domain mismatch");
 let valid=false;
 try{
  const key=await crypto.subtle.importKey("raw",unhex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",key,unhex(env.signature),
    new TextEncoder().encode(env.statement));
 }catch{fail("signature verification unavailable");}
 check(valid,"original signature invalid");
 return {statement,original};
}
export class RootSuccessionV21{
 constructor({v20Config,v20Tip,roots,authorities,fetchBytes,databasePath,trustedTip=null,maxRecords=1311}){
  check(v20Config&&H.test(v20Tip)&&typeof fetchBytes==="function","pinned v20 required");
  check(roots&&Object.keys(roots).sort().join("|")==="custodian|issuer"&&
   roots.issuer.publicHex!==roots.custodian.publicHex,"separate initial root anchors required");
  check(authorities&&Object.keys(authorities).sort().join("|")==="custodian|issuer","initial authority identity required");
  check(databasePath!==v20Config.databasePath&&databasePath!==v20Config.v19Config.databasePath,
   "journal separation required");
  check(trustedTip===null||H.test(trustedTip),"caller highwater invalid");
  this.v20Config=v20Config;this.v20Tip=v20Tip;
  this.roots=roots;this.authorities=authorities;this.fetchBytes=fetchBytes;
  this.databasePath=databasePath;this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async validateChange(item,state,epoch,previous,used){
  exact(item,["changeUrl","changeSha","acceptUrl","acceptSha"]);
  check(item.changeUrl!==item.acceptUrl,"same original URL");
  const old=state.active;
  check(!state.revoked,"revoked root must not sign another change");
  const {statement:s}=await verifyOriginal(item.changeUrl,item.changeSha,old,this.fetchBytes,D);
  exact(s,["domain","role","authority","sourceTip","action","epoch","previous","nonce","oldFingerprint","newPublicHex","newFingerprint"]);
  check(rootChangeStatement(s)===canonical(s)&&s.role===state.role&&
   s.authority===state.authority&&s.sourceTip===this.v20Tip&&
   s.epoch===epoch&&s.previous===previous&&s.oldFingerprint===old.fingerprint,
   "root change predecessor or authority mismatch");
  check(!used.has(s.nonce),"global nonce replay");
  if(s.action==="rotate"){
   const next={publicHex:s.newPublicHex,fingerprint:s.newFingerprint};
   await checkAnchor(next);
   check(next.publicHex!==old.publicHex&&!state.history.has(next.fingerprint),
    "root key reuse or rollback");
   check(item.acceptUrl!==null&&item.acceptSha!==null&&
     item.acceptUrl!==item.changeUrl&&item.acceptSha!==item.changeSha,
     "missing fresh new-root acceptance");
   const {statement:a}=await verifyOriginal(item.acceptUrl,item.acceptSha,next,this.fetchBytes,D+"/ACCEPT");
   exact(a,["domain","role","authority","sourceTip","epoch","previous","nonce","changeSha","newFingerprint"]);
   check(successorAcceptance(a)===canonical(a)&&a.role===s.role&&a.authority===s.authority&&
    a.sourceTip===s.sourceTip&&a.epoch===s.epoch&&a.previous===s.previous&&
    a.nonce===s.nonce&&a.changeSha===item.changeSha&&a.newFingerprint===next.fingerprint,
    "new root did not acknowledge exact original");
   state.active=next;state.history.add(next.fingerprint);
  }else{
   check(item.acceptUrl===null&&item.acceptSha===null,"revocation cannot have successor");
   state.revoked=true;
  }
  used.add(s.nonce);
  return s.action;
 }
 async reopen(){
  check(!this.hold,"session HOLD");
  try{
   const upstream=await new AuthorityEnrollmentV20({...this.v20Config,trustedTip:this.v20Tip}).reopen();
   check(upstream.ledger.records.length===1,"v20 enrollment receipt required");
   for(const role of roles){
    await checkAnchor(this.roots[role]);
    check(this.roots[role].publicHex===this.v20Config.rootAnchors[role].publicHex&&
      this.roots[role].fingerprint===this.v20Config.rootAnchors[role].fingerprint&&
      this.authorities[role]===this.v20Config.authorities[role],
      "root anchors do not match verified v20 enrollment");
   }
   const disk=sqliteCommand(this.databasePath,{op:"read"});
   check(disk.snapshot?.trustedTip===this.tip&&disk.snapshot.maxRecords===this.maxRecords,"v21 journal rollback");
   const ledger=new BraceLedger(disk.snapshot);await ledger.verify();
   const states={};
   for(const role of roles)states[role]={role,authority:this.authorities[role],active:this.roots[role],
    revoked:false,epoch:0,history:new Set([this.roots[role].fingerprint])};
   const used=new Set();
   for(const r of ledger.records){
    check(r.kind==="observe"&&r.evidence.length===2,"bad succession receipt");
    const note=parse(r.note);
    exact(note,["domain","role","changeUrl","changeSha","acceptUrl","acceptSha"]);
    check(note.domain===D&&roles.includes(note.role)&&
      r.evidence[0]===note.changeSha&&r.evidence[1]===(note.acceptSha??note.changeSha),
      "signed succession receipt mutated");
    const state=states[note.role];
    await this.validateChange({changeUrl:note.changeUrl,changeSha:note.changeSha,
      acceptUrl:note.acceptUrl,acceptSha:note.acceptSha},
      state,state.epoch+1,r.previous,used);
    state.epoch++;
   }
   return {ledger,version:disk.version,states,used};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async admit(role,item){
  const {ledger,version,states,used}=await this.reopen();
  try{
   check(roles.includes(role),"unknown role");
   const state=states[role];
   await this.validateChange(item,state,state.epoch+1,ledger.trustedTip,used);
   const r=await ledger.append({kind:"observe",evidence:[item.changeSha,item.acceptSha??item.changeSha],
      note:canonical({domain:D,role,...item})});
   const snapshot=ledger.snapshot();
   check(await sqliteCASStore(this.databasePath).compareAndSwap(version,snapshot)===true,
     "competing authority CAS");
   const read=sqliteCommand(this.databasePath,{op:"read"});
   check(read.version===version+1&&canonical(read.snapshot)===canonical(snapshot),"ambiguous recovery acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const x=await this.reopen();
  return {rotationsAndRevocations:x.ledger.records.length,
   issuerRevoked:x.states.issuer.revoked,custodianRevoked:x.states.custodian.revoked,
   verifiedSignatureSuccession:true,independentAdministrationProven:false,
   externalFinality:"HOLD"};
 }
}
