import test from 'node:test';
import assert from 'node:assert/strict';
import {project,unproject,forwardFrame,inverseFrame,checkProjection,measurementReceipt,FrameHold} from './self_bounds_005.mjs';
import {genesis,apply} from './self_bounds_004.mjs';
const base=()=>({schema:'SELF-BOUND-001',cosmic:{galaxy:'Milky Way',universe:'observable',sun:'Sol',planet:'Earth',moon:'Luna'},
 sphere:0,calendar:{year:2026,day:13,month:12},clock:{hour:10,minute:50,second:0},
 angular:{degree:45,arcminute:30,arcsecond:10}});
const frame=(name,origin=[0,0,0],rotationDeg=[0,0,0])=>({name,origin,rotationDeg});
const setting=()=>({parentFrame:frame('parent.frame',[12,-4,8],[32,-21,7]),
 childFrame:frame('child.frame',[-3,6,2],[-17,16,44]),baseRadius:100,radialStep:5,latitudeArcseconds:20*3600});
function denied(f){assert.throws(f,/SELF_FRAME_HOLD/);}
function near(a,b,eps=1e-7){assert.ok(Math.abs(a-b)<eps,`expected ${a} ≈ ${b}`);}
test('01 sphere zero projection roundtrip',()=>{
 const a=base(),p=setting(),r=project(a,p);
 assert.equal(r.sphere,0);assert.deepEqual(unproject(r.world,p,a),a);
});
test('02 upper endpoint sphere +5 roundtrip',()=>{const a=base();a.sphere=5;assert.equal(unproject(project(a,setting()).world,setting(),a).sphere,5);});
test('03 lower endpoint sphere -5 roundtrip',()=>{const a=base();a.sphere=-5;assert.equal(unproject(project(a,setting()).world,setting(),a).sphere,-5);});
test('04 every sphere maps to unique positive radius',()=>{const p=setting();const radii=[];for(let i=-5;i<=5;i++){const a=base();a.sphere=i;radii.push(project(a,p).radius);}assert.equal(new Set(radii).size,11);assert.ok(radii.every(x=>x>0));});
test('05 azimuth zero roundtrip',()=>{const a=base();a.angular={degree:0,arcminute:0,arcsecond:0};assert.deepEqual(unproject(project(a,setting()).world,setting(),a).angular,a.angular);});
test('06 azimuth almost 360 roundtrip',()=>{const a=base();a.angular={degree:359,arcminute:59,arcsecond:59};assert.deepEqual(unproject(project(a,setting()).world,setting(),a).angular,a.angular);});
test('07 independent parent frame direct inversion',()=>{const f=frame('parent.frame',[2,3,4],[45,15,-25]),v=[7,-2,8];const p=forwardFrame(f,v),r=inverseFrame(f,p);r.forEach((x,i)=>near(x,v[i]));});
test('08 world and inverse exactly quantize address',()=>{const a=base(),p=setting();assert.deepEqual(unproject(project(a,p).world,p,a),a);});
test('09 varying frame rotation remains invertible',()=>{for(const d of [-180,-90,0,90,180]){const p=setting();p.childFrame.rotationDeg=[d,d/2,-d/3];const a=base();assert.deepEqual(unproject(project(a,p).world,p,a),a);}});
test('10 frame center translation changes Cartesian position',()=>{const a=base(),p=setting(),first=project(a,p).world;p.parentFrame.origin[0]+=10;const second=project(a,p).world;near(second[0]-first[0],10);});
test('11 radius must be positive for -5',()=>{const p=setting();p.baseRadius=20;denied(()=>checkProjection(p));});
test('12 radial step must be positive',()=>{const p=setting();p.radialStep=0;denied(()=>checkProjection(p));});
test('13 pole latitude must be excluded',()=>{const p=setting();p.latitudeArcseconds=90*3600;denied(()=>checkProjection(p));});
test('14 uncalibrated latitude discrepancy rejected',()=>{const a=base(),p=setting(),world=project(a,p).world;p.latitudeArcseconds=30*3600;denied(()=>unproject(world,p,a));});
test('15 point not on sphere radius rejected',()=>{const a=base(),p=setting(),world=project(a,p).world;world[0]+=3;denied(()=>unproject(world,p,a));});
test('16 duplicate frame name rejected',()=>{const p=setting();p.childFrame.name=p.parentFrame.name;denied(()=>project(base(),p));});
test('17 invalid rotation rejected',()=>{const p=setting();p.parentFrame.rotationDeg[1]=361;denied(()=>project(base(),p));});
test('18 nonfinite origin rejected',()=>{const p=setting();p.childFrame.origin[0]=Infinity;denied(()=>project(base(),p));});
test('19 null child frame rejected',()=>{const p=setting();p.childFrame=null;denied(()=>project(base(),p));});
test('20 unexpected projection field rejected',()=>{const p=setting();p.fake='unsafe';denied(()=>project(base(),p));});
test('21 original coordinate change alters measured address',()=>{const a=base(),p=setting(),b=structuredClone(a);b.angular.arcsecond++;assert.notEqual(project(a,p).addressKey,project(b,p).addressKey);});
test('22 observation receipt preserves original entity',()=>{const g=genesis('self.root-0',base()),r=measurementReceipt(g,setting());assert.equal(r.entityId,g.entityId);assert.equal(r.predecessorReceiptSha256,g.receiptSha256);});
test('23 measurement receipt binds changed frame',()=>{const g=genesis('self.root-0',base()),p=setting(),r=measurementReceipt(g,p);p.parentFrame.origin[0]+=1;assert.notEqual(r.measurementSha256,measurementReceipt(g,p).measurementSha256);});
test('24 measurement binds successor highwater',()=>{const g=genesis('self.root-0',base()),n=apply(g,'SPHERE',1),p=setting();assert.notEqual(measurementReceipt(g,p).measurementSha256,measurementReceipt(n,p).measurementSha256);});
test('25 observation never asserts physical proof',()=>{const r=measurementReceipt(genesis('self.root-0',base()),setting());assert.equal(r.independentPhysicalWitness,false);assert.equal(r.externalFinality,'HOLD');});
test('26 invalid original highwater rejected',()=>denied(()=>measurementReceipt({entityId:'self',ordinal:0,receiptSha256:'bad',address:base()},setting())));
test('27 inverse projection canonicalizes signed sphere zero',()=>{
 const p=setting(),a=base();p.childFrame.rotationDeg=[-180,-90,60];
 const result=unproject(project(a,p).world,p,a);
 assert.ok(!Object.is(result.sphere,-0));
 assert.deepEqual(result,a);
});
