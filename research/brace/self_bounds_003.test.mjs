import test from 'node:test';
import assert from 'node:assert/strict';
import {genesis,advanceSphere} from './self_bounds_002.mjs';
import {advanceTemporal,verifyMixedChain,verifyTemporalReceipt,TemporalHold} from './self_bounds_003.mjs';
const addr=()=>({schema:'SELF-BOUND-001',
 cosmic:{galaxy:'Milky Way',universe:'observable',sun:'Sol',planet:'Earth',moon:'Luna'},
 sphere:0,calendar:{year:2026,day:13,month:12},
 clock:{hour:23,minute:59,second:59},angular:{degree:359,arcminute:59,arcsecond:59}});
const first=()=>genesis('self.root-0',addr());
const mutate=(op,change)=>{const a=first(),b=advanceTemporal(a,op,1),list=[a,b];change(list);assert.throws(()=>verifyMixedChain(list),/HOLD/);};
test('01 temporal second rollover advances Gregorian day',()=>{const x=advanceTemporal(first(),'SECOND',1);assert.deepEqual(x.address.clock,{hour:0,minute:0,second:0});assert.equal(x.address.calendar.day,14);});
test('02 reverse clock second borrows minute',()=>{const a=first();const x=advanceTemporal(advanceTemporal(a,'SECOND',1),'SECOND',-1);assert.deepEqual(x.address.clock,a.address.clock);});
test('03 angular arcsecond wraps from 359 degrees to 0',()=>{const x=advanceTemporal(first(),'ARCSECOND',1);assert.deepEqual(x.address.angular,{degree:0,arcminute:0,arcsecond:0});});
test('04 reverse angular arcsecond wraps back',()=>{const a=first();const x=advanceTemporal(advanceTemporal(a,'ARCSECOND',1),'ARCSECOND',-1);assert.deepEqual(x.address.angular,a.address.angular);});
test('05 end of month to next month',()=>{const a=addr();a.calendar={year:2026,day:31,month:12};const x=advanceTemporal(genesis('self.root-0',a),'DAY',1);assert.deepEqual(x.address.calendar,{year:2027,day:1,month:1});});
test('06 year reversal',()=>{const a=addr();a.calendar={year:2027,day:1,month:1};const x=advanceTemporal(genesis('self.root-0',a),'DAY',-1);assert.deepEqual(x.address.calendar,{year:2026,day:31,month:12});});
test('07 leap day 2024',()=>{const a=addr();a.calendar={year:2024,day:28,month:2};assert.equal(advanceTemporal(genesis('self.root-0',a),'DAY',1).address.calendar.day,29);});
test('08 non-leap February 28 rolls to March',()=>{const a=addr();a.calendar={year:2025,day:28,month:2};assert.deepEqual(advanceTemporal(genesis('self.root-0',a),'DAY',1).address.calendar,{year:2025,day:1,month:3});});
test('09 Gregorian year 9999 upper bound',()=>{const a=addr();a.calendar={year:9999,day:31,month:12};assert.throws(()=>advanceTemporal(genesis('self.root-0',a),'DAY',1));});
test('10 Gregorian year 1 lower bound',()=>{const a=addr();a.calendar={year:1,day:1,month:1};assert.throws(()=>advanceTemporal(genesis('self.root-0',a),'DAY',-1));});
test('11 second rollover at 9999 upper bound',()=>{const a=addr();a.calendar={year:9999,day:31,month:12};assert.throws(()=>advanceTemporal(genesis('self.root-0',a),'SECOND',1));});
test('12 nonunit temporal delta refused',()=>assert.throws(()=>advanceTemporal(first(),'DAY',2),TemporalHold));
test('13 unsupported operator refused',()=>assert.throws(()=>advanceTemporal(first(),'HOUR',1),TemporalHold));
test('14 sphere is inherited by clock change',()=>{const x=advanceTemporal(advanceSphere(first(),1),'SECOND',1);assert.equal(x.address.sphere,1);});
test('15 cosmic coordinates are inherited unchanged',()=>{const a=first(),b=advanceTemporal(a,'DAY',1);assert.deepEqual(a.address.cosmic,b.address.cosmic);});
test('16 entity ID persists through temporal receipts',()=>{const a=first(),b=advanceTemporal(a,'DAY',1),c=advanceTemporal(b,'ARCSECOND',-1);assert.equal(c.entityId,a.entityId);});
test('17 mixed sphere then clock then angle chain',()=>{const a=first(),b=advanceSphere(a,1),c=advanceTemporal(b,'SECOND',1),d=advanceTemporal(c,'ARCSECOND',1);assert.equal(verifyMixedChain([a,b,c,d]).highwaterOrdinal,3);});
test('18 returning to prior position preserves historical ordinal',()=>{const a=first(),b=advanceTemporal(a,'DAY',1),c=advanceTemporal(b,'DAY',-1);assert.deepEqual(a.address,c.address);assert.notEqual(a.receiptSha256,c.receiptSha256);});
test('19 duplicate receipt denied',()=>mutate('DAY',x=>x.push(x[1])));
test('20 substituted entity ID denied',()=>mutate('SECOND',x=>x[1].entityId='self.other'));
test('21 modified calendar denied',()=>mutate('DAY',x=>x[1].address={...x[1].address,calendar:{year:2022,day:1,month:1}}));
test('22 modified angle denied',()=>mutate('ARCSECOND',x=>x[1].address={...x[1].address,angular:{degree:1,arcminute:0,arcsecond:0}}));
test('23 forged receipt hash denied',()=>mutate('DAY',x=>x[1].receiptSha256='0'.repeat(64)));
test('24 wrong predecessor denied',()=>mutate('DAY',x=>x[1].priorReceiptSha256='f'.repeat(64)));
test('25 invalid date cannot enter history',()=>{const a=addr();a.calendar.day=32;assert.throws(()=>genesis('self.root-0',a));});
test('26 external finality stays HOLD',()=>{const a=first(),b=advanceTemporal(a,'SECOND',1);assert.equal(verifyMixedChain([a,b]).externalFinality,'HOLD');});
