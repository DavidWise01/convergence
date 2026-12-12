/* BRACE v47 — fresh-process, read-only, caller-pinned v46 registry recovery.
 * Replay protection is relative to a genuinely independently retained tip,
 * not to a value copied from the SQLite file being audited.
 */
import {spawnSync} from "node:child_process";
import {dirname,join} from "node:path";
import {fileURLToPath} from "node:url";
import {BraceHold} from "./brace-ledger.mjs";
const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"sqlite_registry_readonly_v47.py");
const H=/^[a-f0-9]{64}$/;
const deny=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(yes,m)=>{if(!yes)deny(m);};
export async function readbackConsumedRegistryV47({
 registryPath,expectedRegistryTip,expectedRecordCount,
 python="python3"
}={}){
 ck(typeof registryPath==="string"&&registryPath.endsWith(".sqlite"),
  "existing local challenge registry required");
 ck(H.test(expectedRegistryTip),"independently caller-pinned registry tip required");
 ck(Number.isSafeInteger(expectedRecordCount)&&expectedRecordCount>=1&&
  expectedRecordCount<=1311,"independently pinned record count required");
 const child=spawnSync(python,[SCRIPT,registryPath],{
  encoding:"utf8",timeout:12000,maxBuffer:1024*1024,windowsHide:true});
 ck(!child.error&&child.status===0,"read-only recovery HOLD: "+
  (child.error?.message??child.stderr?.slice(0,240)??"worker failure"));
 let result;try{result=JSON.parse(child.stdout);}catch{deny("invalid SQLite readback output");}
 ck(result&&Object.keys(result).sort().join("|")==="consumedChallengeCount|recordCount|trustedTip"&&
  result.trustedTip===expectedRegistryTip&&
  result.recordCount===expectedRecordCount&&
  result.consumedChallengeCount===2*expectedRecordCount,
  "readback does not match independently retained highwater");
 return {status:"PINNED_REGISTRY_READ_ONLY_RECOVERY_FINALITY_HOLD",
  registryTip:result.trustedTip,recordCount:result.recordCount,
  challengesConsumed:result.consumedChallengeCount,
  sqliteReadOnly:true,externalOriginalsReverified:false,
  crossHostRecoveryProven:false,independentCustodyProven:false,
  physicalPowerLossRecoveryProven:false,externalFinality:"HOLD"};
}
