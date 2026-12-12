/* BRACE v27 — external checkpoint comparison for signed v26 recovery.
 * Two caller-enrolled witness keys and origins, original-byte readback,
 * SHA-256 pins, replay denial, pinned journal CAS. This is a synthetic
 * protocol layer, not proof of independently operated custody.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {RecoveryChallengeV26} from "./brace-recovery-challenge-v26.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const DOMAIN="BRACE/RETAINED-RECOVERY/v27",H=/^[a-f0-9]{64}$/,ROLES=["holder-a","holder-b"];
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const need=(x,m)=>{if(!x)fail(m);};
const shape=(x,keys)=>need(x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected retained checkpoint fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{fail("invalid checkpoint JSON");}
 need(canonical(o)===s,"noncanonical checkpoint original");return o;};
const toBytes=h=>{need(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid hex");
 return Uint8Array.from(h.match(/../g).map(x=>parseInt(x,16)));};
export function retainedRecoveryStatement({holder,operator,sourceTip,sourceVersion,snapshotSha,epoch,previous,challenge}){
 need(ROLES.includes(holder)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"holder identity invalid");
 need(H.test(sourceTip)&&H.test(snapshotSha)&&Number.isSafeInteger(sourceVersion)&&sourceVersion>=1,"retained source invalid");
 need(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),"retained epoch invalid");
 need(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"retained challenge invalid");
 return canonical({domain:DOMAIN,holder,operator,sourceTip,sourceVersion,snapshotSha,epoch,previous,challenge});
}
async function signed(entry,holder,root,host,fetchBytes){
 shape(entry,["url","sha"]);shape(root,["publicHex","fingerprint"]);
 strictWitnessUrl(entry.url,host);
 need(H.test(entry.sha)&&H.test(root.publicHex)&&H.test(root.fingerprint)&&
  await sha256(root.publicHex)===root.fingerprint,"untrusted holder key");
 const a=await fetchBytes(entry.url,host),b=await fetchBytes(entry.url,host);
 need(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&b.length<=65536&&
   Buffer.from(a).equals(Buffer.from(b)),"checkpoint original equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}catch{fail("invalid checkpoint UTF-8");}
 need(await sha256(raw)===entry.sha,"original digest substitution");
 const envelope=parse(raw);shape(envelope,["statement","signature"]);
 need(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
  /^[a-f0-9]{128}$/.test(envelope.signature),"invalid checkpoint signature");
 const s=parse(envelope.statement);
 shape(s,["domain","holder","operator","sourceTip","sourceVersion","snapshotSha","epoch","previous","challenge"]);
 need(s.domain===DOMAIN&&s.holder===holder&&retainedRecoveryStatement(s)===envelope.statement,
  "signed checkpoint statement mismatch");
 let valid=false;try{
  const key=await crypto.subtle.importKey("raw",toBytes(root.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",key,toBytes(envelope.signature),
   new TextEncoder().encode(envelope.statement));
 }catch{fail("Ed25519 verification unavailable");}
 need(valid,"checkpoint signature invalid");return s;
}
export class RetainedRecoveryV27{
 constructor({v26Config,v26Tip,holderKeys,holderHosts,holderOperators,fetchBytes,databasePath,
  trustedTip=null,maxRecords=1311}){
  need(v26Config&&H.test(v26Tip)&&typeof fetchBytes==="function"&&typeof databasePath==="string"&&
    databasePath!==v26Config.databasePath,"v26 source or separate journal missing");
  for(const v of [holderKeys,holderHosts,holderOperators]){
   need(v&&Object.keys(v).sort().join("|")==="holder-a|holder-b","two holder slots required");
  }
  need(holderKeys["holder-a"].publicHex!==holderKeys["holder-b"].publicHex&&
    holderHosts["holder-a"]!==holderHosts["holder-b"]&&
    holderOperators["holder-a"]!==holderOperators["holder-b"],"holders not distinct");
  const existing=[v26Config.issuerHost,...Object.values(v26Config.v25Config.v24Config.v23Config.hosts)];
  for(const holder of ROLES){
   strictWitnessUrl("https://"+holderHosts[holder]+"/retained",holderHosts[holder]);
   need(!existing.includes(holderHosts[holder]),"holder shares source administrative endpoint");
  }
  need(trustedTip===null||H.test(trustedTip),"caller retained highwater invalid");
  Object.assign(this,{v26Config,v26Tip,holderKeys,holderHosts,holderOperators,fetchBytes,
   databasePath,tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new RecoveryChallengeV26({...this.v26Config,trustedTip:this.v26Tip}).reopen();
  const x=sqliteCommand(this.v26Config.databasePath,{op:"read"});
  need(x.snapshot?.trustedTip===this.v26Tip&&x.version>=1,"v26 source highwater missing");
  return {version:x.version,snapshotSha:await sha256(canonical(x.snapshot))};
 }
 async checkPair(pair,epoch,previous,used,source){
  shape(pair,["holder-a","holder-b"]);
  need(pair["holder-a"].url!==pair["holder-b"].url&&
    pair["holder-a"].sha!==pair["holder-b"].sha,"checkpoint original duplication");
  const checked={};
  for(const holder of ROLES){
   checked[holder]=await signed(pair[holder],holder,this.holderKeys[holder],
    this.holderHosts[holder],this.fetchBytes);
   const s=checked[holder];
   need(s.operator===this.holderOperators[holder]&&s.sourceTip===this.v26Tip&&
    s.sourceVersion===source.version&&s.snapshotSha===source.snapshotSha&&
    s.epoch===epoch&&s.previous===previous,"stale or contradictory highwater");
   need(!used.has(s.challenge),"retained challenge replay");
  }
  need(checked["holder-a"].challenge!==checked["holder-b"].challenge,"shared challenge");
  return checked;
 }
 async reopen(){
  need(!this.hold,"session HOLD");
  try{
   const source=await this.source();
   const x=sqliteCommand(this.databasePath,{op:"read"});
   need(x.snapshot?.trustedTip===this.tip&&x.snapshot.maxRecords===this.maxRecords,
     "retained checkpoint rollback");
   const ledger=new BraceLedger(x.snapshot);await ledger.verify();
   const used=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i];
    need(r.kind==="observe"&&r.evidence.length===2,"invalid checkpoint receipt");
    const n=parse(r.note);shape(n,["domain","aUrl","aSha","bUrl","bSha"]);
    need(n.domain===DOMAIN&&r.evidence[0]===n.aSha&&r.evidence[1]===n.bSha,
      "retained checkpoint receipt substitution");
    const signedPair=await this.checkPair({"holder-a":{url:n.aUrl,sha:n.aSha},
      "holder-b":{url:n.bUrl,sha:n.bSha}},i+1,r.previous,used,source);
    for(const role of ROLES)used.add(signedPair[role].challenge);
   }
   return {ledger,version:x.version,source,used};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async attest(pair){
  const {ledger,version,source,used}=await this.reopen();
  try{
   await this.checkPair(pair,ledger.records.length+1,ledger.trustedTip,used,source);
   const r=await ledger.append({kind:"observe",
     evidence:[pair["holder-a"].sha,pair["holder-b"].sha],
     note:canonical({domain:DOMAIN,aUrl:pair["holder-a"].url,aSha:pair["holder-a"].sha,
      bUrl:pair["holder-b"].url,bSha:pair["holder-b"].sha})});
   const snapshot=ledger.snapshot();
   need(await sqliteCASStore(this.databasePath).compareAndSwap(version,snapshot)===true,
     "competing checkpoint admission");
   const x=sqliteCommand(this.databasePath,{op:"read"});
   need(x.version===version+1&&canonical(x.snapshot)===canonical(snapshot),
     "checkpoint commit acknowledgment ambiguous");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {retainedPairs:ledger.records.length,cryptographicSeparationVerified:true,
    independentAdministratorsProven:false,independentRetentionProven:false,
    powerLossDurabilityProven:false,externalFinality:"HOLD"};
 }
}
