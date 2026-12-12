/* BRACE v5: caller-pinned published evaluation originals.
 * Verifies remote bytes + enrolled Ed25519 original against a v4 receipt.
 * A GitHub URL, signature, or different hostname DOES NOT prove independent control.
 */
import {BraceLedger, BraceHold, canonical, sha256} from "./brace-ledger.mjs";
import {ReconciliationV4} from "./brace-reconciliation-v4.mjs";
const HEX=/^[0-9a-f]{64}$/;
const HOLD=why=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+why);};
const check=(v,why)=>{if(!v)HOLD(why);};
const HOST="raw.githubusercontent.com";
export function pinnedUrl(url){
  check(typeof url==="string","invalid original URL");
  let u;try{u=new URL(url);}catch{HOLD("malformed publication URL");}
  check(u.protocol==="https:" && u.hostname===HOST && !u.username && !u.password &&
    !u.port && !u.search && !u.hash,"untrusted publication origin");
  const bits=u.pathname.split("/").slice(1);
  check(bits.length>=4 && /^[a-zA-Z0-9_.-]+$/.test(bits[0]) &&
    /^[a-zA-Z0-9_.-]+$/.test(bits[1]) && /^[a-f0-9]{40}$/.test(bits[2]) &&
    bits.slice(3).every(x=>x!=="" && x!=="." && x!==".." && /^[a-zA-Z0-9_.-]+$/.test(x)),"mutable or unsafe original path");
  return u.href;
}
const decode=r=>{let v;try{v=JSON.parse(r.note);}catch{HOLD("bad signed event");}
  check(canonical(v)===r.note && v.domain==="BRACE/RECONCILE/v4","invalid signed evaluation format");return v;};
export async function originalReadback(url, expectedSha, fetchBytes){
  pinnedUrl(url);check(HEX.test(expectedSha),"missing independently pinned digest");
  check(typeof fetchBytes==="function","fetch adapter absent");
  const a=await fetchBytes(url), b=await fetchBytes(url);
  check(a instanceof Uint8Array && b instanceof Uint8Array,"non-byte publication");
  check(a.length<=1048576 && b.length<=1048576,"oversize publication");
  const text=new TextDecoder("utf-8",{fatal:true});
  let first,second;try{first=text.decode(a);second=text.decode(b);}catch{HOLD("invalid UTF-8");}
  check(first===second && await sha256(first)===expectedSha,"original publication mismatch");
  return first;
}
export async function browserHttpsFetch(url){
  pinnedUrl(url);
  const response=await fetch(url,{redirect:"error",cache:"no-store",credentials:"omit"});
  check(response.ok && response.url===url,"remote transport changed origin");
  const size=response.headers.get("content-length");
  if(size!==null)check(Number(size)<=1048576,"oversize original");
  const arr=new Uint8Array(await response.arrayBuffer());
  check(arr.length<=1048576,"oversize original");
  return arr;
}
export class PublishedEvaluationV5 {
 constructor({shadowStore,shadowTip,v4Store,v4Tip,evaluatorPublicHex,evaluatorFingerprint,
   publicationStore,publicationTip,fetchBytes,maxRecords=1311}){
   check(publicationStore?.read && publicationStore?.write,"publication archive missing");
   check(HEX.test(shadowTip)&&HEX.test(v4Tip),"caller-pinned history required");
   check(publicationTip===null||HEX.test(publicationTip),"invalid publication highwater");
   this.source={shadowStore,shadowTip,receiptStore:v4Store,receiptTip:v4Tip,
     evaluatorPublicHex,evaluatorFingerprint,maxRecords};
   this.publicationStore=publicationStore;this.publicationTip=publicationTip;
   this.fetchBytes=fetchBytes;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
   check(!this.hold,"session HOLD");
   try{
     // Revalidate all shadow originals, v4 signature chains, and source pins.
     const source=new ReconciliationV4(this.source);
     const {ledger:v4}=await source.reopen();
     const saved=await this.publicationStore.read();
     check(saved?.trustedTip===this.publicationTip && saved.maxRecords===this.maxRecords,"publication tip mismatch");
     const ledger=new BraceLedger(saved);await ledger.verify();
     const seen=new Set();
     for(const record of ledger.records){
       check(record.kind==="observe" && record.evidence.length===1,"invalid publication receipt shape");
       let entry;try{entry=JSON.parse(record.note);}catch{HOLD("invalid publication metadata");}
       check(canonical(entry)===record.note && Object.keys(entry).sort().join("|")==="domain|originalSha|sourceReceipt|url" &&
         entry.domain==="BRACE/PUBLISHED-EVALUATION/v5","wrong publication domain");
       check(HEX.test(entry.sourceReceipt)&&entry.sourceReceipt===record.evidence[0],"source receipt mismatch");
       check(v4.records.some(r=>r.hash===entry.sourceReceipt),"missing original signed evaluation");
       pinnedUrl(entry.url);check(HEX.test(entry.originalSha),"original digest invalid");
       check(!seen.has(entry.sourceReceipt),"duplicate publication evidence");
       seen.add(entry.sourceReceipt);
     }
     return {ledger,v4,source,publications:seen.size};
   }catch(e){this.hold=true;HOLD(e.message);}
 }
 async admit({url,originalSha,sourceReceipt}){
   const {ledger,v4}=await this.reopen();
   try{
     check(HEX.test(sourceReceipt),"missing source receipt");
     const found=v4.records.find(r=>r.hash===sourceReceipt);
     check(found,"original signed evaluation unavailable");
     check(!ledger.records.some(r=>r.evidence.includes(sourceReceipt)),"duplicate published original");
     const original=await originalReadback(url,originalSha,this.fetchBytes);
     check(original===canonical({receipt:found}),"publication must contain exact v4 signed receipt wrapper");
     const event=decode(found);
     check(typeof event.signature==="string" && /^[0-9a-f]{128}$/.test(event.signature),"invalid v4 signature");
     const record=await ledger.append({kind:"observe",evidence:[sourceReceipt],
       note:canonical({domain:"BRACE/PUBLISHED-EVALUATION/v5",originalSha,url,sourceReceipt})});
     const snapshot=ledger.snapshot();await this.publicationStore.write(snapshot);
     check(canonical(await this.publicationStore.read())===canonical(snapshot),"publication storage readback mismatch");
     this.publicationTip=record.hash;return record;
   }catch(e){this.hold=true;HOLD(e.message);}
 }
 async status(){const s=await this.reopen();return {publishedEvidence:s.publications,
   independentAdministrationProven:false,externalFinality:"HOLD",deployment:"HOLD"};}
}
export function memoryPublicationStore(maxRecords=1311){
 let saved={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(saved)},async write(x){saved=structuredClone(x)}};
}
