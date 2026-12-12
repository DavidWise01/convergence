/* BRACE v3 — Jungian Shadow as an adversarial *internal* review protocol.
 * Shadow is metaphorical: not an independent identity, signature, or authority.
 * Append-only, pinned-tip, explicit store; no execution or automatic upgrades.
 */
import {BraceLedger, BraceHold, canonical} from "./brace-ledger.mjs";
const HEX=/^[0-9a-f]{64}$/;
const DOMAIN="BRACE/SHADOW/v3";
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const must=(v,m)=>{if(!v)fail(m);};
const str=(v,m,min=1,max=400)=>must(typeof v==="string"&&v.length>=min&&v.length<=max,m);
const exact=(o,keys)=>must(o && typeof o==="object"&&!Array.isArray(o)&&
  Object.keys(o).sort().join("|")===keys.slice().sort().join("|"),"unexpected metadata fields");
const decode=r=>{let obj;try{obj=JSON.parse(r.note);}catch{fail("invalid event JSON");}
  must(canonical(obj)===r.note,"noncanonical event");return obj;};

export function examineShadow(records){
 const prior=new Map(), claims=new Map(), decisions=new Map();
 let conflicts=0, challenges=0, reversals=0;
 for(const r of records){
   const x=decode(r);
   must(x.domain===DOMAIN,"shadow domain mismatch");
   const dep=r.evidence;
   if(x.type==="claim"){
     exact(x,["domain","type","subject","value","source"]);
     str(x.subject,"subject"); str(x.value,"claim"); str(x.source,"source");
     must(dep.length===0&&r.kind==="observe","claim dependencies invalid");
     // Distinct source strings are NOT independent custody evidence.
     const key=x.subject, older=claims.get(key)||[];
     for(const e of older) if(e.value!==x.value) conflicts++;
     claims.set(key,[...older,{hash:r.hash,value:x.value}]);
   } else if(x.type==="shadow"){
     exact(x,["domain","type","target","counter","uncertainty","bias"]);
     const target=prior.get(x.target);
     must(target?.type==="claim","shadow needs original claim");
     must(dep.length===1&&dep[0]===x.target&&r.kind==="observe","shadow reference mismatch");
     str(x.counter,"counter-reading",3);str(x.uncertainty,"uncertainty",3);str(x.bias,"possible bias",3);
     challenges++;
   } else if(x.type==="decision"){
     exact(x,["domain","type","target","shadow","change","verdict"]);
     must(["candidate","hold"].includes(x.verdict),"self-approval forbidden");
     const target=prior.get(x.target), shadow=prior.get(x.shadow);
     must(target?.type==="claim" && shadow?.type==="shadow" && shadow.target===x.target,"invalid decision chain");
     must(dep.length===2&&dep[0]===x.target&&dep[1]===x.shadow&&r.kind==="refine","decision evidence invalid");
     str(x.change,"change");
     must(!Array.from(decisions.values()).some(d=>d.target===x.target&&d.active),"active duplicate decision");
     const conflict=(claims.get(target.subject)||[]).some(p=>p.hash!==x.target&&p.value!==target.value);
     must(x.verdict!=="candidate"||!conflict,"unresolved conflicting observations");
     decisions.set(r.hash,{target:x.target,active:x.verdict==="candidate",verdict:x.verdict});
   } else if(x.type==="reversal"){
     exact(x,["domain","type","decision","reason"]);
     const d=decisions.get(x.decision);
     must(d?.active,"reversal requires active candidate");
     must(r.kind==="write" && dep.length===1 && dep[0]===x.decision,"invalid reversal dependency");
     str(x.reason,"reversal reason",3);
     d.active=false;reversals++;
   } else fail("unknown shadow event");
   prior.set(r.hash,x);
 }
 return {claims:[...claims.values()].reduce((a,v)=>a+v.length,0), conflicts, challenges,
  decisions:decisions.size, activeCandidates:[...decisions.values()].filter(d=>d.active).length,
  reversals, independentApproval:false};
}
const meta=obj=>{const s=canonical({domain:DOMAIN,...obj});must(s.length<=1024,"metadata too large");return s;};

export class ShadowLedger{
 constructor({store,trustedTip,maxRecords=1311}){
   must(store&&typeof store.read==="function"&&typeof store.write==="function","store required");
   must(trustedTip===null||HEX.test(trustedTip),"trusted pin invalid");
   this.store=store;this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
   must(!this.hold,"session held");
   try{
     const saved=await this.store.read();
     must(saved&&saved.trustedTip===this.tip&&saved.maxRecords===this.maxRecords,"highwater mismatch");
     const ledger=new BraceLedger(saved);
     await ledger.verify(); const shadow=examineShadow(ledger.records);
     return {ledger,shadow};
   }catch(e){this.hold=true;fail(e.message);}
 }
 async append(kind,obj,deps=[]){
   const {ledger}=await this.reopen();
   try{
     const r=await ledger.append({kind,note:meta(obj),evidence:deps});
     examineShadow(ledger.records);
     const candidate=ledger.snapshot();
     await this.store.write(candidate);
     const actual=await this.store.read();
     must(canonical(actual)===canonical(candidate),"durable readback mismatch");
     const reconstructed=new BraceLedger(actual);await reconstructed.verify();
     examineShadow(reconstructed.records);
     this.tip=r.hash;return r;
   }catch(e){this.hold=true;fail(e.message);}
 }
 claim(subject,value,source="local claim"){return this.append("observe",{type:"claim",subject,value,source});}
 challenge(target,counter,uncertainty,bias){
   must(HEX.test(target),"bad target");
   return this.append("observe",{type:"shadow",target,counter,uncertainty,bias},[target]);
 }
 decide(target,shadow,change,verdict="candidate"){
   must(HEX.test(target)&&HEX.test(shadow),"bad decision pointers");
   return this.append("refine",{type:"decision",target,shadow,change,verdict},[target,shadow]);
 }
 reverse(decision,reason){
   must(HEX.test(decision),"bad reversal pointer");
   return this.append("write",{type:"reversal",decision,reason},[decision]);
 }
 async status(){return (await this.reopen()).shadow;}
}
export function memoryShadowStore(maxRecords=1311){
 let snapshot={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(snapshot);},async write(v){snapshot=structuredClone(v);}};
}
