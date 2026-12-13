// BRACE v77 — offline evidence intake, observation-only.
// Does not independently establish external identity, storage, or cold recovery.
import {createHash, createPublicKey, verify as edVerify} from 'node:crypto';
import {readFileSync, realpathSync, lstatSync, statSync} from 'node:fs';
import {resolve, relative, isAbsolute} from 'node:path';

export class IntakeHold extends Error {
 constructor(message){super('BRACE v77 HOLD: '+message);this.name='IntakeHold';}
}
const hold=reason=>{throw new IntakeHold(reason);};
const sha=data=>createHash('sha256').update(data).digest('hex');
const hex=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
function stable(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(stable).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
 return hold('noncanonical evidence');
}
function exactKeys(value,keys){
 if(!value||typeof value!=='object'||Array.isArray(value)||Object.getPrototypeOf(value)!==Object.prototype||
  Object.keys(value).sort().join('|')!==[...keys].sort().join('|'))hold('unexpected evidence schema fields');
}
const isId=s=>typeof s==='string'&&/^[a-z0-9][a-z0-9._-]{2,63}$/.test(s);
function spki(pem){
 try{
  const key=createPublicKey(pem);
  if(key.asymmetricKeyType!=='ed25519')hold('wrong external key type');
  return {key,fp:sha(key.export({type:'spki',format:'der'}))};
 }catch(err){if(err instanceof IntakeHold)throw err;hold('unparseable external key');}
}
function verifySignature(key,data,sig){
 if(typeof sig!=='string'||!/^[0-9a-f]{128}$/.test(sig))hold('signature encoding invalid');
 if(!edVerify(null,Buffer.from(stable(data)),key,Buffer.from(sig,'hex')))hold('invalid external signature');
}
export function screenDossier({anchor,retainedBytes,recovery,nowMs}){
 exactKeys(anchor,['schema','witnessId','publicKeyPem','pinnedSpkiSha256','pinProvenance','checkpointSha256']);
 if(anchor.schema!=='BRACE-v77-trust-anchor-v1'||!isId(anchor.witnessId)||
  !hex(anchor.pinnedSpkiSha256)||!hex(anchor.checkpointSha256))hold('invalid anchor');
 const {key,fp}=spki(anchor.publicKeyPem);
 if(fp!==anchor.pinnedSpkiSha256)hold('anchor fingerprint mismatch');
 if(anchor.pinProvenance!=='OPERATOR_OUT_OF_BAND_UNVERIFIED')hold('unqualified trust provenance claim');
 if(!Buffer.isBuffer(retainedBytes)||retainedBytes.length===0||retainedBytes.length>1048576)hold('invalid retained bytes');
 exactKeys(recovery,['schema','witnessId','checkpointSha256','retainedBytesSha256','challengeId','issuedAtMs','expiresAtMs','signatureHex']);
 if(recovery.schema!=='BRACE-v77-recovery-ack-v1'||recovery.witnessId!==anchor.witnessId||
  recovery.checkpointSha256!==anchor.checkpointSha256||
  recovery.retainedBytesSha256!==sha(retainedBytes)||!isId(recovery.challengeId)||
  !Number.isSafeInteger(recovery.issuedAtMs)||!Number.isSafeInteger(recovery.expiresAtMs)||
  recovery.expiresAtMs<=recovery.issuedAtMs||recovery.expiresAtMs-recovery.issuedAtMs>300000||
  !Number.isSafeInteger(nowMs)||nowMs<recovery.issuedAtMs||nowMs>=recovery.expiresAtMs)
  hold('checkpoint, challenge time, or retained byte mismatch');
 const {signatureHex,...message}=recovery;
 verifySignature(key,message,signatureHex);
 return {schema:'BRACE-v77-offline-screen-v1',status:'CRYPTOGRAPHIC_EVIDENCE_SCREENED_EXTERNAL_ADMISSION_HOLD',
  witnessId:anchor.witnessId,checkpointSha256:anchor.checkpointSha256,
  retainedBytesSha256:sha(retainedBytes),challengeId:recovery.challengeId,
  dossierDigestSha256:sha(stable({anchorFingerprint:fp,recovery})),
  sourceIndependentOfGitHubVerified:false,outOfBandKeyControlVerified:false,
  retainedCheckpointIndependentlyReadBack:false,oneUseConsumptionProven:false,
  physicalColdRecoveryProven:false,externalFinality:'HOLD'};
}
export function readOutsideRepository(root,input,maxBytes=1048576){
 if(typeof input!=='string'||!isAbsolute(input))hold('absolute external path required');
 const repo=realpathSync(resolve(root)),path=resolve(input);
 let info;
 try{info=lstatSync(path);}catch{hold('evidence file not found');}
 if(!info.isFile()||info.isSymbolicLink())hold('symlink or non-file evidence');
 const real=realpathSync(path),rel=relative(repo,real);
 if(rel===''||(!rel.startsWith('..')&&!isAbsolute(rel)))hold('evidence not outside repository');
 if(statSync(real).size>maxBytes||statSync(real).size===0)hold('invalid evidence file size');
 return readFileSync(real);
}
export function absentInventory(inventory){
 const expected='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a';
 if(inventory?.schema!=='BRACE-v75-external-witness-admission-inventory-v1'||
    inventory.sourceCheckpointSha256!==expected||inventory.externalFinality!=='HOLD')
  hold('unqualified original');
 const fields=['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt',
  'originSignedChallengeReceipt','independentWitnessSignature','offhostRetainedCheckpointReadback',
  'durableExternalOneUseConsumption','physicalColdRecoveryEvidence'];
 if(fields.some(k=>inventory[k]!==null))hold('unverified external claims present');
 return {status:'NO_INDEPENDENT_EVIDENCE_SCREENABLE',missing:fields,
  independentWitnessAdmitted:false,physicalColdRecoveryProven:false,externalFinality:'HOLD'};
}
export const canonicalEvidence=stable;
