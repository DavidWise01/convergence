/* BRACE v24 — signed witness service enrollment and pinned checkpoint gate.
 * Caller supplies root keys, original hashes, service identities and full
 * v23 configuration. Two distinct roots and hosts are NOT independence proof.
 */
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {CrossOriginHighwaterV23,strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const D="BRACE/SERVICE-ENROLLMENT/v24",H=/^[a-f0-9]{64}$/;
const roles=["witness-a","witness-b"];
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(x,m)=>{if(!x)hold(m);};
const exact=(o,keys)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===keys.slice().sort().join("|"),"enrollment fields invalid");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{hold("invalid signed JSON");}
 ck(canonical(x)===s,"noncanonical original");return x;};
const bytes=s=>Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));
export function serviceEnrollmentStatement({role,operator,hostname,publicHex,fingerprint,sourceTip,sourceSnapshotSha,checkpointSha,epoch,predecessor}){
 ck(roles.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"operator/role");
 ck(typeof hostname==="string"&&/^[a-z0-9.-]+$/.test(hostname),"hostname");
 strictWitnessUrl("https://"+hostname+"/enrollment",hostname);
 ck(H.test(publicHex)&&H.test(fingerprint)&&H.test(sourceTip)&&H.test(sourceSnapshotSha)&&
 H.test(checkpointSha),"invalid enrollment pins");
 ck(epoch===1&&predecessor===null,"unenrolled renewal prohibited");
 return canonical({domain:D,role,operator,hostname,publicHex,fingerprint,
  sourceTip,sourceSnapshotSha,checkpointSha,epoch,predecessor});
}
async function verifyService(role,entry,root,expected,v23){
 exact(entry,["url","sha"]);exact(root,["publicHex","fingerprint"]);
 ck(H.test(entry.sha)&&H.test(root.publicHex)&&H.test(root.fingerprint)&&
   await sha256(root.publicHex)===root.fingerprint,"root enrollment pin invalid");
 strictWitnessUrl(entry.url,v23.hosts[role]);
 const a=await v23.fetchBytes(entry.url,v23.hosts[role]);
 const b=await v23.fetchBytes(entry.url,v23.hosts[role]);
 ck(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&
  Buffer.from(a).equals(Buffer.from(b)),"enrollment original equivocation");
 let original;try{original=new TextDecoder("utf-8",{fatal:true}).decode(a);}
 catch{hold("invalid original encoding");}
 ck(await sha256(original)===entry.sha,"original digest mismatch");
 const envelope=parse(original);exact(envelope,["statement","signature"]);
 ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
  /^[a-f0-9]{128}$/.test(envelope.signature),"invalid enrollment signature");
 const statement=parse(envelope.statement);
 exact(statement,["domain","role","operator","hostname","publicHex","fingerprint","sourceTip",
  "sourceSnapshotSha","checkpointSha","epoch","predecessor"]);
 ck(statement.domain===D&&serviceEnrollmentStatement(statement)===envelope.statement,
   "malformed signed enrollment");
 ck(statement.role===role&&statement.operator===expected.operator&&
 statement.hostname===v23.hosts[role]&&statement.publicHex===v23.anchors[role].publicHex&&
 statement.fingerprint===v23.anchors[role].fingerprint&&
 statement.sourceTip===v23.sourceTip&&
 statement.sourceSnapshotSha===v23.sourceSnapshotSha&&
 statement.checkpointSha===v23.expectedSha[role]&&await sha256(statement.publicHex)===statement.fingerprint,
 "enrollment does not match caller-pinned source");
 let valid=false;
 try{
  const k=await crypto.subtle.importKey("raw",bytes(root.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",k,bytes(envelope.signature),
   new TextEncoder().encode(envelope.statement));
 }catch{hold("Ed25519 verifier unavailable");}
 ck(valid,"enrollment root signature invalid");
 return statement;
}
export class ServiceEnrollmentV24{
 constructor({v23Config,entries,roots,operators,retainedTip=null}){
  ck(v23Config&&entries&&roots&&operators,"caller trust bundle missing");
  for(const obj of [entries,roots,operators])
   ck(Object.keys(obj).sort().join("|")==="witness-a|witness-b","exact two witness slots required");
  ck(roots["witness-a"].publicHex!==roots["witness-b"].publicHex&&
     operators["witness-a"]!==operators["witness-b"],"separate enrollment identities required");
  ck(retainedTip===null||H.test(retainedTip),"retained highwater invalid");
  this.v23Config=v23Config;this.entries=entries;this.roots=roots;
  this.operators=operators;this.retainedTip=retainedTip;this.hold=false;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   const v23=new CrossOriginHighwaterV23({...this.v23Config,trustedTip:this.retainedTip});
   await v23.reopen();
   ck(this.entries["witness-a"].url!==this.entries["witness-b"].url&&
     this.entries["witness-a"].sha!==this.entries["witness-b"].sha,"shared enrollment original");
   for(const role of roles){
    await verifyService(role,this.entries[role],this.roots[role],
      {operator:this.operators[role]},this.v23Config);
   }
   return v23;
  }catch(e){this.hold=true;hold(e.message);}
 }
 async attest(checkpointEntries){
  const v23=await this.reopen();
  try{
   const receipt=await v23.attest(checkpointEntries);
   this.retainedTip=receipt.hash;
   return receipt;
  }catch(e){this.hold=true;hold(e.message);}
 }
 async status(){
  const v23=await this.reopen();
  const status=await v23.status();
  return {...status,signedServiceEnrollments:2,
   independentlyOperatedWitnessesProven:false,externalFinality:"HOLD"};
 }
}
