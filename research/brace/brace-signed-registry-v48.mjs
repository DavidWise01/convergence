/* BRACE v48 — two pinned external signed registry checkpoints.
 * Exact v47 read-only registry verification precedes both independent
 * SHA-256-pinned, Ed25519-signed HTTPS checkpoint readbacks.
 * This does NOT prove separate administration or physical cold restart.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {readbackConsumedRegistryV47} from "./brace-registry-recovery-v47.mjs";
const ROLES=["source-a","source-b"],H=/^[a-f0-9]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)stop(m);};
const fields=(o,k)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===k.slice().sort().join("|"),"unexpected signed checkpoint fields");
const hash=b=>createHash("sha256").update(b).digest("hex");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{stop("invalid checkpoint JSON");}
 ck(canonical(x)===s,"noncanonical signed checkpoint");return x;};
const bytes=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid signature encoding");
 return Uint8Array.from(h.match(/../g).map(x=>parseInt(x,16)));};
export function retainedRegistryStatementV48({
 role,issuer,registryTip,recordCount,previousTip,challenge
}){
 ck(ROLES.includes(role)&&typeof issuer==="string"&&
  /^[a-z][a-z0-9-]{2,63}$/.test(issuer),"invalid registry issuer");
 ck(H.test(registryTip)&&(previousTip===null||H.test(previousTip)),
  "untrusted checkpoint tip");
 ck(Number.isSafeInteger(recordCount)&&recordCount>=1&&recordCount<=1311,
  "checkpoint record count invalid");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,
  "caller challenge missing or malformed");
 return canonical({domain:"BRACE/REGISTRY-CHECKPOINT/v48",role,issuer,
  registryTip,recordCount,previousTip,challenge});
}
export async function verifyExternallySignedRegistryV48({
 registryPath=null,expectedRegistryTip=null,expectedRecordCount=null,
 expectedPreviousTip=null,pinnedCheckpoints=null,signerRoots=null,
 expectedChallenges=null,fetchImpl=fetch,allowInjectedTransport=false
}={}){
 if(!registryPath||!expectedRegistryTip||!pinnedCheckpoints||
  !signerRoots||!expectedChallenges)
  return {status:"HOLD",missingExternallyPinnedCheckpoints:true,externalFinality:"HOLD"};
 ck(allowInjectedTransport===true||fetchImpl===fetch,
  "test network adapter disallowed in production");
 ck(expectedPreviousTip===null||H.test(expectedPreviousTip),
  "invalid caller predecessor pin");
 for(const o of [pinnedCheckpoints,signerRoots,expectedChallenges])fields(o,ROLES);
 const hosts=new Set(),keys=new Set(),challenges=new Set(),issuers=new Set();
 for(const role of ROLES){
  const cp=pinnedCheckpoints[role],root=signerRoots[role],nonce=expectedChallenges[role];
  fields(cp,["url","host","sha","issuer"]);
  fields(root,["publicHex","fingerprint"]);
  strictWitnessUrl(cp.url,cp.host);
  ck(H.test(cp.sha)&&H.test(root.publicHex)&&H.test(root.fingerprint)&&
    hash(root.publicHex)===root.fingerprint,"source or signer pin invalid");
  ck(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,
    "fresh expected challenge required");
  ck(!hosts.has(cp.host)&&!keys.has(root.publicHex)&&
    !challenges.has(nonce)&&!issuers.has(cp.issuer),
    "duplicate signer, host, issuer or challenge");
  hosts.add(cp.host);keys.add(root.publicHex);
  challenges.add(nonce);issuers.add(cp.issuer);
 }
 const recovered=await readbackConsumedRegistryV47({
  registryPath,expectedRegistryTip,expectedRecordCount});
 ck(recovered.recordCount===expectedRecordCount&&
  recovered.registryTip===expectedRegistryTip,"local registry not qualified");
 const verified=[];
 for(const role of ROLES){
  const cp=pinnedCheckpoints[role],root=signerRoots[role];
  const a=await strictLiveOriginal(cp.url,cp.host,{fetchImpl});
  const b=await strictLiveOriginal(cp.url,cp.host,{fetchImpl});
  ck(Buffer.from(a).equals(Buffer.from(b))&&hash(a)===cp.sha,
    "external original equivocation or SHA mismatch");
  let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}
  catch{stop("signed original UTF-8 invalid");}
  const envelope=parse(raw);fields(envelope,["statement","signature"]);
  ck(typeof envelope.statement==="string"&&/^[a-f0-9]{128}$/.test(envelope.signature),
   "invalid signed checkpoint envelope");
  const statement=parse(envelope.statement);
  fields(statement,["domain","role","issuer","registryTip","recordCount","previousTip","challenge"]);
  ck(statement.domain==="BRACE/REGISTRY-CHECKPOINT/v48"&&
    retainedRegistryStatementV48(statement)===envelope.statement&&
    statement.role===role&&statement.issuer===cp.issuer&&
    statement.registryTip===expectedRegistryTip&&
    statement.recordCount===expectedRecordCount&&
    statement.previousTip===expectedPreviousTip&&
    statement.challenge===expectedChallenges[role],
    "checkpoint contradicts caller highwater or challenge");
  let valid=false;try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const key=await subtle.importKey("raw",bytes(root.publicHex),
    {name:"Ed25519"},false,["verify"]);
   valid=await subtle.verify("Ed25519",key,bytes(envelope.signature),
    new TextEncoder().encode(envelope.statement));
  }catch{stop("checkpoint Ed25519 verification unavailable");}
  ck(valid,"checkpoint signature rejected");
  verified.push({role,issuer:cp.issuer,sha:cp.sha});
 }
 return {status:"TWO_SIGNED_REGISTRY_CHECKPOINTS_VERIFIED_FINALITY_HOLD",
  signedCheckpointsVerified:2,localRegistryRecordsVerified:expectedRecordCount,
  pinnedOriginals:verified,syntheticTestMode:fetchImpl!==fetch,
  independentSourceAdministrationProven:false,
  genuineOffhostRetentionProven:false,
  physicalColdRestartProven:false,externalFinality:"HOLD"};
}
