import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,sign} from 'node:crypto';
import {mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {sha,stable,verifyCeremony,writeLocalOnce,evaluateActualInventory,CeremonyHold} from './brace_ceremony_succession_v79.mjs';
const signed=(p,key)=>({...p,signatureHex:sign(null,Buffer.from(stable(p)),key).toString('hex')});
function fixture(){
 const pair=generateKeyPairSync('ed25519'),witnessKeyPem=pair.publicKey.export({type:'spki',format:'pem'});
 const witnessFingerprint=sha(pair.publicKey.export({type:'spki',format:'der'}));
 const checkpointSha256='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a';
 const retainedBytes=Buffer.from('synthetic checkpoint original');
 const challenge={schema:'BRACE-v79-challenge-v1',challengeId:'challenge.fixture-1',checkpointSha256,witnessId:'witness.fixture-1',
   issuedAtMs:1700000000000,expiresAtMs:1700000030000};
 const before={schema:'BRACE-v79-pre-v1',witnessId:challenge.witnessId,challengeId:challenge.challengeId,
  checkpointSha256,retainedBytesSha256:sha(retainedBytes),bootId:'boot.before-1',observedAtMs:1700000001000};
 const after={schema:'BRACE-v79-post-v1',witnessId:challenge.witnessId,challengeId:challenge.challengeId,
  checkpointSha256,retainedBytesSha256:sha(retainedBytes),bootId:'boot.after-1',observedAtMs:1700000002000,
  preRecordSha256:sha(Buffer.from(stable(before)))};
 const certificate={schema:'BRACE-v79-ceremony-v1',ceremonyId:'ceremony.fixture-1',
  witnessId:challenge.witnessId,challengeId:challenge.challengeId,checkpointSha256,
  retainedBytesSha256:sha(retainedBytes),witnessFingerprint,ordinal:1,predecessorSha256:null,
  powerLossIndependentlyWitnessed:false,externalFinality:'HOLD'};
 return {certificate,witnessKeyPem,challenge,pre:signed(before,pair.privateKey),post:signed(after,pair.privateKey),
  retainedBytes,previous:null};
}
const denied=fn=>{const x=fixture();fn(x);assert.throws(()=>verifyCeremony(x),CeremonyHold);};
test('01 valid signed synthetic transcript remains HOLD',()=>{
 const r=verifyCeremony(fixture());assert.equal(r.externalFinality,'HOLD');
 assert.equal(r.powerLossIndependentlyWitnessed,false);assert.equal(r.ordinal,1);
});
test('02 mismatched witness key',()=>denied(x=>x.certificate.witnessFingerprint='f'.repeat(64)));
test('03 false power loss claim rejected',()=>denied(x=>x.certificate.powerLossIndependentlyWitnessed=true));
test('04 changed retained bytes',()=>denied(x=>x.retainedBytes=Buffer.from('tampered')));
test('05 changed original checkpoint',()=>denied(x=>x.certificate.checkpointSha256='0'.repeat(64)));
test('06 substituted challenge id',()=>denied(x=>x.challenge.challengeId='challenge.new-1'));
test('07 replay identical boot id',()=>denied(x=>x.post.bootId=x.pre.bootId));
test('08 changed pre-shutdown signature',()=>denied(x=>x.pre.signatureHex='0'.repeat(128)));
test('09 changed post-restart signature',()=>denied(x=>x.post.signatureHex='0'.repeat(128)));
test('10 stale predecessor linkage',()=>denied(x=>x.post.preRecordSha256='0'.repeat(64)));
test('11 negative time ordering',()=>denied(x=>x.post.observedAtMs=x.pre.observedAtMs-1));
test('12 ordinal jump without predecessor',()=>denied(x=>x.certificate.ordinal=3));
test('13 false predecessor branch',()=>denied(x=>x.certificate.predecessorSha256='f'.repeat(64)));
test('14 duplicate local receipt rejected',()=>{
 const t=mkdtempSync(join(tmpdir(),'brace-v79-'));
 try{const receipt=verifyCeremony(fixture());const r=writeLocalOnce(t,receipt);
  assert.equal(r.externalFinality,'HOLD');assert.throws(()=>writeLocalOnce(t,receipt),CeremonyHold);
 }finally{rmSync(t,{recursive:true,force:true});}
});
test('15 live external evidence is absent, must refuse',()=>{
 const i={schema:'BRACE-v75-external-witness-admission-inventory-v1',
  sourceCheckpointSha256:'e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a',
  externalFinality:'HOLD'};
 for(const k of ['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt','originSignedChallengeReceipt',
  'independentWitnessSignature','offhostRetainedCheckpointReadback','durableExternalOneUseConsumption',
  'physicalColdRecoveryEvidence'])i[k]=null;
 assert.equal(evaluateActualInventory(i).physicalColdRecoveryVerified,false);
 i.independentWitnessSignature='self-declared';assert.throws(()=>evaluateActualInventory(i),CeremonyHold);
});
