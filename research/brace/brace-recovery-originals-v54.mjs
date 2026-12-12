/* BRACE v54 — immutable recovery-original candidate readback.
 * Exact caller pins, double HTTPS readback, signed recovery binding.
 * This does NOT establish independent operator control or physical power loss.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const ROLES=["custodian-a","custodian-b"],H=/^[a-f0-9]{64}$/;
const deny=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const ck=(yes,msg)=>{if(!yes)deny(msg);};
const fields=(o,ks)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===ks.slice().sort().join("|"),"unexpected recovery fields");
const hash=x=>createHash("sha256").update(x).digest("hex");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{deny("invalid recovery JSON");}
 ck(canonical(x)===s,"noncanonical recovery original");return x;};
const bytes=s=>{ck(typeof s==="string"&&/^(?:[0-9a-f]{2})+$/.test(s),"invalid hex");return Buffer.from(s,"hex");};
export async function verifyRecoveryOriginalsV54({
 pinnedOrigins=null,witnessRoots=null,callerPins=null,
 fetchImpl=fetch,allowSyntheticTransport=false
}={}){
 if(!pinnedOrigins||!witnessRoots||!callerPins)return {
  status:"HOLD",verifiedRecoveryOriginals:0,externalFinality:"HOLD"};
 ck(fetchImpl===fetch||allowSyntheticTransport===true,
  "injected network not allowed outside explicit test mode");
 fields(callerPins,["registryTip","localTip","epoch","challenge","predecessorTip"]);
 ck(H.test(callerPins.registryTip)&&H.test(callerPins.localTip)&&
  (callerPins.predecessorTip===null||H.test(callerPins.predecessorTip))&&
  Number.isSafeInteger(callerPins.epoch)&&callerPins.epoch>=1&&
  callerPins.epoch<=1311&&typeof callerPins.challenge==="string"&&
  callerPins.challenge.length>=24&&callerPins.challenge.length<=128,
  "missing caller-retained independent pins");
 fields(pinnedOrigins,ROLES);fields(witnessRoots,ROLES);
 const hosts=new Set(),keys=new Set(),identities=new Set(),receipts=new Set(),observed=[];
 for(const role of ROLES){
  const src=pinnedOrigins[role],root=witnessRoots[role];
  fields(src,["url","host","sha","identity"]);
  fields(root,["publicHex","fingerprint"]);
  strictWitnessUrl(src.url,src.host);
  ck(H.test(src.sha)&&H.test(root.publicHex)&&root.fingerprint===hash(root.publicHex),
   "bad external trust pin");
  ck(typeof src.identity==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(src.identity),
   "missing identity");
  ck(!hosts.has(src.host)&&!keys.has(root.publicHex)&&!identities.has(src.identity),
   "duplicated purported recovery custodian");
  hosts.add(src.host);keys.add(root.publicHex);identities.add(src.identity);
  const a=await strictLiveOriginal(src.url,src.host,{fetchImpl});
  const b=await strictLiveOriginal(src.url,src.host,{fetchImpl});
  ck(Buffer.from(a).equals(Buffer.from(b))&&hash(a)===src.sha,
   "original missing, equivocated or altered");
  let content;try{content=new TextDecoder("utf-8",{fatal:true}).decode(a);}
  catch{deny("invalid UTF-8");}
  const env=parse(content);fields(env,["statement","signature"]);
  ck(typeof env.statement==="string"&&/^[a-f0-9]{128}$/.test(env.signature),
   "unsigned recovery original");
  const s=parse(env.statement);
  fields(s,["domain","role","identity","registryTip","localTip","epoch",
   "challenge","predecessorTip","retainedSha256","recoveredSha256"]);
  ck(s.domain==="BRACE/RECOVERY-ORIGINAL/v54"&&s.role===role&&
   s.identity===src.identity&&s.registryTip===callerPins.registryTip&&
   s.localTip===callerPins.localTip&&s.epoch===callerPins.epoch&&
   s.challenge===callerPins.challenge&&s.predecessorTip===callerPins.predecessorTip&&
   H.test(s.retainedSha256)&&s.recoveredSha256===s.retainedSha256,
   "recovery claim contradicts caller pins or original digest");
  ck(!receipts.has(s.retainedSha256),"duplicated recovered original digest");
  receipts.add(s.retainedSha256);
  let valid=false;
  try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const key=await subtle.importKey("raw",bytes(root.publicHex),{name:"Ed25519"},false,["verify"]);
   valid=await subtle.verify("Ed25519",key,bytes(env.signature),
     new TextEncoder().encode(env.statement));
  }catch{deny("signature verifier unavailable");}
  ck(valid,"forged recovery original signature");
  observed.push({role,identity:src.identity,sha:src.sha,
   recoveredSha256:s.recoveredSha256});
 }
 return {status:"TWO_SIGNED_RECOVERY_ORIGINAL_CANDIDATES_FINALITY_HOLD",
  verifiedRecoveryOriginals:2,observed,
  syntheticTestMode:fetchImpl!==fetch,
  independentCustodianControlProven:false,
  actualOffhostRetentionProven:false,
  physicalColdStartProven:false,
  durableCrossSessionChallengeConsumptionProven:false,
  externalFinality:"HOLD"};
}
