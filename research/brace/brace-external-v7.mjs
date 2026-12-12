/* BRACE v7: original signed witness publication readback and retained highwater.
 * Independent administration is an evidentiary requirement, never inferred.
 * The caller supplies a real v6 requalification adapter, original URLs, pins,
 * and an external trusted receipt tip. No signing, deployment or retries.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {CustodyV6} from "./brace-custody-v6.mjs";
import {pinnedUrl} from "./brace-published-v5.mjs";
const HEX=/^[a-f0-9]{64}$/;
const fail=s=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+s);};
const must=(v,s)=>{if(!v)fail(s);};
const parse=r=>{let x;try{x=JSON.parse(r.note);}catch{fail("invalid original metadata");}
 must(canonical(x)===r.note,"noncanonical original");return x;};
function fields(x, names){must(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===names.slice().sort().join("|"),"unrecognized publication fields");}
function canonBytes(b){must(b instanceof Uint8Array && b.byteLength<=1048576,"invalid original byte size");
 let s;try{s=new TextDecoder("utf-8",{fatal:true}).decode(b);}catch{fail("non-UTF8 original");}
 return s;
}
export async function verifyOriginalPublication(url,expectedSha,fetchOriginal){
 pinnedUrl(url);must(HEX.test(expectedSha) && typeof fetchOriginal==="function","missing out-of-band source pin");
 const a=canonBytes(await fetchOriginal(url)),b=canonBytes(await fetchOriginal(url));
 must(a===b && await sha256(a)===expectedSha,"publication equivocation or changed original");
 return a;
}
export class ExternalWitnessV7 {
 constructor({v6Config,v6Tip,receiptStore,receiptTip,fetchOriginal,maxRecords=1311}){
  must(v6Config && HEX.test(v6Tip),"pinned source v6 required");
  must(receiptStore?.read && receiptStore?.write,"receipt store required");
  must(receiptTip===null||HEX.test(receiptTip),"bad caller receipt highwater");
  this.v6Config=v6Config;this.v6Tip=v6Tip;
  this.store=receiptStore;this.tip=receiptTip;
  this.fetchOriginal=fetchOriginal;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  must(!this.hold,"session held");
  try{
   const v6=new CustodyV6({...this.v6Config,trustedTip:this.v6Tip});
   const {ledger:source}=await v6.reopen();
   const saved=await this.store.read();
   must(saved?.trustedTip===this.tip && saved.maxRecords===this.maxRecords,"retained receipt tip mismatch");
   const receipts=new BraceLedger(saved);await receipts.verify();
   const seen=new Set();
   for(const r of receipts.records){
    must(r.kind==="observe"&&r.evidence.length===1,"invalid receipt kind");
    const e=parse(r);
    fields(e,["domain","url","pin","original"]);
    must(e.domain==="BRACE/WITNESS-PUBLICATION/v7","wrong receipt domain");
    must(HEX.test(e.pin),"invalid original pin");
    pinnedUrl(e.url);
    must(e.original===r.evidence[0] && HEX.test(e.original),"witness source pointer mismatch");
    const s=source.records.find(x=>x.hash===e.original);
    must(s,"signed original not in v6");
    must(!seen.has(e.original),"same signed witness original published twice");
    seen.add(e.original);
   }
   return {source,receipts,seen};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async admit({url,pin,original}){
  const {source,receipts,seen}=await this.reopen();
  try{
   must(HEX.test(original)&&!seen.has(original),"missing or replayed witness original");
   const sourceRecord=source.records.find(x=>x.hash===original);
   must(sourceRecord,"source witness checkpoint absent");
   const bytes=await verifyOriginalPublication(url,pin,this.fetchOriginal);
   must(bytes===canonical({receipt:sourceRecord}),"published original differs from signed checkpoint");
   const r=await receipts.append({kind:"observe",evidence:[original],
    note:canonical({domain:"BRACE/WITNESS-PUBLICATION/v7",url,pin,original})});
   const snap=receipts.snapshot();
   await this.store.write(snap);
   must(canonical(await this.store.read())===canonical(snap),"receipt readback mismatch");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const {receipts}=await this.reopen();
  return {publishedWitnessOriginals:receipts.records.length,
   retainedTip:this.tip,independentAdministrationProven:false,
   independentCustody:"HOLD",externalFinality:"HOLD",deployment:"HOLD"};
 }
}
export function memoryWitnessReceiptStore(maxRecords=1311){
 let saved={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(saved)},async write(x){saved=structuredClone(x)}};
}
