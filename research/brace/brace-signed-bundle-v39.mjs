/* BRACE v39 — external signed-auditor verification command core.
 * Never auto-discovers witnesses or imports a private signing key.
 * Run v38 against independently provided manifest + auditor public pin.
 * No independent-operation or power-loss finality claims are possible.
 */
import {webcrypto} from "node:crypto";
import {BraceHold} from "./brace-ledger.mjs";
import {qualifyAuditorOriginalV38} from "./brace-auditor-v38.mjs";
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const keys=(o,k)=>{if(!(o&&typeof o==="object"&&!Array.isArray(o)&&
  Object.keys(o).sort().join("|")===k.slice().sort().join("|")))stop("invalid original input fields");};
export async function verifySignedWitnessBundleV39({
 manifest=null,auditorRoot=null,fetchImpl=fetch,allowInjectedTransport=false
}={}){
 if(manifest===null||auditorRoot===null)return {
  status:"HOLD",missingManifest:manifest===null,missingAuditorRoot:auditorRoot===null,
  originalReadbackVerified:false,auditorSignatureVerified:false,
  externalFinality:"HOLD"};
 keys(auditorRoot,["publicHex","fingerprint"]);
 const originalCrypto=globalThis.crypto;
 if(!originalCrypto)globalThis.crypto=webcrypto;
 try{
  const v38=await qualifyAuditorOriginalV38(manifest,{
   auditorRoot,fetchImpl,allowInjectedTransport
  });
  if(v38.auditSignatureValid!==true||v38.originalsVerified!==7)
   stop("auditor verification incomplete");
  return {status:"SIGNED_ORIGINALS_VERIFIED_FINALITY_HOLD",
   originalReadbackVerified:true,auditorSignatureVerified:true,
   originalsVerified:v38.originalsVerified,
   syntheticTestMode:v38.syntheticTestMode,
   independentAdministrationVerified:false,
   physicalRestartVerified:false,externalFinality:"HOLD"};
 }finally{
  if(!originalCrypto)delete globalThis.crypto;
 }
}
