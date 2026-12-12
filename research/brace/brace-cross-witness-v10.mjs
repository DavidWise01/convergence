/* BRACE v10: compare two complete, independently supplied v9 ledger views.
 * Explicitly pinned source tips; v9 re-verification per view on every reopen.
 * No proof of administrative independence, no reconciliation or auto-promotion.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {EpochV9} from "./brace-epoch-v9.mjs";
const H=/^[0-9a-f]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ok=(v,m)=>{if(!v)stop(m);};
const parsed=s=>{let x;try{x=JSON.parse(s);}catch{stop("bad signed ledger metadata");}
 ok(canonical(x)===s,"noncanonical signed ledger metadata");return x;};
function originalPerEpoch(records){
 const positions={"operator-a":0,"operator-b":0}, originals=new Map();
 for(const r of records){
  const e=parsed(r.note);
  ok(e.domain==="BRACE/EPOCH-SUCCESSION/v9"&&
    ["operator-a","operator-b"].includes(e.operator)&&typeof e.original==="string","not a v9 original");
  const envelope=parsed(e.original),statement=parsed(envelope.statement);
  const ordinal=++positions[e.operator];
  ok(statement.epoch===ordinal && statement.operator===e.operator,"unexpected original epoch");
  originals.set(e.operator+":"+ordinal,e.original);
 }
 return originals;
}
export function compareHistories(leftRecords,rightRecords){
 const left=originalPerEpoch(leftRecords),right=originalPerEpoch(rightRecords);
 let common=0,unilateral=0;
 for(const [k,a] of left){
  if(right.has(k)){ok(right.get(k)===a,"SIGNED EQUIVOCATION at "+k);common++;}
  else unilateral++;
 }
 for(const k of right.keys())if(!left.has(k))unilateral++;
 return {common,unilateral,divergent:false,fullyMatched:unilateral===0};
}
export class CrossWitnessV10{
 constructor({left,right,archive,trustedTip,maxRecords=1311}){
  ok(left&&right&&H.test(left.trustedTip)&&H.test(right.trustedTip),"two caller-pinned histories required");
  ok(left.store!==right.store,"different archive adapters required");
  ok(archive?.read&&archive?.write,"comparison archive required");
  ok(trustedTip===null||H.test(trustedTip),"caller comparison highwater required");
  this.left=left;this.right=right;this.archive=archive;this.tip=trustedTip;
  this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  ok(!this.hold,"session HOLD");
  try{
   const lhs=await new EpochV9(this.left).reopen();
   const rhs=await new EpochV9(this.right).reopen();
   const summary=compareHistories(lhs.ledger.records,rhs.ledger.records);
   const snap=await this.archive.read();
   ok(snap?.trustedTip===this.tip&&snap.maxRecords===this.maxRecords,"audit highwater mismatch");
   const journal=new BraceLedger(snap);await journal.verify();
   const seen=new Set();
   for(const r of journal.records){
    ok(r.kind==="observe"&&r.evidence.length===2,"audit receipt shape");
    const event=parsed(r.note);
    ok(canonical(event)===r.note && event.domain==="BRACE/CROSS-WITNESS/v10"&&
      event.left===r.evidence[0]&&event.right===r.evidence[1]&&
      typeof event.summary==="string","invalid comparison receipt");
    const key=event.left+":"+event.right;
    ok(!seen.has(key),"duplicate comparison");seen.add(key);
   }
   return {journal,summary,seen};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async attest(){
  const {journal,summary,seen}=await this.reopen();
  try{
   const key=this.left.trustedTip+":"+this.right.trustedTip;
   ok(!seen.has(key),"comparison already recorded");
   const record=await journal.append({kind:"observe",
    evidence:[this.left.trustedTip,this.right.trustedTip],
    note:canonical({domain:"BRACE/CROSS-WITNESS/v10",left:this.left.trustedTip,
      right:this.right.trustedTip,summary:canonical(summary)})});
   const snapshot=journal.snapshot();
   await this.archive.write(snapshot);
   ok(canonical(await this.archive.read())===canonical(snapshot),"audit readback mismatch");
   this.tip=record.hash;return record;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const {summary}=await this.reopen();
  return {...summary,independentAdministrationProven:false,
    externalFinality:"HOLD",autonomousPromotion:false};
 }
}
export function memoryComparisonStore(maxRecords=1311){
 let s={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(s)},async write(v){s=structuredClone(v)}};
}
