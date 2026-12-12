/* BRACE v45 — independently pinned issuer-signed remote highwater claims.
 * Requalifies v44 exact two-origin unsigned byte claims + v43 read-only SQLite.
 * Two distinct issuer Ed25519 public roots, pinned before fetching, must
 * authenticate the exact v44 original URLs/SHA and fresh caller challenges.
 * Signed claims cannot establish physical independence or cold-start finality.
 */
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {strictLiveOriginal} from "./brace-live-readback-v33.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {verifyTwoOriginRetainedTipV44} from "./brace-crosshost-tip-v44.mjs";
const ROLES=["source-a","source-b"],H=/^[a-f0-9]{64}$/;
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(x,m)=>{if(!x)hold(m);};
const fields=(o,keys)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===keys.slice().sort().join("|"),"unexpected signed highwater fields");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{hold("invalid signed highwater JSON");}
 ck(canonical(x)===s,"noncanonical highwater source");return x;};
const bytes=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid Ed25519 hex");
 return Uint8Array.from(h.match(/../g).map(z=>Number.parseInt(z,16)));};
const sha=b=>createHash("sha256").update(b).digest("hex");
export function signedRetentionStatementV45({
 role,issuer,originalUrl,originalSha,tip,epoch,recordCount,previousTip,challenge
}){
 ck(ROLES.includes(role)&&typeof issuer==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(issuer),
  "invalid signed issuer identity");
 ck(typeof originalUrl==="string"&&originalUrl.startsWith("https://")&&H.test(originalSha)&&H.test(tip),
  "invalid source commitment");
 ck(Number.isSafeInteger(epoch)&&epoch>=2&&epoch<=1311&&
 Number.isSafeInteger(recordCount)&&recordCount>=1&&recordCount<=1310,
 "invalid signed highwater coordinates");
 ck(previousTip===null||H.test(previousTip),"invalid signed predecessor");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,
 "caller challenge invalid");
 return canonical({domain:"BRACE/SIGNED-RETAINED-HIGHWATER/v45",role,issuer,
 originalUrl,originalSha,tip,epoch,recordCount,previousTip,challenge});
}
export async function verifySignedRetainedOriginsV45({
 databasePath=null,trustedStoredTip=null,expectedEpoch=null,expectedRecordCount=null,
 expectedPreviousTip=null,pinnedOriginals=null,signerRoots=null,
 signedOriginals=null,expectedChallenges=null,
 fetchImpl=fetch,allowInjectedTransport=false
}={}){
 if(!databasePath||!trustedStoredTip||!pinnedOriginals||
    !signerRoots||!signedOriginals||!expectedChallenges)
  return {status:"HOLD",missingExternalSignedEvidence:true,externalFinality:"HOLD"};
 ck(allowInjectedTransport===true||fetchImpl===fetch,
  "injected transport cannot be used as production verification");
 for(const o of [pinnedOriginals,signerRoots,signedOriginals,expectedChallenges])
  fields(o,ROLES);
 const allKeys=new Set(),allChallenges=new Set(),allUrls=new Set();
 for(const role of ROLES){
  const root=signerRoots[role],o=signedOriginals[role],raw=pinnedOriginals[role];
  fields(root,["publicHex","fingerprint"]);
  fields(o,["url","host","sha"]);
  ck(H.test(root.publicHex)&&H.test(root.fingerprint)&&
    sha(root.publicHex)===root.fingerprint,"invalid independently pinned signer root");
  ck(!allKeys.has(root.publicHex),"reused public signer key");
  allKeys.add(root.publicHex);
  strictWitnessUrl(o.url,o.host);
  ck(H.test(o.sha)&&o.host===raw.host&&o.url!==raw.url,
    "signed source must be separately published on the enrolled origin");
  ck(!allUrls.has(o.url),"duplicate signed original URL");
  allUrls.add(o.url);
  ck(typeof expectedChallenges[role]==="string"&&
    expectedChallenges[role].length>=16&&expectedChallenges[role].length<=128&&
    !allChallenges.has(expectedChallenges[role]),"caller challenges reused or missing");
  allChallenges.add(expectedChallenges[role]);
 }
 // Revalidate existing remote byte claims, exact v43 SQLite history and pins first.
 const original=await verifyTwoOriginRetainedTipV44({
  databasePath,trustedStoredTip,expectedEpoch,expectedRecordCount,
  expectedPreviousTip,pinnedOriginals,fetchImpl,allowInjectedTransport
 });
 ck(original.remoteOriginalsVerified===2&&original.localRecordsVerified===expectedRecordCount,
  "upstream v44 readback did not qualify");
 const signed=[];
 for(const role of ROLES){
  const pin=signedOriginals[role],root=signerRoots[role],claim=pinnedOriginals[role];
  const a=await strictLiveOriginal(pin.url,pin.host,{fetchImpl});
  const b=await strictLiveOriginal(pin.url,pin.host,{fetchImpl});
  ck(Buffer.from(a).equals(Buffer.from(b))&&sha(a)===pin.sha,
    "signed retention origin equivocation or mismatched SHA");
  let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}
  catch{hold("invalid signed retention UTF-8");}
  const envelope=parse(raw);fields(envelope,["statement","signature"]);
  ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
    /^[a-f0-9]{128}$/.test(envelope.signature),"invalid signed retention envelope");
  const statement=parse(envelope.statement);
  fields(statement,["domain","role","issuer","originalUrl","originalSha","tip",
    "epoch","recordCount","previousTip","challenge"]);
  ck(statement.domain==="BRACE/SIGNED-RETAINED-HIGHWATER/v45"&&
    signedRetentionStatementV45(statement)===envelope.statement&&
    statement.role===role&&statement.issuer===claim.issuer&&
    statement.originalUrl===claim.url&&statement.originalSha===claim.sha&&
    statement.tip===trustedStoredTip&&statement.epoch===expectedEpoch&&
    statement.recordCount===expectedRecordCount&&
    statement.previousTip===expectedPreviousTip&&
    statement.challenge===expectedChallenges[role],
    "signed source does not match caller pins or fresh challenge");
  let valid=false;try{
    const crypto=globalThis.crypto?.subtle??webcrypto.subtle;
    const pk=await crypto.importKey("raw",bytes(root.publicHex),
     {name:"Ed25519"},false,["verify"]);
    valid=await crypto.verify("Ed25519",pk,bytes(envelope.signature),
     new TextEncoder().encode(envelope.statement));
  }catch{hold("issuer Ed25519 unavailable");}
  ck(valid,"issuer signature invalid");
  signed.push({role,issuer:statement.issuer,originalSha:claim.sha,
   signedSha:pin.sha});
 }
 return {status:"SIGNED_CROSSHOST_HIGHWATER_VERIFIED_FINALITY_HOLD",
  originalHighwaterClaimsVerified:2,validIssuerSignatures:signed.length,
  signedOriginalPins:signed,localRecordsVerified:original.localRecordsVerified,
  syntheticTestMode:fetchImpl!==fetch,
  replayProtection:"CALLER_CHALLENGES_ONLY_NO_DURABLE_CONSUMPTION",
  independentlyControlledSignersProven:false,
  physicalColdRecoveryProven:false,externalFinality:"HOLD"};
}
