// SELF-BOUND-005: explicit spherical coordinate frame and reversible parent-child Euclidean transforms.
// This is mathematical modeling, not an astronomical coordinate calibration.
import {createHash} from 'node:crypto';
import {validateSelfAddress,selfAddressKey} from './self_bounds_001.mjs';
import {genesis} from './self_bounds_004.mjs';
export class FrameHold extends Error {
 constructor(reason){super('SELF_FRAME_HOLD: '+reason);this.name='FrameHold';}
}
const fail=r=>{throw new FrameHold(r);};
const sha=x=>createHash('sha256').update(x).digest('hex');
const finite=x=>typeof x==='number'&&Number.isFinite(x);
function stable(v){
 if(v===null||typeof v==='string'||typeof v==='boolean')return JSON.stringify(v);
 if(finite(v))return JSON.stringify(v);
 if(Array.isArray(v))return '['+v.map(stable).join(',')+']';
 if(v&&typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype)
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
 fail('noncanonical frame data');
}
function exact(o,keys){
 if(!o||typeof o!=='object'||Array.isArray(o)||Object.keys(o).sort().join(',')!==[...keys].sort().join(','))
  fail('unexpected frame fields');
}
function vector(v){
 if(!Array.isArray(v)||v.length!==3||!v.every(finite)||v.some(x=>Math.abs(x)>1e9))fail('invalid bounded 3D vector');
 return v;
}
const plus=(a,b)=>a.map((x,i)=>x+b[i]);
const minus=(a,b)=>a.map((x,i)=>x-b[i]);
function matmul(a,b){return a.map(row=>[0,1,2].map(j=>row.reduce((t,x,k)=>t+x*b[k][j],0)));}
function mv(m,v){return m.map(row=>row.reduce((t,x,i)=>t+x*v[i],0));}
function transpose(m){return [0,1,2].map(i=>[0,1,2].map(j=>m[j][i]));}
const toRadians=x=>x*Math.PI/180;
function rotate(frame){
 const [yaw,pitch,roll]=frame.rotationDeg.map(toRadians);
 const cz=Math.cos(yaw),sz=Math.sin(yaw),cy=Math.cos(pitch),sy=Math.sin(pitch),cx=Math.cos(roll),sx=Math.sin(roll);
 const z=[[cz,-sz,0],[sz,cz,0],[0,0,1]];
 const y=[[cy,0,sy],[0,1,0],[-sy,0,cy]];
 const x=[[1,0,0],[0,cx,-sx],[0,sx,cx]];
 return matmul(matmul(z,y),x);
}
export function checkFrame(frame){
 exact(frame,['name','origin','rotationDeg']);
 if(typeof frame.name!=='string'||!/^[a-z][a-z0-9._-]{2,63}$/.test(frame.name))fail('invalid frame name');
 vector(frame.origin);vector(frame.rotationDeg);
 if(frame.rotationDeg.some(x=>Math.abs(x)>360))fail('noncanonical rotation outside ±360 degrees');
 return frame;
}
export function forwardFrame(frame,local){
 checkFrame(frame);vector(local);
 return plus(mv(rotate(frame),local),frame.origin);
}
export function inverseFrame(frame,parentPoint){
 checkFrame(frame);vector(parentPoint);
 return mv(transpose(rotate(frame)),minus(parentPoint,frame.origin));
}
export function checkProjection(projection){
 exact(projection,['parentFrame','childFrame','baseRadius','radialStep','latitudeArcseconds']);
 checkFrame(projection.parentFrame);checkFrame(projection.childFrame);
 if(projection.parentFrame.name===projection.childFrame.name)fail('same frame name');
 if(!finite(projection.baseRadius)||!finite(projection.radialStep)||projection.baseRadius<=0||
  projection.baseRadius>1e6||projection.radialStep<=0||projection.radialStep>1e5||
  projection.baseRadius-5*projection.radialStep<=0)fail('nonpositive or unbounded sphere radius');
 if(!Number.isSafeInteger(projection.latitudeArcseconds)||
  Math.abs(projection.latitudeArcseconds)>=90*3600)fail('latitude must be strictly away from poles');
 return projection;
}
const arcseconds=a=>a.degree*3600+a.arcminute*60+a.arcsecond;
const wrap=x=>((x%1296000)+1296000)%1296000;
const angleFromInt=x=>({degree:Math.floor(x/3600),arcminute:Math.floor((x%3600)/60),arcsecond:x%60});
const tolerance=(a,b)=>Math.abs(a-b)<1e-6;
export function project(address,projection){
 const a=validateSelfAddress(address);checkProjection(projection);
 const radius=projection.baseRadius+a.sphere*projection.radialStep;
 const az=toRadians(arcseconds(a.angular)/3600);
 const lat=toRadians(projection.latitudeArcseconds/3600);
 const local=[radius*Math.cos(lat)*Math.cos(az),radius*Math.cos(lat)*Math.sin(az),radius*Math.sin(lat)];
 const parentPoint=forwardFrame(projection.childFrame,local);
 const world=forwardFrame(projection.parentFrame,parentPoint);
 const inverse=unproject(world,projection,a);
 if(inverse.sphere!==a.sphere||JSON.stringify(inverse.angular)!==JSON.stringify(a.angular))
  fail('projection failed exact quantized address round trip');
 return {schema:'SELF-BOUND-005-PROJECTION',addressKey:selfAddressKey(a),
  sphere:a.sphere,radius,local,parentPoint,world,
  parentFrame:projection.parentFrame.name,childFrame:projection.childFrame.name,
  referenceFrameCalibrated:false,externalFinality:'HOLD'};
}
export function unproject(world,projection,templateAddress){
 vector(world);checkProjection(projection);
 const a=validateSelfAddress(templateAddress);
 const child=inverseFrame(projection.parentFrame,world);
 const local=inverseFrame(projection.childFrame,child);
 const radius=Math.hypot(...local);
 if(!finite(radius)||radius<1e-9)fail('unrecoverable zero radius');
 const latitude=Math.asin(Math.max(-1,Math.min(1,local[2]/radius)))*180/Math.PI;
 if(Math.abs(latitude-projection.latitudeArcseconds/3600)>1e-7)fail('latitude incompatible with pinned frame');
 const az=Math.atan2(local[1],local[0]);
 const normalized=wrap(Math.round((az*180/Math.PI)*3600));
 const sphereRaw=(radius-projection.baseRadius)/projection.radialStep;
 const sphere=Math.round(sphereRaw);
 if(sphere< -5||sphere>5||!tolerance(sphereRaw,sphere))fail('world point not on a permitted sphere');
 return validateSelfAddress({...a,sphere:sphere===0?0:sphere,angular:angleFromInt(normalized)});
}
export function measurementReceipt(prior,projection){
 if(!prior||typeof prior.entityId!=='string'||!Number.isSafeInteger(prior.ordinal)||
  typeof prior.receiptSha256!=='string'||!/^[a-f0-9]{64}$/.test(prior.receiptSha256))
  fail('original committed identity/receipt unavailable');
 const result=project(prior.address,projection);
 const body={schema:'SELF-BOUND-005-MEASUREMENT',entityId:prior.entityId,
  predecessorReceiptSha256:prior.receiptSha256,predecessorOrdinal:prior.ordinal,
  addressKey:result.addressKey,sphere:result.sphere,world:result.world,
  frameModelSha256:sha(stable(projection)),independentPhysicalWitness:false,externalFinality:'HOLD'};
 return {...body,measurementSha256:sha(stable(body))};
}
