// SELF-BOUND-004: any-order typed coordinate transitions in one hash-linked history.
// Symbolic coordinates; no inferred time zone or physical frame.
import {createHash} from 'node:crypto';
import {validateSelfAddress,selfAddressKey} from './self_bounds_001.mjs';
import {genesis as originalGenesis,verifyReceipt as verifyV2} from './self_bounds_002.mjs';

export class Bound004Hold extends Error {
  constructor(reason){super('SELF_BOUND_004_HOLD: '+reason);this.name='Bound004Hold';}
}
const hold=x=>{throw new Bound004Hold(x);};
const hash=b=>createHash('sha256').update(b).digest('hex');
function canonical(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';
 hold('noncanonical input');
}
const isHash=s=>typeof s==='string'&&/^[0-9a-f]{64}$/.test(s);
const leap=y=>y%4===0&&(y%100!==0||y%400===0);
const monthDays=(y,m)=>[31,leap(y)?29:28,31,30,31,30,31,31,30,31,30,31][m-1];
const OPS=Object.freeze(['SPHERE','YEAR','MONTH','DAY','HOUR','MINUTE','SECOND','DEGREE','ARCMINUTE','ARCSECOND']);
export const OPERATORS=OPS;
export const genesis=originalGenesis;
function shiftDay(input,n){
 const {year,month,day}=input;
 let y=year,m=month,d=day+n;
 if(n===1&&d>monthDays(y,m)){d=1;m++;if(m>12){m=1;y++;}}
 if(n===-1&&d<1){m--;if(m<1){m=12;y--;}if(y>=1)d=monthDays(y,m);}
 if(y<1||y>9999)hold('Gregorian year boundary');
 return {year:y,day:d,month:m};
}
function changeDate(input,op,delta){
 if(op==='DAY')return shiftDay(input,delta);
 let y=input.year,m=input.month,d=input.day;
 if(op==='YEAR')y+=delta;
 if(op==='MONTH'){m+=delta;if(m>12){m=1;y++;}if(m<1){m=12;y--;}}
 if(y<1||y>9999)hold('Gregorian year boundary');
 if(d>monthDays(y,m))hold('invalid target day, no lossy calendar clipping');
 return {year:y,day:d,month:m};
}
function changeClock(a,op,delta){
 const factor=op==='HOUR'?3600:op==='MINUTE'?60:1;
 let count=a.clock.hour*3600+a.clock.minute*60+a.clock.second+delta*factor;
 let date=a.calendar;
 if(count>=86400){count-=86400;date=shiftDay(date,1);}
 if(count<0){count+=86400;date=shiftDay(date,-1);}
 return {...a,calendar:date,clock:{hour:Math.floor(count/3600),minute:Math.floor(count%3600/60),second:count%60}};
}
function changeAngle(a,op,delta){
 const factor=op==='DEGREE'?3600:op==='ARCMINUTE'?60:1;
 const current=a.angular.degree*3600+a.angular.arcminute*60+a.angular.arcsecond;
 const value=((current+delta*factor)%1296000+1296000)%1296000;
 return {...a,angular:{degree:Math.floor(value/3600),arcminute:Math.floor(value%3600/60),arcsecond:value%60}};
}
export function transition(address,operator,delta){
 const a=validateSelfAddress(address);
 if(!OPS.includes(operator)||![1,-1].includes(delta))hold('unsupported operator or delta');
 let result;
 if(operator==='SPHERE'){
  if(a.sphere+delta< -5||a.sphere+delta>5)hold('sphere endpoint, no wrap');
  result={...a,sphere:a.sphere+delta};
 }else if(['YEAR','MONTH','DAY'].includes(operator)){
  result={...a,calendar:changeDate(a.calendar,operator,delta)};
 }else if(['HOUR','MINUTE','SECOND'].includes(operator)){
  result=changeClock(a,operator,delta);
 }else result=changeAngle(a,operator,delta);
 return validateSelfAddress(result);
}
function verifyEnvelope(r){
 if(!r||r.schema!=='SELF-BOUND-004-RECEIPT'||r.externalFinality!=='HOLD'||
    typeof r.entityId!=='string'||!Number.isSafeInteger(r.ordinal)||r.ordinal<=0||
    !isHash(r.priorReceiptSha256)||!isHash(r.receiptSha256)||
    !OPS.includes(r.operator)||![1,-1].includes(r.delta)||
    typeof r.beforeKey!=='string')hold('bad successor envelope');
 const {receiptSha256,...body}=r;
 if(hash(canonical(body))!==receiptSha256)hold('mutated receipt digest');
 if(selfAddressKey(r.address)!==r.afterKey)hold('mutated successor address');
 return true;
}
export function apply(prior,operator,delta){
 if(prior?.schema==='SELF-BOUND-002-RECEIPT')verifyV2(prior);
 else verifyEnvelope(prior);
 const next=transition(prior.address,operator,delta);
 const body={schema:'SELF-BOUND-004-RECEIPT',entityId:prior.entityId,
   ordinal:prior.ordinal+1,priorReceiptSha256:prior.receiptSha256,
   beforeKey:prior.afterKey,afterKey:selfAddressKey(next),
   address:next,operator,delta,externalFinality:'HOLD'};
 return {...body,receiptSha256:hash(canonical(body))};
}
export function verifySequence(chain){
 if(!Array.isArray(chain)||chain.length<1||chain.length>100000)hold('invalid receipt population');
 const initial=chain[0];
 if(initial?.schema!=='SELF-BOUND-002-RECEIPT'||initial.ordinal!==0)hold('missing original genesis');
 verifyV2(initial);
 let prior=initial;
 const seen=new Set([initial.receiptSha256]);
 for(let index=1;index<chain.length;index++){
  const next=chain[index];
  verifyEnvelope(next);
  if(seen.has(next.receiptSha256))hold('replayed receipt hash');
  if(next.entityId!==prior.entityId||next.ordinal!==prior.ordinal+1||
    next.priorReceiptSha256!==prior.receiptSha256||
    next.beforeKey!==prior.afterKey)hold('broken identity or historical predecessor');
  const exact=apply(prior,next.operator,next.delta);
  if(canonical(exact)!==canonical(next))hold('noncanonical transition');
  seen.add(next.receiptSha256);
  prior=next;
 }
 return {status:'UNIFIED_TRANSITION_CHAIN_VERIFIED',entityId:prior.entityId,
  totalReceipts:chain.length,highwaterOrdinal:prior.ordinal,
  highwaterSha256:prior.receiptSha256,finalAddress:prior.address,
  physicalCorrespondenceVerified:false,externalFinality:'HOLD'};
}
export function compose(prior,steps){
 if(!Array.isArray(steps)||steps.length>10000)hold('invalid composition');
 const receipts=[];
 let current=prior;
 for(const step of steps){
  if(!step||Object.keys(step).sort().join(',')!=='delta,operator')hold('unexpected operation payload');
  current=apply(current,step.operator,step.delta);
  receipts.push(current);
 }
 return receipts;
}
