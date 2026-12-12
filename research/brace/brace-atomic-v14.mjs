/* BRACE v14 — transactional CAS admission of already-signed v13 consumption.
 * The source v13 chain is never edited. A compare-and-swap store is required.
 * A crash or ambiguous acknowledgement is HOLD until caller-pinned recovery.
 * Synthetic CAS in tests is NOT proof of fsync, atomic power-loss durability,
 * independent custody or cross-service exactly-once execution.
 */
import {BraceLedger,BraceHold,canonical} from "./brace-ledger.mjs";
import {SignedCustodyV13} from "./brace-challenge-v13.mjs";
const D="BRACE/ATOMIC-CONSUMPTION/v14",H=/^[0-9a-f]{64}$/;
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const need=(v,m)=>{if(!v)fail(m);};
const decode=s=>{let x;try{x=JSON.parse(s);}catch{fail("malformed event");}
 need(canonical(x)===s,"noncanonical event");return x;};
function exact(x,fields){need(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===fields.slice().sort().join("|"),"extra event fields");}
function consumptionMap(records){
 const issues=new Set(),consumed=new Map();
 for(const r of records){
  const x=decode(r.note);
  if(x.type==="issue")issues.add(r.hash);
  if(x.type==="consume"){
   need(issues.has(x.issue)&&!consumed.has(x.issue),"invalid source consumption");
   consumed.set(x.issue,r.hash);
  }
 }
 return consumed;
}
export class AtomicConsumptionV14{
 constructor({v13Config,v13Tip,store,trustedTip,maxRecords=1311}){
  need(v13Config&&H.test(v13Tip),"pinned v13 source required");
  need(store?.read&&typeof store.compareAndSwap==="function","atomic CAS adapter required");
  need(trustedTip===null||H.test(trustedTip),"caller trusted highwater invalid");
  this.source=v13Config;this.sourceTip=v13Tip;this.store=store;
  this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  need(!this.hold,"session HOLD");
  try{
   const src=await new SignedCustodyV13({...this.source,trustedTip:this.sourceTip}).reopen();
   const consumed=consumptionMap(src.ledger.records);
   const state=await this.store.read();
   need(state&&Number.isSafeInteger(state.version)&&state.version>=0,"missing CAS version");
   need(state.snapshot?.trustedTip===this.tip && state.snapshot.maxRecords===this.maxRecords,
     "untrusted/rolled-back admission highwater");
   const ledger=new BraceLedger(state.snapshot);await ledger.verify();
   const seen=new Set();
   for(const r of ledger.records){
    need(r.kind==="observe"&&r.evidence.length===2,"invalid admission receipt");
    const x=decode(r.note);
    exact(x,["domain","sourceTip","issue","consumption"]);
    need(x.domain===D&&x.sourceTip===this.sourceTip&&H.test(x.issue)&&
      H.test(x.consumption)&&r.evidence[0]===x.issue&&r.evidence[1]===x.consumption,
      "admission evidence mismatch");
    need(consumed.get(x.issue)===x.consumption,"original signed consumption missing");
    need(!seen.has(x.issue),"duplicate consumed challenge");seen.add(x.issue);
   }
   return {ledger,consumed,seen,version:state.version};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async admit(issue){
  const {ledger,consumed,seen,version}=await this.reopen();
  try{
   need(H.test(issue)&&consumed.has(issue),"source does not contain signed consumption");
   need(!seen.has(issue),"one-use admission already consumed");
   const receipt=consumed.get(issue);
   const r=await ledger.append({kind:"observe",evidence:[issue,receipt],
     note:canonical({domain:D,sourceTip:this.sourceTip,issue,consumption:receipt})});
   const intended=ledger.snapshot();
   const won=await this.store.compareAndSwap(version,intended);
   need(won===true,"atomic compare-and-swap lost or rejected");
   const actual=await this.store.read();
   need(actual.version===version+1 && canonical(actual.snapshot)===canonical(intended),
     "CAS committed but exact retained readback is missing");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const s=await this.reopen();
  return {admissions:s.seen.size,sourceConsumptions:s.consumed.size,
    retainedTip:this.tip,atomicAdapterQualified:false,crashSafeExternalCustodyProven:false,
    independentAdministrationProven:false,externalFinality:"HOLD"};
 }
}
export function memoryCASStore(maxRecords=1311){
 let version=0,snapshot={trustedTip:null,records:[],maxRecords};
 return {
  async read(){return {version,snapshot:structuredClone(snapshot)};},
  async compareAndSwap(expected,next){
   if(version!==expected)return false;
   snapshot=structuredClone(next);version++;return true;
  }
 };
}
