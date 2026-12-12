/* BRACE v43 — truly read-only cold-process audit of v42 retained SQLite.
 * Requires caller's independently retained exact highwater. Never writes,
 * fetches remote originals, generates keys, or claims physical power survival.
 */
import {spawnSync} from "node:child_process";
import {dirname,join} from "node:path";
import {fileURLToPath} from "node:url";
import {webcrypto} from "node:crypto";
import {BraceHold,BraceLedger,canonical} from "./brace-ledger.mjs";
const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"sqlite_readonly_v43.py");
const H=/^[a-f0-9]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(x,m)=>{if(!x)stop(m);};
const note=s=>{let n;try{n=JSON.parse(s);}catch{stop("invalid retained receipt note");}
 ck(canonical(n)===s,"noncanonical retained receipt");
 ck(n&&typeof n==="object"&&!Array.isArray(n)&&
  Object.keys(n).sort().join("|")==="epoch|previousCheckpoint|retainedTip|sourceASha|sourceBSha",
  "unexpected retained note fields");
 ck(Number.isSafeInteger(n.epoch)&&n.epoch>=2&&n.epoch<=1311&&
  ["previousCheckpoint","retainedTip","sourceASha","sourceBSha"].every(k=>H.test(n[k])),
  "invalid retained checkpoint fields");
 return n;};
export async function auditRetainedHighwaterV43({databasePath,
 trustedStoredTip,expectedEpoch,expectedRecordCount,python="python3"}={}){
 ck(typeof databasePath==="string"&&databasePath.endsWith(".sqlite"),"existing SQLite path required");
 ck(H.test(trustedStoredTip),"independently pinned highwater REQUIRED");
 ck(Number.isSafeInteger(expectedEpoch)&&expectedEpoch>=2&&expectedEpoch<=1311,
  "caller-pinned epoch required");
 ck(Number.isSafeInteger(expectedRecordCount)&&expectedRecordCount>=1&&expectedRecordCount<=1310,
  "caller-pinned record count required");
 const worker=spawnSync(python,[SCRIPT,databasePath],{
  encoding:"utf8",timeout:10000,maxBuffer:5*1024*1024,windowsHide:true});
 ck(!worker.error&&worker.status===0,"read-only SQLite inspection failed: "+
   (worker.error?.message??worker.stderr?.slice(0,180)??"unknown error"));
 let parsed;try{parsed=JSON.parse(worker.stdout);}catch{stop("invalid snapshot readback");}
 ck(parsed&&Number.isSafeInteger(parsed.version)&&parsed.version>=0&&
  parsed.snapshot&&typeof parsed.snapshot==="object","bad SQLite state");
 const s=parsed.snapshot;
 ck(s.trustedTip===trustedStoredTip&&Array.isArray(s.records)&&
  s.records.length===expectedRecordCount,"SQLite tip or count differs from caller pin");
 const originalCrypto=globalThis.crypto;
 if(!originalCrypto)globalThis.crypto=webcrypto;
 try{
  const ledger=new BraceLedger(s);
  await ledger.verify();
  let preceding=null;
  for(let i=0;i<ledger.records.length;i++){
   const r=ledger.records[i],n=note(r.note);
   ck(r.kind==="observe"&&r.evidence.length===0,"unexpected retained receipt kind");
   ck(n.epoch===i+2,"skipped or duplicate retained epoch");
   if(preceding)ck(n.previousCheckpoint===ledger.records[i-1].hash,
     "auditor retained predecessor mismatch");
   preceding=n;
  }
  ck(preceding.epoch===expectedEpoch,"caller epoch differs from persisted highwater");
  return {status:"READ_ONLY_RETAINED_HIGHWATER_VERIFIED_FINALITY_HOLD",
   storedVersion:parsed.version,recordCount:ledger.records.length,
   latestEpoch:preceding.epoch,retainedTip:trustedStoredTip,
   readOnlySqlite:true,remoteSourceRequalified:false,
   independentOffhostRetentionProven:false,physicalPowerLossProven:false,
   externalFinality:"HOLD"};
 }finally{if(!originalCrypto)delete globalThis.crypto;}
}
