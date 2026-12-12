/* BRACE v44 — two-origin retained-tip exact readback before local v43 audit.
 * Caller pins BOTH public originals out-of-band. Remote claims must match
 * the independently caller-pinned SQLite tip, epoch and count exactly.
 * Claims of independent hosting or physical reboot remain UNVERIFIED.
 */
import {createHash} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {auditRetainedHighwaterV43} from "./brace-readonly-auditor-v43.mjs";
const H=/^[a-f0-9]{64}$/;
const stop=s=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+s);};
const ck=(x,s)=>{if(!x)stop(s);};
const shape=(x,k)=>ck(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===k.slice().sort().join("|"),"unexpected retention fields");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{stop("invalid retained origin");}
 ck(canonical(x)===s,"noncanonical retained origin");return x;};
export function retainedTipClaimV44({issuer,tip,epoch,recordCount,previousTip}){
 ck(typeof issuer==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(issuer),
  "invalid source issuer");
 ck(H.test(tip)&&Number.isSafeInteger(epoch)&&epoch>=2&&epoch<=1311&&
  Number.isSafeInteger(recordCount)&&recordCount>=1&&recordCount<=1310,
  "invalid retained source highwater");
 ck(previousTip===null||H.test(previousTip),"invalid claimed predecessor");
 return canonical({domain:"BRACE/RETAINED-TIP-READBACK/v44",issuer,tip,epoch,
  recordCount,previousTip});
}
export async function verifyTwoOriginRetainedTipV44({
 databasePath=null,trustedStoredTip=null,expectedEpoch=null,expectedRecordCount=null,
 pinnedOriginals=null,expectedPreviousTip=null,
 fetchImpl=fetch,allowInjectedTransport=false
}={}){
 if(!databasePath||!trustedStoredTip||!pinnedOriginals)
  return {status:"HOLD",missingExternalEvidence:true,externalFinality:"HOLD"};
 ck(allowInjectedTransport===true||fetchImpl===fetch,
  "test fetch adapter disabled in production");
 ck(expectedPreviousTip===null||H.test(expectedPreviousTip),"invalid predecessor pin");
 shape(pinnedOriginals,["source-a","source-b"]);
 const first=pinnedOriginals["source-a"],second=pinnedOriginals["source-b"];
 for(const p of [first,second]){
  shape(p,["issuer","host","url","sha"]);
  strictWitnessUrl(p.url,p.host);
  ck(H.test(p.sha),"missing independently pinned source digest");
 }
 ck(first.host!==second.host&&first.url!==second.url&&
  first.issuer!==second.issuer,"independent source identities must be distinct");
 const verified=[];
 for(const p of [first,second]){
  const a=await strictLiveOriginal(p.url,p.host,{fetchImpl});
  const b=await strictLiveOriginal(p.url,p.host,{fetchImpl});
  ck(Buffer.from(a).equals(Buffer.from(b)),"retained-tip origin equivocation");
  ck(createHash("sha256").update(a).digest("hex")===p.sha,
    "remote retained-tip original changed");
  let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}
  catch{stop("invalid remote original encoding");}
  const claim=parse(raw);
  shape(claim,["domain","issuer","tip","epoch","recordCount","previousTip"]);
  ck(claim.domain==="BRACE/RETAINED-TIP-READBACK/v44"&&
    retainedTipClaimV44(claim)===raw&&claim.issuer===p.issuer&&
    claim.tip===trustedStoredTip&&claim.epoch===expectedEpoch&&
    claim.recordCount===expectedRecordCount&&
    claim.previousTip===expectedPreviousTip,
    "remote claimed highwater differs from independent caller pin");
  verified.push({issuer:claim.issuer,url:p.url,sha:p.sha});
 }
 const local=await auditRetainedHighwaterV43({
  databasePath,trustedStoredTip,expectedEpoch,expectedRecordCount
 });
 ck(local.readOnlySqlite===true&&local.retainedTip===trustedStoredTip,
  "retained local ledger readback not qualified");
 return {status:"TWO_ORIGIN_TIP_READBACK_AND_LOCAL_LEDGER_VERIFIED_HOLD",
  remoteOriginalsVerified:verified.length,originPins:verified,
  localRecordsVerified:local.recordCount,syntheticTestMode:fetchImpl!==fetch,
  signaturesVerified:false,independentOperatorsProven:false,
  physicalPowerLossProven:false,externalFinality:"HOLD"};
}
