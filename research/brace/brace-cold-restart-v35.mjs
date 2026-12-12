/* BRACE v35 — cold-restart evidence intake.
 * Read-only qualification of externally supplied signed restart observations.
 * Upstream v34 history must pass first. No auto-approval or finality promotion.
 * Distinct signatures and boot claims do not prove distinct physical machines.
 */
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {OperatorEvidenceV34} from "./brace-governance-v34.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const D="BRACE/COLD-RESTART-EVIDENCE/v35",H=/^[0-9a-f]{64}$/,ROLES=["anchor-a","anchor-b"];
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)stop(m);};
const shape=(x,keys)=>ck(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected recovery evidence fields");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{stop("invalid original JSON");}
 ck(canonical(x)===s,"noncanonical signed original");return x;};
const hex=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid signature hex");
 return Uint8Array.from(h.match(/../g).map(x=>parseInt(x,16)));};
export function coldRestartStatement({role,operator,administrator,retainedTip,checkpointSha,
  governanceSha,beforeBoot,afterBoot,sequence,challenge}){
 ck(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator)&&
  typeof administrator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(administrator),"recovery identity");
 ck(H.test(retainedTip)&&H.test(checkpointSha)&&H.test(governanceSha),"unbound recovery source");
 ck(typeof beforeBoot==="string"&&beforeBoot.length>=16&&beforeBoot.length<=128&&
    typeof afterBoot==="string"&&afterBoot.length>=16&&afterBoot.length<=128&&
    beforeBoot!==afterBoot,"restart boot identities invalid");
 ck(Number.isSafeInteger(sequence)&&sequence>=1&&sequence<=1311,"sequence invalid");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"challenge invalid");
 return canonical({domain:D,role,operator,administrator,retainedTip,checkpointSha,governanceSha,
   beforeBoot,afterBoot,sequence,challenge});
}
export class ColdRestartEvidenceV35{
 constructor({v34Config,readbackOriginals=null,readbackRoots=null,readbackHosts=null,fetchImpls=null}){
  ck(v34Config&&v34Config.v33Config&&H.test(v34Config.v33Config.v32Tip),
    "v34 verified source configuration missing");
  if(readbackOriginals!==null||readbackRoots!==null||readbackHosts!==null){
   for(const x of [readbackOriginals,readbackRoots,readbackHosts])shape(x,ROLES);
   ck(readbackOriginals["anchor-a"].url!==readbackOriginals["anchor-b"].url&&
     readbackRoots["anchor-a"].publicHex!==readbackRoots["anchor-b"].publicHex&&
     readbackHosts["anchor-a"]!==readbackHosts["anchor-b"],"separated evidence missing");
   for(const role of ROLES){
    shape(readbackOriginals[role],["url","sha"]);
    shape(readbackRoots[role],["publicHex","fingerprint"]);
    strictWitnessUrl(readbackOriginals[role].url,readbackHosts[role]);
    ck(H.test(readbackOriginals[role].sha)&&H.test(readbackRoots[role].publicHex)&&
      H.test(readbackRoots[role].fingerprint),"externally pinned evidence missing");
   }
  }
  if(fetchImpls!==null){
   shape(fetchImpls,ROLES);
   ck(fetchImpls["anchor-a"]!==fetchImpls["anchor-b"]&&
     ROLES.every(role=>typeof fetchImpls[role]==="function"),"shared evidence transport");
  }
  Object.assign(this,{v34Config,readbackOriginals,readbackRoots,readbackHosts,fetchImpls,held:false});
 }
 async qualify(){
  ck(!this.held,"session HOLD");
  try{
   const source=await new OperatorEvidenceV34(this.v34Config).qualify();
   if(this.readbackOriginals===null){
    return {historicalPairs:source.historicalPairs,signedRestartObservations:0,
      missingIndependentEvidence:true,independentOperationProven:false,
      physicalRestartProven:false,externalFinality:"HOLD"};
   }
   const nonces=new Set(),boots=new Set();
   for(const role of ROLES){
    const entry=this.readbackOriginals[role],root=this.readbackRoots[role];
    const host=this.readbackHosts[role];
    const opts={fetchImpl:this.fetchImpls?.[role]??fetch};
    const a=await strictLiveOriginal(entry.url,host,opts);
    const b=await strictLiveOriginal(entry.url,host,opts);
    ck(Buffer.from(a).equals(Buffer.from(b)),"cold-restart original equivocation");
    const raw=new TextDecoder("utf-8",{fatal:true}).decode(a);
    ck(await sha256(raw)===entry.sha,"cold-restart source digest changed");
    const envelope=parse(raw);shape(envelope,["statement","signature"]);
    ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
      /^[0-9a-f]{128}$/.test(envelope.signature),"invalid restart envelope");
    const s=parse(envelope.statement);
    shape(s,["domain","role","operator","administrator","retainedTip","checkpointSha",
      "governanceSha","beforeBoot","afterBoot","sequence","challenge"]);
    ck(s.domain===D&&s.role===role&&coldRestartStatement(s)===envelope.statement,
      "restart signed statement altered");
    ck(s.operator===this.v34Config.v33Config.v32Config.operators[role]&&
      s.administrator===this.v34Config.authorities[role]&&
      s.retainedTip===this.v34Config.v33Config.v32Tip&&
      s.checkpointSha===this.v34Config.v33Config.expectedOriginals[role].sha&&
      s.governanceSha===this.v34Config.governanceOriginals[role].sha&&s.sequence===1,
      "cold-restart observation conflicts with pinned highwater");
    ck(!nonces.has(s.challenge),"replayed restart challenge");nonces.add(s.challenge);
    ck(!boots.has(s.beforeBoot)&&!boots.has(s.afterBoot),"boot identity reused");
    boots.add(s.beforeBoot);boots.add(s.afterBoot);
    ck(await sha256(root.publicHex)===root.fingerprint,"untrusted restart key");
    let ok=false;
    try{
     const key=await crypto.subtle.importKey("raw",hex(root.publicHex),{name:"Ed25519"},false,["verify"]);
     ok=await crypto.subtle.verify("Ed25519",key,hex(envelope.signature),
       new TextEncoder().encode(envelope.statement));
    }catch{stop("restart signature verifier unavailable");}
    ck(ok,"restart evidence signature invalid");
   }
   return {historicalPairs:source.historicalPairs,signedRestartObservations:2,
    missingIndependentEvidence:false,independentOperationProven:false,
    physicalRestartProven:false,externalFinality:"HOLD"};
  }catch(e){this.held=true;stop(e.message);}
 }
}
