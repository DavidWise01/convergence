// BRACE v79 — append-only local ceremony succession; no physical-recovery promotion.
import {createHash, createPublicKey, verify as edVerify} from 'node:crypto';
import {openSync,writeSync,fsyncSync,closeSync,readFileSync,mkdirSync,realpathSync} from 'node:fs';
import {resolve,join} from 'node:path';
export class CeremonyHold extends Error {
 constructor(s){super('BRACE v79 HOLD: '+s);this.name='CeremonyHold';}
}
const stop=s=>{throw new CeremonyHold(s);};
export const sha=b=>createHash('sha256').update(b).digest('hex');
export function stable(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(stable).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
 stop('noncanonical ceremony');
}
const hex=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const id=x=>typeof x==='string'&&/^[a-z0-9][a-z0-9._-]{2,63}$/.test(x);
function check(cond,reason){if(!cond)stop(reason);}
function witnessKey(pem){
 let k;try{k=createPublicKey(pem);}catch{stop('invalid signing key');}
 check(k.asymmetricKeyType==='ed25519','non-Ed25519 witness');
 return k;
}
export function verifyCeremony({certificate,witnessKeyPem,challenge,pre,post,retainedBytes,previous}){
 check(certificate?.schema==='BRACE-v79-ceremony-v1','wrong ceremony schema');
 check(certificate.externalFinality==='HOLD'&&certificate.powerLossIndependentlyWitnessed===false,
   'unsupported physical-finality claim');
 const k=witnessKey(witnessKeyPem),fingerprint=sha(k.export({type:'spki',format:'der'}));
 check(fingerprint===certificate.witnessFingerprint,'witness key pin mismatch');
 check(id(certificate.ceremonyId)&&id(certificate.witnessId)&&id(certificate.challengeId),'invalid identities');
 check(hex(certificate.checkpointSha256)&&hex(certificate.retainedBytesSha256),'invalid checkpoint hashes');
 check(Buffer.isBuffer(retainedBytes)&&retainedBytes.length>0&&retainedBytes.length<=1048576&&
  sha(retainedBytes)===certificate.retainedBytesSha256,'retained bytes mismatch');
 check(challenge?.schema==='BRACE-v79-challenge-v1'&&challenge.challengeId===certificate.challengeId&&
  challenge.checkpointSha256===certificate.checkpointSha256&&challenge.witnessId===certificate.witnessId,
  'challenge substitution');
 check(Number.isSafeInteger(challenge.issuedAtMs)&&Number.isSafeInteger(challenge.expiresAtMs)&&
  challenge.expiresAtMs>challenge.issuedAtMs&&challenge.expiresAtMs-challenge.issuedAtMs<=300000,
  'invalid challenge lifetime');
 function verifyRecord(record,schema){
  check(record?.schema===schema&&record.witnessId===certificate.witnessId&&
   record.challengeId===certificate.challengeId&&
   record.checkpointSha256===certificate.checkpointSha256&&
   record.retainedBytesSha256===certificate.retainedBytesSha256,'ceremony transcript substitution');
  check(typeof record.signatureHex==='string'&&/^[0-9a-f]{128}$/.test(record.signatureHex),'invalid signature encoding');
  const {signatureHex,...unsigned}=record;
  check(edVerify(null,Buffer.from(stable(unsigned)),k,Buffer.from(signatureHex,'hex')),'invalid witness signature');
  return unsigned;
 }
 const before=verifyRecord(pre,'BRACE-v79-pre-v1');
 const after=verifyRecord(post,'BRACE-v79-post-v1');
 check(id(before.bootId)&&id(after.bootId)&&before.bootId!==after.bootId,'boot identifier replay');
 check(Number.isSafeInteger(before.observedAtMs)&&Number.isSafeInteger(after.observedAtMs)&&
  before.observedAtMs<after.observedAtMs&&
  before.observedAtMs>=challenge.issuedAtMs&&after.observedAtMs<challenge.expiresAtMs,'nonmonotone boot timing');
 check(after.preRecordSha256===sha(Buffer.from(stable(before))),'original predecessor record substitution');
 check(Number.isSafeInteger(certificate.ordinal)&&certificate.ordinal>0,'invalid ceremony ordinal');
 const predecessor=previous===null?null:previous.ceremonySha256;
 if(previous!==null){
  check(previous?.schema==='BRACE-v79-candidate-receipt-v1'&&
   hex(previous.ceremonySha256)&&previous.ordinal===certificate.ordinal-1&&
   previous.checkpointSha256===certificate.checkpointSha256,'missing retained succession highwater');
  check(previous.ceremonyId!==certificate.ceremonyId&&
   previous.challengeId!==certificate.challengeId,'replayed predecessor ceremony or challenge');
 }else check(certificate.ordinal===1,'non-genesis ceremony missing predecessor');
 check(certificate.predecessorSha256===predecessor,'fork or backward predecessor');
 const core={schema:'BRACE-v79-candidate-receipt-v1',ordinal:certificate.ordinal,
  ceremonyId:certificate.ceremonyId,challengeId:certificate.challengeId,
  checkpointSha256:certificate.checkpointSha256,
  preRecordSha256:sha(Buffer.from(stable(before))),postRecordSha256:sha(Buffer.from(stable(after))),
  predecessorSha256:predecessor,verifiedSignature:true,
  independentCustodyVerified:false,powerLossIndependentlyWitnessed:false,
  offhostHighwaterReadbackVerified:false,externalFinality:'HOLD'};
 return {...core,ceremonySha256:sha(Buffer.from(stable(core)))};
}
export function writeLocalOnce(directory,receipt){
 check(receipt?.schema==='BRACE-v79-candidate-receipt-v1'&&
  receipt.externalFinality==='HOLD'&&hex(receipt.ceremonySha256),'invalid local candidate');
 const {ceremonySha256,...body}=receipt;
 check(sha(Buffer.from(stable(body)))===ceremonySha256,'candidate receipt hash mismatch');
 const folder=resolve(directory);mkdirSync(folder,{recursive:true,mode:0o700});
 check(realpathSync(folder)===folder,'symlinked output directory');
 const path=join(folder,receipt.ordinal.toString().padStart(10,'0')+'-'+receipt.ceremonySha256+'.json');
 const bytes=Buffer.from(stable(receipt)+'\n');
 let fd;try{fd=openSync(path,'wx',0o600);}catch(e){if(e?.code==='EEXIST')stop('one-use receipt replay');throw e;}
 try{let n=0;while(n<bytes.length)n+=writeSync(fd,bytes,n,bytes.length-n);fsyncSync(fd);}finally{closeSync(fd);}
 const d=openSync(folder,'r');try{fsyncSync(d);}finally{closeSync(d);}
 check(readFileSync(path).equals(bytes),'local receipt readback altered');
 return {status:'LOCAL_CEREMONY_RECEIPT_WRITTEN_EXTERNAL_HOLD',sha256:sha(bytes),
  localOnly:true,physicalRecoveryVerified:false,externalFinality:'HOLD'};
}
export function evaluateActualInventory(inventory){
 check(inventory?.schema==='BRACE-v75-external-witness-admission-inventory-v1'&&
  inventory.sourceCheckpointSha256==='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a'&&
  inventory.externalFinality==='HOLD','wrong existing source inventory');
 const fields=['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt','originSignedChallengeReceipt',
  'independentWitnessSignature','offhostRetainedCheckpointReadback','durableExternalOneUseConsumption',
  'physicalColdRecoveryEvidence'];
 check(fields.every(k=>inventory[k]===null),'unvetted external evidence cannot be admitted');
 return {status:'BRACE_V79_EXTERNAL_CEREMONY_EVIDENCE_ABSENT',missing:fields,
  independentWitnessAdmitted:false,physicalColdRecoveryVerified:false,externalFinality:'HOLD'};
}
