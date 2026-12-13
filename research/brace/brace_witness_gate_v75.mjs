// BRACE v75 — candidate witness admission and durable local one-use challenge consumption.
// GitHub-hosted tests are synthetic; this does not establish an independent custodian.
import {createHash, createPublicKey, verify as verifySignature, timingSafeEqual} from 'node:crypto';
import {openSync,writeSync,fsyncSync,closeSync,readFileSync,mkdirSync,realpathSync} from 'node:fs';
import {join, resolve} from 'node:path';

export class WitnessHold extends Error {
  constructor(reason){super(`{{ why? [[ d i d (( u stop )) ]] }}: ${reason}`);this.name='WitnessHold';}
}
const sha = data => createHash('sha256').update(data).digest('hex');
const fail = reason => {throw new WitnessHold(reason);};
function stable(value){
  if(value===null||typeof value==='string'||typeof value==='boolean')return JSON.stringify(value);
  if(typeof value==='number'&&Number.isSafeInteger(value))return JSON.stringify(value);
  if(Array.isArray(value))return '['+value.map(stable).join(',')+']';
  if(value&&typeof value==='object'&&Object.getPrototypeOf(value)===Object.prototype)
    return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+stable(value[k])).join(',')+'}';
  return fail('noncanonical input');
}
const hex64=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const safeId=x=>typeof x==='string'&&/^[a-z0-9][a-z0-9._-]{2,63}$/.test(x);
function ed25519Key(pem){
  try{
    const key=createPublicKey(pem);
    if(key.asymmetricKeyType!=='ed25519')fail('not an Ed25519 public key');
    return key;
  }catch(error){if(error instanceof WitnessHold)throw error;fail('unparseable witness key');}
}
function verifyEd25519(pem,content,signature){
  if(typeof signature!=='string'||!/^[0-9a-f]+$/.test(signature)||signature.length!==128)fail('invalid signature encoding');
  return verifySignature(null,Buffer.from(stable(content),'utf8'),ed25519Key(pem),Buffer.from(signature,'hex'));
}
export function publicKeyFingerprint(pem){
  return sha(ed25519Key(pem).export({format:'der',type:'spki'}));
}
export function verifyCandidate({checkpoint,witness,challenge,originPublicKeyPem,originSignatureHex,witnessSignatureHex,clockMs}){
  if(!checkpoint||checkpoint.schema!=='BRACE-v74-provisional-highwater-v1'||
      checkpoint.externalFinality!=='HOLD'||checkpoint.retainedOrigin!=='GITHUB_ONLY'||
      !hex64(checkpoint.checkpointSha256))fail('unqualified original checkpoint');
  const c={...checkpoint};delete c.checkpointSha256;
  if(sha(stable(c))!==checkpoint.checkpointSha256)fail('checkpoint hash mismatch');
  if(!safeId(witness?.id)||!hex64(witness?.spkiSha256)||witness.spkiSha256!==publicKeyFingerprint(witness.publicKeyPem))
    fail('witness identity/key fingerprint mismatch');
  if(!safeId(challenge?.challengeId)||challenge?.schema!=='BRACE-v75-one-use-challenge-v1'||
      challenge.witnessId!==witness.id||challenge.checkpointSha256!==checkpoint.checkpointSha256)
    fail('challenge checkpoint or identity substitution');
  if(!Number.isSafeInteger(clockMs)||!Number.isSafeInteger(challenge.issuedAtMs)||
     !Number.isSafeInteger(challenge.expiresAtMs)||challenge.issuedAtMs>clockMs||
     clockMs>=challenge.expiresAtMs||challenge.expiresAtMs-challenge.issuedAtMs>300000)
    fail('expired, future, or excessively long challenge');
  if(!verifyEd25519(originPublicKeyPem,challenge,originSignatureHex))fail('origin challenge signature invalid');
  const answer={schema:'BRACE-v75-witness-response-v1',challenge,originSignatureHex,
    witnessId:witness.id,publicKeyFingerprint:witness.spkiSha256};
  if(!verifyEd25519(witness.publicKeyPem,answer,witnessSignatureHex))fail('witness response signature invalid');
  return {status:'CANDIDATE_CRYPTOGRAPHY_VERIFIED_ADMISSION_HOLD',
    challengeId:challenge.challengeId,checkpointSha256:checkpoint.checkpointSha256,
    responseSha256:sha(stable(answer)),witnessFingerprint:witness.spkiSha256,
    externalTrustAnchorVerified:false,independentExternalCustodyVerified:false,
    externalFinality:'HOLD'};
}
export function consumeLocalOnce(directory,candidate){
  if(candidate?.status!=='CANDIDATE_CRYPTOGRAPHY_VERIFIED_ADMISSION_HOLD'||
      candidate.externalFinality!=='HOLD'||!safeId(candidate.challengeId)||!hex64(candidate.responseSha256))
    fail('unqualified candidate consumption');
  const parent=resolve(directory);
  mkdirSync(parent,{recursive:true,mode:0o700});
  if(realpathSync(parent)!==parent)fail('symlinked receipt directory');
  const path=join(parent,sha(candidate.challengeId)+'.json');
  const record={schema:'BRACE-v75-local-consumption-v1',challengeId:candidate.challengeId,
    responseSha256:candidate.responseSha256,localOnly:true,externalFinality:'HOLD'};
  const bytes=Buffer.from(stable(record)+'\n','utf8');
  let fd;
  try{fd=openSync(path,'wx',0o600);}
  catch(error){if(error?.code==='EEXIST')fail('one-use challenge replay');throw error;}
  try{
    let written=0;
    while(written<bytes.length)written+=writeSync(fd,bytes,written,bytes.length-written);
    fsyncSync(fd);
  }finally{closeSync(fd);}
  const directoryFd=openSync(parent,'r');
  try{fsyncSync(directoryFd);}finally{closeSync(directoryFd);}
  if(!timingSafeEqual(bytes,readFileSync(path)))fail('local retained receipt readback mismatch');
  return {status:'LOCALLY_CONSUMED_EXTERNAL_ADMISSION_HOLD',
    localReceiptSha256:sha(bytes),challengeId:candidate.challengeId,
    independentlyRetained:false,independentExternalWitnessAdmitted:false,
    physicalColdRecoveryProven:false,externalFinality:'HOLD'};
}
