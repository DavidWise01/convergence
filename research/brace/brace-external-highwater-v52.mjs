/* BRACE v52 — two pinned external highwater originals.
 * Source verification only; distinct hosts and keys DO NOT prove independent custody.
 * Genuine network is mandatory unless explicit synthetic test mode is enabled.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {spawnSync} from "node:child_process";
import {dirname,join} from "node:path";
import {fileURLToPath} from "node:url";
const ROLES=["source-a","source-b"],HEX=/^[a-f0-9]{64}$/;
const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"sqlite_durable_v51.py");
const fail=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const check=(c,m)=>{if(!c)fail(m);};
const exact=(o,fields)=>check(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===fields.slice().sort().join("|"),"unexpected checkpoint fields");
const sha=b=>createHash("sha256").update(b).digest("hex");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{fail("invalid JSON");}
 check(canonical(o)===s,"noncanonical signed original");return o;};
const raw=h=>{check(typeof h==="string"&&/^(?:[0-9a-f]{2})+$/.test(h),"invalid hex");
 return Buffer.from(h,"hex");};
export async function corroborateHighwaterV52({
 registryPath=null,expectedLocalTip=null,expectedLocalCount=null,
 expectedRegistryTip=null,expectedChallenge=null,pinnedSources=null,
 signerRoots=null,fetchImpl=fetch,allowInjectedTransport=false,
 allowSyntheticLocalReadback=false,syntheticLocalReadback=null
}={}){
 if(!registryPath||!pinnedSources||!signerRoots)return {
  status:"HOLD",externalFinality:"HOLD",sourceCorroborationProven:false};
 check((fetchImpl===fetch&&!allowSyntheticLocalReadback)||
  (allowInjectedTransport===true&&allowSyntheticLocalReadback===true),
  "synthetic adapters require explicit test-only mode");
 check(HEX.test(expectedLocalTip)&&HEX.test(expectedRegistryTip)&&
  Number.isSafeInteger(expectedLocalCount)&&expectedLocalCount>=1&&
  expectedLocalCount<=1311,"missing trusted caller pins");
 check(typeof expectedChallenge==="string"&&expectedChallenge.length>=24&&
  expectedChallenge.length<=128,"missing fresh caller challenge");
 for(const o of [pinnedSources,signerRoots])exact(o,ROLES);
 let local;
 if(allowSyntheticLocalReadback){
  check(typeof syntheticLocalReadback==="function","test adapter missing");
  local=await syntheticLocalReadback();
 }else{
  const proc=spawnSync("python3",[SCRIPT,"read",registryPath],{
   input:JSON.stringify({pin:expectedLocalTip}),encoding:"utf8",timeout:12000,maxBuffer:65536});
  check(!proc.error&&proc.status===0,"local v51 readback failed");
  try{local=JSON.parse(proc.stdout);}catch{fail("invalid local readback");}
 }
 check(local&&local.tip===expectedLocalTip&&local.count===expectedLocalCount&&
  local.externalFinality==="HOLD","local readback contradicts trusted highwater");
 const hosts=new Set(),keys=new Set(),issuers=new Set(),results=[];
 for(const role of ROLES){
  const source=pinnedSources[role],root=signerRoots[role];
  exact(source,["url","host","sha","issuer"]);
  exact(root,["publicHex","fingerprint"]);
  strictWitnessUrl(source.url,source.host);
  check(HEX.test(source.sha)&&HEX.test(root.publicHex)&&
   root.fingerprint===sha(root.publicHex),"invalid independently pinned source");
  check(!hosts.has(source.host)&&!keys.has(root.publicHex)&&
   !issuers.has(source.issuer),"duplicate host signer or issuer");
  hosts.add(source.host);keys.add(root.publicHex);issuers.add(source.issuer);
  const a=await strictLiveOriginal(source.url,source.host,{fetchImpl});
  const b=await strictLiveOriginal(source.url,source.host,{fetchImpl});
  check(Buffer.from(a).equals(Buffer.from(b))&&sha(a)===source.sha,
   "external original changed or hash mismatch");
  let envelope;
  try{envelope=parse(new TextDecoder("utf-8",{fatal:true}).decode(a));}
  catch(e){if(e instanceof BraceHold)throw e;fail("invalid UTF-8 original");}
  exact(envelope,["statement","signature"]);
  check(typeof envelope.statement==="string"&&/^[0-9a-f]{128}$/.test(envelope.signature),
   "missing signature");
  const s=parse(envelope.statement);
  exact(s,["domain","role","issuer","registryTip","localTip","localCount","challenge"]);
  check(s.domain==="BRACE/EXTERNAL-HIGHWATER/v52"&&s.role===role&&
   s.issuer===source.issuer&&s.registryTip===expectedRegistryTip&&
   s.localTip===expectedLocalTip&&s.localCount===expectedLocalCount&&
   s.challenge===expectedChallenge,"signed statement conflicts with caller pins");
  let valid=false;
  try{
   const subtle=globalThis.crypto?.subtle??webcrypto.subtle;
   const k=await subtle.importKey("raw",raw(root.publicHex),{name:"Ed25519"},false,["verify"]);
   valid=await subtle.verify("Ed25519",k,raw(envelope.signature),
    new TextEncoder().encode(envelope.statement));
  }catch{fail("signature verifier unavailable");}
  check(valid,"invalid external signature");
  results.push({role,issuer:source.issuer,sha:source.sha});
 }
 return {status:"TWO_SIGNED_SOURCE_CANDIDATES_VERIFIED_FINALITY_HOLD",
  signedSourcesVerified:2,localCount:local.count,sourceReceipts:results,
  syntheticTestMode:fetchImpl!==fetch||allowSyntheticLocalReadback,
  independentAdministrationProven:false,offhostPersistenceProven:false,
  physicalColdRecoveryProven:false,externalFinality:"HOLD"};
}
