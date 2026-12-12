/* BRACE v46 — durable one-use signer challenge consumption.
 * Verify v45 first, then SQLite atomic CAS over two challenges. Callers retain
 * the registry tip outside the database, and supply it on every invocation.
 * SQLite process restart is not proof of an off-host physical recovery.
 */
import {spawnSync} from "node:child_process";
import {dirname,join} from "node:path";
import {fileURLToPath} from "node:url";
import {createHash} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {verifySignedRetainedOriginsV45} from "./brace-signed-crosshost-v45.mjs";
const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"sqlite_challenge_v46.py");
const H=/^[a-f0-9]{64}$/;
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const check=(b,m)=>{if(!b)fail(m);};
const hash=s=>createHash("sha256").update(s,"utf8").digest("hex");
export async function consumeSignedChallengesV46({
 registryPath,expectedRegistryTip,sourceConfig,
 verifier=verifySignedRetainedOriginsV45,allowInjectedVerifier=false,
 python="python3"
}={}){
 check(typeof registryPath==="string"&&registryPath.endsWith(".sqlite"),
  "registry SQLite path required");
 check(expectedRegistryTip===null||H.test(expectedRegistryTip),
  "independently retained registry tip must be null for genesis or SHA-256 for succession");
 check(sourceConfig&&typeof sourceConfig==="object"&&!Array.isArray(sourceConfig)&&
   typeof verifier==="function","v45 source verification configuration missing");
 check(verifier===verifySignedRetainedOriginsV45||allowInjectedVerifier===true,
  "mock source verifier disabled in production");
 const challenges=sourceConfig.expectedChallenges;
 check(challenges&&Object.keys(challenges).sort().join("|")==="source-a|source-b",
  "exactly two signed source challenges required");
 check(typeof challenges["source-a"]==="string"&&
  typeof challenges["source-b"]==="string"&&
  challenges["source-a"]!==challenges["source-b"],"identical issuer challenges");
 const upstream=await verifier(sourceConfig);
 check(upstream?.status==="SIGNED_CROSSHOST_HIGHWATER_VERIFIED_FINALITY_HOLD"&&
  upstream.validIssuerSignatures===2&&upstream.localRecordsVerified>=1,
  "upstream v45 signed witness qualification missing");
 const pins={
  trustedStoredTip:sourceConfig.trustedStoredTip,
  expectedEpoch:sourceConfig.expectedEpoch,
  expectedRecordCount:sourceConfig.expectedRecordCount,
  expectedPreviousTip:sourceConfig.expectedPreviousTip,
  signedA:sourceConfig.signedOriginals?.["source-a"]?.sha,
  signedB:sourceConfig.signedOriginals?.["source-b"]?.sha,
  rootA:sourceConfig.signerRoots?.["source-a"]?.fingerprint,
  rootB:sourceConfig.signerRoots?.["source-b"]?.fingerprint
 };
 check(H.test(pins.trustedStoredTip)&&H.test(pins.signedA)&&H.test(pins.signedB)&&
  H.test(pins.rootA)&&H.test(pins.rootB)&&
  Number.isSafeInteger(pins.expectedEpoch)&&
  Number.isSafeInteger(pins.expectedRecordCount),"source original pins incomplete");
 const sourceDigest=hash(canonical(pins));
 const request={expectedTip:expectedRegistryTip,challenges,sourceDigest};
 const child=spawnSync(python,[SCRIPT,registryPath],{
  input:JSON.stringify(request),encoding:"utf8",timeout:15000,
  maxBuffer:1024*1024,windowsHide:true});
 check(!child.error&&child.status===0,"retained challenge CAS HOLD: "+
  (child.error?.message??child.stderr?.slice(0,220)??"worker error"));
 let result;try{result=JSON.parse(child.stdout);}catch{fail("invalid retained challenge acknowledgment");}
 check(H.test(result?.tip)&&result.previous===expectedRegistryTip&&
  Number.isSafeInteger(result.sequence)&&result.sequence>=1&&
  result.consumedChallenges===2,"invalid retained challenge acknowledgment");
 return {status:"DURABLE_LOCAL_CHALLENGE_CONSUMPTION_FINALITY_HOLD",
  registryTip:result.tip,previousRegistryTip:result.previous,
  registrySequence:result.sequence,consumedChallenges:2,
  sourceDigest,syntheticTestMode:verifier!==verifySignedRetainedOriginsV45||
   upstream.syntheticTestMode===true,
  independentRegistryHighwaterVerified:false,
  physicalPowerLossRecoveryProven:false,externalFinality:"HOLD"};
}
