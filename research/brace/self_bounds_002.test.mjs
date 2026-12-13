import test from 'node:test';
import assert from 'node:assert/strict';
import {genesis,advanceSphere,verifyReceipt,verifyChain,pathBetween,SphereHold} from './self_bounds_002.mjs';
const address=()=>({schema:'SELF-BOUND-001',
 cosmic:{galaxy:'Milky Way',universe:'observable',sun:'Sol',planet:'Earth',moon:'Luna'},
 sphere:0,calendar:{year:2026,day:13,month:12},
 clock:{hour:10,minute:50,second:0},angular:{degree:45,arcminute:30,arcsecond:10}});
const genesisReceipt=()=>genesis('self.root-0',address());
function denied(mutate){
 const start=genesisReceipt();
 const chain=[start,advanceSphere(start,1)];
 mutate(chain);
 assert.throws(()=>verifyChain(chain),/SELF_SPHERE_HOLD|SELF_BOUND_HOLD/);
}
test('01 genesis exact stable identity',()=>{const r=genesisReceipt();assert.equal(r.ordinal,0);assert.equal(r.entityId,'self.root-0');assert.equal(verifyReceipt(r),true);});
test('02 forward adjacent sphere',()=>{const r=advanceSphere(genesisReceipt(),1);assert.equal(r.address.sphere,1);});
test('03 backward adjacent sphere',()=>{const r=advanceSphere(genesisReceipt(),-1);assert.equal(r.address.sphere,-1);});
test('04 inherited cosmic/calendar/clock/angular unchanged',()=>{const start=genesisReceipt(),next=advanceSphere(start,1);for(const k of ['cosmic','calendar','clock','angular'])assert.deepEqual(next.address[k],start.address[k]);});
test('05 immutable entity ID through transitions',()=>{const start=genesisReceipt(),a=advanceSphere(start,1),b=advanceSphere(a,-1);assert.equal(start.entityId,b.entityId);});
test('06 zero step denied',()=>assert.throws(()=>advanceSphere(genesisReceipt(),0),SphereHold));
test('07 multi sphere skip denied',()=>assert.throws(()=>advanceSphere(genesisReceipt(),2),SphereHold));
test('08 out of upper bound denied',()=>{const start=genesisReceipt();const chain=pathBetween(start,5);assert.throws(()=>advanceSphere(chain.at(-1),1),SphereHold);});
test('09 out of lower bound denied',()=>{const chain=pathBetween(genesisReceipt(),-5);assert.throws(()=>advanceSphere(chain.at(-1),-1),SphereHold);});
test('10 target out of bounds denied',()=>assert.throws(()=>pathBetween(genesisReceipt(),6),SphereHold));
test('11 all eleven sphere slots reachable',()=>{const chain=pathBetween(genesisReceipt(),-5);assert.equal(chain.length,5);const second=pathBetween(chain.at(-1),5);assert.equal(second.length,10);});
test('12 a valid chain accepts signed direction history',()=>{const g=genesisReceipt();const a=advanceSphere(g,1),b=advanceSphere(a,-1);const v=verifyChain([g,a,b]);assert.equal(v.receipts,3);assert.equal(v.finalSphere,0);assert.equal(v.externalFinality,'HOLD');});
test('13 replayed receipt rejected',()=>denied(chain=>chain.push(chain[1])));
test('14 changed entity ID rejected',()=>denied(chain=>chain[1].entityId='self.other'));
test('15 changed prior digest rejected',()=>denied(chain=>chain[1].priorReceiptSha256='f'.repeat(64)));
test('16 changed calendar denied',()=>denied(chain=>chain[1].address={...chain[1].address,calendar:{...chain[1].address.calendar,day:14}}));
test('17 changed clock denied',()=>denied(chain=>chain[1].address={...chain[1].address,clock:{...chain[1].address.clock,second:1}}));
test('18 changed angle denied',()=>denied(chain=>chain[1].address={...chain[1].address,angular:{...chain[1].address.angular,degree:46}}));
test('19 altered cosmic label denied',()=>denied(chain=>chain[1].address={...chain[1].address,cosmic:{...chain[1].address.cosmic,planet:'Mars'}}));
test('20 overwritten sphere denied',()=>denied(chain=>chain[1].address={...chain[1].address,sphere:2}));
test('21 noncanonical step denied',()=>denied(chain=>chain[1].step=-1));
test('22 ordinal skip denied',()=>denied(chain=>chain[1].ordinal=4));
test('23 forged receipt digest denied',()=>denied(chain=>chain[1].receiptSha256='0'.repeat(64)));
test('24 missing genesis denied',()=>{const g=genesisReceipt();assert.throws(()=>verifyChain([advanceSphere(g,1)]),SphereHold);});
test('25 empty chain denied',()=>assert.throws(()=>verifyChain([]),SphereHold));
test('26 no physical claim from software receipts',()=>{const r=verifyChain([genesisReceipt()]);assert.equal(r.spatialIdentityPhysicallyProven,false);});
