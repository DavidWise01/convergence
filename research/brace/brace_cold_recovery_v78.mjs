// BRACE v78 — signed pre/post boot recovery transcript screening.
// An authenticated transcript is NOT independently witnessed physical cold recovery.
import {createHash,createPublicKey,verify as verifySignature} from 'node:crypto';

export class RecoveryHold extends Error {
 constructor(reason){super('BRACE v78 HOLD: '+reason);this.name='RecoveryHold';}
}
const hold=why=>{throw new RecoveryHold(why);};
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const hex64=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const ident=x=>typeof x==='string'&&/^[a-z0-9][a-z0-9._-]{2,63}$/.test(x);
export function canonical(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';
 hold('noncanonical structure');
}
function exact(value,fields){
 if(!value||typeof value!=='object'||Array.isArray(value)||
  Object.getPrototypeOf(value)!==Object.prototype||
  Object.keys(value).sort().join('|')!==[...fields].sort().join('|'))hold('invalid or extra fields');
}
function spki(pem){
 try{
  const key=createPublicKey(pem);
  if(key.asymmetricKeyType!=='ed25519')hold('wrong signature key algorithm');
  return {key,fingerprint:sha(key.export({type:'spki',format:'der'}))};
 }catch(err){if(err instanceof RecoveryHold)throw err;hold('invalid witness public key');}
}
function verifySigned(record,key,fields){
 exact(record,[...fields,'signatureHex']);
 const {signatureHex,...message}=record;
 if(!/^[0-9a-f]{128}$/.test(signatureHex||''))hold('invalid signature encoding');
 if(!verifySignature(null,Buffer.from(canonical(message)),key,Buffer.from(signatureHex,'hex')))
  hold('signed boot transcript mismatch');
 return message;
}
export function screenColdRecovery({trust,pre,post,highwater,retainedBytes,observedNowMs}){
 exact(trust,['schema','witnessId','publicKeyPem','pinnedSpkiSha256','anchorAcquiredIndependently']);
 if(trust.schema!=='BRACE-v78-trust-anchor-v1'||!ident(trust.witnessId)||
  trust.anchorAcquiredIndependently!=='NOT_ESTABLISHED')hold('unverified trust anchor promotion');
 const {key,fingerprint}=spki(trust.publicKeyPem);
 if(fingerprint!==trust.pinnedSpkiSha256)hold('key pin mismatch');
 const start=verifySigned(pre,key,['schema','witnessId','bootId','checkpointSha256','retainedBytesSha256',
  'highwaterOrdinal','challengeId','observedAtMs']);
 const end=verifySigned(post,key,['schema','witnessId','bootId','preBootDigest','checkpointSha256',
  'retainedBytesSha256','highwaterOrdinal','challengeId','observedAtMs']);
 if(start.schema!=='BRACE-v78-pre-shutdown-v1'||end.schema!=='BRACE-v78-post-restart-v1'||
  start.witnessId!==trust.witnessId||end.witnessId!==trust.witnessId||
  !ident(start.bootId)||!ident(end.bootId)||start.bootId===end.bootId||
  !ident(start.challengeId)||!ident(end.challengeId)||start.challengeId===end.challengeId)
  hold('boot separation, witness, or challenge invalid');
 if(!hex64(start.checkpointSha256)||start.checkpointSha256!==end.checkpointSha256||
  !hex64(start.retainedBytesSha256)||start.retainedBytesSha256!==end.retainedBytesSha256||
  !Buffer.isBuffer(retainedBytes)||retainedBytes.length===0||
  retainedBytes.length>1048576||sha(retainedBytes)!==start.retainedBytesSha256)
  hold('retained checkpoint byte mismatch');
 if(!Number.isSafeInteger(start.highwaterOrdinal)||start.highwaterOrdinal<1||
  end.highwaterOrdinal!==start.highwaterOrdinal||
  end.preBootDigest!==sha(Buffer.from(canonical(start)))||
  !Number.isSafeInteger(start.observedAtMs)||!Number.isSafeInteger(end.observedAtMs)||
  !Number.isSafeInteger(observedNowMs)||start.observedAtMs>=end.observedAtMs||
  end.observedAtMs>observedNowMs||observedNowMs-end.observedAtMs>300000)
  hold('highwater rollback or boot observation ordering invalid');
 exact(highwater,['schema','checkpointSha256','ordinal','lastBootId','lastChallengeId',
  'preBootDigest','postBootDigest','predecessorOrdinal']);
 if(highwater.schema!=='BRACE-v78-retained-highwater-v1'||
  highwater.checkpointSha256!==start.checkpointSha256||
  highwater.ordinal!==start.highwaterOrdinal||
  highwater.predecessorOrdinal!==start.highwaterOrdinal-1||
  highwater.lastBootId!==end.bootId||highwater.lastChallengeId!==end.challengeId||
  highwater.preBootDigest!==sha(Buffer.from(canonical(start)))||
  highwater.postBootDigest!==sha(Buffer.from(canonical(end))))
  hold('retained highwater missing, stale or substituted');
 return {status:'SIGNED_COLD_RECOVERY_TRANSCRIPT_SCREENED_FINALITY_HOLD',
  checkpointSha256:start.checkpointSha256,
  retainedBytesSha256:start.retainedBytesSha256,
  preBootDigest:highwater.preBootDigest,postBootDigest:highwater.postBootDigest,
  highwaterOrdinal:highwater.ordinal,preBootId:start.bootId,postBootId:end.bootId,
  independentPowerLossObserved:false,independentKeyControlVerified:false,
  retainedHighwaterFetchedOutsideGitHub:false,oneUseConsumedOffhost:false,
  physicalColdRecoveryProven:false,externalFinality:'HOLD'};
}
export function realInventoryHold(inventory){
 const base='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a';
 if(inventory?.schema!=='BRACE-v75-external-witness-admission-inventory-v1'||
  inventory.sourceCheckpointSha256!==base||inventory.externalFinality!=='HOLD')
  hold('unexpected predecessor inventory');
 const needed=['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt',
  'originSignedChallengeReceipt','independentWitnessSignature','offhostRetainedCheckpointReadback',
  'durableExternalOneUseConsumption','physicalColdRecoveryEvidence'];
 if(needed.some(k=>inventory[k]!==null))hold('unscreened external evidence must not be admitted');
 return {status:'COLD_RECOVERY_EXTERNAL_EVIDENCE_ABSENT_ADMISSION_HOLD',
  checkpointSha256:base,missing:needed,
  verifiedColdBoot:false,independentExternalCustodian:false,externalFinality:'HOLD'};
}
