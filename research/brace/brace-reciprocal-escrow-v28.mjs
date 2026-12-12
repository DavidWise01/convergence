/* BRACE v28 — reciprocal cross-host escrow of retained v27 highwater.
 * Two observer originals sign the same v27 disk checkpoint and explicitly
 * identify the *other* observer's independently supplied key fingerprint.
 * All v27 custody history is requalified on every reopen. Local fixture
 * operators are NOT proof of actual independent administration.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {RetainedRecoveryV27} from "./brace-retained-recovery-v27.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/RECIPROCAL-ESCROW/v28",H=/^[a-f0-9]{64}$/,ROLES=["escrow-a","escrow-b"];
const halt=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const need=(x,m)=>{if(!x)halt(m);};
const shape=(x,keys)=>need(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected escrow fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{halt("invalid JSON");}
 need(canonical(o)===s,"noncanonical escrow original");return o;};
const hex=s=>{need(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid hex");
 return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
export function escrowStatement({role,operator,sourceTip,sourceVersion,snapshotSha,peerFingerprint,epoch,previous,nonce}){
 need(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"escrow role");
 need(H.test(sourceTip)&&H.test(snapshotSha)&&H.test(peerFingerprint)&&
  Number.isSafeInteger(sourceVersion)&&sourceVersion>=1,"escrow source");
 need(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),
  "escrow epoch");
 need(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"escrow nonce");
 return canonical({domain:D,role,operator,sourceTip,sourceVersion,snapshotSha,peerFingerprint,
  epoch,previous,nonce});
}
async function verify(role,entry,anchor,host,fetchBytes){
 shape(entry,["url","sha"]);shape(anchor,["publicHex","fingerprint"]);
 strictWitnessUrl(entry.url,host);
 need(H.test(entry.sha)&&H.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
  await sha256(anchor.publicHex)===anchor.fingerprint,"untrusted escrow root");
 const a=await fetchBytes(entry.url,host),b=await fetchBytes(entry.url,host);
 need(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&b.length<=65536&&
 Buffer.from(a).equals(Buffer.from(b)),"escrow original equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}
 catch{halt("invalid UTF-8");}
 need(await sha256(raw)===entry.sha,"escrow SHA mismatch");
 const env=parse(raw);shape(env,["statement","signature"]);
 need(typeof env.statement==="string"&&typeof env.signature==="string"&&
  /^[a-f0-9]{128}$/.test(env.signature),"invalid signature");
 const s=parse(env.statement);shape(s,["domain","role","operator","sourceTip","sourceVersion",
 "snapshotSha","peerFingerprint","epoch","previous","nonce"]);
 need(s.domain===D&&s.role===role&&escrowStatement(s)===env.statement,"escrow signed scope");
 let good=false;try{
  const key=await crypto.subtle.importKey("raw",hex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  good=await crypto.subtle.verify("Ed25519",key,hex(env.signature),
    new TextEncoder().encode(env.statement));
 }catch{halt("Ed25519 unavailable");}
 need(good,"escrow signature invalid");
 return s;
}
export class ReciprocalEscrowV28{
 constructor({v27Config,v27Tip,escrowKeys,escrowHosts,escrowOperators,fetchBytes,databasePath,
  trustedTip=null,maxRecords=1311}){
  need(v27Config&&H.test(v27Tip)&&typeof fetchBytes==="function"&&typeof databasePath==="string"&&
    databasePath!==v27Config.databasePath,"v27 source or separate escrow required");
  for(const x of [escrowKeys,escrowHosts,escrowOperators])
   need(x&&Object.keys(x).sort().join("|")==="escrow-a|escrow-b","two escrow roles required");
  need(escrowKeys["escrow-a"].publicHex!==escrowKeys["escrow-b"].publicHex&&
    escrowHosts["escrow-a"]!==escrowHosts["escrow-b"]&&
    escrowOperators["escrow-a"]!==escrowOperators["escrow-b"],"distinct escrow role required");
  const old=[...Object.values(v27Config.holderHosts),v27Config.v26Config.issuerHost,
    ...Object.values(v27Config.v26Config.v25Config.v24Config.v23Config.hosts)];
  for(const role of ROLES){
   strictWitnessUrl("https://"+escrowHosts[role]+"/escrow",escrowHosts[role]);
   need(!old.includes(escrowHosts[role]),"escrow host reused");
  }
  need(trustedTip===null||H.test(trustedTip),"caller escrow pin invalid");
  Object.assign(this,{v27Config,v27Tip,escrowKeys,escrowHosts,escrowOperators,
   fetchBytes,databasePath,tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new RetainedRecoveryV27({...this.v27Config,trustedTip:this.v27Tip}).reopen();
  const s=sqliteCommand(this.v27Config.databasePath,{op:"read"});
  need(s.snapshot?.trustedTip===this.v27Tip&&s.version>=1,"retained v27 source absent");
  return {version:s.version,snapshotSha:await sha256(canonical(s.snapshot))};
 }
 async pair(entries,epoch,previous,seen,source){
  shape(entries,["escrow-a","escrow-b"]);
  need(entries["escrow-a"].url!==entries["escrow-b"].url&&
    entries["escrow-a"].sha!==entries["escrow-b"].sha,"shared escrow original");
  const checked={};
  for(const role of ROLES){
   checked[role]=await verify(role,entries[role],this.escrowKeys[role],
    this.escrowHosts[role],this.fetchBytes);
   const x=checked[role],peer=role==="escrow-a"?"escrow-b":"escrow-a";
   need(x.operator===this.escrowOperators[role]&&x.sourceTip===this.v27Tip&&
    x.sourceVersion===source.version&&x.snapshotSha===source.snapshotSha&&
    x.peerFingerprint===this.escrowKeys[peer].fingerprint&&x.epoch===epoch&&
    x.previous===previous,"conflicting escrow, source or peer key");
   need(!seen.has(x.nonce),"replayed escrow nonce");
  }
  need(checked["escrow-a"].nonce!==checked["escrow-b"].nonce,"shared escrow challenge");
  return checked;
 }
 async reopen(){
  need(!this.hold,"session HOLD");
  try{
   const source=await this.source();
   const s=sqliteCommand(this.databasePath,{op:"read"});
   need(s.snapshot?.trustedTip===this.tip&&s.snapshot.maxRecords===this.maxRecords,
    "retained escrow rollback");
   const ledger=new BraceLedger(s.snapshot);await ledger.verify();
   const seen=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i];
    need(r.kind==="observe"&&r.evidence.length===2,"escrow record kind mismatch");
    const n=parse(r.note);shape(n,["domain","aUrl","aSha","bUrl","bSha"]);
    need(n.domain===D&&n.aSha===r.evidence[0]&&n.bSha===r.evidence[1],
      "retained escrow receipt tampered");
    const sig=await this.pair({"escrow-a":{url:n.aUrl,sha:n.aSha},
      "escrow-b":{url:n.bUrl,sha:n.bSha}},i+1,r.previous,seen,source);
    for(const role of ROLES)seen.add(sig[role].nonce);
   }
   return {ledger,version:s.version,source,seen};
  }catch(e){this.hold=true;halt(e.message);}
 }
 async attest(entries){
  const {ledger,version,source,seen}=await this.reopen();
  try{
   await this.pair(entries,ledger.records.length+1,ledger.trustedTip,seen,source);
   const r=await ledger.append({kind:"observe",
    evidence:[entries["escrow-a"].sha,entries["escrow-b"].sha],
    note:canonical({domain:D,aUrl:entries["escrow-a"].url,aSha:entries["escrow-a"].sha,
      bUrl:entries["escrow-b"].url,bSha:entries["escrow-b"].sha})});
   const snap=ledger.snapshot();
   need(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,
    "competing escrow CAS");
   const back=sqliteCommand(this.databasePath,{op:"read"});
   need(back.version===version+1&&canonical(back.snapshot)===canonical(snap),
    "ambiguous escrow acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;halt(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {escrowPairs:ledger.records.length,reciprocalKeyFingerprintVerification:true,
   independentAdministrationProven:false,independentOffHostRetentionProven:false,
   externalFinality:"HOLD"};
 }
}
