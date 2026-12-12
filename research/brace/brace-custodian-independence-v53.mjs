/* BRACE v53 — authenticated custodian evidence ADMISSION SCREEN, not proof of independence.
 * Trust anchors are provided outside the candidate evidence; no inference from hostnames.
 * Read-only. Signed operator claims cannot certify independent administration or cold recovery.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";

const ROLES=["custodian-a","custodian-b"];
const H=/^[0-9a-f]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const requireTrue=(ok,m)=>{if(!ok)stop(m);};
const exact=(o,fields)=>requireTrue(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===fields.slice().sort().join("|"),"unexpected evidence fields");
const sha=s=>createHash("sha256").update(s).digest("hex");
const decode=h=>{requireTrue(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid hexadecimal encoding");return Buffer.from(h,"hex");};
const parse=s=>{
 let v;try{v=JSON.parse(s);}catch{stop("invalid evidence JSON");}
 requireTrue(canonical(v)===s,"noncanonical evidence JSON");return v;
};
export async function screenCustodianIndependenceV53({
 evidenceText=null,callerPins=null,operatorRoots=null,authorityRoots=null
}={}){
 if(evidenceText===null||callerPins===null||operatorRoots===null||authorityRoots===null)
  return {status:"HOLD",candidateAttestationsScreened:false,externalFinality:"HOLD"};
 requireTrue(typeof evidenceText==="string"&&Buffer.byteLength(evidenceText,"utf8")<=65536,
  "invalid evidence byte length");
 exact(callerPins,["registryTip","localTip","localCount","ceremonyChallenge","epoch"]);
 requireTrue(H.test(callerPins.registryTip)&&H.test(callerPins.localTip)&&
  Number.isSafeInteger(callerPins.localCount)&&callerPins.localCount>=1&&callerPins.localCount<=1311&&
  Number.isSafeInteger(callerPins.epoch)&&callerPins.epoch>=1&&callerPins.epoch<=1311&&
  typeof callerPins.ceremonyChallenge==="string"&&
  callerPins.ceremonyChallenge.length>=24&&callerPins.ceremonyChallenge.length<=128,
  "missing caller-held recovery pins");
 for(const m of [operatorRoots,authorityRoots])exact(m,ROLES);
 const evidence=parse(evidenceText);
 exact(evidence,["domain","registryTip","localTip","localCount","ceremonyChallenge","epoch","custodians"]);
 requireTrue(evidence.domain==="BRACE/CUSTODIAN-INDEPENDENCE/v53"&&
  evidence.registryTip===callerPins.registryTip&&evidence.localTip===callerPins.localTip&&
  evidence.localCount===callerPins.localCount&&
  evidence.ceremonyChallenge===callerPins.ceremonyChallenge&&
  evidence.epoch===callerPins.epoch,"candidate evidence conflicts with independent caller pins");
 exact(evidence.custodians,ROLES);
 const operators=new Set(),organizations=new Set(),authorityKeys=new Set(),operatorKeys=new Set(),
  storageDigests=new Set(),recoveryDigests=new Set();
 const verified=[];
 for(const role of ROLES){
  const c=evidence.custodians[role],op=operatorRoots[role],auth=authorityRoots[role];
  exact(c,["operatorStatement","operatorSignature","authorityStatement","authoritySignature"]);
  for(const r of [op,auth]){
   exact(r,["identity","organization","publicHex","fingerprint"]);
   requireTrue(typeof r.identity==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(r.identity)&&
    typeof r.organization==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(r.organization)&&
    H.test(r.publicHex)&&r.fingerprint===sha(r.publicHex),"untrusted root metadata");
  }
  requireTrue(op.organization===auth.organization,"authority organization mismatch");
  requireTrue(!operators.has(op.identity)&&!organizations.has(op.organization)&&
   !authorityKeys.has(auth.publicHex)&&!operatorKeys.has(op.publicHex)&&
   auth.publicHex!==op.publicHex,"duplicate candidate authorities or control roots");
  operators.add(op.identity);organizations.add(op.organization);
  authorityKeys.add(auth.publicHex);operatorKeys.add(op.publicHex);
  const s=parse(c.operatorStatement);
  exact(s,["domain","role","operator","organization","registryTip","localTip",
   "localCount","epoch","challenge","retentionDigest","recoveryDigest"]);
  requireTrue(s.domain==="BRACE/CUSTODIAN-CLAIM/v53"&&s.role===role&&
   s.operator===op.identity&&s.organization===op.organization&&
   s.registryTip===callerPins.registryTip&&s.localTip===callerPins.localTip&&
   s.localCount===callerPins.localCount&&s.epoch===callerPins.epoch&&
   s.challenge===callerPins.ceremonyChallenge&&H.test(s.retentionDigest)&&
   H.test(s.recoveryDigest),"operator claim mismatches independently held pins");
  requireTrue(!storageDigests.has(s.retentionDigest)&&!recoveryDigests.has(s.recoveryDigest),
   "duplicated purported independent storage or recovery evidence");
  storageDigests.add(s.retentionDigest);recoveryDigests.add(s.recoveryDigest);
  const a=parse(c.authorityStatement);
  exact(a,["domain","role","authority","organization","operator","operatorStatementSha256",
   "challenge","epoch"]);
  requireTrue(a.domain==="BRACE/OPERATOR-AUTHORITY/v53"&&a.role===role&&
   a.authority===auth.identity&&a.organization===auth.organization&&
   a.operator===op.identity&&a.operatorStatementSha256===sha(c.operatorStatement)&&
   a.challenge===callerPins.ceremonyChallenge&&a.epoch===callerPins.epoch,
   "authority claim does not bind precise operator statement");
  for(const [root,statement,signature] of [[op,c.operatorStatement,c.operatorSignature],
    [auth,c.authorityStatement,c.authoritySignature]]){
   requireTrue(typeof signature==="string"&&/^[a-f0-9]{128}$/.test(signature),
    "missing Ed25519 signature");
   let ok=false;
   try{
    const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
    const k=await subtle.importKey("raw",decode(root.publicHex),{name:"Ed25519"},false,["verify"]);
    ok=await subtle.verify("Ed25519",k,decode(signature),new TextEncoder().encode(statement));
   }catch{stop("Ed25519 unavailable");}
   requireTrue(ok,"forged evidence signature");
  }
  verified.push({role,operator:op.identity,organization:op.organization,
    retentionDigest:s.retentionDigest,recoveryDigest:s.recoveryDigest});
 }
 return {status:"TWO_SIGNED_OPERATOR_AND_AUTHORITY_CLAIMS_SCREENED_FINALITY_HOLD",
  candidateAttestationsScreened:true,verifiedSignatures:4,custodians:verified,
  externallyEstablishedLegalIdentity:false,independentAdministratorControlProven:false,
  independentlyRetainedStorageProven:false,physicallyWitnessedColdRecoveryProven:false,
  externalFinality:"HOLD"};
}
