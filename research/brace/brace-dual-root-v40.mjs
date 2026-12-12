/* BRACE v40 — dual-source out-of-band auditor-root cross-check.
 * Two independently supplied (caller-pinned) HTTPS root originals must agree
 * byte-for-byte on auditor public root, while their URL/SHA pins are distinct.
 * This is verification of source agreement, not proof of independent operators.
 */
import {createHash} from "node:crypto";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {verifySignedWitnessBundleV39} from "./brace-signed-bundle-v39.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const H=/^[a-f0-9]{64}$/;
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)hold(m);};
const shape=(v,k)=>ck(v&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).sort().join("|")===k.slice().sort().join("|"),"unexpected root provenance fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{hold("invalid public root JSON");}
 ck(canonical(o)===s,"noncanonical public root");return o;};
export async function crossCheckAuditorRootV40({
 manifest=null,provenance=null,fetchImpl=fetch,allowInjectedTransport=false
}={}){
 if(manifest===null||provenance===null)
  return {status:"HOLD",missingManifest:manifest===null,
   missingProvenance:provenance===null,externalFinality:"HOLD"};
 shape(provenance,["source-a","source-b"]);
 const a=provenance["source-a"],b=provenance["source-b"];
 const items=[a,b];
 for(const p of items){
  shape(p,["url","sha","host"]);
  strictWitnessUrl(p.url,p.host);
  ck(H.test(p.sha),"caller-pinned root SHA missing");
 }
 ck(a.url!==b.url&&a.host!==b.host&&a.sha!==b.sha,
  "distinct pinned source originals required");
 ck(allowInjectedTransport===true||fetchImpl===fetch,
  "test transport disallowed in production");
 const roots=[];
 for(const item of items){
  const one=await strictLiveOriginal(item.url,item.host,{fetchImpl});
  const two=await strictLiveOriginal(item.url,item.host,{fetchImpl});
  ck(Buffer.from(one).equals(Buffer.from(two)),"auditor key origin equivocation");
  ck(createHash("sha256").update(one).digest("hex")===item.sha,
   "out-of-band root original SHA mismatch");
  let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(one);}
  catch{hold("root UTF-8 invalid");}
  const record=parse(raw);
  shape(record,["auditor","root"]);
  shape(record.root,["publicHex","fingerprint"]);
  ck(record.auditor===manifest.externalAudit?.auditor&&
   H.test(record.root.publicHex)&&H.test(record.root.fingerprint)&&
   await sha256(record.root.publicHex)===record.root.fingerprint,
   "auditor pinned root mismatched");
  roots.push(record.root);
 }
 ck(canonical(roots[0])===canonical(roots[1]),"competing auditor public roots");
 const result=await verifySignedWitnessBundleV39({
  manifest,auditorRoot:roots[0],fetchImpl,allowInjectedTransport});
 ck(result.auditorSignatureVerified===true&&result.originalsVerified===7,
  "signed bundle not qualified");
 return {status:"DUAL_ROOT_SOURCES_AND_SIGNED_ORIGINALS_VERIFIED_HOLD",
  externalRootSources:2,originalsVerified:result.originalsVerified,
  auditorRootSignatureVerified:true,syntheticTestMode:result.syntheticTestMode,
  independentlyAdministeredOriginsProven:false,
  physicalColdRestartProven:false,externalFinality:"HOLD"};
}
