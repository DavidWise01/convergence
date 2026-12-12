/* BRACE v23 — cross-origin signed checkpoint readback gate.
 * Two distinct, caller-enrolled HTTPS origins and Ed25519 signing keys;
 * exact two-read bytes, deny redirects, downgrade, mutation, conflicting
 * source tips or signed challenges. Does not certify independent operators.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/CROSS-ORIGIN-HIGHWATER/v23",H=/^[a-f0-9]{64}$/;
const ROLES=["witness-a","witness-b"];
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const assert=(v,m)=>{if(!v)stop(m);};
const fields=(v,keys)=>assert(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"unexpected fields");
const parse=s=>{let v;try{v=JSON.parse(s);}catch{stop("invalid JSON");}
 assert(canonical(v)===s,"noncanonical signed original");return v;};
const unhex=s=>{assert(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid hex");
 return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
export function strictWitnessUrl(url,allowedHost){
 assert(typeof url==="string"&&typeof allowedHost==="string"&&
  /^[a-z0-9.-]+$/.test(allowedHost),"invalid witness origin");
 let u;try{u=new URL(url);}catch{stop("invalid witness HTTPS URL");}
 assert(u.protocol==="https:"&&u.hostname===allowedHost&&u.host===allowedHost&&
  !u.username&&!u.password&&!u.port&&!u.search&&!u.hash&&
  u.pathname.startsWith("/")&&u.pathname.length>1&&!u.pathname.split("/").some(x=>x==="."||x===".."||/%2f|%5c|%2e/i.test(x)),
  "untrusted, mutable, or redirected origin");
 assert(u.href===url,"noncanonical URL");
 return u.href;
}
export async function strictHttpsBytes(url,options={}){
 const {fetchImpl=fetch,allowedHost}=options;
 strictWitnessUrl(url,allowedHost);
 let res;try{res=await fetchImpl(url,{redirect:"error",cache:"no-store",credentials:"omit"});}
 catch{stop("witness HTTPS request failed");}
 assert(res?.ok&&res.url===url,"failed, redirected or changed-origin response");
 const declared=res.headers?.get?.("content-length");
 assert(declared===null||declared===undefined||(Number.isSafeInteger(Number(declared))&&
  Number(declared)>=0&&Number(declared)<=65536),"oversize response");
 const bytes=new Uint8Array(await res.arrayBuffer());
 assert(bytes.length<=65536,"oversize original");
 return bytes;
}
export function crossOriginStatement({role,sourceTip,sourceSnapshotSha,epoch,previous,challenge,retainedTip}){
 assert(ROLES.includes(role)&&H.test(sourceTip)&&H.test(sourceSnapshotSha)&&H.test(retainedTip),
  "invalid source evidence");
 assert(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311,"invalid epoch");
 assert(previous===null||H.test(previous),"invalid predecessor");
 assert(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"invalid challenge");
 return canonical({domain:D,role,sourceTip,sourceSnapshotSha,epoch,previous,challenge,retainedTip});
}
async function witness(entry,anchor,host,role,fetchBytes,expectedSha){
 fields(entry,["url","sha"]);fields(anchor,["publicHex","fingerprint"]);
 assert(entry.sha===expectedSha&&H.test(entry.sha),"out-of-band original pin differs");
 strictWitnessUrl(entry.url,host);
 assert(/^[a-f0-9]{64}$/.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
   await sha256(anchor.publicHex)===anchor.fingerprint,"untrusted witness enrollment");
 const a=await fetchBytes(entry.url,host),b=await fetchBytes(entry.url,host);
 assert(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&
  b.length<=65536&&Buffer.from(a).equals(Buffer.from(b)),"witness original equivocation");
 let original;try{original=new TextDecoder("utf-8",{fatal:true}).decode(a);}
 catch{stop("invalid witness UTF-8");}
 assert(await sha256(original)===entry.sha,"witness original digest mismatch");
 const env=parse(original);fields(env,["statement","signature"]);
 assert(typeof env.statement==="string"&&typeof env.signature==="string"&&/^[a-f0-9]{128}$/.test(env.signature),
  "malformed signed response");
 const s=parse(env.statement);
 fields(s,["domain","role","sourceTip","sourceSnapshotSha","epoch","previous","challenge","retainedTip"]);
 assert(s.domain===D&&s.role===role&&crossOriginStatement(s)===env.statement,
  "signed response domain/role mismatch");
 let verified=false;
 try{
  const key=await crypto.subtle.importKey("raw",unhex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  verified=await crypto.subtle.verify("Ed25519",key,unhex(env.signature),
    new TextEncoder().encode(env.statement));
 }catch{stop("signature verification unavailable");}
 assert(verified,"signed original forged");
 return s;
}
export class CrossOriginHighwaterV23 {
 constructor({sourceVerify,sourceTip,sourceSnapshotSha,anchors,hosts,fetchBytes,expectedSha,
  databasePath,trustedTip=null,maxRecords=1311}){
  assert(typeof sourceVerify==="function"&&H.test(sourceTip)&&H.test(sourceSnapshotSha),
   "caller pinned v22 source verification required");
  for(const x of [anchors,hosts,expectedSha])assert(x&&
   Object.keys(x).sort().join("|")==="witness-a|witness-b","two exact witness slots required");
  assert(hosts["witness-a"]!==hosts["witness-b"]&&
   anchors["witness-a"].publicHex!==anchors["witness-b"].publicHex,
   "different hostnames and witness public keys required");
  assert(typeof fetchBytes==="function"&&typeof databasePath==="string"&&
   (trustedTip===null||H.test(trustedTip)),"audit store or tip invalid");
  this.sourceVerify=sourceVerify;this.sourceTip=sourceTip;this.sourceSnapshotSha=sourceSnapshotSha;
  this.anchors=anchors;this.hosts=hosts;this.fetchBytes=fetchBytes;this.expectedSha=expectedSha;
  this.databasePath=databasePath;this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async verifyPair(entries,epoch,previous,used){
  fields(entries,["witness-a","witness-b"]);
  assert(entries["witness-a"].url!==entries["witness-b"].url&&
   entries["witness-a"].sha!==entries["witness-b"].sha,"duplicate original");
  const signed={};
  for(const role of ROLES){
   signed[role]=await witness(entries[role],this.anchors[role],this.hosts[role],role,
    this.fetchBytes,this.expectedSha[role]);
   const s=signed[role];
   assert(s.sourceTip===this.sourceTip&&s.retainedTip===this.sourceTip&&
    s.sourceSnapshotSha===this.sourceSnapshotSha&&s.epoch===epoch&&s.previous===previous,
    "conflicting or stale source highwater");
   assert(!used.has(s.challenge),"replayed challenge");
  }
  assert(signed["witness-a"].challenge!==signed["witness-b"].challenge,"shared challenge");
  return signed;
 }
 async reopen(){
  assert(!this.hold,"session HOLD");
  try{
   assert(await this.sourceVerify(this.sourceTip,this.sourceSnapshotSha)===true,
    "v22 source requalification failed");
   const stored=sqliteCommand(this.databasePath,{op:"read"});
   assert(stored.snapshot?.trustedTip===this.tip&&
    stored.snapshot.maxRecords===this.maxRecords,"caller retained checkpoint mismatched");
   const ledger=new BraceLedger(stored.snapshot);await ledger.verify();
   const used=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i],x=parse(r.note);
    fields(x,["domain","aUrl","aSha","bUrl","bSha"]);
    assert(r.kind==="observe"&&r.evidence.length===2&&
     x.domain===D&&r.evidence[0]===x.aSha&&r.evidence[1]===x.bSha,"witness receipt mismatch");
    const statements=await this.verifyPair({
      "witness-a":{url:x.aUrl,sha:x.aSha},"witness-b":{url:x.bUrl,sha:x.bSha}
    },i+1,r.previous,used);
    used.add(statements["witness-a"].challenge);used.add(statements["witness-b"].challenge);
   }
   return {ledger,version:stored.version,used};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async attest(entries){
  const {ledger,version,used}=await this.reopen();
  try{
   await this.verifyPair(entries,ledger.records.length+1,ledger.trustedTip,used);
   const r=await ledger.append({kind:"observe",
    evidence:[entries["witness-a"].sha,entries["witness-b"].sha],
    note:canonical({domain:D,aUrl:entries["witness-a"].url,aSha:entries["witness-a"].sha,
      bUrl:entries["witness-b"].url,bSha:entries["witness-b"].sha})});
   const snapshot=ledger.snapshot();
   assert(await sqliteCASStore(this.databasePath).compareAndSwap(version,snapshot)===true,
    "competing witness CAS");
   const state=sqliteCommand(this.databasePath,{op:"read"});
   assert(state.version===version+1&&canonical(state.snapshot)===canonical(snapshot),
    "ambiguous witness acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {crossOriginCheckpointPairs:ledger.records.length,
   distinctHostnamesVerified:true,independentAdministrationProven:false,
   independentHighwaterRetentionProven:false,externalFinality:"HOLD"};
 }
}
