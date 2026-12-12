/* BRACE v41 — auditor-signed retained checkpoint succession.
 * Requires v40 original-key cross-check first, then verifies a one-step
 * signed highwater successor under that exact auditor root from both origins.
 * Distinct hosts are not independently administered by implication.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {crossCheckAuditorRootV40} from "./brace-dual-root-v40.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const H=/^[a-f0-9]{64}$/;
const deny=s=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+s);};
const ck=(x,s)=>{if(!x)deny(s);};
const shape=(x,keys)=>ck(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected succession fields");
const parsed=s=>{let x;try{x=JSON.parse(s);}catch{deny("invalid checkpoint JSON");}
 ck(canonical(x)===s,"noncanonical checkpoint");return x;};
const hex=s=>{ck(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid signature hex");
 return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
export function auditorSuccessionStatement({auditor,retainedTip,previousCheckpoint,
 epoch,nonce,sourceAuditSha}){
 ck(typeof auditor==="string"&&auditor.length>=3&&auditor.length<=128,"auditor invalid");
 ck(H.test(retainedTip)&&H.test(previousCheckpoint)&&H.test(sourceAuditSha),"history pin invalid");
 ck(Number.isSafeInteger(epoch)&&epoch>=2&&epoch<=1311,"epoch invalid");
 ck(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"nonce invalid");
 return canonical({domain:"BRACE/AUDITOR-SUCCESSION/v41",auditor,retainedTip,
  previousCheckpoint,epoch,nonce,sourceAuditSha});
}
export async function verifyAuditorSuccessionV41({
 manifest=null,provenance=null,successors=null,previousCheckpoint=null,
 expectedEpoch=2,fetchImpl=fetch,allowInjectedTransport=false
}={}){
 if(manifest===null||provenance===null||successors===null||previousCheckpoint===null)
  return {status:"HOLD",missingSuccessionEvidence:true,externalFinality:"HOLD"};
 ck(H.test(previousCheckpoint)&&Number.isSafeInteger(expectedEpoch)&&
   expectedEpoch>=2&&expectedEpoch<=1311,"untrusted predecessor/epoch");
 shape(successors,["source-a","source-b"]);
 ck(allowInjectedTransport||fetchImpl===fetch,"injected transport requires test flag");
 const upstream=await crossCheckAuditorRootV40({
  manifest,provenance,fetchImpl,allowInjectedTransport});
 ck(upstream.auditorRootSignatureVerified===true,"historical root original not qualified");
 // Reconstruct the auditor signing root from both pinned public source originals.
 const rootSource=provenance["source-a"];
 const bytes=await strictLiveOriginal(rootSource.url,rootSource.host,{fetchImpl});
 const rootObj=parsed(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
 shape(rootObj,["auditor","root"]);shape(rootObj.root,["publicHex","fingerprint"]);
 ck(await sha256(rootObj.root.publicHex)===rootObj.root.fingerprint,
  "untrusted upstream auditor root");
 const originals=[];
 for(const role of ["source-a","source-b"]){
  const p=successors[role];
  shape(p,["url","host","sha"]);
  strictWitnessUrl(p.url,p.host);
  ck(H.test(p.sha)&&p.host===provenance[role].host,
    "successor host or caller SHA does not match enrolled origin");
  const a=await strictLiveOriginal(p.url,p.host,{fetchImpl});
  const b=await strictLiveOriginal(p.url,p.host,{fetchImpl});
  ck(Buffer.from(a).equals(Buffer.from(b))&&
    createHash("sha256").update(a).digest("hex")===p.sha,
    "successor source equivocation");
  const raw=new TextDecoder("utf-8",{fatal:true}).decode(a);
  const env=parsed(raw);
  shape(env,["statement","signature"]);
  ck(typeof env.statement==="string"&&/^[a-f0-9]{128}$/.test(env.signature),
    "missing signed successor");
  const stmt=parsed(env.statement);
  shape(stmt,["domain","auditor","retainedTip","previousCheckpoint","epoch",
    "nonce","sourceAuditSha"]);
  ck(stmt.domain==="BRACE/AUDITOR-SUCCESSION/v41"&&
    auditorSuccessionStatement(stmt)===env.statement&&
    stmt.auditor===manifest.externalAudit.auditor&&
    stmt.retainedTip===manifest.retainedTip&&
    stmt.previousCheckpoint===previousCheckpoint&&
    stmt.sourceAuditSha===manifest.externalAudit.auditSha&&
    stmt.epoch===expectedEpoch,"stale or contradictory auditor checkpoint");
  let valid=false;try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const key=await subtle.importKey("raw",hex(rootObj.root.publicHex),
    {name:"Ed25519"},false,["verify"]);
   valid=await subtle.verify("Ed25519",key,hex(env.signature),
    new TextEncoder().encode(env.statement));
  }catch{deny("auditor successor Ed25519 unavailable");}
  ck(valid,"forged auditor successor");
  originals.push({stmt,sha:p.sha});
 }
 ck(successors["source-a"].url!==successors["source-b"].url&&
    successors["source-a"].host!==successors["source-b"].host,
   "same successor source");
 ck(originals[0].stmt.nonce!==originals[1].stmt.nonce,
   "replayed challenge across independent reads");
 return {status:"SIGNED_AUDITOR_SUCCESSION_VERIFIED_FINALITY_HOLD",
   signedSuccessorOriginals:2,epoch:expectedEpoch,
   predecessorVerified:true,syntheticTestMode:upstream.syntheticTestMode,
   independentlyRetainedAuditorHighwaterProven:false,
   independentlyOperatedOriginsProven:false,externalFinality:"HOLD"};
}
