import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {mkdtempSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {verifyCandidate,publicKeyFingerprint,consumeLocalOnce,WitnessHold} from './brace_witness_gate_v75.mjs';

const sha=x=>createHash('sha256').update(x).digest('hex');
function stable(value){
 if(value===null||typeof value==='string'||typeof value==='boolean'||typeof value==='number')return JSON.stringify(value);
 if(Array.isArray(value))return '['+value.map(stable).join(',')+']';
 return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+stable(value[k])).join(',')+'}';
}
function signed(privateKey,object){return sign(null,Buffer.from(stable(object)),privateKey).toString('hex');}
function fixture(){
 const origin=generateKeyPairSync('ed25519'),external=generateKeyPairSync('ed25519');
 const key=p=>p.export({type:'spki',format:'pem'});
 const checkpoint={schema:'BRACE-v74-provisional-highwater-v1',retainedOrigin:'GITHUB_ONLY',
   externalFinality:'HOLD',highwaterRunId:49122430094,physicalRecoveryProven:false,
   independentWitnessSignature:null};
 checkpoint.checkpointSha256=sha(stable(checkpoint));
 const witness={id:'witness.external-1',publicKeyPem:key(external.publicKey)};
 witness.spkiSha256=publicKeyFingerprint(witness.publicKeyPem);
 const challenge={schema:'BRACE-v75-one-use-challenge-v1',challengeId:'challenge.0001',
   witnessId:witness.id,checkpointSha256:checkpoint.checkpointSha256,
   issuedAtMs:1700000000000,expiresAtMs:1700000030000};
 const originSignatureHex=signed(origin.privateKey,challenge);
 const response={schema:'BRACE-v75-witness-response-v1',challenge,originSignatureHex,
   witnessId:witness.id,publicKeyFingerprint:witness.spkiSha256};
 const witnessSignatureHex=signed(external.privateKey,response);
 const input={checkpoint,witness,challenge,originPublicKeyPem:key(origin.publicKey),
   originSignatureHex,witnessSignatureHex,clockMs:1700000001000};
 return {input,origin,external};
}
function denied(mutate){
 const {input}=fixture();mutate(input);
 assert.throws(()=>verifyCandidate(input),WitnessHold);
}
test('01 valid synthetic signatures remain candidate HOLD',()=>{
 const r=verifyCandidate(fixture().input);
 assert.equal(r.externalFinality,'HOLD');
 assert.equal(r.externalTrustAnchorVerified,false);
 assert.equal(r.independentExternalCustodyVerified,false);
});
test('02 modified original checkpoint refused',()=>denied(x=>x.checkpoint.highwaterRunId++));
test('03 switched original checkpoint digest refused',()=>denied(x=>x.challenge.checkpointSha256='0'.repeat(64)));
test('04 witness identity substitution refused',()=>denied(x=>x.witness.id='witness.changed'));
test('05 witness public key fingerprint mismatch refused',()=>denied(x=>x.witness.spkiSha256='f'.repeat(64)));
test('06 substituted origin public key refused',()=>denied(x=>x.originPublicKeyPem=fixture().input.originPublicKeyPem));
test('07 substituted origin signature refused',()=>denied(x=>x.originSignatureHex='0'.repeat(128)));
test('08 substituted witness signature refused',()=>denied(x=>x.witnessSignatureHex='0'.repeat(128)));
test('09 replay outside time window refused',()=>denied(x=>x.clockMs=x.challenge.expiresAtMs));
test('10 future challenge refused',()=>denied(x=>x.clockMs=x.challenge.issuedAtMs-1));
test('11 longer than five minute validity refused',()=>denied(x=>x.challenge.expiresAtMs=x.challenge.issuedAtMs+300001));
test('12 signed candidate can consume locally exactly once',()=>{
 const directory=mkdtempSync(join(tmpdir(),'brace-v75-'));
 try{
  const r=verifyCandidate(fixture().input);
  const consumed=consumeLocalOnce(directory,r);
  assert.equal(consumed.status,'LOCALLY_CONSUMED_EXTERNAL_ADMISSION_HOLD');
  assert.equal(consumed.independentlyRetained,false);
  assert.equal(consumed.externalFinality,'HOLD');
  assert.throws(()=>consumeLocalOnce(directory,r),WitnessHold);
 }finally{rmSync(directory,{recursive:true,force:true});}
});
test('13 unqualified local challenge refused',()=>{
 const directory=mkdtempSync(join(tmpdir(),'brace-v75-'));
 try{assert.throws(()=>consumeLocalOnce(directory,{status:'PASS',challengeId:'challenge.0001'}),WitnessHold);}
 finally{rmSync(directory,{recursive:true,force:true});}
});
test('14 invalid witness proof is not consumed locally',()=>{
 const directory=mkdtempSync(join(tmpdir(),'brace-v75-'));
 try{
  const {input}=fixture();input.witnessSignatureHex='0'.repeat(128);
  assert.throws(()=>verifyCandidate(input),WitnessHold);
 }finally{rmSync(directory,{recursive:true,force:true});}
});
test('15 no physical recovery claim can be inferred from local receipt',()=>{
 const directory=mkdtempSync(join(tmpdir(),'brace-v75-'));
 try{
  const result=consumeLocalOnce(directory,verifyCandidate(fixture().input));
  assert.equal(result.physicalColdRecoveryProven,false);
  assert.equal(result.independentExternalWitnessAdmitted,false);
 }finally{rmSync(directory,{recursive:true,force:true});}
});
