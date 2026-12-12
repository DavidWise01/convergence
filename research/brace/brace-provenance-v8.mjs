/* BRACE v8 — evidence of custody claims, NOT proof of independence.
 * Two out-of-band pinned administrator signing keys; signed checkpoint originals;
 * exact two-read immutable HTTPS publication, append-only receipt sidecar.
 * No automatic promotion. No internally generated keys in verifier.
 */
import {BraceLedger, BraceHold, canonical, sha256} from "./brace-ledger.mjs";
import {pinnedUrl} from "./brace-published-v5.mjs";
const DOMAIN="BRACE/CUSTODY-PROVENANCE/v8";
const HEX=/^[a-f0-9]{64}$/;
const stop=why=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+why);};
const require_=(v,why)=>{if(!v)stop(why);};
const fields=(v,keys)=>require_(v && typeof v==="object" && !Array.isArray(v) &&
  Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"unexpected evidence fields");
const raw=s=>new TextEncoder().encode(s);
const fromHex=s=>{require_(typeof s==="string"&&/^(?:[0-9a-f]{2})+$/.test(s),"bad hex");return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
const plain=s=>{let x;try{x=JSON.parse(s);}catch{stop("invalid JSON");}
 require_(canonical(x)===s,"noncanonical published evidence");return x;};
async function enroll(a){
 fields(a,["operator","publicHex","fingerprint","url","expectedSha"]);
 require_(typeof a.operator==="string"&&/^[a-z0-9-]{2,64}$/.test(a.operator),"operator");
 require_(typeof a.publicHex==="string"&&/^[a-f0-9]{64}$/.test(a.publicHex)&&HEX.test(a.fingerprint),"key");
 require_(await sha256(a.publicHex)===a.fingerprint,"public-key substitution");
 pinnedUrl(a.url);require_(HEX.test(a.expectedSha),"original digest missing");
 try{return await crypto.subtle.importKey("raw",fromHex(a.publicHex),{name:"Ed25519"},false,["verify"]);}
 catch{stop("Ed25519 import failure");}
}
export function custodyStatement({operator,sourceTip,ordinal,previous,nonce,checkpoint}){
 require_(typeof operator==="string"&&/^[a-z0-9-]{2,64}$/.test(operator),"operator");
 require_(HEX.test(sourceTip)&&HEX.test(checkpoint),"pinned source/checkpoint");
 require_(Number.isSafeInteger(ordinal)&&ordinal>0&&ordinal<=1311,"ordinal");
 require_(previous===null||HEX.test(previous),"previous");
 require_(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"nonce");
 return canonical({domain:DOMAIN,operator,sourceTip,ordinal,previous,nonce,checkpoint});
}
const parseEvent=r=>{
 require_(r.kind==="observe"&&r.evidence.length===1,"unexpected receipt kind");
 const e=plain(r.note);fields(e,["domain","operator","originalSha","url","checkpoint"]);
 require_(e.domain===DOMAIN&&r.evidence[0]===e.checkpoint&&HEX.test(e.checkpoint),"source pointer");
 return e;
};
export class ProvenanceV8{
 constructor({sourceTip,sourceVerify,sourceCheckpoints,anchors,store,trustedTip,
              fetchOriginal,maxRecords=1311}){
  require_(HEX.test(sourceTip)&&typeof sourceVerify==="function","pinned v7 chain required");
  require_(Array.isArray(sourceCheckpoints),"source checkpoint inventory missing");
  require_(anchors && Object.keys(anchors).sort().join("|")==="operator-a|operator-b","two pinned administrator slots");
  require_(anchors["operator-a"].publicHex!==anchors["operator-b"].publicHex,"duplicate keys");
  require_(anchors["operator-a"].url!==anchors["operator-b"].url,"same original endpoint");
  require_(store?.read&&store?.write&&typeof fetchOriginal==="function","store and transport required");
  require_(trustedTip===null||HEX.test(trustedTip),"trusted highwater malformed");
  this.sourceTip=sourceTip;this.sourceVerify=sourceVerify;this.sourceCheckpoints=sourceCheckpoints;
  this.anchors=anchors;this.store=store;this.tip=trustedTip;this.fetchOriginal=fetchOriginal;
  this.maxRecords=maxRecords;this.hold=false;
 }
 async original(operator,key){
  const anchor=this.anchors[operator];
  const originals=[];
  for(let i=0;i<2;i++){
   const data=await this.fetchOriginal(anchor.url);
   require_(data instanceof Uint8Array&&data.length<=1048576,"invalid original bytes");
   let text;try{text=new TextDecoder("utf-8",{fatal:true}).decode(data);}
   catch{stop("invalid original encoding");}
   originals.push(text);
  }
  require_(originals[0]===originals[1] && await sha256(originals[0])===anchor.expectedSha,
    "publication equivocation or original mismatch");
  const envelope=plain(originals[0]);fields(envelope,["statement","signature"]);
  require_(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&
    /^[0-9a-f]{128}$/.test(envelope.signature),"invalid signed envelope");
  const statement=plain(envelope.statement);
  fields(statement,["domain","operator","sourceTip","ordinal","previous","nonce","checkpoint"]);
  require_(custodyStatement(statement)===envelope.statement&&statement.domain===DOMAIN,
    "signed statement is not canonical");
  let valid=false;
  try{valid=await crypto.subtle.verify("Ed25519",key,fromHex(envelope.signature),raw(envelope.statement));}
  catch{stop("signature verification error");}
  require_(valid,"invalid original signature");
  return statement;
 }
 async reopen(){
  require_(!this.hold,"session held");
  try{
   require_(await this.sourceVerify(this.sourceTip)===true,"v7 source not requalified");
   require_(this.sourceCheckpoints.every(h=>HEX.test(h)),"bad source checkpoints");
   const keys={};
   for(const id of ["operator-a","operator-b"]) {
     require_(this.anchors[id].operator===id,"operator identity mismatch");
     keys[id]=await enroll(this.anchors[id]);
   }
   const snapshot=await this.store.read();
   require_(snapshot?.trustedTip===this.tip&&snapshot.maxRecords===this.maxRecords,
     "retained highwater mismatch");
   const ledger=new BraceLedger(snapshot);await ledger.verify();
   const seen=new Set(), ordinal={"operator-a":0,"operator-b":0};
   const heads={"operator-a":null,"operator-b":null};
   for(const record of ledger.records){
    const event=parseEvent(record);
    require_(event.operator in keys,"unknown operator receipt");
    require_(event.url===this.anchors[event.operator].url&&
      event.originalSha===this.anchors[event.operator].expectedSha,"substituted publication origin");
    require_(this.sourceCheckpoints.includes(event.checkpoint),"unknown source original");
    require_(!seen.has(event.operator),"duplicate operator attestation");
    const signed=await this.original(event.operator,keys[event.operator]);
    require_(signed.operator===event.operator && signed.sourceTip===this.sourceTip &&
      signed.ordinal===ordinal[event.operator]+1 && signed.previous===null &&
      signed.checkpoint===event.checkpoint,"retained signed original mismatch");
    seen.add(event.operator);
    ordinal[event.operator]++;heads[event.operator]=record.hash;
   }
   return {ledger,keys,seen,ordinal,heads};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async admit(operator){
  const {ledger,keys,seen,ordinal,heads}=await this.reopen();
  try{
   require_(operator in keys&&!seen.has(operator),"unknown or repeated operator");
   const statement=await this.original(operator,keys[operator]);
   require_(statement.operator===operator && statement.sourceTip===this.sourceTip &&
      statement.ordinal===ordinal[operator]+1&&statement.previous===heads[operator],
      "signed custody succession mismatch");
   require_(this.sourceCheckpoints.includes(statement.checkpoint),"unrecognized source checkpoint");
   const r=await ledger.append({kind:"observe",evidence:[statement.checkpoint],
     note:canonical({domain:DOMAIN,operator,url:this.anchors[operator].url,
        originalSha:this.anchors[operator].expectedSha,checkpoint:statement.checkpoint})});
   const snapshot=ledger.snapshot();
   await this.store.write(snapshot);
   require_(canonical(await this.store.read())===canonical(snapshot),"retained readback mismatch");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const {seen}=await this.reopen();
  return {attestedOperators:seen.size,independentAdministrationProven:false,
    independenceEvidence:"UNVERIFIED",externalFinality:"HOLD",deployment:"HOLD"};
 }
}
export function memoryProvenanceStore(maxRecords=1311){
 let snapshot={records:[],trustedTip:null,maxRecords};
 return {async read(){return structuredClone(snapshot);},async write(v){snapshot=structuredClone(v)}};
}
