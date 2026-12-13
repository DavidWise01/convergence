import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {mkdtempSync,mkdirSync,writeFileSync,symlinkSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {screenDossier,readOutsideRepository,absentInventory,IntakeHold,canonicalEvidence} from './brace_offline_evidence_v77.mjs';
const sha=x=>createHash('sha256').update(x).digest('hex');
function fixture(){
 const pair=generateKeyPairSync('ed25519');const pem=pair.publicKey.export({format:'pem',type:'spki'});
 const fp=sha(pair.publicKey.export({format:'der',type:'spki'}));const bytes=Buffer.from('synthetic recovered checkpoint bytes');
 const anchor={schema:'BRACE-v77-trust-anchor-v1',witnessId:'outside.test-1',publicKeyPem:pem,pinnedSpkiSha256:fp,
  pinProvenance:'OPERATOR_OUT_OF_BAND_UNVERIFIED',checkpointSha256:'e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a'};
 const recovery={schema:'BRACE-v77-recovery-ack-v1',witnessId:anchor.witnessId,checkpointSha256:anchor.checkpointSha256,
  retainedBytesSha256:sha(bytes),challengeId:'challenge.0001',issuedAtMs:1700000000000,expiresAtMs:1700000030000};
 recovery.signatureHex=sign(null,Buffer.from(canonicalEvidence(recovery)),pair.privateKey).toString('hex');
 return {anchor,recovery,retainedBytes:bytes,nowMs:1700000010000};
}
function denied(mutate){
 const f=fixture();mutate(f);
 assert.throws(()=>screenDossier(f),IntakeHold);
}
test('01 synthetic valid signature remains finality HOLD',()=>{
 const x=screenDossier(fixture());assert.equal(x.externalFinality,'HOLD');assert.equal(x.outOfBandKeyControlVerified,false);
});
test('02 anchor fingerprint tampering',()=>denied(x=>x.anchor.pinnedSpkiSha256='f'.repeat(64)));
test('03 self-attested provenance promotion refused',()=>denied(x=>x.anchor.pinProvenance='INDEPENDENTLY_VERIFIED'));
test('04 mutated recovered bytes refused',()=>denied(x=>x.retainedBytes=Buffer.from('different')));
test('05 substituted checkpoint refused',()=>denied(x=>x.recovery.checkpointSha256='0'.repeat(64)));
test('06 substituted witness refused',()=>denied(x=>x.recovery.witnessId='another.witness'));
test('07 substituted signature refused',()=>denied(x=>x.recovery.signatureHex='0'.repeat(128)));
test('08 expiry refused',()=>denied(x=>x.nowMs=x.recovery.expiresAtMs));
test('09 future-issued challenge refused',()=>denied(x=>x.nowMs=x.recovery.issuedAtMs-1));
test('10 overlong challenge refused',()=>denied(x=>x.recovery.expiresAtMs=x.recovery.issuedAtMs+300001));
test('11 extra schema field refused',()=>denied(x=>x.recovery.privilegedAdmin=true));
test('12 source inside repository refused',()=>{
 const root=mkdtempSync(join(tmpdir(),'brace-v77-repo-'));
 try{writeFileSync(join(root,'in.json'),'bytes');assert.throws(()=>readOutsideRepository(root,join(root,'in.json')),IntakeHold);}
 finally{rmSync(root,{recursive:true,force:true});}
});
test('13 external file is readable, but source independence is not inferred',()=>{
 const root=mkdtempSync(join(tmpdir(),'brace-v77-repo-'));
 const ext=mkdtempSync(join(tmpdir(),'brace-v77-offsite-'));
 try{writeFileSync(join(ext,'evidence.bin'),'external');assert.equal(readOutsideRepository(root,join(ext,'evidence.bin')).toString(),'external');}
 finally{rmSync(root,{recursive:true,force:true});rmSync(ext,{recursive:true,force:true});}
});
test('14 symlink evidence refused',()=>{
 const root=mkdtempSync(join(tmpdir(),'brace-v77-repo-'));
 const ext=mkdtempSync(join(tmpdir(),'brace-v77-offsite-'));
 try{writeFileSync(join(ext,'real.bin'),'external');symlinkSync(join(ext,'real.bin'),join(ext,'linked.bin'));
  assert.throws(()=>readOutsideRepository(root,join(ext,'linked.bin')),IntakeHold);}
 finally{rmSync(root,{recursive:true,force:true});rmSync(ext,{recursive:true,force:true});}
});
test('15 missing real independent evidence returns HOLD',()=>{
 const inventory={schema:'BRACE-v75-external-witness-admission-inventory-v1',
  sourceCheckpointSha256:'e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a',
  externalFinality:'HOLD'};
 for(const k of ['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt','originSignedChallengeReceipt',
 'independentWitnessSignature','offhostRetainedCheckpointReadback','durableExternalOneUseConsumption',
 'physicalColdRecoveryEvidence'])inventory[k]=null;
 assert.equal(absentInventory(inventory).independentWitnessAdmitted,false);
 inventory.externalWitnessEnrollmentReceipt='self-attested';
 assert.throws(()=>absentInventory(inventory),IntakeHold);
});
