/* BRACE v25 — operator-signed retained custody checkpoints.
 * Revalidates v24 signed enrollment and v23 highwater; two operator-root
 * signatures bind exact retained snapshot, predecessor and one-use challenges.
 * Synthetic signatures do not establish independent administration.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {ServiceEnrollmentV24} from "./brace-service-enrollment-v24.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/OPERATOR-CUSTODY/v25",H=/^[a-f0-9]{64}$/,ROLES=["witness-a","witness-b"];
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const check=(v,m)=>{if(!v)hold(m);};
const exact=(v,ks)=>check(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===ks.slice().sort().join("|"),"unexpected custody fields");
const parse=s=>{let v;try{v=JSON.parse(s);}catch{hold("invalid canonical JSON");}
 check(canonical(v)===s,"noncanonical custody record");return v;};
const unhex=s=>{check(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"bad hex");
 return Uint8Array.from(s.match(/../g).map(v=>parseInt(v,16)));};
export function operatorCustodyStatement({role,operator,sourceTip,sourceVersion,snapshotSha,epoch,previous,challenge}){
 check(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"invalid operator");
 check(H.test(sourceTip)&&H.test(snapshotSha)&&Number.isSafeInteger(sourceVersion)&&sourceVersion>=1,
  "missing externally pinned source");
 check(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311,"epoch invalid");
 check(previous===null||H.test(previous),"predecessor invalid");
 check(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"challenge invalid");
 return canonical({domain:D,role,operator,sourceTip,sourceVersion,snapshotSha,epoch,previous,challenge});
}
async function original(role,entry,root,config){
 exact(entry,["url","sha"]);exact(root,["publicHex","fingerprint"]);
 const host=config.v23Config.hosts[role];
 strictWitnessUrl(entry.url,host);
 check(H.test(entry.sha)&&H.test(root.publicHex)&&H.test(root.fingerprint)&&
  await sha256(root.publicHex)===root.fingerprint,"untrusted operator key");
 const a=await config.v23Config.fetchBytes(entry.url,host);
 const b=await config.v23Config.fetchBytes(entry.url,host);
 check(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&
  b.length<=65536&&Buffer.from(a).equals(Buffer.from(b)),"custody original equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}
 catch{hold("invalid custody encoding");}
 check(await sha256(raw)===entry.sha,"custody original SHA mismatch");
 const envelope=parse(raw);exact(envelope,["statement","signature"]);
 check(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
  /^[a-f0-9]{128}$/.test(envelope.signature),"bad operator signature");
 const statement=parse(envelope.statement);
 exact(statement,["domain","role","operator","sourceTip","sourceVersion","snapshotSha","epoch","previous","challenge"]);
 check(statement.domain===D&&statement.role===role&&
  operatorCustodyStatement(statement)===envelope.statement,"operator signed scope mismatch");
 let valid=false;try{
  const key=await crypto.subtle.importKey("raw",unhex(root.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",key,unhex(envelope.signature),
    new TextEncoder().encode(envelope.statement));
 }catch{hold("signature verifier unavailable");}
 check(valid,"operator signature invalid");
 return statement;
}
export class OperatorCustodyV25 {
 constructor({v24Config,sourceTip,databasePath,trustedTip=null,maxRecords=1311}){
  check(v24Config&&H.test(sourceTip)&&typeof databasePath==="string"&&
   databasePath!==v24Config.v23Config.databasePath,"separate custody database required");
  check(trustedTip===null||H.test(trustedTip),"caller highwater invalid");
  this.v24Config=v24Config;this.sourceTip=sourceTip;this.databasePath=databasePath;
  this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async source(){
  check(this.v24Config.retainedTip===this.sourceTip,"v24 pinned highwater changed");
  await new ServiceEnrollmentV24(this.v24Config).reopen();
  const state=sqliteCommand(this.v24Config.v23Config.databasePath,{op:"read"});
  check(state.snapshot?.trustedTip===this.sourceTip&&state.version>=1,"v24 checkpoint absent");
  return {version:state.version,snapshotSha:await sha256(canonical(state.snapshot))};
 }
 async checkPair(entries,epoch,previous,used,source){
  exact(entries,["witness-a","witness-b"]);
  check(entries["witness-a"].url!==entries["witness-b"].url&&
    entries["witness-a"].sha!==entries["witness-b"].sha,"shared operator original");
  const signed={};
  for(const role of ROLES){
   signed[role]=await original(role,entries[role],this.v24Config.roots[role],this.v24Config);
   const s=signed[role];
   check(s.operator===this.v24Config.operators[role]&&s.sourceTip===this.sourceTip&&
    s.sourceVersion===source.version&&s.snapshotSha===source.snapshotSha&&
    s.epoch===epoch&&s.previous===previous,"conflicting retained highwater");
   check(!used.has(s.challenge),"operator challenge replay");
  }
  check(signed["witness-a"].challenge!==signed["witness-b"].challenge,"shared operator challenge");
  return signed;
 }
 async reopen(){
  check(!this.hold,"session HOLD");
  try{
   const source=await this.source();
   const state=sqliteCommand(this.databasePath,{op:"read"});
   check(state.snapshot?.trustedTip===this.tip&&state.snapshot.maxRecords===this.maxRecords,
    "custody ledger rollback or missing pin");
   const ledger=new BraceLedger(state.snapshot);await ledger.verify();
   const used=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i];check(r.kind==="observe"&&r.evidence.length===2,"bad receipt");
    const note=parse(r.note);
    exact(note,["domain","aUrl","aSha","bUrl","bSha"]);
    check(note.domain===D&&note.aSha===r.evidence[0]&&note.bSha===r.evidence[1],
      "custody receipt differs from original");
    const signed=await this.checkPair({"witness-a":{url:note.aUrl,sha:note.aSha},
      "witness-b":{url:note.bUrl,sha:note.bSha}},i+1,r.previous,used,source);
    used.add(signed["witness-a"].challenge);used.add(signed["witness-b"].challenge);
   }
   return {ledger,version:state.version,source,used};
  }catch(e){this.hold=true;hold(e.message);}
 }
 async attest(entries){
  const {ledger,version,source,used}=await this.reopen();
  try{
   await this.checkPair(entries,ledger.records.length+1,ledger.trustedTip,used,source);
   const r=await ledger.append({kind:"observe",
    evidence:[entries["witness-a"].sha,entries["witness-b"].sha],
    note:canonical({domain:D,aUrl:entries["witness-a"].url,aSha:entries["witness-a"].sha,
      bUrl:entries["witness-b"].url,bSha:entries["witness-b"].sha})});
   const snap=ledger.snapshot();
   check(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,"competing custody CAS");
   const state=sqliteCommand(this.databasePath,{op:"read"});
   check(state.version===version+1&&canonical(state.snapshot)===canonical(snap),
    "ambiguous custody receipt acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;hold(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {operatorCustodyPairs:ledger.records.length,signatureQualification:true,
   independentlyAdministeredOperatorsProven:false,independentRetainedHighwaterProven:false,
   externalFinality:"HOLD"};
 }
}
