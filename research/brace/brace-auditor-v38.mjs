/* BRACE v38 — independent auditor-key signature qualification over v37.
 * Out-of-band pinned Ed25519 auditor root must sign all six witness original
 * URL/SHA commitments and the exact retained highwater. Audit is read twice.
 * This proves a signature under the pinned key, NOT independent administration.
 */
import {webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {probeLiveWitnessManifest} from "./brace-live-probe-v37.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
const DOMAIN="BRACE/AUDITOR-CONSUMPTION/v38",H=/^[0-9a-f]{64}$/,ROLES=["anchor-a","anchor-b"];
const stop=msg=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+msg);};
const check=(x,msg)=>{if(!x)stop(msg);};
const exact=(x,keys)=>check(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected auditor evidence fields");
const parsed=x=>{let o;try{o=JSON.parse(x);}catch{stop("invalid canonical JSON");}
 check(canonical(o)===x,"noncanonical signed auditor original");return o;};
const binary=s=>{check(typeof s==="string"&&/^(?:[0-9a-f]{2})+$/.test(s),"malformed signature hex");
 return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
export function auditorStatement({auditor,retainedTip,originals,challenge}){
 check(typeof auditor==="string"&&auditor.length>=3&&auditor.length<=128,"auditor identity invalid");
 check(H.test(retainedTip)&&typeof challenge==="string"&&challenge.length>=16&&
  challenge.length<=128,"unbound auditor challenge");
 exact(originals,ROLES);
 for(const role of ROLES){
  exact(originals[role],["checkpointUrl","checkpointSha","governanceUrl","governanceSha",
    "restartUrl","restartSha","publicHex","fingerprint"]);
  for(const field of ["checkpointSha","governanceSha","restartSha","publicHex","fingerprint"])
   check(H.test(originals[role][field]),"invalid signed witness digest");
 }
 return canonical({domain:DOMAIN,auditor,retainedTip,originals,challenge});
}
function sourceBindings(manifest){
 const originals={};
 for(const role of ROLES){
  const w=manifest.witnesses[role];
  originals[role]={checkpointUrl:w.checkpointUrl,checkpointSha:w.checkpointSha,
   governanceUrl:w.governanceUrl,governanceSha:w.governanceSha,
   restartUrl:w.restartUrl,restartSha:w.restartSha,publicHex:w.publicHex,fingerprint:w.fingerprint};
 }
 return originals;
}
export async function qualifyAuditorOriginalV38(manifest,{
 auditorRoot,fetchImpl=fetch,allowInjectedTransport=false
}={}){
 exact(auditorRoot,["publicHex","fingerprint"]);
 check(H.test(auditorRoot.publicHex)&&H.test(auditorRoot.fingerprint)&&
  await sha256(auditorRoot.publicHex)===auditorRoot.fingerprint,
  "auditor root does not match independently supplied pin");
 const probe=await probeLiveWitnessManifest(manifest,{fetchImpl,allowInjectedTransport});
 const url=manifest.externalAudit.auditUrl,host=new URL(url).hostname;
 const a=await strictLiveOriginal(url,host,{fetchImpl});
 const b=await strictLiveOriginal(url,host,{fetchImpl});
 check(Buffer.from(a).equals(Buffer.from(b)),"auditor original equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}
 catch{stop("auditor UTF-8 invalid");}
 const signed=parsed(raw);
 exact(signed,["statement","signature"]);
 check(typeof signed.statement==="string"&&/^[0-9a-f]{128}$/.test(signed.signature),
  "auditor envelope missing signature");
 const statement=parsed(signed.statement);
 exact(statement,["domain","auditor","retainedTip","originals","challenge"]);
 check(statement.domain===DOMAIN&&
  auditorStatement(statement)===signed.statement&&
  statement.auditor===manifest.externalAudit.auditor&&
  statement.retainedTip===manifest.retainedTip&&
  canonical(statement.originals)===canonical(sourceBindings(manifest)),
  "auditor statement conflicts with caller-pinned witness originals");
 let valid=false;try{
  const crypto=globalThis.crypto?.subtle??webcrypto.subtle;
  const key=await crypto.importKey("raw",binary(auditorRoot.publicHex),
   {name:"Ed25519"},false,["verify"]);
  valid=await crypto.verify("Ed25519",key,binary(signed.signature),
   new TextEncoder().encode(signed.statement));
 }catch{stop("auditor Ed25519 signature verification unavailable");}
 check(valid,"auditor signature invalid");
 return {originalsVerified:probe.originalsVerified,
  auditSignatureValid:true,auditorKeyPinned:true,
  signedWitnessOriginalsBound:6,syntheticTestMode:probe.readbackMode==="INJECTED_TEST",
  independentAdministratorControlProven:false,
  physicalColdRestartProven:false,externalFinality:"HOLD"};
}
