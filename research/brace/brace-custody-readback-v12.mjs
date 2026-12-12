/* BRACE v12 — cross-service original-readback qualification.
 * Sidecar revalidates v11 originals and two remote custody snapshots.
 * Operators/endpoints are provided, NEVER discovered or self-certified.
 * No independent administration, crash durability or external finality is inferred.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {HighwaterV11} from "./brace-highwater-v11.mjs";
const H=/^[0-9a-f]{64}$/;
const fail=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const ck=(v,x)=>{if(!v)fail(x);};
const parse=s=>{let o;try{o=JSON.parse(s);}catch{fail("invalid JSON");}ck(canonical(o)===s,"noncanonical JSON");return o;};
const exact=(x,k)=>ck(x&&Object.getPrototypeOf(x)===Object.prototype&&Object.keys(x).sort().join("|")===k.slice().sort().join("|"),"unexpected fields");
const admin=["administrator-a","administrator-b"];
async function boundBytes(fetchOriginal,w){
 const data=await fetchOriginal(w);
 ck(data instanceof Uint8Array&&data.length<=1048576,"non-byte or oversized readback");
 try{return new TextDecoder("utf-8",{fatal:true}).decode(data);}catch{fail("invalid UTF-8");}
}
async function remoteOriginal(endpoint,w,expect){
 ck(endpoint&&typeof endpoint.fetchOriginal==="function"&&typeof endpoint.fetchHighwater==="function","missing remote custody adapter");
 const first=await boundBytes(endpoint.fetchOriginal,w),second=await boundBytes(endpoint.fetchOriginal,w);
 ck(first===second && first===expect,"signed original readback mismatch");
 return sha256(first);
}
export class CustodyReadbackV12 {
 constructor({v11Config,v11Tip,ends,store,trustedTip,maxRecords=1311}){
  ck(v11Config&&H.test(v11Tip),"v11 source and external pin required");
  ck(ends&&Object.keys(ends).sort().join("|")==="administrator-a|administrator-b","both custody endpoints required");
  ck(ends["administrator-a"]!==ends["administrator-b"],"same endpoint adapter");
  ck(store?.read&&store?.write,"audit store missing");
  ck(trustedTip===null||H.test(trustedTip),"invalid audit pin");
  this.v11Config=v11Config;this.v11Tip=v11Tip;this.ends=ends;
  this.store=store;this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async audit(){
  ck(!this.hold,"session HOLD");
  try{
   const source=new HighwaterV11({...this.v11Config,trustedTip:this.v11Tip});
   const verified=await source.reopen();
   ck(verified.ledger.records.length>=2,"two original administrator claims required");
   const latest={};
   for(const r of verified.ledger.records){
    const receipt=parse(r.note);
    const envelope=parse(receipt.original);
    const statement=parse(envelope.statement);
    latest[statement.administrator]=receipt.original;
   }
   const pins={},hashes={};
   for(const w of admin){
    ck(typeof latest[w]==="string","missing original administrator response");
    const ep=this.ends[w];
    const remote=await ep.fetchHighwater(w);
    exact(remote,["tip","operator","epoch"]);
    ck(remote.operator===w&&remote.tip===this.v11Tip&&remote.epoch===verified.seq[w],"remote highwater mismatch");
    const reread=await ep.fetchHighwater(w);
    ck(canonical(remote)===canonical(reread),"remote highwater equivocation");
    hashes[w]=await remoteOriginal(ep,w,latest[w]);pins[w]=remote.tip;
   }
   ck(pins["administrator-a"]===pins["administrator-b"],"cross-domain highwater disagreement");
   const snap=await this.store.read();
   ck(snap?.trustedTip===this.tip&&snap.maxRecords===this.maxRecords,"audit highwater mismatch");
   const journal=new BraceLedger(snap);await journal.verify();
   for(const r of journal.records){
    ck(r.kind==="observe"&&r.evidence.length===2,"audit receipt shape");
    const x=parse(r.note);
    exact(x,["domain","sourceTip","aDigest","bDigest"]);
    ck(x.domain==="BRACE/EXTERNAL-READBACK/v12"&&x.sourceTip===this.v11Tip &&
       x.aDigest===r.evidence[0]&&x.bDigest===r.evidence[1],"old readback receipt mismatch");
    ck(x.aDigest===hashes["administrator-a"]&&x.bDigest===hashes["administrator-b"],"retained original changed");
   }
   return {journal,hashes,sourceCount:verified.ledger.records.length};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async attest(){
  const {journal,hashes}=await this.audit();
  try{
   ck(journal.records.length===0,"duplicate audit for same pinned source");
   const a=hashes["administrator-a"],b=hashes["administrator-b"];
   const r=await journal.append({kind:"observe",evidence:[a,b],
      note:canonical({domain:"BRACE/EXTERNAL-READBACK/v12",sourceTip:this.v11Tip,aDigest:a,bDigest:b})});
   const snapshot=journal.snapshot();
   await this.store.write(snapshot);
   ck(canonical(await this.store.read())===canonical(snapshot),"audit receipt readback mismatch");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const s=await this.audit();
  return {originalClaims:s.sourceCount,externalReadback:"VERIFIED_AGAINST_SYNTHETIC_ENDPOINTS",
    attested:s.journal.records.length,independentAdministrationProven:false,
    crashSafeExternalCustodyProven:false,externalFinality:"HOLD"};
 }
}
export function memoryReadbackStore(maxRecords=1311){
 let s={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(s)},async write(v){s=structuredClone(v)}};
}
