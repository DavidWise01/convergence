// BRACE v75 real deployment admission inventory — absence of evidence remains HOLD.
// This is a read-only source policy gate, not independent verification of an outside custodian.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';

const fail=reason=>{throw new Error(`{{ why? [[ d i d (( u stop )) ]] }}: ${reason}`);};
const known='e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a';
const fields=['externalTrustAnchorFingerprint','externalWitnessEnrollmentReceipt',
 'originSignedChallengeReceipt','independentWitnessSignature',
 'offhostRetainedCheckpointReadback','durableExternalOneUseConsumption',
 'physicalColdRecoveryEvidence'];
function stable(v) {
 if(v===null||typeof v==='string'||typeof v==='boolean'||typeof v==='number')return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(stable).join(',')+']';
 if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
 fail('noncanonical inventory');
}
const path=resolve(process.argv[2]||'research/brace/brace_v75_external_inventory.json');
try{
 const inventory=JSON.parse(readFileSync(path,'utf8'));
 if(inventory.schema!=='BRACE-v75-external-witness-admission-inventory-v1'||
   inventory.sourceCheckpointSha256!==known||
   inventory.sourceCheckpointHighwaterRunId!==49122430094||
   inventory.externalFinality!=='HOLD')fail('invalid original checkpoint policy');
 const claims=fields.filter(k=>inventory[k]!==null);
 if(claims.length)fail('external evidence supplied but no independently authenticated admission workflow: '+claims.join(','));
 const receipt={schema:'BRACE-v75-read-only-admission-result-v1',
   sourceCheckpointSha256:known,sourceCheckpointHighwaterRunId:49122430094,
   missingExternalFields:fields,unverifiedExternalClaims:[],
   independentCustodianAdmitted:false,challengeConsumedExternally:false,
   physicalColdRecoveryProven:false,externalFinality:'HOLD'};
 console.log(JSON.stringify({...receipt,sourceInventorySha256:
  createHash('sha256').update(Buffer.from(stable(inventory))).digest('hex')}));
}catch(e){console.error(e.message);process.exitCode=1;}
