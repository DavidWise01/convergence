/* BRACE v32: signed out-of-band highwater claims above v31.
 * Caller supplies two distinct witness signing keys, origin hosts, two
 * separate byte transports and a pinned source. Checks original bytes twice,
 * authenticates exact SQLite source highwater, chains challenges and receipts.
 * This verifier never asserts that witnesses are independently administered.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {AdministratorEnrollmentV31} from "./brace-administrator-v31.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/OFFHOST-HIGHWATER/v32",H=/^[a-f0-9]{64}$/,ROLES=["anchor-a","anchor-b"];
const deny=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(x,m)=>{if(!x)deny(m);};
const shape=(x,keys)=>ck(x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected checkpoint fields");
const parse=t=>{let x;try{x=JSON.parse(t);}catch{deny("invalid JSON");}ck(canonical(x)===t,"noncanonical original");return x;};
const hex=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid hex");return Uint8Array.from(h.match(/../g).map(n=>parseInt(n,16)));};
export function offhostStatement({role,operator,sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce,peerFingerprint}){
 ck(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"role");
 ck(H.test(sourceTip)&&H.test(snapshotSha)&&H.test(peerFingerprint)&&
  Number.isSafeInteger(sourceVersion)&&sourceVersion>=1,"missing source pin");
 ck(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),"epoch");
 ck(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"nonce");
 return canonical({domain:D,role,operator,sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce,peerFingerprint});
}
async function verifyOriginal(role,entry,cfg){
 shape(entry,["url","sha"]);
 const key=cfg.anchors[role],host=cfg.hosts[role];
 shape(key,["publicHex","fingerprint"]);strictWitnessUrl(entry.url,host);
 ck(H.test(entry.sha)&&H.test(key.publicHex)&&H.test(key.fingerprint)&&
  await sha256(key.publicHex)===key.fingerprint,"untrusted out-of-band anchor");
 const one=await cfg.transports[role](entry.url,host);
 const two=await cfg.transports[role](entry.url,host);
 ck(one instanceof Uint8Array&&two instanceof Uint8Array&&one.length<=65536&&two.length<=65536&&
  Buffer.from(one).equals(Buffer.from(two)),"source equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(one);}catch{deny("bad UTF-8");}
 ck(await sha256(raw)===entry.sha,"original digest mismatch");
 const envelope=parse(raw);shape(envelope,["statement","signature"]);
 ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
   /^[a-f0-9]{128}$/.test(envelope.signature),"invalid signature envelope");
 const s=parse(envelope.statement);
 shape(s,["domain","role","operator","sourceTip","sourceVersion","snapshotSha","epoch","previous","nonce","peerFingerprint"]);
 ck(s.domain===D&&s.role===role&&offhostStatement(s)===envelope.statement,"signed scope mismatch");
 let valid=false;try{
  const imported=await crypto.subtle.importKey("raw",hex(key.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",imported,hex(envelope.signature),
    new TextEncoder().encode(envelope.statement));
 }catch{deny("Ed25519 verification unavailable");}
 ck(valid,"forged original");
 return s;
}
export class OffhostHighwaterV32 {
 constructor({v31Config,v31Tip,anchors,hosts,operators,transports,databasePath,
   trustedTip=null,maxRecords=1311}){
  ck(v31Config&&H.test(v31Tip)&&typeof databasePath==="string"&&
    databasePath!==v31Config.databasePath,"caller-pinned v31 highwater required");
  for(const obj of [anchors,hosts,operators,transports])
   ck(obj&&Object.keys(obj).sort().join("|")==="anchor-a|anchor-b","two witness roles required");
  ck(anchors["anchor-a"].publicHex!==anchors["anchor-b"].publicHex&&
   hosts["anchor-a"]!==hosts["anchor-b"]&&operators["anchor-a"]!==operators["anchor-b"]&&
   transports["anchor-a"]!==transports["anchor-b"],"non-distinct witness roots or adapters");
  const old=[...Object.values(v31Config.v30Config.hosts),
   v31Config.v30Config.v29Config.issuerHost];
  for(const role of ROLES){
   ck(typeof transports[role]==="function","transport missing");
   strictWitnessUrl("https://"+hosts[role]+"/highwater",hosts[role]);
   ck(!old.includes(hosts[role]),"source host reused");
  }
  ck(trustedTip===null||H.test(trustedTip),"caller anchor tip invalid");
  Object.assign(this,{v31Config,v31Tip,anchors,hosts,operators,transports,databasePath,
    tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new AdministratorEnrollmentV31({...this.v31Config,trustedTip:this.v31Tip}).reopen();
  const read=sqliteCommand(this.v31Config.databasePath,{op:"read"});
  ck(read.snapshot?.trustedTip===this.v31Tip&&read.version>=1,"v31 highwater unavailable");
  return {version:read.version,snapshotSha:await sha256(canonical(read.snapshot))};
 }
 async compare(pair,epoch,previous,seen,source){
  shape(pair,["anchor-a","anchor-b"]);
  ck(pair["anchor-a"].url!==pair["anchor-b"].url&&
    pair["anchor-a"].sha!==pair["anchor-b"].sha,"repeated source original");
  const statements={};
  for(const role of ROLES){
   const r=await verifyOriginal(role,pair[role],this);
   const peer=role==="anchor-a"?"anchor-b":"anchor-a";
   ck(r.operator===this.operators[role]&&r.sourceTip===this.v31Tip&&
      r.sourceVersion===source.version&&r.snapshotSha===source.snapshotSha&&
      r.peerFingerprint===this.anchors[peer].fingerprint&&
      r.epoch===epoch&&r.previous===previous,
      "stale or contradictory offhost highwater");
   ck(!seen.has(r.nonce),"challenge replay");
   statements[role]=r;
  }
  ck(statements["anchor-a"].nonce!==statements["anchor-b"].nonce,"shared challenge");
  return statements;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   const source=await this.source(),read=sqliteCommand(this.databasePath,{op:"read"});
   ck(read.snapshot?.trustedTip===this.tip&&read.snapshot.maxRecords===this.maxRecords,
    "offhost highwater rollback or missing tip");
   const ledger=new BraceLedger(read.snapshot);await ledger.verify();
   const seen=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i],note=parse(r.note);
    shape(note,["domain","aUrl","aSha","bUrl","bSha"]);
    ck(r.kind==="observe"&&r.evidence.length===2&&note.domain===D&&
     note.aSha===r.evidence[0]&&note.bSha===r.evidence[1],"retained original receipt invalid");
    const statements=await this.compare({
      "anchor-a":{url:note.aUrl,sha:note.aSha},
      "anchor-b":{url:note.bUrl,sha:note.bSha}},i+1,r.previous,seen,source);
    for(const role of ROLES)seen.add(statements[role].nonce);
   }
   return {ledger,version:read.version,seen,source};
  }catch(e){this.hold=true;deny(e.message);}
 }
 async attest(pair){
  const {ledger,version,seen,source}=await this.reopen();
  try{
   await this.compare(pair,ledger.records.length+1,ledger.trustedTip,seen,source);
   const r=await ledger.append({kind:"observe",
    evidence:[pair["anchor-a"].sha,pair["anchor-b"].sha],
    note:canonical({domain:D,aUrl:pair["anchor-a"].url,aSha:pair["anchor-a"].sha,
      bUrl:pair["anchor-b"].url,bSha:pair["anchor-b"].sha})});
   const snapshot=ledger.snapshot();
   ck(await sqliteCASStore(this.databasePath).compareAndSwap(version,snapshot)===true,
    "competing checkpoint CAS");
   const back=sqliteCommand(this.databasePath,{op:"read"});
   ck(back.version===version+1&&canonical(back.snapshot)===canonical(snapshot),
    "ambiguous checkpoint acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;deny(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {checkpointPairs:ledger.records.length,crossKeySignatureQualification:true,
    independentlyOperatedWitnessesProven:false,offHostDurabilityProven:false,externalFinality:"HOLD"};
 }
}
