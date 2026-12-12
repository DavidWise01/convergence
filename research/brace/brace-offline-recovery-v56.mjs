/* BRACE v56: two offline recovery artifact readbacks.
 * This screens signed claims, NOT physical recovery or independent custody.
 */
import {createHash,webcrypto} from "node:crypto";
import {readFileSync,statSync,realpathSync} from "node:fs";
import {BraceHold,canonical} from "./brace-ledger.mjs";
const roles=["witness-a","witness-b"],H=/^[0-9a-f]{64}$/;
const deny=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const check=(x,m)=>{if(!x)deny(m);};
const exact=(o,k)=>check(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===k.slice().sort().join("|"),"unexpected fields");
const hash=x=>createHash("sha256").update(x).digest("hex");
const parse=s=>{let v;try{v=JSON.parse(s);}catch{deny("bad JSON");}
 check(canonical(v)===s,"noncanonical evidence");return v;};
export async function screenOfflineRecoveryV56({callerPins=null,rootPins=null,
 evidence=null,artifactPaths=null}={}){
 if(!callerPins||!rootPins||!evidence||!artifactPaths)
  return {status:"HOLD",externalFinality:"HOLD"};
 exact(callerPins,["registryTip","consumptionTip","challenge","epoch"]);
 check(H.test(callerPins.registryTip)&&H.test(callerPins.consumptionTip)&&
  typeof callerPins.challenge==="string"&&callerPins.challenge.length>=24&&
  callerPins.challenge.length<=128&&Number.isSafeInteger(callerPins.epoch)&&
  callerPins.epoch>=1&&callerPins.epoch<=1311,"caller pins invalid");
 for(const o of [rootPins,evidence,artifactPaths])exact(o,roles);
 const paths=new Set(),keys=new Set(),orgs=new Set(),digests=new Set();
 const originals=[];
 for(const role of roles){
  const root=rootPins[role],att=evidence[role],location=artifactPaths[role];
  exact(root,["identity","organization","publicHex","fingerprint","artifactSha256"]);
  exact(att,["statement","signature"]);
  check(typeof root.identity==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(root.identity)&&
   typeof root.organization==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(root.organization)&&
   H.test(root.publicHex)&&root.fingerprint===hash(root.publicHex)&&
   H.test(root.artifactSha256),"untrusted witness root");
  check(!keys.has(root.publicHex)&&!orgs.has(root.organization)&&
   !digests.has(root.artifactSha256),"duplicate witness or artifact");
  keys.add(root.publicHex);orgs.add(root.organization);digests.add(root.artifactSha256);
  let real,bytes;
  try{
   check(typeof location==="string"&&location.length>0,"location missing");
   real=realpathSync(location);
   const st=statSync(real);
   check(st.isFile()&&st.size>0&&st.size<=1048576,"invalid artifact length");
   bytes=readFileSync(real);
  }catch(e){if(e instanceof BraceHold)throw e;deny("missing offline original");}
  check(!paths.has(real)&&hash(bytes)===root.artifactSha256,
   "reused original or wrong bytes");paths.add(real);
  check(typeof att.statement==="string"&&/^[a-f0-9]{128}$/.test(att.signature),
   "missing witness signature");
  const s=parse(att.statement);
  exact(s,["domain","role","identity","organization","registryTip","consumptionTip",
   "challenge","epoch","artifactSha256","postRestartDigest","replayResult"]);
  check(s.domain==="BRACE/OFFLINE-RECOVERY/v56"&&s.role===role&&
   s.identity===root.identity&&s.organization===root.organization&&
   s.registryTip===callerPins.registryTip&&s.consumptionTip===callerPins.consumptionTip&&
   s.challenge===callerPins.challenge&&s.epoch===callerPins.epoch&&
   s.artifactSha256===root.artifactSha256&&
   s.postRestartDigest===root.artifactSha256&&s.replayResult==="REJECTED",
   "signed evidence contradicts caller pins");
  let valid=false;
  try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const key=await subtle.importKey("raw",Buffer.from(root.publicHex,"hex"),
    {name:"Ed25519"},false,["verify"]);
   valid=await subtle.verify("Ed25519",key,Buffer.from(att.signature,"hex"),
    new TextEncoder().encode(att.statement));
  }catch{deny("Ed25519 unavailable");}
  check(valid,"witness signature forged");
  originals.push({role,identity:root.identity,artifactSha256:root.artifactSha256});
 }
 return {status:"TWO_OFFLINE_ORIGINAL_CANDIDATES_VERIFIED_FINALITY_HOLD",
  verifiedOriginals:2,verifiedSignatures:2,originals,
  independentCustodyProven:false,physicalColdRecoveryProven:false,
  durableRemoteChallengeConsumptionProven:false,externalFinality:"HOLD"};
}
