// SELF-BOUND-002: inherit calendar, clock and angle across adjacent relative spheres.
// Immutable entity identity is distinct from mutable coordinate address.
import {validateSelfAddress,selfAddressKey} from './self_bounds_001.mjs';
import {createHash} from 'node:crypto';

export class SphereHold extends Error{
 constructor(reason){super('SELF_SPHERE_HOLD: '+reason);this.name='SphereHold';}
}
const stop=(reason)=>{throw new SphereHold(reason);};
export const hash=(s)=>createHash('sha256').update(s).digest('hex');
function canonical(v){
 if(v===null||typeof v==='boolean'||typeof v==='string')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';
 stop('noncanonical record');
}
const ident=x=>typeof x==='string'&&/^[a-z0-9][a-z0-9._-]{2,63}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const equal=(a,b)=>canonical(a)===canonical(b);
export function genesis(entityId,address){
 if(!ident(entityId))stop('invalid immutable entity identifier');
 const a=validateSelfAddress(address);
 const record={schema:'SELF-BOUND-002-RECEIPT',entityId,ordinal:0,
   priorReceiptSha256:null,operation:'GENESIS',step:0,
   beforeKey:null,afterKey:selfAddressKey(a),
   address:a,externalFinality:'HOLD'};
 return {...record,receiptSha256:hash(canonical(record))};
}
export function verifyReceipt(record){
 if(record?.schema!=='SELF-BOUND-002-RECEIPT'||!ident(record.entityId)||
  !Number.isSafeInteger(record.ordinal)||record.ordinal<0||
  record.externalFinality!=='HOLD'||!hex(record.receiptSha256))
  stop('invalid receipt envelope');
 const {receiptSha256,...body}=record;
 if(hash(canonical(body))!==receiptSha256)stop('receipt modified');
 const a=validateSelfAddress(record.address);
 if(record.afterKey!==selfAddressKey(a))stop('address key mismatch');
 if(record.ordinal===0){
  if(record.operation!=='GENESIS'||record.step!==0||
     record.priorReceiptSha256!==null||record.beforeKey!==null)stop('invalid genesis');
 }else{
  if(record.operation!=='ADJACENT_SPHERE'||![1,-1].includes(record.step)||
    !hex(record.priorReceiptSha256)||typeof record.beforeKey!=='string')
    stop('invalid successor receipt');
 }
 return true;
}
export function advanceSphere(prior,delta){
 verifyReceipt(prior);
 if(delta!==1&&delta!==-1)stop('only an adjacent sphere transition is allowed');
 const old=validateSelfAddress(prior.address);
 const next=old.sphere+delta;
 if(next< -5||next>5)stop('relative sphere range exceeded; no implicit wrap');
 const nextAddress=validateSelfAddress({...old,sphere:next});
 // Deep equality on inherited children makes the lineage invariant explicit.
 for(const key of ['cosmic','calendar','clock','angular'])
  if(!equal(old[key],nextAddress[key]))stop('inherited coordinate changed');
 const record={schema:'SELF-BOUND-002-RECEIPT',entityId:prior.entityId,
  ordinal:prior.ordinal+1,priorReceiptSha256:prior.receiptSha256,
  operation:'ADJACENT_SPHERE',step:delta,beforeKey:prior.afterKey,
  afterKey:selfAddressKey(nextAddress),address:nextAddress,externalFinality:'HOLD'};
 return {...record,receiptSha256:hash(canonical(record))};
}
export function verifyChain(chain){
 if(!Array.isArray(chain)||chain.length===0)stop('empty ledger');
 if(chain.length>100000)stop('chain too large');
 let previous=null;
 const used=new Set();
 for(const item of chain){
  verifyReceipt(item);
  if(used.has(item.receiptSha256))stop('duplicate receipt');
  used.add(item.receiptSha256);
  if(previous===null){
   if(item.ordinal!==0)stop('missing genesis');
  }else{
   if(item.ordinal!==previous.ordinal+1||item.entityId!==previous.entityId||
      item.priorReceiptSha256!==previous.receiptSha256||
      item.beforeKey!==previous.afterKey)stop('broken predecessor, ordinal or identity');
   const expected=advanceSphere(previous,item.step);
   if(!equal(expected,item))stop('noncanonical transition, branch substitution or inherited change');
  }
  previous=item;
 }
 return {status:'DETERMINISTIC_SPHERE_CHAIN_VERIFIED',
  entityId:previous.entityId,receipts:chain.length,
  highwaterOrdinal:previous.ordinal,highwaterSha256:previous.receiptSha256,
  finalSphere:previous.address.sphere,
  spatialIdentityPhysicallyProven:false,externalFinality:'HOLD'};
}
export function pathBetween(prior,target){
 verifyReceipt(prior);
 if(!Number.isSafeInteger(target)||target< -5||target>5)stop('target sphere outside bounds');
 let current=prior;const result=[];
 while(current.address.sphere!==target){
  current=advanceSphere(current,target>current.address.sphere?1:-1);
  result.push(current);
 }
 return result;
}
