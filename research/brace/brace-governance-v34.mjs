/* BRACE v34 — independently pinned operator-governance proof intake.
 * Verifies signed governance enrollments against exact v33 live-source pins.
 * It is impossible to derive administrator independence merely from signatures;
 * real-world operator evidence remains a separate, explicit HOLD.
 */
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {LiveOriginalGateV33,strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const D="BRACE/OPERATOR-EVIDENCE/v34",H=/^[a-f0-9]{64}$/,ROLES=["anchor-a","anchor-b"];
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)hold(m);};
const fields=(o,keys)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===keys.slice().sort().join("|"),"unexpected governance fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{hold("invalid governance JSON");}
 ck(canonical(o)===s,"noncanonical governance original");return o;};
const bytes=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid hex");
 return Uint8Array.from(h.match(/../g).map(x=>parseInt(x,16)));};
export function governanceStatement({role,authority,operator,origin,subjectKey,subjectFingerprint,
 checkpointUrl,checkpointSha,retainedTip,challenge}){
 ck(ROLES.includes(role)&&typeof authority==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(authority)&&
  typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"governance identity");
 strictWitnessUrl(checkpointUrl,origin);
 ck(H.test(subjectKey)&&H.test(subjectFingerprint)&&H.test(checkpointSha)&&H.test(retainedTip),
   "governance key or retained highwater invalid");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"governance challenge invalid");
 return canonical({domain:D,role,authority,operator,origin,subjectKey,subjectFingerprint,
  checkpointUrl,checkpointSha,retainedTip,challenge});
}
export class OperatorEvidenceV34{
 constructor({v33Config,governanceRoots,authorities,governanceOriginals,governanceHosts,fetchImpls=null}){
  ck(v33Config&&v33Config.v32Config&&H.test(v33Config.v32Tip),"v33 pinned custody source required");
  for(const x of [governanceRoots,authorities,governanceOriginals,governanceHosts])
   fields(x,ROLES);
  ck(governanceRoots["anchor-a"].publicHex!==governanceRoots["anchor-b"].publicHex&&
    authorities["anchor-a"]!==authorities["anchor-b"]&&
    governanceHosts["anchor-a"]!==governanceHosts["anchor-b"],
    "governance roles not distinct");
  for(const role of ROLES){
   const root=governanceRoots[role],pin=governanceOriginals[role];
   fields(root,["publicHex","fingerprint"]);fields(pin,["url","sha"]);
   ck(H.test(root.publicHex)&&H.test(root.fingerprint)&&H.test(pin.sha),
    "governance root or original pin invalid");
   strictWitnessUrl(pin.url,governanceHosts[role]);
   ck(root.publicHex!==v33Config.v32Config.anchors[role].publicHex,
    "governance key identical to custody key");
  }
  if(fetchImpls!==null){
   fields(fetchImpls,ROLES);
   ck(fetchImpls["anchor-a"]!==fetchImpls["anchor-b"]&&
     ROLES.every(r=>typeof fetchImpls[r]==="function"),"governance transport sharing");
  }
  Object.assign(this,{v33Config,governanceRoots,authorities,governanceOriginals,
    governanceHosts,fetchImpls,hold:false});
 }
 async qualify(){
  ck(!this.hold,"session HOLD");
  try{
   const v33=new LiveOriginalGateV33(this.v33Config);
   const source=await v33.qualify();
   const seen=new Set();
   for(const role of ROLES){
    const entry=this.governanceOriginals[role],host=this.governanceHosts[role];
    const read=()=>strictLiveOriginal(entry.url,host,{
      fetchImpl:this.fetchImpls?.[role]??fetch});
    const a=await read(),b=await read();
    ck(Buffer.from(a).equals(Buffer.from(b)),"governance original equivocation");
    const raw=new TextDecoder("utf-8",{fatal:true}).decode(a);
    ck(await sha256(raw)===entry.sha,"governance original SHA mismatch");
    const envelope=parse(raw);fields(envelope,["statement","signature"]);
    ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
      /^[a-f0-9]{128}$/.test(envelope.signature),"governance signed envelope invalid");
    const s=parse(envelope.statement);
    fields(s,["domain","role","authority","operator","origin","subjectKey","subjectFingerprint",
      "checkpointUrl","checkpointSha","retainedTip","challenge"]);
    ck(s.domain===D&&s.role===role&&governanceStatement(s)===envelope.statement,
      "governance signed domain");
    const root=this.governanceRoots[role],subject=this.v33Config.v32Config.anchors[role];
    ck(await sha256(root.publicHex)===root.fingerprint,"governance key fingerprint invalid");
    ck(s.authority===this.authorities[role]&&
       s.operator===this.v33Config.v32Config.operators[role]&&
       s.origin===this.v33Config.v32Config.hosts[role]&&
       s.subjectKey===subject.publicHex&&s.subjectFingerprint===subject.fingerprint&&
       s.checkpointUrl===this.v33Config.expectedOriginals[role].url&&
       s.checkpointSha===this.v33Config.expectedOriginals[role].sha&&
       s.retainedTip===this.v33Config.v32Tip,"governance enrollment not bound to caller pins");
    ck(!seen.has(s.challenge),"reused governance challenge");
    seen.add(s.challenge);
    let ok=false;try{
     const key=await crypto.subtle.importKey("raw",bytes(root.publicHex),{name:"Ed25519"},false,["verify"]);
     ok=await crypto.subtle.verify("Ed25519",key,bytes(envelope.signature),
       new TextEncoder().encode(envelope.statement));
    }catch{hold("governance Ed25519 unsupported");}
    ck(ok,"governance root signature invalid");
   }
   return {historicalPairs:source.historicalPairs,signedGovernanceEnrollments:2,
     simulatedTransport:this.fetchImpls!==null||source.syntheticTestMode,
     actualIndependentAdministrationVerified:false,actualOffHostColdRecoveryVerified:false,
     externalFinality:"HOLD"};
  }catch(e){this.hold=true;hold(e.message);}
 }
}
