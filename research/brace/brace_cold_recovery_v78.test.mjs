import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {canonical,screenColdRecovery,realInventoryHold,RecoveryHold} from './brace_cold_recovery_v78.mjs';
const hash=x=>createHash('sha256').update(Buffer.isBuffer(x)?x:Buffer.from(canonical(x))).digest('hex');
function fixture(){
 const pair=generateKeyPairSync('ed25519');
 const pem=pair.publicKey.export({type:'spki',format:'pem'});
 const trust={schema:'BRACE-v78-trust-anchor-v1',witnessId:'witness.fixture-1',
  publicKeyPem:pem,pinnedSpkiSha256:createHash('sha256').update(pair.publicKey.export({type:'spki',format:'der'})).digest('hex'),
  anchorAcquiredIndependently:'NOT_ESTABLISHED'};
 const retainedBytes=Buffer.from('synthetic retained checkpoint bytes');
 const checkpointSha256='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a';
 const pre={schema:'BRACE-v78-pre-shutdown-v1',witnessId:trust.witnessId,bootId:'boot.previous',
  checkpointSha256,retainedBytesSha256:hash(retainedBytes),highwaterOrdinal:7,
  challengeId:'challenge.before',observedAtMs:1700000000000};
 const post={schema:'BRACE-v78-post-restart-v1',witnessId:trust.witnessId,bootId:'boot.next',
  preBootDigest:hash(pre),checkpointSha256,retainedBytesSha256:hash(retainedBytes),
  highwaterOrdinal:7,challengeId:'challenge.after',observedAtMs:1700000010000};
 function signRec(msg){return {...msg,signatureHex:sign(null,Buffer.from(canonical(msg)),pair.privateKey).toString('hex')};}
 const highwater={schema:'BRACE-v78-retained-highwater-v1',checkpointSha256,ordinal:7,predecessorOrdinal:6,
  lastBootId:post.bootId,lastChallengeId:post.challengeId,preBootDigest:hash(pre),postBootDigest:hash(post)};
 return {trust,pre:signRec(pre),post:signRec(post),highwater,retainedBytes,observedNowMs:1700000015000};
}
function denied(fn){const x=fixture();fn(x);assert.throws(()=>screenColdRecovery(x),RecoveryHold);}
test('01 valid synthetic signed pre/post transcript remains HOLD',()=>{
 const v=screenColdRecovery(fixture());
 assert.equal(v.highwaterOrdinal,7);assert.equal(v.externalFinality,'HOLD');
 assert.equal(v.physicalColdRecoveryProven,false);
});
test('02 replaced trust fingerprint rejected',()=>denied(x=>x.trust.pinnedSpkiSha256='0'.repeat(64)));
test('03 false external key independence promotion rejected',()=>denied(x=>x.trust.anchorAcquiredIndependently='VERIFIED'));
test('04 same boot identifier rejected',()=>denied(x=>x.post.bootId=x.pre.bootId));
test('05 repeated challenge rejected',()=>denied(x=>x.post.challengeId=x.pre.challengeId));
test('06 mutated recovery bytes rejected',()=>denied(x=>x.retainedBytes=Buffer.from('replaced')));
test('07 substituted pre-shutdown signature rejected',()=>denied(x=>x.pre.signatureHex='0'.repeat(128)));
test('08 substituted post-restart signature rejected',()=>denied(x=>x.post.signatureHex='0'.repeat(128)));
test('09 changed checkpoint rejected',()=>denied(x=>x.post.checkpointSha256='0'.repeat(64)));
test('10 stale pre-boot digest rejected',()=>denied(x=>x.post.preBootDigest='0'.repeat(64)));
test('11 rollback highwater rejected',()=>denied(x=>x.highwater.ordinal=6));
test('12 changed highwater continuation rejected',()=>denied(x=>x.highwater.postBootDigest='f'.repeat(64)));
test('13 future or nonmonotone clock rejected',()=>denied(x=>x.observedNowMs=x.post.observedAtMs-1));
test('14 omitted source predecessor ordinal rejected',()=>denied(x=>x.highwater.predecessorOrdinal=null));
test('15 actual unpopulated external inventory remains HOLD',()=>{
 const inventory={schema:'BRACE-v75-external-witness-admission-inventory-v1',
  sourceCheckpointSha256:'e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a',
  externalFinality:'HOLD'};
 for(const p of ['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt',
  'originSignedChallengeReceipt','independentWitnessSignature','offhostRetainedCheckpointReadback',
  'durableExternalOneUseConsumption','physicalColdRecoveryEvidence'])inventory[p]=null;
 const result=realInventoryHold(inventory);
 assert.equal(result.verifiedColdBoot,false);assert.equal(result.externalFinality,'HOLD');
 inventory.physicalColdRecoveryEvidence='fabricated';
 assert.throws(()=>realInventoryHold(inventory),RecoveryHold);
});
