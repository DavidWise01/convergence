import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {reviewExternalBundle,holdMissingExternalEvidence,ExternalHold} from './brace_external_custody_v76.mjs';
import {publicKeyFingerprint} from './brace_witness_gate_v75.mjs';

function stable(v) {
 if(v===null||typeof v==='string'||typeof v==='boolean'||typeof v==='number')return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(stable).join(',')+']';
 return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
}
const hash=v=>createHash('sha256').update(typeof v==='string'?v:stable(v)).digest('hex');
const sig=(key,obj)=>sign(null,Buffer.from(stable(obj)),key).toString('hex');
function fixture(){
 const origin=generateKeyPairSync('ed25519'),external=generateKeyPairSync('ed25519');
 const pem=k=>k.export({type:'spki',format:'pem'});
 const witness={id:'witness.outside-1',publicKeyPem:pem(external.publicKey)};
 witness.spkiSha256=publicKeyFingerprint(witness.publicKeyPem);
 const checkpoint={schema:'BRACE-v74-provisional-highwater-v1',retainedOrigin:'GITHUB_ONLY',externalFinality:'HOLD',
   source:'synthetic-only'};
 checkpoint.checkpointSha256=hash(checkpoint);
 const challenge={schema:'BRACE-v75-one-use-challenge-v1',challengeId:'challenge.test-1',
  witnessId:witness.id,checkpointSha256:checkpoint.checkpointSha256,issuedAtMs:1700000000000,expiresAtMs:1700000030000};
 const originSignatureHex=sig(origin.privateKey,challenge);
 const response={schema:'BRACE-v75-witness-response-v1',challenge,originSignatureHex,witnessId:witness.id,
  publicKeyFingerprint:witness.spkiSha256};
 const witnessSignatureHex=sig(external.privateKey,response);
 const retention={schema:'BRACE-v76-retention-ack-v1',witnessId:witness.id,
  checkpointSha256:checkpoint.checkpointSha256,challengeId:challenge.challengeId,
  domainId:'test-domain',retainedBytesSha256:hash('fixture bytes')};
 const consumption={schema:'BRACE-v76-consumed-once-v1',witnessId:witness.id,
  challengeId:challenge.challengeId,checkpointSha256:checkpoint.checkpointSha256,
  retentionStatementSha256:hash(retention),domainId:retention.domainId,consumedAtMs:1700000005000};
 const bundle={schema:'BRACE-v76-external-custodian-bundle-v1',checkpoint,witness,challenge,
  originSignatureHex,witnessSignatureHex,retention,retentionSignatureHex:sig(external.privateKey,retention),
  consumption,consumptionSignatureHex:sig(external.privateKey,consumption)};
 const trust={evidenceObtainedOutOfBand:true,independentlyVerifiedOperator:true,
  independentRetentionDomainVerified:true,enrolledWitnessSpkiSha256:witness.spkiSha256,
  expectedOffhostCheckpointBytesSha256:retention.retainedBytesSha256,
  independentlyVerifiedDomainId:'test-domain'};
 const retainedHighwater={schema:'BRACE-v76-offhost-retained-highwater-v1',domainId:'test-domain',
  checkpointSha256:checkpoint.checkpointSha256,latestChallengeId:challenge.challengeId,
  retentionStatementSha256:hash(retention),consumptionStatementSha256:hash(consumption),
  predecessorChallengeId:null,earlierChallengeIds:[]};
 return {bundle,originPublicKeyPem:pem(origin.publicKey),trust,retainedHighwater,clockMs:1700000010000};
}
function denied(mutator){const x=fixture();mutator(x);assert.throws(()=>reviewExternalBundle(x));}
test('01 valid synthetic signed chain stays HOLD',()=>{
 const result=reviewExternalBundle(fixture());
 assert.equal(result.externalFinality,'HOLD');
 assert.equal(result.sourceOfTrustIndependentlyAuditedByVerifier,false);
 assert.equal(result.durableExternalConsumptionIndependentlyReadBack,false);
});
test('02 no out-of-band trust refused',()=>denied(x=>x.trust.evidenceObtainedOutOfBand=false));
test('03 independent operator not attested refused',()=>denied(x=>x.trust.independentlyVerifiedOperator=false));
test('04 witness fingerprint substitution refused',()=>denied(x=>x.trust.enrolledWitnessSpkiSha256='0'.repeat(64)));
test('05 untrusted domain refused',()=>denied(x=>x.trust.independentlyVerifiedDomainId='other-domain'));
test('06 altered checkpoint refused',()=>denied(x=>x.bundle.checkpoint.source='tampered'));
test('07 switched origin signature refused',()=>denied(x=>x.bundle.originSignatureHex='f'.repeat(128)));
test('08 false witness signature refused',()=>denied(x=>x.bundle.witnessSignatureHex='f'.repeat(128)));
test('09 altered retention statement refused',()=>denied(x=>x.bundle.retention.retainedBytesSha256='f'.repeat(64)));
test('10 altered consumption statement refused',()=>denied(x=>x.bundle.consumption.consumedAtMs++));
test('11 replay in retained prior challenge list refused',()=>denied(x=>x.retainedHighwater.earlierChallengeIds.push('challenge.test-1')));
test('12 missing retained readback refused',()=>denied(x=>x.retainedHighwater=null));
test('13 expired challenge refused',()=>denied(x=>x.clockMs=x.bundle.challenge.expiresAtMs));
test('14 external inventory null fields correctly refused admission',()=>{
 const inventory={schema:'BRACE-v75-external-witness-admission-inventory-v1',
  sourceCheckpointSha256:'e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a',
  externalFinality:'HOLD'};
 for(const field of ['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt','originSignedChallengeReceipt',
 'independentWitnessSignature','offhostRetainedCheckpointReadback','durableExternalOneUseConsumption',
 'physicalColdRecoveryEvidence'])inventory[field]=null;
 const outcome=holdMissingExternalEvidence(inventory);
 assert.equal(outcome.externalWitnessAdmitted,false);
 assert.equal(outcome.externalFinality,'HOLD');
 inventory.independentWitnessSignature='invented';
 assert.throws(()=>holdMissingExternalEvidence(inventory),ExternalHold);
});
test('15 forged claim of actual independently measured source remains unverified',()=>{
 const r=reviewExternalBundle(fixture());
 assert.equal(r.offhostDataIndependentlyRetrievedByVerifier,false);
 assert.equal(r.physicalColdRecoveryProven,false);
});
