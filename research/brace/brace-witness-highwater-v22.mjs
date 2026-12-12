/* BRACE v22 — signed dual-witness checkpoints over verified v21 history.
 * Requalifies v21 on every reopen; pins two exact original SHA/URLs and
 * witness keys separately; rejects divergent signed histories and rollback.
 * This does NOT establish independently governed witness administration.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {RootSuccessionV21} from "./brace-root-succession-v21.mjs";
import {originalReadback} from "./brace-published-v5.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/DUAL-WITNESS-CHECKPOINT/v22",H=/^[a-f0-9]{64}$/;
const roles=["witness-a","witness-b"];
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)fail(m);};
const exact=(v,fields)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===fields.slice().sort().join("|"),"unexpected witness fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{fail("invalid JSON");}
 ck(canonical(o)===s,"noncanonical signed original");return o;};
const unhex=s=>{ck(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid hex");
 return Uint8Array.from(s.match(/../g).map(v=>parseInt(v,16)));};
export function checkpointStatement({witness,sourceTip,snapshotSha,rootStatesSha,epoch,previous,challenge}){
 ck(roles.includes(witness),"unknown witness");
 ck(H.test(sourceTip)&&H.test(snapshotSha)&&H.test(rootStatesSha),"unbound source");
 ck(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311,"invalid epoch");
 ck(previous===null||H.test(previous),"invalid predecessor");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"invalid challenge");
 return canonical({domain:D,witness,sourceTip,snapshotSha,rootStatesSha,epoch,previous,challenge});
}
async function signedOriginal(witness,entry,anchor,fetchBytes){
 exact(entry,["url","sha"]);exact(anchor,["publicHex","fingerprint"]);
 ck(/^[a-f0-9]{64}$/.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
  await sha256(anchor.publicHex)===anchor.fingerprint,"wrong enrolled witness key");
 const original=await originalReadback(entry.url,entry.sha,fetchBytes);
 const env=parse(original);exact(env,["statement","signature"]);
 ck(typeof env.statement==="string"&&typeof env.signature==="string"&&
  /^[a-f0-9]{128}$/.test(env.signature),"invalid witness signature shape");
 const s=parse(env.statement);
 exact(s,["domain","witness","sourceTip","snapshotSha","rootStatesSha","epoch","previous","challenge"]);
 ck(s.domain===D&&s.witness===witness&&checkpointStatement(s)===env.statement,"signed witness domain mismatch");
 let valid=false;
 try{
  const key=await crypto.subtle.importKey("raw",unhex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",key,unhex(env.signature),
   new TextEncoder().encode(env.statement));
 }catch{fail("Ed25519 verifier unavailable");}
 ck(valid,"signed witness original invalid");
 return s;
}
export class WitnessHighwaterV22{
 constructor({v21Config,v21Tip,anchors,fetchBytes,databasePath,trustedTip=null,maxRecords=1311}){
  ck(v21Config&&H.test(v21Tip)&&typeof fetchBytes==="function","pinned v21 required");
  ck(anchors&&Object.keys(anchors).sort().join("|")==="witness-a|witness-b"&&
    anchors["witness-a"].publicHex!==anchors["witness-b"].publicHex,"two distinct witness keys required");
  ck(typeof databasePath==="string"&&databasePath!==v21Config.databasePath&&
    databasePath!==v21Config.v20Config.databasePath&&
    databasePath!==v21Config.v20Config.v19Config.databasePath,"independent audit journal path required");
  ck(trustedTip===null||H.test(trustedTip),"caller highwater invalid");
  this.v21Config=v21Config;this.v21Tip=v21Tip;this.anchors=anchors;
  this.fetchBytes=fetchBytes;this.databasePath=databasePath;this.tip=trustedTip;
  this.maxRecords=maxRecords;this.hold=false;
 }
 async source(){
  const v21=await new RootSuccessionV21({...this.v21Config,trustedTip:this.v21Tip}).reopen();
  ck(v21.ledger.records.length>=1,"empty root succession cannot be witnessed");
  const disk=sqliteCommand(this.v21Config.databasePath,{op:"read"});
  const snapshotSha=await sha256(canonical(disk.snapshot));
  const rootStatesSha=await sha256(canonical({
   issuer:{fingerprint:v21.states.issuer.active.fingerprint,revoked:v21.states.issuer.revoked},
   custodian:{fingerprint:v21.states.custodian.active.fingerprint,revoked:v21.states.custodian.revoked}
  }));
  return {snapshotSha,rootStatesSha};
 }
 async pair(entries,epoch,previous,used,source){
  exact(entries,["witness-a","witness-b"]);
  ck(entries["witness-a"].url!==entries["witness-b"].url &&
    entries["witness-a"].sha!==entries["witness-b"].sha,"shared witness original");
  const statements={};
  for(const role of roles){
   statements[role]=await signedOriginal(role,entries[role],this.anchors[role],this.fetchBytes);
   const s=statements[role];
   ck(s.sourceTip===this.v21Tip&&s.snapshotSha===source.snapshotSha&&
    s.rootStatesSha===source.rootStatesSha&&s.epoch===epoch&&s.previous===previous,
    "stale, conflicting, or substituted highwater checkpoint");
   ck(!used.has(s.challenge),"one-use witness challenge replay");
  }
  ck(statements["witness-a"].challenge!==statements["witness-b"].challenge,"duplicated challenge across witnesses");
  return statements;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   const source=await this.source();
   const state=sqliteCommand(this.databasePath,{op:"read"});
   ck(state.snapshot?.trustedTip===this.tip&&state.snapshot.maxRecords===this.maxRecords,
    "retained witness highwater mismatch");
   const ledger=new BraceLedger(state.snapshot);await ledger.verify();
   const used=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i];
    ck(r.kind==="observe"&&r.evidence.length===2,"invalid witness receipt");
    const note=parse(r.note);
    exact(note,["domain","witnessAUrl","witnessASha","witnessBUrl","witnessBSha"]);
    ck(note.domain===D&&note.witnessASha===r.evidence[0]&&
      note.witnessBSha===r.evidence[1],"witness receipt tampered");
    const entries={"witness-a":{url:note.witnessAUrl,sha:note.witnessASha},
      "witness-b":{url:note.witnessBUrl,sha:note.witnessBSha}};
    const signed=await this.pair(entries,i+1,r.previous,used,source);
    used.add(signed["witness-a"].challenge);used.add(signed["witness-b"].challenge);
   }
   return {ledger,version:state.version,source,used};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async attest(entries){
  const {ledger,version,used,source}=await this.reopen();
  try{
   const signed=await this.pair(entries,ledger.records.length+1,ledger.trustedTip,used,source);
   ck(!used.has(signed["witness-a"].challenge)&&!used.has(signed["witness-b"].challenge),
    "replayed witness challenge");
   const note=canonical({domain:D,witnessAUrl:entries["witness-a"].url,witnessASha:entries["witness-a"].sha,
    witnessBUrl:entries["witness-b"].url,witnessBSha:entries["witness-b"].sha});
   const r=await ledger.append({kind:"observe",evidence:[entries["witness-a"].sha,entries["witness-b"].sha],note});
   const snapshot=ledger.snapshot();
   ck(await sqliteCASStore(this.databasePath).compareAndSwap(version,snapshot)===true,
    "competing witness CAS");
   const read=sqliteCommand(this.databasePath,{op:"read"});
   ck(read.version===version+1&&canonical(read.snapshot)===canonical(snapshot),
    "ambiguous witness CAS acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const x=await this.reopen();
  return {checkpointPairs:x.ledger.records.length,snapshotSha:x.source.snapshotSha,
   rootStatesSha:x.source.rootStatesSha,independentAdministrationProven:false,
   independentlyRetainedHighwaterProven:false,externalFinality:"HOLD"};
 }
}
