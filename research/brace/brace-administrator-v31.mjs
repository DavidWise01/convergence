/* BRACE v31: independently pinned administrator-enrollment assertions.
 * Two root-signed statements authorize exact v30 custody signer/host/operator
 * and retained highwater, with historical SQLite CAS readback.
 * Distinct roots are not evidence of separate administration.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {ExternalCustodyIntakeV30} from "./brace-external-custody-v30.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/ADMIN-ENROLLMENT/v31",H=/^[a-f0-9]{64}$/,roles=["custody-a","custody-b"];
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)stop(m);};
const shape=(v,k)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).sort().join("|")===k.slice().sort().join("|"),"unexpected fields");
const decode=s=>{let v;try{v=JSON.parse(s);}catch{stop("invalid JSON");}
 ck(canonical(v)===s,"noncanonical original");return v;};
const bytes=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"bad hex");
 return Uint8Array.from(h.match(/../g).map(x=>parseInt(x,16)));};
export function administratorStatement({role,administrator,operator,host,subjectHex,subjectFingerprint,
 sourceTip,sourceVersion,snapshotSha,epoch,previous,challenge}){
 ck(roles.includes(role)&&typeof administrator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(administrator)&&
  typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"admin identity");
 strictWitnessUrl("https://"+host+"/admin",host);
 ck(H.test(subjectHex)&&H.test(subjectFingerprint)&&H.test(sourceTip)&&H.test(snapshotSha)&&
  Number.isSafeInteger(sourceVersion)&&sourceVersion>=1,"source anchors");
 ck(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),"epoch");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"challenge");
 return canonical({domain:D,role,administrator,operator,host,subjectHex,subjectFingerprint,
  sourceTip,sourceVersion,snapshotSha,epoch,previous,challenge});
}
async function verify(role,entry,root,cfg){
 shape(entry,["url","sha"]);shape(root,["publicHex","fingerprint"]);
 const host=cfg.v30Config.hosts[role];
 strictWitnessUrl(entry.url,host);
 ck(H.test(entry.sha)&&H.test(root.publicHex)&&H.test(root.fingerprint)&&
  await sha256(root.publicHex)===root.fingerprint,"out-of-band root invalid");
 const fetchBytes=cfg.transports[role];
 const a=await fetchBytes(entry.url,host),b=await fetchBytes(entry.url,host);
 ck(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&b.length<=65536&&
  Buffer.from(a).equals(Buffer.from(b)),"enrollment readback equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}catch{stop("bad UTF-8");}
 ck(await sha256(raw)===entry.sha,"enrollment SHA mismatch");
 const env=decode(raw);shape(env,["statement","signature"]);
 ck(typeof env.statement==="string"&&typeof env.signature==="string"&&
 /^[a-f0-9]{128}$/.test(env.signature),"signed envelope");
 const s=decode(env.statement);
 shape(s,["domain","role","administrator","operator","host","subjectHex","subjectFingerprint",
  "sourceTip","sourceVersion","snapshotSha","epoch","previous","challenge"]);
 ck(s.domain===D&&s.role===role&&administratorStatement(s)===env.statement,"signed enrollment scope");
 let valid=false;try{
  const key=await crypto.subtle.importKey("raw",bytes(root.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",key,bytes(env.signature),new TextEncoder().encode(env.statement));
 }catch{stop("Ed25519 unavailable");}
 ck(valid,"administrator signature invalid");return s;
}
export class AdministratorEnrollmentV31 {
 constructor({v30Config,v30Tip,roots,administrators,transports,databasePath,
  trustedTip=null,maxRecords=1311}){
  ck(v30Config&&H.test(v30Tip)&&typeof databasePath==="string"&&
    databasePath!==v30Config.databasePath,"pinned v30 highwater required");
  for(const obj of [roots,administrators,transports])
   ck(obj&&Object.keys(obj).sort().join("|")==="custody-a|custody-b","two enrolled administrators required");
  ck(roots["custody-a"].publicHex!==roots["custody-b"].publicHex&&
    administrators["custody-a"]!==administrators["custody-b"]&&
    transports["custody-a"]!==transports["custody-b"],"administrator role separation required");
  for(const role of roles){
   ck(typeof transports[role]==="function","fetch transport missing");
   ck(roots[role].publicHex!==v30Config.anchors[role].publicHex,
    "administrator must not share witness key");
  }
  ck(trustedTip===null||H.test(trustedTip),"caller pin invalid");
  Object.assign(this,{v30Config,v30Tip,roots,administrators,transports,
   databasePath,tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new ExternalCustodyIntakeV30({...this.v30Config,trustedTip:this.v30Tip}).reopen();
  const r=sqliteCommand(this.v30Config.databasePath,{op:"read"});
  ck(r.snapshot?.trustedTip===this.v30Tip&&r.version>=1,"v30 custody highwater mismatch");
  return {version:r.version,snapshotSha:await sha256(canonical(r.snapshot))};
 }
 async compare(entries,epoch,previous,used,source){
  shape(entries,["custody-a","custody-b"]);
  ck(entries["custody-a"].url!==entries["custody-b"].url&&
   entries["custody-a"].sha!==entries["custody-b"].sha,"duplicated administrator original");
  const signed={};
  for(const role of roles){
   const s=await verify(role,entries[role],this.roots[role],this);
   ck(s.administrator===this.administrators[role]&&
    s.operator===this.v30Config.operators[role]&&
    s.host===this.v30Config.hosts[role]&&
    s.subjectHex===this.v30Config.anchors[role].publicHex&&
    s.subjectFingerprint===this.v30Config.anchors[role].fingerprint&&
    s.sourceTip===this.v30Tip&&s.sourceVersion===source.version&&
    s.snapshotSha===source.snapshotSha&&s.epoch===epoch&&s.previous===previous,
    "administrator enrollment does not match pinned custody source");
   ck(!used.has(s.challenge),"administrator challenge replay");
   signed[role]=s;
  }
  ck(signed["custody-a"].challenge!==signed["custody-b"].challenge,"reused challenge between authorities");
  return signed;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   const source=await this.source(),disk=sqliteCommand(this.databasePath,{op:"read"});
   ck(disk.snapshot?.trustedTip===this.tip&&disk.snapshot.maxRecords===this.maxRecords,
    "enrollment rollback or missing pin");
   const ledger=new BraceLedger(disk.snapshot);await ledger.verify();
   const seen=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i],n=decode(r.note);
    shape(n,["domain","aUrl","aSha","bUrl","bSha"]);
    ck(r.kind==="observe"&&r.evidence.length===2&&n.domain===D&&
      r.evidence[0]===n.aSha&&r.evidence[1]===n.bSha,"enrollment journal corruption");
    const pair=await this.compare({"custody-a":{url:n.aUrl,sha:n.aSha},
      "custody-b":{url:n.bUrl,sha:n.bSha}},i+1,r.previous,seen,source);
    for(const role of roles)seen.add(pair[role].challenge);
   }
   return {ledger,version:disk.version,source,seen};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async enroll(entries){
  const {ledger,version,source,seen}=await this.reopen();
  try{
   await this.compare(entries,ledger.records.length+1,ledger.trustedTip,seen,source);
   const r=await ledger.append({kind:"observe",
    evidence:[entries["custody-a"].sha,entries["custody-b"].sha],
    note:canonical({domain:D,aUrl:entries["custody-a"].url,aSha:entries["custody-a"].sha,
      bUrl:entries["custody-b"].url,bSha:entries["custody-b"].sha})});
   const snap=ledger.snapshot();
   ck(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,
    "competing administrator enrollment");
   const disk=sqliteCommand(this.databasePath,{op:"read"});
   ck(disk.version===version+1&&canonical(disk.snapshot)===canonical(snap),"ambiguous enrollment readback");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {signedAdministratorPairs:ledger.records.length,
    administratorSignatureValidation:true,independentAdministrationProven:false,
    offHostRetentionProven:false,externalFinality:"HOLD"};
 }
}
