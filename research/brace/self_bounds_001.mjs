// SELF-BOUND-001: deterministic five-layer address; no cosmological validity implied.
export const BOUNDS = Object.freeze({
  schema: 'SELF-BOUND-001',
  levels: Object.freeze([
    Object.freeze({level:1, name:'cosmic', labels:Object.freeze(['galaxy','universe','sun','planet','moon'])}),
    Object.freeze({level:2, name:'spheres', min:-5, max:5}),
    Object.freeze({level:3, name:'calendar', labels:Object.freeze(['year','day','month'])}),
    Object.freeze({level:4, name:'clock', labels:Object.freeze(['hour','minute','second'])}),
    Object.freeze({level:5, name:'angular', labels:Object.freeze(['degree','arcminute','arcsecond'])})
  ])
});
const fail=(s)=>{throw new Error('SELF_BOUND_HOLD: '+s)};
function exactKeys(o,ks){
 if (!o || typeof o!=='object' || Array.isArray(o) ||
     Object.keys(o).sort().join('|')!==[...ks].sort().join('|'))fail('unexpected or missing fields');
}
const integer=(x,a,b)=>Number.isSafeInteger(x)&&x>=a&&x<=b;
const leap=(y)=>y%4===0&&(y%100!==0||y%400===0);
const days=(y,m)=>[31,leap(y)?29:28,31,30,31,30,31,31,30,31,30,31][m-1];
export function validateSelfAddress(a){
 exactKeys(a,['schema','cosmic','sphere','calendar','clock','angular']);
 if(a.schema!==BOUNDS.schema)fail('unrecognized schema');
 exactKeys(a.cosmic,['galaxy','universe','sun','planet','moon']);
 for(const label of BOUNDS.levels[0].labels){
  const val=a.cosmic[label];
  if(typeof val!=='string'||val.trim().length===0||val.length>128)fail('invalid cosmic address '+label);
 }
 if(!integer(a.sphere,-5,5))fail('sphere outside relative -5 to +5');
 // User's order is year, day, month; validation does not silently reorder the public representation.
 exactKeys(a.calendar,['year','day','month']);
 const {year,day,month}=a.calendar;
 if(!integer(year,1,9999)||!integer(month,1,12)||!integer(day,1,days(year,month)))fail('invalid Gregorian date');
 exactKeys(a.clock,['hour','minute','second']);
 if(!integer(a.clock.hour,0,23)||!integer(a.clock.minute,0,59)||!integer(a.clock.second,0,59))
  fail('invalid 24-hour clock; leap seconds are not represented');
 exactKeys(a.angular,['degree','arcminute','arcsecond']);
 if(!integer(a.angular.degree,0,359)||!integer(a.angular.arcminute,0,59)||
    !integer(a.angular.arcsecond,0,59))fail('invalid normalized angular coordinate');
 return Object.freeze({
  schema:BOUNDS.schema, cosmic:Object.freeze({...a.cosmic}), sphere:a.sphere,
  calendar:Object.freeze({...a.calendar}),clock:Object.freeze({...a.clock}),
  angular:Object.freeze({...a.angular})
 });
}
export function selfAddressKey(a){
 const v=validateSelfAddress(a);
 const fmt=(n,w)=>String(n).padStart(w,'0');
 return [v.schema,...BOUNDS.levels[0].labels.map(k=>encodeURIComponent(v.cosmic[k])),
   (v.sphere>=0?'+':'-')+fmt(Math.abs(v.sphere),1),
   fmt(v.calendar.year,4),fmt(v.calendar.day,2),fmt(v.calendar.month,2),
   fmt(v.clock.hour,2),fmt(v.clock.minute,2),fmt(v.clock.second,2),
   fmt(v.angular.degree,3),fmt(v.angular.arcminute,2),fmt(v.angular.arcsecond,2)].join('|');
}
export function boundedSpaceCount(){
 return 5*11*3*3*3; // Symbolic label/slot product only; not number of times or cosmos positions.
}
