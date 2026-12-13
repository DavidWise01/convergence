import test from 'node:test';
import assert from 'node:assert/strict';
import {genesis,apply,compose,transition,verifySequence,OPERATORS,Bound004Hold} from './self_bounds_004.mjs';
const address=()=>({schema:'SELF-BOUND-001',
 cosmic:{galaxy:'Milky Way',universe:'observable',sun:'Sol',planet:'Earth',moon:'Luna'},
 sphere:0,calendar:{year:2026,day:13,month:12},clock:{hour:23,minute:59,second:59},
 angular:{degree:359,arcminute:59,arcsecond:59}});
const beginning=()=>genesis('self.root-0',address());
const held=fn=>assert.throws(fn,/HOLD|BOUND/);
test('01 all ten operators supported',()=>assert.equal(OPERATORS.length,10));
test('02 genesis preserved under unified engine',()=>assert.equal(verifySequence([beginning()]).highwaterOrdinal,0));
for(const operator of OPERATORS){
 test('03-12 forward and backward '+operator,()=>{
  const first=beginning();
  const a=apply(first,operator,1);
  const b=apply(a,operator,-1);
  assert.deepEqual(b.address,first.address);
  const result=verifySequence([first,a,b]);
  assert.equal(result.totalReceipts,3);
  assert.equal(result.externalFinality,'HOLD');
 });
}
test('13 arbitrary order of sphere second and angle',()=>{
 const first=beginning(),operations=[{operator:'SPHERE',delta:1},{operator:'SECOND',delta:1},
  {operator:'ARCSECOND',delta:1},{operator:'DAY',delta:-1},{operator:'SPHERE',delta:-1}];
 const history=compose(first,operations);
 const q=verifySequence([first,...history]);
 assert.equal(q.finalAddress.sphere,0);
 assert.equal(q.highwaterOrdinal,operations.length);
});
test('14 changing order changes history hash even with same final state',()=>{
 const first=beginning(),a=compose(first,[{operator:'SPHERE',delta:1},{operator:'DAY',delta:1}]);
 const b=compose(first,[{operator:'DAY',delta:1},{operator:'SPHERE',delta:1}]);
 assert.deepEqual(a.at(-1).address,b.at(-1).address);
 assert.notEqual(a.at(-1).receiptSha256,b.at(-1).receiptSha256);
});
test('15 Gregorian leap year preserved',()=>{
 const a=address();a.calendar={year:2024,day:28,month:2};
 assert.equal(transition(a,'DAY',1).calendar.day,29);
});
test('16 nonleap February rollover',()=>{
 const a=address();a.calendar={year:2025,day:28,month:2};
 assert.deepEqual(transition(a,'DAY',1).calendar,{year:2025,day:1,month:3});
});
test('17 midnight carries Gregorian year',()=>{
 const a=address();a.calendar={year:2026,day:31,month:12};
 assert.deepEqual(transition(a,'SECOND',1).calendar,{year:2027,day:1,month:1});
});
test('18 angular wrap',()=>{
 assert.deepEqual(transition(address(),'ARCSECOND',1).angular,{degree:0,arcminute:0,arcsecond:0});
});
test('19 month move cannot clip day 31',()=>{
 const a=address();a.calendar={year:2026,day:31,month:1};
 held(()=>transition(a,'MONTH',1));
});
test('20 year move cannot clip leap day',()=>{
 const a=address();a.calendar={year:2024,day:29,month:2};
 held(()=>transition(a,'YEAR',1));
});
test('21 Gregorian year lower boundary',()=>{
 const a=address();a.calendar={year:1,day:1,month:1};
 held(()=>transition(a,'DAY',-1));
});
test('22 Gregorian year upper boundary',()=>{
 const a=address();a.calendar={year:9999,day:31,month:12};
 held(()=>transition(a,'DAY',1));
});
test('23 sphere stops at upper endpoint',()=>{
 let r=beginning();for(let i=0;i<5;i++)r=apply(r,'SPHERE',1);
 held(()=>apply(r,'SPHERE',1));
});
test('24 sphere stops at lower endpoint',()=>{
 let r=beginning();for(let i=0;i<5;i++)r=apply(r,'SPHERE',-1);
 held(()=>apply(r,'SPHERE',-1));
});
test('25 unsupported operator rejected',()=>held(()=>apply(beginning(),'SOMETHING',1)));
test('26 nonunit delta rejected',()=>held(()=>apply(beginning(),'SECOND',10)));
test('27 forged receipt digest denied',()=>{
 const g=beginning(),b=apply(g,'DAY',1);b.receiptSha256='f'.repeat(64);
 held(()=>verifySequence([g,b]));
});
test('28 changed prior hash denied',()=>{
 const g=beginning(),b=apply(g,'DAY',1);b.priorReceiptSha256='f'.repeat(64);
 held(()=>verifySequence([g,b]));
});
test('29 changed entity identity denied',()=>{
 const g=beginning(),b=apply(g,'DAY',1);b.entityId='self.other';
 held(()=>verifySequence([g,b]));
});
test('30 duplicate receipt replay denied',()=>{
 const g=beginning(),b=apply(g,'DAY',1);held(()=>verifySequence([g,b,b]));
});
test('31 no genesis denied',()=>{
 const g=beginning(),b=apply(g,'DAY',1);held(()=>verifySequence([b]));
});
test('32 immutable cosmic referents and identity',()=>{
 const g=beginning(),steps=compose(g,[{operator:'SECOND',delta:1},{operator:'SPHERE',delta:1},
 {operator:'MONTH',delta:1},{operator:'ARCMINUTE',delta:-1}]);
 assert.deepEqual(steps.at(-1).address.cosmic,g.address.cosmic);
 assert.equal(steps.at(-1).entityId,g.entityId);
});
test('33 mutation of inherited address rejected',()=>{
 const g=beginning(),b=apply(g,'SECOND',1);
 b.address={...b.address,cosmic:{...b.address.cosmic,moon:'Other'}};
 held(()=>verifySequence([g,b]));
});
test('34 unknown payload field rejected',()=>{
 const g=beginning();held(()=>compose(g,[{operator:'DAY',delta:1,unknown:'unsafe'}]));
});
test('35 one-unit reverse angle wraps',()=>{
 const a=address();a.angular={degree:0,arcminute:0,arcsecond:0};
 assert.deepEqual(transition(a,'ARCSECOND',-1).angular,{degree:359,arcminute:59,arcsecond:59});
});
test('36 arbitrary order is reproducible',()=>{
 const ops=[{operator:'SPHERE',delta:1},{operator:'HOUR',delta:1},{operator:'DEGREE',delta:-1}];
 const a=compose(beginning(),ops),b=compose(beginning(),ops);
 assert.equal(a.at(-1).receiptSha256,b.at(-1).receiptSha256);
});
