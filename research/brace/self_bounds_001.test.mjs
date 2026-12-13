import test from 'node:test';
import assert from 'node:assert/strict';
import {BOUNDS,validateSelfAddress,selfAddressKey,boundedSpaceCount} from './self_bounds_001.mjs';
const base=()=>({schema:'SELF-BOUND-001',cosmic:{galaxy:'Milky Way',universe:'observable',sun:'Sol',planet:'Earth',moon:'Luna'},
  sphere:0,calendar:{year:2026,day:13,month:12},clock:{hour:10,minute:50,second:0},
  angular:{degree:45,arcminute:30,arcsecond:10}});
function denied(mutator){const a=base();mutator(a);assert.throws(()=>validateSelfAddress(a),/SELF_BOUND_HOLD/);}
test('01 five nested layers preserved',()=>{assert.equal(BOUNDS.levels.length,5);assert.deepEqual(BOUNDS.levels.map(x=>x.name),['cosmic','spheres','calendar','clock','angular']);});
test('02 deterministic stable bounded address',()=>{assert.equal(selfAddressKey(base()),selfAddressKey(base()));assert.equal(validateSelfAddress(base()).sphere,0);});
test('03 symbolic product is 1485',()=>assert.equal(boundedSpaceCount(),1485));
test('04 negative sphere endpoint accepted',()=>{const a=base();a.sphere=-5;assert.equal(validateSelfAddress(a).sphere,-5);});
test('05 positive sphere endpoint accepted',()=>{const a=base();a.sphere=5;assert.equal(validateSelfAddress(a).sphere,5);});
test('06 too negative sphere denied',()=>denied(a=>a.sphere=-6));
test('07 too positive sphere denied',()=>denied(a=>a.sphere=6));
test('08 fractional sphere denied',()=>denied(a=>a.sphere=0.5));
test('09 absent cosmic referent denied',()=>denied(a=>a.cosmic.moon=''));
test('10 calendar day overflow denied',()=>denied(a=>{a.calendar.month=2;a.calendar.day=30;}));
test('11 leap day 2024 accepted',()=>{const a=base();a.calendar.year=2024;a.calendar.month=2;a.calendar.day=29;assert.equal(validateSelfAddress(a).calendar.day,29);});
test('12 invalid 2025 leap day denied',()=>denied(a=>{a.calendar.year=2025;a.calendar.month=2;a.calendar.day=29;}));
test('13 24 hour overflow denied',()=>denied(a=>a.clock.hour=24));
test('14 seconds overflow denied',()=>denied(a=>a.clock.second=60));
test('15 angular degree overflow denied',()=>denied(a=>a.angular.degree=360));
test('16 arcminute overflow denied',()=>denied(a=>a.angular.arcminute=60));
test('17 arcsecond overflow denied',()=>denied(a=>a.angular.arcsecond=60));
test('18 unknown field denied',()=>denied(a=>a.untrusted=true));
test('19 coordinate changes key',()=>{const a=base(),b=base();b.angular.arcsecond++;assert.notEqual(selfAddressKey(a),selfAddressKey(b));});
