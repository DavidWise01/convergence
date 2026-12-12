/* BRACE v50: signed challenge-consumption succession candidate screening.
 * Read-only: a signed assertion of consumption is NOT durable consumption evidence.
 * No independent hardware, storage, administrator, or power-cycle qualification.
 */
import {createHash,webcrypto} from "node:crypto";
import {canonical,BraceHold} from "./brace-ledger.mjs";
import {screenCustodyEvidenceV49} from "./brace-custody-admission-v49.mjs";
const ROLES=["custodian-a","custodian-b"],H=/^[0-9a-f]{64}$/;
const stop=s=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+s);};
const ck=(yes,why)=>{if(!yes)stop(why);};
const keys=(o,k)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===k.slice().sort().join("|"),"unexpected succession fields");
const sha=s=>createHash("sha256").update(s).digest("hex");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{stop("invalid JSON");}
 ck(canonical(o)===s,"noncanonical succession");return o;};
const bytes=x=>{ck(typeof x==="string"&&/^(?:[a-f0-9]{2})+$/.test(x),"invalid hex");return Buffer.from(x,"hex");};
export async function screenWitnessSuccessionV50({
 v49=null,receiptTexts=null,priorReceiptPins=null,expectedEpoch=null,
 expectedChallenge=null,expectedRegistryTip=null,pinnedSuccessorRoots=null
}={}){
 if(!v49||!receiptTexts||!priorReceiptPins||!pinnedSuccessorRoots)
  return {status:"HOLD",externalFinality:"HOLD",signedSuccessionScreened:false};
 const prior=await screenCustodyEvidenceV49(v49);
 ck(prior.candidateEvidenceScreened===true&&prior.externalFinality==="HOLD",
   "v49 candidate evidence must first screen");
 ck(H.test(expectedRegistryTip)&&expectedRegistryTip===v49.expectedRegistryTip,
   "caller highwater differs from v49");
 ck(Number.isSafeInteger(expectedEpoch)&&expectedEpoch>=1&&expectedEpoch<=1311,
   "invalid caller-pinned epoch");
 ck(typeof expectedChallenge==="string"&&expectedChallenge.length>=24&&
   expectedChallenge.length<=128&&expectedChallenge!==v49.expectedChallenge,
   "fresh challenge cannot reuse v49 challenge");
 for(const o of [receiptTexts,priorReceiptPins,pinnedSuccessorRoots])keys(o,ROLES);
 const identities=new Set(),pubkeys=new Set(),nonces=new Set(),digests=new Set();
 const observed=[];
 for(const role of ROLES){
  const root=pinnedSuccessorRoots[role],priorPin=priorReceiptPins[role];
  keys(root,["identity","publicHex","fingerprint"]);
  ck(H.test(root.publicHex)&&H.test(root.fingerprint)&&sha(root.publicHex)===root.fingerprint,
   "untrusted successor root");
  ck(typeof root.identity==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(root.identity),
   "invalid successor identity");
  ck(H.test(priorPin),"missing independently pinned prior receipt");
  ck(!identities.has(root.identity)&&!pubkeys.has(root.publicHex)&&!digests.has(priorPin),
   "duplicate successor authority or predecessor");
  identities.add(root.identity);pubkeys.add(root.publicHex);digests.add(priorPin);
  ck(typeof receiptTexts[role]==="string"&&
   Buffer.byteLength(receiptTexts[role],"utf8")<=8192,"invalid signed receipt length");
  const envelope=parse(receiptTexts[role]);
  keys(envelope,["statement","signature"]);
  ck(typeof envelope.statement==="string"&&/^[a-f0-9]{128}$/.test(envelope.signature),
   "missing signed receipt");
  const stmt=parse(envelope.statement);
  keys(stmt,["domain","role","identity","epoch","registryTip","priorReceiptSha256",
   "challenge","consumptionDigest","recoveryDigest"]);
  ck(stmt.domain==="BRACE/CHALLENGE-SUCCESSION/v50"&&
   stmt.role===role&&stmt.identity===root.identity&&stmt.epoch===expectedEpoch&&
   stmt.registryTip===expectedRegistryTip&&stmt.priorReceiptSha256===priorPin&&
   stmt.challenge===expectedChallenge&&H.test(stmt.consumptionDigest)&&
   H.test(stmt.recoveryDigest),"signed succession contradicts independent pins");
  ck(!nonces.has(stmt.challenge+"|"+role),"replayed challenge");
  nonces.add(stmt.challenge+"|"+role);
  let valid=false;
  try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const key=await subtle.importKey("raw",bytes(root.publicHex),
     {name:"Ed25519"},false,["verify"]);
   valid=await subtle.verify("Ed25519",key,bytes(envelope.signature),
     new TextEncoder().encode(envelope.statement));
  }catch{stop("Ed25519 verification unavailable");}
  ck(valid,"invalid successor signature");
  observed.push({role,receiptSha256:sha(receiptTexts[role]),identity:root.identity});
 }
 return {status:"SIGNED_SUCCESSION_CANDIDATES_SCREENED_FINALITY_HOLD",
  signedSuccessionScreened:true,validSuccessorSignatures:2,observed,
  durableChallengeConsumptionProven:false,independentOffhostStorageProven:false,
  crossSessionReplayResistanceProven:false,physicalColdRecoveryProven:false,
  externalFinality:"HOLD"};
}
