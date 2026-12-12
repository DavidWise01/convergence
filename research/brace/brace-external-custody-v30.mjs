/* BRACE v30 — external custody evidence intake and split-source recovery.
 * A caller-supplied, independently pinned v29 highwater is requalified first.
 * Distinct transport adapters and host/key bindings are mandatory. Two
 * operator-signed readbacks are consumed once in append-only SQLite CAS.
 * Transport separation and distinct keys do NOT prove separate admins.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {ColdStartRecoveryV29} from "./brace-cold-start-v29.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/EXTERNAL-CUSTODY-INTAKE/v30",H=/^[a-f0-9]{64}$/,ROLES=["custody-a","custody-b"];
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const check=(x,m)=>{if(!x)fail(m);};
const exact=(x,ks)=>check(x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join("|")===ks.slice().sort().join("|"),"unexpected custody fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{fail("invalid JSON");}
 check(canonical(o)===s,"noncanonical custody original");return o;};
const unhex=s=>{check(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"bad hex");
 return Uint8Array.from(s.match(/../g).map(v=>parseInt(v,16)));};
export function custodyReadbackStatement({role,operator,tip,version,snapshotSha,epoch,previous,challenge,receiptSha}){
 check(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"custody identity");
 check(H.test(tip)&&H.test(snapshotSha)&&H.test(receiptSha)&&
  Number.isSafeInteger(version)&&version>=1,"unbound custody source");
 check(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),"invalid epoch");
 check(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"invalid challenge");
 return canonical({domain:D,role,operator,tip,version,snapshotSha,epoch,previous,challenge,receiptSha});
}
async function original(role,entry,cfg){
 exact(entry,["url","sha"]);const a=cfg.anchors[role],host=cfg.hosts[role];
 exact(a,["publicHex","fingerprint"]);strictWitnessUrl(entry.url,host);
 check(H.test(entry.sha)&&H.test(a.publicHex)&&H.test(a.fingerprint)&&
  await sha256(a.publicHex)===a.fingerprint,"untrusted enrolled custody key");
 const transport=cfg.transports[role];
 const one=await transport(entry.url,host),two=await transport(entry.url,host);
 check(one instanceof Uint8Array&&two instanceof Uint8Array&&one.length<=65536&&
  two.length<=65536&&Buffer.from(one).equals(Buffer.from(two)),"remote original equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(one);}
 catch{fail("invalid UTF-8 original");}
 check(await sha256(raw)===entry.sha,"remote digest mismatch");
 const e=parse(raw);exact(e,["statement","signature"]);
 check(typeof e.statement==="string"&&typeof e.signature==="string"&&/^[a-f0-9]{128}$/.test(e.signature),
  "invalid signed envelope");
 const s=parse(e.statement);
 exact(s,["domain","role","operator","tip","version","snapshotSha","epoch","previous","challenge","receiptSha"]);
 check(s.domain===D&&s.role===role&&custodyReadbackStatement(s)===e.statement,"signed custody scope");
 let verified=false;
 try{const key=await crypto.subtle.importKey("raw",unhex(a.publicHex),{name:"Ed25519"},false,["verify"]);
  verified=await crypto.subtle.verify("Ed25519",key,unhex(e.signature),new TextEncoder().encode(e.statement));
 }catch{fail("signature verification unavailable");}
 check(verified,"remote signature invalid");return s;
}
export class ExternalCustodyIntakeV30{
 constructor({v29Config,v29Tip,anchors,hosts,operators,transports,databasePath,
  trustedTip=null,maxRecords=1311}){
  check(v29Config&&H.test(v29Tip)&&typeof databasePath==="string"&&
    databasePath!==v29Config.databasePath,"pinned v29 source required");
  for(const obj of [anchors,hosts,operators,transports])
   check(obj&&Object.keys(obj).sort().join("|")==="custody-a|custody-b","two custody roles required");
  check(anchors["custody-a"].publicHex!==anchors["custody-b"].publicHex&&
    hosts["custody-a"]!==hosts["custody-b"]&&operators["custody-a"]!==operators["custody-b"]&&
    transports["custody-a"]!==transports["custody-b"],"two distinct custody endpoints required");
  const past=[v29Config.issuerHost,...Object.values(v29Config.v28Config.escrowHosts)];
  for(const role of ROLES){
   check(typeof transports[role]==="function","custody readback adapter missing");
   strictWitnessUrl("https://"+hosts[role]+"/custody",hosts[role]);
   check(!past.includes(hosts[role]),"custody endpoint reused");
  }
  check(trustedTip===null||H.test(trustedTip),"external tip invalid");
  Object.assign(this,{v29Config,v29Tip,anchors,hosts,operators,transports,
   databasePath,tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new ColdStartRecoveryV29({...this.v29Config,trustedTip:this.v29Tip}).reopen();
  const disk=sqliteCommand(this.v29Config.databasePath,{op:"read"});
  check(disk.snapshot?.trustedTip===this.v29Tip&&disk.version>=1,"v29 highwater mismatch");
  return {version:disk.version,snapshotSha:await sha256(canonical(disk.snapshot))};
 }
 async verifyPair(entries,epoch,previous,seen,source){
  exact(entries,["custody-a","custody-b"]);
  check(entries["custody-a"].url!==entries["custody-b"].url&&
   entries["custody-a"].sha!==entries["custody-b"].sha,"custody originals duplicated");
  const read={};
  for(const role of ROLES){
   read[role]=await original(role,entries[role],this);
   const s=read[role];
   check(s.operator===this.operators[role]&&s.tip===this.v29Tip&&
    s.version===source.version&&s.snapshotSha===source.snapshotSha&&
    s.epoch===epoch&&s.previous===previous&&s.receiptSha===this.v29Tip,
    "contradictory external highwater");
   check(!seen.has(s.challenge),"custody challenge replay");
  }
  check(read["custody-a"].challenge!==read["custody-b"].challenge,"shared custody nonce");
  return read;
 }
 async reopen(){
  check(!this.hold,"session HOLD");
  try{
   const source=await this.source(),disk=sqliteCommand(this.databasePath,{op:"read"});
   check(disk.snapshot?.trustedTip===this.tip&&disk.snapshot.maxRecords===this.maxRecords,
    "external custody journal rollback");
   const ledger=new BraceLedger(disk.snapshot);await ledger.verify();
   const seen=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i],note=parse(r.note);
    exact(note,["domain","aUrl","aSha","bUrl","bSha"]);
    check(r.kind==="observe"&&r.evidence.length===2&&note.domain===D&&
      note.aSha===r.evidence[0]&&note.bSha===r.evidence[1],"external receipt corrupted");
    const read=await this.verifyPair({"custody-a":{url:note.aUrl,sha:note.aSha},
     "custody-b":{url:note.bUrl,sha:note.bSha}},i+1,r.previous,seen,source);
    for(const role of ROLES)seen.add(read[role].challenge);
   }
   return {ledger,version:disk.version,seen,source};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async admit(entries){
  const {ledger,version,seen,source}=await this.reopen();
  try{
   await this.verifyPair(entries,ledger.records.length+1,ledger.trustedTip,seen,source);
   const r=await ledger.append({kind:"observe",
    evidence:[entries["custody-a"].sha,entries["custody-b"].sha],
    note:canonical({domain:D,aUrl:entries["custody-a"].url,aSha:entries["custody-a"].sha,
      bUrl:entries["custody-b"].url,bSha:entries["custody-b"].sha})});
   const snap=ledger.snapshot();
   check(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,"competing external custody CAS");
   const back=sqliteCommand(this.databasePath,{op:"read"});
   check(back.version===version+1&&canonical(back.snapshot)===canonical(snap),
    "ambiguous external custody readback");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {verifiedCustodyOriginalPairs:ledger.records.length,
   distinctConfiguredTransports:true,independentAdministratorsProven:false,
   independentPhysicalRetentionProven:false,externalFinality:"HOLD"};
 }
}
