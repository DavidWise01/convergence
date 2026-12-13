// BRACE v76 — fail-closed independent custodian evidence screening.
// Cryptographic validity is NOT independent control of a key or real off-host retention.
import {createHash,createPublicKey,verify as verifySignature} from 'node:crypto';
import {verifyCandidate,publicKeyFingerprint} from './brace_witness_gate_v75.mjs';

export class ExternalHold extends Error {
 constructor(reason){super(`{{ why? [[ d i d (( u stop )) ]] }}: ${reason}`);this.name='ExternalHold';}
}
const stop=x=>{throw new ExternalHold(x);};
function canonical(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';
 return stop('noncanonical record');
}
const sha=v=>createHash('sha256').update(typeof v==='string'?v:canonical(v)).digest('hex');
const hex64=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v);
function edVerify(pem,message,signature){
 if(typeof signature!=='string'||!/^[0-9a-f]{128}$/.test(signature))stop('invalid Ed25519 signature encoding');
 let key;
 try{key=createPublicKey(pem);}catch{stop('unparseable key');}
 if(key.asymmetricKeyType!=='ed25519')stop('non Ed25519 key');
 return verifySignature(null,Buffer.from(canonical(message)),key,Buffer.from(signature,'hex'));
}
export function reviewExternalBundle({bundle,originPublicKeyPem,trust,clockMs,retainedHighwater}){
 if(!trust||trust.evidenceObtainedOutOfBand!==true||
    trust.independentlyVerifiedOperator!==true||
    trust.independentRetentionDomainVerified!==true||
    !hex64(trust.enrolledWitnessSpkiSha256))
  stop('independently established trust and retention evidence missing');
 if(!bundle||bundle.schema!=='BRACE-v76-external-custodian-bundle-v1')stop('invalid evidence bundle schema');
 const {checkpoint,witness,challenge,originSignatureHex,witnessSignatureHex,
   retention,retentionSignatureHex,consumption,consumptionSignatureHex}=bundle;
 if(!witness||trust.enrolledWitnessSpkiSha256!==publicKeyFingerprint(witness.publicKeyPem))
  stop('untrusted external witness key');
 const candidate=verifyCandidate({checkpoint,witness,challenge,
   originPublicKeyPem,originSignatureHex,witnessSignatureHex,clockMs});
 if(candidate.externalFinality!=='HOLD')stop('candidate gate unexpectedly promoted finality');
 if(!retention||retention.schema!=='BRACE-v76-retention-ack-v1'||
    retention.witnessId!==witness.id||
    retention.checkpointSha256!==checkpoint.checkpointSha256||
    retention.challengeId!==challenge.challengeId||
    !hex64(retention.retainedBytesSha256)||
    retention.retainedBytesSha256!==trust.expectedOffhostCheckpointBytesSha256||
    retention.domainId!==trust.independentlyVerifiedDomainId)
  stop('offhost retained checkpoint provenance does not match trust anchor');
 if(!edVerify(witness.publicKeyPem,retention,retentionSignatureHex))
  stop('external retention statement signature invalid');
 if(!consumption||consumption.schema!=='BRACE-v76-consumed-once-v1'||
    consumption.witnessId!==witness.id||
    consumption.challengeId!==challenge.challengeId||
    consumption.checkpointSha256!==checkpoint.checkpointSha256||
    consumption.retentionStatementSha256!==sha(retention)||
    consumption.domainId!==retention.domainId||
    !Number.isSafeInteger(consumption.consumedAtMs)||
    consumption.consumedAtMs<challenge.issuedAtMs||
    consumption.consumedAtMs>=challenge.expiresAtMs)
  stop('one-use consumption record invalid');
 if(!edVerify(witness.publicKeyPem,consumption,consumptionSignatureHex))
  stop('one-use consumption signature invalid');
 if(!retainedHighwater||retainedHighwater.schema!=='BRACE-v76-offhost-retained-highwater-v1'||
    retainedHighwater.domainId!==retention.domainId||
    retainedHighwater.latestChallengeId!==challenge.challengeId||
    retainedHighwater.checkpointSha256!==checkpoint.checkpointSha256||
    retainedHighwater.retentionStatementSha256!==sha(retention)||
    retainedHighwater.consumptionStatementSha256!==sha(consumption)||
    retainedHighwater.earlierChallengeIds?.includes(challenge.challengeId))
  stop('retained highwater mismatch or challenge replay');
 if(retainedHighwater.predecessorChallengeId!==null &&
    !retainedHighwater.earlierChallengeIds?.includes(retainedHighwater.predecessorChallengeId))
  stop('missing prior challenge link');
 // The caller-supplied trust facts and retained highwater can be fabricated.
 // Cryptographic screening never asserts independence or physical recovery.
 return {status:'EXTERNAL_CRYPTOGRAPHIC_EVIDENCE_SCREENED_ADMISSION_HOLD',
   checkpointSha256:checkpoint.checkpointSha256,
   challengeId:challenge.challengeId,
   fingerprint:trust.enrolledWitnessSpkiSha256,
   retentionStatementSha256:sha(retention),
   consumptionStatementSha256:sha(consumption),
   sourceOfTrustIndependentlyAuditedByVerifier:false,
   offhostDataIndependentlyRetrievedByVerifier:false,
   durableExternalConsumptionIndependentlyReadBack:false,
   physicalColdRecoveryProven:false,externalFinality:'HOLD'};
}
export function holdMissingExternalEvidence(inventory){
 const expected='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a';
 if(inventory?.schema!=='BRACE-v75-external-witness-admission-inventory-v1'||
  inventory.sourceCheckpointSha256!==expected||
  inventory.externalFinality!=='HOLD')stop('invalid prerequisite checkpoint inventory');
 const requirements=['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt',
  'originSignedChallengeReceipt','independentWitnessSignature',
  'offhostRetainedCheckpointReadback','durableExternalOneUseConsumption',
  'physicalColdRecoveryEvidence'];
 if(requirements.some(x=>inventory[x]!==null))stop('outside evidence was supplied without independent verification');
 return {status:'NO_EXTERNAL_CUSTODIAN_EVIDENCE_ADMISSION_REFUSED',
  missingRequirements:requirements,
  externalWitnessAdmitted:false,physicalColdRecoveryProven:false,
  externalFinality:'HOLD'};
}
