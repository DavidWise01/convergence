// SELF-BOUND-003: deterministic temporal and angular operators, no implicit time zone.
import {validateSelfAddress,selfAddressKey} from './self_bounds_001.mjs';
import {verifyReceipt as verifySphereReceipt,advanceSphere} from './self_bounds_002.mjs';
import {createHash} from 'node:crypto';
export class TemporalHold extends Error{
  constructor(reason){super('SELF_TEMPORAL_HOLD: '+reason);this.name='TemporalHold';}
}
const stop=s=>{throw new TemporalHold(s)};
const sha=s=>createHash('sha256').update(s).digest('hex');
function stable(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(stable).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
 stop('noncanonical input');
}
const hex=s=>typeof s==='string'&&/^[0-9a-f]{64}$/.test(s);
const leap=y=>(y%4===0&&(y%100!==0||y%400===0));
const monthLength=(y,m)=>[31,leap(y)?29:28,31,30,31,30,31,31,30,31,30,31][m-1];
function addDay({year,month,day},direction){
 let y=year,m=month,d=day+direction;
 if(direction===1&&d>monthLength(y,m)){d=1;m++;if(m===13){m=1;y++;}}
 if(direction===-1&&d===0){m--;if(m===0){m=12;y--;}if(y<1)stop('calendar underflow');d=monthLength(y,m);}
 if(y>9999)stop('calendar overflow');
 return {year:y,day:d,month:m};
}
function dayTimeSecond(a,delta){
 let {hour,minute,second}=a.clock;
 let t=hour*3600+minute*60+second+delta;
 let calendar=a.calendar;
 if(t>=86400){t-=86400;calendar=addDay(calendar,1);}
 if(t<0){t+=86400;calendar=addDay(calendar,-1);}
 return {...a,calendar,clock:{hour:Math.floor(t/3600),minute:Math.floor(t%3600/60),second:t%60}};
}
function angleSecond(a,delta){
 const {degree,arcminute,arcsecond}=a.angular;
 const total=((degree*3600+arcminute*60+arcsecond+delta)%1296000+1296000)%1296000;
 return {...a,angular:{degree:Math.floor(total/3600),arcminute:Math.floor(total%3600/60),arcsecond:total%60}};
}
export const OPERATORS=Object.freeze(['DAY','SECOND','ARCSECOND']);
function expected(address,operator,delta){
 const a=validateSelfAddress(address);
 if(!OPERATORS.includes(operator)||![1,-1].includes(delta))stop('unsupported operator or jump');
 let next;
 if(operator==='DAY')next={...a,calendar:addDay(a.calendar,delta)};
 if(operator==='SECOND')next=dayTimeSecond(a,delta);
 if(operator==='ARCSECOND')next=angleSecond(a,delta);
 return validateSelfAddress(next);
}
export function verifyTemporalReceipt(r){
 if(!r||r.schema!=='SELF-BOUND-003-RECEIPT'||r.externalFinality!=='HOLD'||
  !Number.isSafeInteger(r.ordinal)||r.ordinal<1||!hex(r.priorReceiptSha256)||
  !hex(r.receiptSha256)||typeof r.beforeKey!=='string'||typeof r.entityId!=='string')
   stop('invalid temporal receipt envelope');
 const {receiptSha256,...body}=r;
 if(sha(stable(body))!==receiptSha256)stop('tampered temporal receipt');
 if(r.afterKey!==selfAddressKey(r.address)||!OPERATORS.includes(r.operator)||![1,-1].includes(r.delta))
  stop('invalid receipt address or operator');
 return true;
}
function verifyPrior(p){
 if(p?.schema==='SELF-BOUND-002-RECEIPT')verifySphereReceipt(p);
 else verifyTemporalReceipt(p);
}
export function advanceTemporal(prior,operator,delta){
 verifyPrior(prior);
 const current=validateSelfAddress(prior.address);
 const next=expected(current,operator,delta);
 if(current.sphere!==next.sphere||stable(current.cosmic)!==stable(next.cosmic))
  stop('time/angle transition changed cosmic identity or sphere');
 const record={schema:'SELF-BOUND-003-RECEIPT',entityId:prior.entityId,
  ordinal:prior.ordinal+1,priorReceiptSha256:prior.receiptSha256,
  operator,delta,beforeKey:prior.afterKey,afterKey:selfAddressKey(next),
  address:next,externalFinality:'HOLD'};
 return {...record,receiptSha256:sha(stable(record))};
}
export function verifyMixedChain(chain){
 if(!Array.isArray(chain)||chain.length===0||chain.length>100000)stop('invalid chain length');
 if(chain[0]?.schema!=='SELF-BOUND-002-RECEIPT'||chain[0].ordinal!==0)
  stop('missing sphere genesis');
 let previous=null;
 const receipts=new Set();
 for(const r of chain){
  verifyPrior(r);
  if(receipts.has(r.receiptSha256))stop('duplicate receipt');
  receipts.add(r.receiptSha256);
  if(previous!==null){
   if(r.entityId!==previous.entityId||r.ordinal!==previous.ordinal+1||
     r.priorReceiptSha256!==previous.receiptSha256||r.beforeKey!==previous.afterKey)
    stop('history, entity identity or predecessor mismatch');
   let intended;
   if(r.schema==='SELF-BOUND-003-RECEIPT')intended=advanceTemporal(previous,r.operator,r.delta);
   else if(r.schema==='SELF-BOUND-002-RECEIPT')intended=advanceSphere(previous,r.step);
   if(stable(intended)!==stable(r))stop('historical transition inconsistency');
  }else verifySphereReceipt(r);
  previous=r;
 }
 return {status:'SELF_MIXED_TRANSITION_CHAIN_PASS',entityId:previous.entityId,
  highwaterOrdinal:previous.ordinal,highwaterSha256:previous.receiptSha256,
  finalKey:previous.afterKey,externalFinality:'HOLD',physicalTimeFrameCalibrated:false};
}
