/* BRACE v9: append-only epoch succession from externally pinned signing keys.
 * External control and durable retention are NOT established by synthetic fixtures.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {pinnedUrl} from "./brace-published-v5.mjs";
const D="BRACE/EPOCH-SUCCESSION/v9",H=/^[0-9a-f]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)stop(m);};
const keys=(o,k)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join("|")===k.slice().sort().join("|"),"unexpected fields");
const enc=new TextEncoder();
const dehex=s=>{ck(typeof s==="string"&&/^(?:[0-9a-f]{2})+$/.test(s),"hex invalid");return Uint8Array.from(s.match(/../g).map(v=>parseInt(v,16)));};
const parse=s=>{let v;try{v=JSON.parse(s);}catch{stop("JSON invalid");}ck(canonical(v)===s,"noncanonical JSON");return v;};
export function epochStatement({operator,epoch,previous,nonce,sourceTip}){
 ck(["operator-a","operator-b"].includes(operator),"operator identity");
 ck(Number.isSafeInteger(epoch)&&epoch>0&&epoch<=1311,"epoch");
 ck(previous===null||H.test(previous),"previous epoch");
 ck(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"nonce");
 ck(H.test(sourceTip),"pinned source");
 return canonical({domain:D,operator,epoch,previous,nonce,sourceTip});
}
async function verificationKey(anchor){
 keys(anchor,["publicHex","fingerprint"]);
 ck(/^[0-9a-f]{64}$/.test(anchor.publicHex)&&H.test(anchor.fingerprint),"key malformed");
 ck(await sha256(anchor.publicHex)===anchor.fingerprint,"key enrollment mismatch");
 return crypto.subtle.importKey("raw",dehex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
}
async function verifyEnvelope(s,operator,anchor,sourceTip){
 const envelope=parse(s);keys(envelope,["statement","signature"]);
 const st=parse(envelope.statement);keys(st,["domain","operator","epoch","previous","nonce","sourceTip"]);
 ck(st.domain===D&&st.operator===operator&&st.sourceTip===sourceTip&&
    epochStatement(st)===envelope.statement,"statement mismatch");
 ck(typeof envelope.signature==="string"&&/^[0-9a-f]{128}$/.test(envelope.signature),"signature malformed");
 let valid=false;
 try{valid=await crypto.subtle.verify("Ed25519",await verificationKey(anchor),dehex(envelope.signature),enc.encode(envelope.statement));}
 catch{stop("verification failure");}
 ck(valid,"signature forgery");return st;
}
async function readTwice(url,expected,fetchBytes){
 pinnedUrl(url);ck(H.test(expected),"original pin absent");
 const values=[];
 for(let i=0;i<2;i++){
  const b=await fetchBytes(url);
  ck(b instanceof Uint8Array&&b.length<=1048576,"original byte bound");
  let s;try{s=new TextDecoder("utf-8",{fatal:true}).decode(b);}catch{stop("invalid UTF-8");}
  values.push(s);
 }
 ck(values[0]===values[1]&&await sha256(values[0])===expected,"publication equivocation");
 return values[0];
}
export class EpochV9{
 constructor({sourceTip,sourceVerify,anchors,store,trustedTip,fetchBytes,maxRecords=1311}){
  ck(H.test(sourceTip)&&typeof sourceVerify==="function","v8 source required");
  ck(anchors&&Object.keys(anchors).sort().join("|")==="operator-a|operator-b","enrollment slots");
  ck(anchors["operator-a"].publicHex!==anchors["operator-b"].publicHex,"shared signing key");
  ck(store?.read&&store?.write&&typeof fetchBytes==="function","readback adapter");
  ck(trustedTip===null||H.test(trustedTip),"trusted highwater");
  this.sourceTip=sourceTip;this.sourceVerify=sourceVerify;this.anchors=anchors;
  this.store=store;this.tip=trustedTip;this.fetchBytes=fetchBytes;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  ck(!this.hold,"session held");
  try{
   ck(await this.sourceVerify(this.sourceTip)===true,"v8 source requalification");
   for(const w of ["operator-a","operator-b"])await verificationKey(this.anchors[w]);
   const saved=await this.store.read();
   ck(saved?.trustedTip===this.tip&&saved.maxRecords===this.maxRecords,"highwater rollback");
   const ledger=new BraceLedger(saved);await ledger.verify();
   const heads={"operator-a":null,"operator-b":null},seq={"operator-a":0,"operator-b":0};
   const nonces=new Set(),urlPins=new Map();
   for(const r of ledger.records){
    ck(r.kind==="observe"&&r.evidence.length===0,"receipt shape");
    const e=parse(r.note);keys(e,["domain","operator","url","pin","original"]);
    ck(e.domain===D&&e.operator in heads&&H.test(e.pin),"envelope metadata");
    ck(!urlPins.has(e.url)||urlPins.get(e.url)===e.pin,"competing URL original");
    urlPins.set(e.url,e.pin);
    const orig=await readTwice(e.url,e.pin,this.fetchBytes);
    ck(orig===e.original,"changed retained original");
    const st=await verifyEnvelope(orig,e.operator,this.anchors[e.operator],this.sourceTip);
    ck(st.epoch===seq[e.operator]+1&&st.previous===heads[e.operator],"epoch predecessor mismatch");
    ck(!nonces.has(st.nonce),"cross-operator nonce replay");nonces.add(st.nonce);
    seq[e.operator]++;heads[e.operator]=r.hash;
   }
   return {ledger,heads,seq,nonces,urlPins};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async admit({operator,url,pin}){
  const {ledger,heads,seq,nonces,urlPins}=await this.reopen();
  try{
   ck(operator in heads,"unknown signer");
   ck(!urlPins.has(url),"immutable URL already consumed");
   const original=await readTwice(url,pin,this.fetchBytes);
   const st=await verifyEnvelope(original,operator,this.anchors[operator],this.sourceTip);
   ck(st.epoch===seq[operator]+1&&st.previous===heads[operator],"stale or competing epoch");
   ck(!nonces.has(st.nonce),"nonce replay");
   const r=await ledger.append({kind:"observe",note:canonical({domain:D,operator,url,pin,original})});
   const snapshot=ledger.snapshot();await this.store.write(snapshot);
   ck(canonical(await this.store.read())===canonical(snapshot),"readback mismatch");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const x=await this.reopen();
  return {epochs:x.seq,retainedTip:this.tip,independentAdministrationProven:false,
   externalFinality:"HOLD",deployment:"HOLD"};
 }
}
export function memoryEpochStore(maxRecords=1311){
 let s={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(s)},async write(v){s=structuredClone(v)}};
}
