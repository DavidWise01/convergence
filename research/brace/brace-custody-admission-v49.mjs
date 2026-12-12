/* BRACE v49 — candidate evidence screening only, never physical custody certification.
 * Trust roots and expected highwater must come from outside the submitted manifest.
 * No writes and no network side effects. Unknown fields fail closed.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
const H=/^[0-9a-f]{64}$/;
const ROLES=["custodian-a","custodian-b"];
const stop=why=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+why);};
const ck=(v,why)=>{if(!v)stop(why);};
const exact=(v,keys)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"unexpected evidence fields");
const hash=x=>createHash("sha256").update(x).digest("hex");
const raw=h=>{ck(typeof h==="string"&&/^(?:[0-9a-f]{2})+$/.test(h),"bad hex");
 return Uint8Array.from(Buffer.from(h,"hex"));};
function parseCanonical(text){
 let v;try{v=JSON.parse(text);}catch{stop("malformed JSON");}
 ck(canonical(v)===text,"noncanonical evidence bytes");return v;
}
export async function screenCustodyEvidenceV49({
 manifestText=null,expectedRegistryTip=null,expectedRecordCount=null,
 expectedPreviousTip=null,expectedSubjectCommit=null,expectedV48ReportSha=null,
 expectedChallenge=null,pinnedWitnessRoots=null
}={}){
 // An evidence manifest is not evidence of who administers the underlying keys.
 if(manifestText===null||pinnedWitnessRoots===null)return {
  status:"HOLD",candidateEvidenceScreened:false,externalFinality:"HOLD"};
 for(const x of [expectedRegistryTip,expectedV48ReportSha])ck(H.test(x),"missing external caller pin");
 ck(expectedPreviousTip===null||H.test(expectedPreviousTip),"bad predecessor pin");
 ck(typeof expectedSubjectCommit==="string"&&/^[0-9a-f]{40}$/.test(expectedSubjectCommit),"missing commit pin");
 ck(Number.isSafeInteger(expectedRecordCount)&&expectedRecordCount>=1&&expectedRecordCount<=1311,"invalid record count");
 ck(typeof expectedChallenge==="string"&&expectedChallenge.length>=24&&expectedChallenge.length<=128,
  "missing caller-retained fresh challenge");
 ck(typeof manifestText==="string"&&Buffer.byteLength(manifestText,"utf8")<=65536,"oversized manifest");
 exact(pinnedWitnessRoots,ROLES);
 const m=parseCanonical(manifestText);
 exact(m,["domain","registryTip","recordCount","previousTip","subjectCommit",
  "v48ReportSha256","challenge","attestations"]);
 ck(m.domain==="BRACE/INDEPENDENT-CUSTODY/v49"&&m.registryTip===expectedRegistryTip&&
  m.recordCount===expectedRecordCount&&m.previousTip===expectedPreviousTip&&
  m.subjectCommit===expectedSubjectCommit&&m.v48ReportSha256===expectedV48ReportSha&&
  m.challenge===expectedChallenge,"evidence is inconsistent with caller highwater");
 exact(m.attestations,ROLES);
 const keys=new Set(),identities=new Set(),receipts=new Set();
 const checked=[];
 for(const role of ROLES){
  const root=pinnedWitnessRoots[role],att=m.attestations[role];
  exact(root,["publicHex","fingerprint","identity"]);
  exact(att,["statement","signature"]);
  ck(/^[0-9a-f]{64}$/.test(root.publicHex)&&hash(root.publicHex)===root.fingerprint,
   "witness key not independently pinned");
  ck(typeof root.identity==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(root.identity),
   "missing witness identity");
  ck(!keys.has(root.publicHex)&&!identities.has(root.identity),"duplicate witness");
  keys.add(root.publicHex);identities.add(root.identity);
  ck(typeof att.statement==="string"&&/^[0-9a-f]{128}$/.test(att.signature),
   "missing signed statement");
  const s=parseCanonical(att.statement);
  exact(s,["domain","role","identity","challenge","registryTip","recordCount",
   "retentionDigest","recoveryDigest","predecessorTip"]);
  ck(s.domain==="BRACE/CUSTODY-WITNESS/v49"&&s.role===role&&
   s.identity===root.identity&&s.challenge===expectedChallenge&&
   s.registryTip===expectedRegistryTip&&s.recordCount===expectedRecordCount&&
   s.predecessorTip===expectedPreviousTip&&H.test(s.retentionDigest)&&
   H.test(s.recoveryDigest),"witness statement mismatch");
  ck(!receipts.has(s.retentionDigest),"duplicate retention receipt");
  receipts.add(s.retentionDigest);
  let good=false;
  try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const key=await subtle.importKey("raw",raw(root.publicHex),{name:"Ed25519"},false,["verify"]);
   good=await subtle.verify("Ed25519",key,raw(att.signature),new TextEncoder().encode(att.statement));
  }catch{stop("witness verification unavailable");}
  ck(good,"witness signature rejected");
  checked.push({role,identity:root.identity,retentionDigest:s.retentionDigest,
   recoveryDigest:s.recoveryDigest});
 }
 return {status:"SIGNED_CANDIDATE_EVIDENCE_SCREENED_FINALITY_HOLD",
  candidateEvidenceScreened:true,validSignatures:2,checked,
  // These cannot be established from applicant-supplied statements or mocked keys.
  independentCustodianControlProven:false,externalRetentionProven:false,
  physicalColdRecoveryProven:false,durableCrossSessionChallengeConsumptionProven:false,
  externalFinality:"HOLD"};
}
