/* BRACE v11 — externally signed fresh-challenge highwater receipts.
 * Caller supplies separately retained v10 tip, two out-of-band enrolled keys,
 * source requalification and original signed responses. No self-certified finality.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
const D="BRACE/EXTERNAL-HIGHWATER/v11", H=/^[0-9a-f]{64}$/;
const halt=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const ck=(v,x)=>{if(!v)halt(x);};
const bytes=s=>new TextEncoder().encode(s);
const fromHex=s=>{ck(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"hex");return Uint8Array.from(s.match(/../g).map(v=>parseInt(v,16)));};
const strict=(obj,k)=>ck(obj&&Object.getPrototypeOf(obj)===Object.prototype &&
 Object.keys(obj).sort().join("|")===k.slice().sort().join("|"),"unknown fields");
const json=s=>{let r;try{r=JSON.parse(s);}catch{halt("malformed JSON");}
 ck(canonical(r)===s,"noncanonical JSON");return r;};
async function key(a) {
 strict(a,["publicHex","fingerprint","administrator"]);
 ck(typeof a.publicHex==="string"&&/^[0-9a-f]{64}$/.test(a.publicHex)&&H.test(a.fingerprint),"invalid key");
 ck(await sha256(a.publicHex)===a.fingerprint,"untrusted key substitution");
 try{return await crypto.subtle.importKey("raw",fromHex(a.publicHex),{name:"Ed25519"},false,["verify"]);}catch{halt("Ed25519 unavailable");}
}
export function highwaterStatement({administrator,challenge,sourceTip,leftTip,rightTip,ordinal,previous,retainedTip}){
 ck(["administrator-a","administrator-b"].includes(administrator),"unknown administrator");
 ck(typeof challenge==="string"&&challenge.length>=16&&challenge.length<=128,"invalid challenge");
 ck(H.test(sourceTip)&&H.test(leftTip)&&H.test(rightTip)&&H.test(retainedTip),"missing source/highwater");
 ck(Number.isSafeInteger(ordinal)&&ordinal>=1&&ordinal<=1311,"invalid ordinal");
 ck(previous===null||H.test(previous),"previous receipt");
 return canonical({domain:D,administrator,challenge,sourceTip,leftTip,rightTip,ordinal,previous,retainedTip});
}
async function originalVerify(original,anchor){
 ck(typeof original==="string"&&original.length<=1048576,"original length");
 const envelope=json(original);strict(envelope,["statement","signature"]);
 ck(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&/^[0-9a-f]{128}$/.test(envelope.signature),"signature shape");
 const st=json(envelope.statement);strict(st,["domain","administrator","challenge","sourceTip","leftTip","rightTip","ordinal","previous","retainedTip"]);
 ck(st.domain===D&&highwaterStatement(st)===envelope.statement,"statement mismatch");
 ck(st.administrator===anchor.administrator,"issuer mismatch");
 let valid=false;
 try{valid=await crypto.subtle.verify("Ed25519",await key(anchor),fromHex(envelope.signature),bytes(envelope.statement));}
 catch{halt("signature verification error");}
 ck(valid,"invalid signature");
 return st;
}
function receiptRecord(r){
 ck(r.kind==="observe"&&r.evidence.length===2,"invalid receipt kind");
 const e=json(r.note);strict(e,["domain","original"]);
 ck(e.domain===D,"receipt domain mismatch");
 return e;
}
export class HighwaterV11{
 constructor({sourceVerify,sourceTip,leftTip,rightTip,anchors,store,trustedTip,maxRecords=1311}){
  ck(typeof sourceVerify==="function"&&H.test(sourceTip)&&H.test(leftTip)&&H.test(rightTip),"pinned v10 sources required");
  ck(anchors&&Object.keys(anchors).sort().join("|")==="administrator-a|administrator-b","two enrolled authority slots");
  ck(anchors["administrator-a"].publicHex!==anchors["administrator-b"].publicHex,"same key");
  ck(anchors["administrator-a"].administrator==="administrator-a"&&
     anchors["administrator-b"].administrator==="administrator-b","administrator mismatch");
  ck(store?.read&&store?.write,"retained store required");
  ck(trustedTip===null||H.test(trustedTip),"caller highwater malformed");
  this.sourceVerify=sourceVerify;this.sourceTip=sourceTip;
  this.leftTip=leftTip;this.rightTip=rightTip;this.anchors=anchors;
  this.store=store;this.tip=trustedTip;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   ck(await this.sourceVerify({sourceTip:this.sourceTip,leftTip:this.leftTip,rightTip:this.rightTip})===true,
      "v10 source not requalified");
   for(const w of ["administrator-a","administrator-b"])await key(this.anchors[w]);
   const snap=await this.store.read();
   ck(snap?.trustedTip===this.tip&&snap.maxRecords===this.maxRecords,"retained highwater rollback");
   const ledger=new BraceLedger(snap);await ledger.verify();
   const seq={"administrator-a":0,"administrator-b":0};
   const heads={"administrator-a":null,"administrator-b":null};
   const retained={"administrator-a":null,"administrator-b":null};
   const challenges=new Set();
   for(const r of ledger.records){
    const e=receiptRecord(r);
    const st=json(e.original); // envelope
    const stmt=json(st.statement);
    ck(stmt.administrator in seq,"unrecognized retained administrator");
    const x=await originalVerify(e.original,this.anchors[stmt.administrator]);
    ck(x.sourceTip===this.sourceTip&&x.leftTip===this.leftTip&&x.rightTip===this.rightTip,"wrong source highwater");
    ck(x.ordinal===seq[x.administrator]+1&&x.previous===heads[x.administrator],"nonmonotonic succession");
    ck(r.evidence[0]===x.leftTip&&r.evidence[1]===x.rightTip,"receipt source pointers changed");
    ck(!challenges.has(x.challenge),"one-use challenge replay");challenges.add(x.challenge);
    if(retained[x.administrator]!==null)ck(x.retainedTip===retained[x.administrator],"conflicting signed highwater");
    retained[x.administrator]=x.retainedTip;
    seq[x.administrator]++;heads[x.administrator]=r.hash;
   }
   // Contradictory claimed highwaters from different administrators fail closed.
   if(retained["administrator-a"]!==null&&retained["administrator-b"]!==null)
    ck(retained["administrator-a"]===retained["administrator-b"],"CROSS-ADMINISTRATOR HIGHWATER EQUIVOCATION");
   return {ledger,seq,heads,challenges,retained};
  }catch(e){this.hold=true;halt(e.message);}
 }
 async admit(original){
  const {ledger,seq,heads,challenges,retained}=await this.reopen();
  try{
   const envelope=json(original);const statement=json(envelope.statement);
   ck(statement.administrator in seq,"unknown administrator");
   const x=await originalVerify(original,this.anchors[statement.administrator]);
   ck(x.sourceTip===this.sourceTip&&x.leftTip===this.leftTip&&x.rightTip===this.rightTip,"source mutation");
   ck(x.ordinal===seq[x.administrator]+1&&x.previous===heads[x.administrator],"stale or competing succession");
   ck(!challenges.has(x.challenge),"challenge replay");
   for(const v of Object.values(retained))if(v!==null)ck(x.retainedTip===v,"cross-admin highwater disagreement");
   const r=await ledger.append({kind:"observe",evidence:[x.leftTip,x.rightTip],
      note:canonical({domain:D,original})});
   const snapshot=ledger.snapshot();await this.store.write(snapshot);
   ck(canonical(await this.store.read())===canonical(snapshot),"post-write readback mismatch");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;halt(e.message);}
 }
 async status(){
  const x=await this.reopen();
  return {signedHighwaterResponses:x.ledger.records.length,epochs:x.seq,
   independentAdministrationProven:false,externalFinality:"HOLD",deployment:"HOLD"};
 }
}
export function memoryHighwaterStore(maxRecords=1311){
 let state={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(state)},async write(x){state=structuredClone(x)}};
}
