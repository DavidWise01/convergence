/* BRACE v4 — signed conflict reconciliation sidecar.
 * The source v3 ledger stays append-only and unchanged. An evaluator signature
 * authenticates the enrolled key, NOT administrative independence or truth.
 */
import {BraceLedger, BraceHold, canonical, sha256} from "./brace-ledger.mjs";
import {examineShadow} from "./brace-shadow-v3.mjs";
const DOMAIN="BRACE/RECONCILE/v4";
const HEX=/^[a-f0-9]{64}$/;
const hold=why=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+why);};
const check=(ok,why)=>{if(!ok)hold(why);};
const bytes=s=>new TextEncoder().encode(s);
const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
const fromHex=s=>{check(typeof s==="string" && /^[0-9a-f]+$/.test(s) && s.length%2===0,"bad hex");return new Uint8Array(s.match(/../g).map(x=>parseInt(x,16)));};
const isPlain=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const exact=(v,keys)=>check(isPlain(v)&&Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"noncanonical field set");
const parse=r=>{let x;try{x=JSON.parse(r.note);}catch{hold("invalid JSON");}check(canonical(x)===r.note,"noncanonical metadata");return x;};

async function enrolledKey(pubHex, trustedFingerprint) {
 check(typeof pubHex==="string"&&/^[0-9a-f]{64}$/.test(pubHex),"invalid Ed25519 public key");
 check(HEX.test(trustedFingerprint),"invalid evaluator key pin");
 check(await sha256(String.fromCharCode(...fromHex(pubHex)))===trustedFingerprint ||
       await sha256(pubHex)===trustedFingerprint,"evaluator key fingerprint mismatch");
 try {return await crypto.subtle.importKey("raw",fromHex(pubHex),{name:"Ed25519"},false,["verify"]);}
 catch {hold("Ed25519 unavailable");}
}
function findConflict(records,left,right){
 check(HEX.test(left)&&HEX.test(right)&&left!==right,"invalid conflict pointers");
 const map=new Map();
 for(const r of records){
   const x=parse(r);
   if(x.type==="claim")map.set(r.hash,x);
 }
 const a=map.get(left),b=map.get(right);
 check(a && b && a.domain==="BRACE/SHADOW/v3" && b.domain==="BRACE/SHADOW/v3" &&
       a.subject===b.subject && a.value!==b.value,"originals are not conflicting claims");
 return a.subject;
}
export function evaluationStatement({sourceTip,left,right,subject,decision,reason,nonce,ordinal,previous}){
 check(HEX.test(sourceTip) && HEX.test(left) && HEX.test(right),"invalid original pins");
 check(["prefer-left","prefer-right","unresolved"].includes(decision),"invalid evaluator verdict");
 check(typeof reason==="string"&&reason.length>=3&&reason.length<=240,"reason missing");
 check(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=120,"bad one-use nonce");
 check(Number.isSafeInteger(ordinal)&&ordinal>=1,"bad sequence");
 check(previous===null||HEX.test(previous),"invalid previous checkpoint");
 return canonical({domain:DOMAIN,sourceTip,left,right,subject,decision,reason,nonce,ordinal,previous});
}
async function evaluateReceipt(r, sourceRecords, sourceTip, key) {
 check(r.kind==="observe" && r.evidence.length===0,"unexpected receipt kind");
 const event=parse(r);
 exact(event,["domain","statement","signature"]);
 check(event.domain===DOMAIN && typeof event.statement==="string" && /^[0-9a-f]{128}$/.test(event.signature),"invalid signed evaluation");
 let statement;try{statement=JSON.parse(event.statement);}catch{hold("invalid statement");}
 check(canonical(statement)===event.statement,"noncanonical signed statement");
 exact(statement,["domain","sourceTip","left","right","subject","decision","reason","nonce","ordinal","previous"]);
 check(statement.domain===DOMAIN && statement.sourceTip===sourceTip &&
       statement.ordinal===r.seq && statement.previous===r.previous,"wrong source or predecessor");
 check(findConflict(sourceRecords,statement.left,statement.right)===statement.subject,"conflict mismatch");
 check(evaluationStatement(statement)===event.statement,"statement invalid");
 let ok;try{ok=await crypto.subtle.verify({name:"Ed25519"},key,fromHex(event.signature),bytes(event.statement));}
 catch{hold("signature verification failed");}
 check(ok,"invalid evaluator signature");
 return statement;
}
export class ReconciliationV4 {
 constructor({shadowStore,shadowTip,receiptStore,receiptTip,evaluatorPublicHex,evaluatorFingerprint,maxRecords=1311}){
   check(shadowStore?.read&&receiptStore?.read&&receiptStore?.write,"stores required");
   check(HEX.test(shadowTip),"pinned Shadow tip required");
   check(receiptTip===null||HEX.test(receiptTip),"invalid receipt highwater");
   this.shadowStore=shadowStore;this.shadowTip=shadowTip;this.receiptStore=receiptStore;
   this.receiptTip=receiptTip;this.evaluatorPublicHex=evaluatorPublicHex;
   this.evaluatorFingerprint=evaluatorFingerprint;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
   check(!this.hold,"session HOLD");
   try{
     const ss=await this.shadowStore.read();
     check(ss?.trustedTip===this.shadowTip,"Shadow tip rollback");
     const shadow=new BraceLedger(ss);await shadow.verify();examineShadow(shadow.records);
     const rs=await this.receiptStore.read();
     check(rs?.trustedTip===this.receiptTip&&rs?.maxRecords===this.maxRecords,"reconciliation highwater rollback");
     const ledger=new BraceLedger(rs);await ledger.verify();
     const key=await enrolledKey(this.evaluatorPublicHex,this.evaluatorFingerprint);
     const nonces=new Set(), decisions=new Map();
     for(const r of ledger.records){
       const x=await evaluateReceipt(r,shadow.records,this.shadowTip,key);
       check(!nonces.has(x.nonce),"signed nonce replay");nonces.add(x.nonce);
       const pair=[x.left,x.right].sort().join(":");
       check(!decisions.has(pair),"conflict already adjudicated");
       decisions.set(pair,x.decision);
     }
     return {ledger,shadow,decisions,key};
   }catch(e){this.hold=true;hold(e.message);}
 }
 async admit({left,right,decision,reason,nonce,signatureHex}){
   const {ledger,shadow,key}=await this.reopen();
   try{
     const statement=evaluationStatement({sourceTip:this.shadowTip,left,right,
       subject:findConflict(shadow.records,left,right),decision,reason,nonce,
       ordinal:ledger.records.length+1,previous:this.receiptTip});
     check(typeof signatureHex==="string" && /^[0-9a-f]{128}$/.test(signatureHex),"invalid original signature");
     check(await crypto.subtle.verify("Ed25519",key,fromHex(signatureHex),bytes(statement)),"signature mismatch");
     const record=await ledger.append({kind:"observe",
       note:canonical({domain:DOMAIN,statement,signature:signatureHex})});
     // Recheck all original signatures, source pins and duplicate decisions before persisting.
     const seen=new Set(),pairs=new Set();
     for(const r of ledger.records){
       const x=await evaluateReceipt(r,shadow.records,this.shadowTip,key);
       const pair=[x.left,x.right].sort().join(":");
       check(!seen.has(x.nonce)&&!pairs.has(pair),"replay or competing evaluation");
       seen.add(x.nonce);pairs.add(pair);
     }
     const snapshot=ledger.snapshot();
     await this.receiptStore.write(snapshot);
     check(canonical(await this.receiptStore.read())===canonical(snapshot),"retained readback mismatch");
     this.receiptTip=record.hash;
     return record;
   }catch(e){this.hold=true;hold(e.message);}
 }
 async status(){
   const x=await this.reopen();
   return {adjudications:x.decisions.size, shadowTip:this.shadowTip,
     receiptTip:this.receiptTip, independentAdministrationProven:false,
     externalFinality:"HOLD", automaticPromotion:false};
 }
}
export function memoryReceiptStore(maxRecords=1311){
 let state={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(state);},async write(v){state=structuredClone(v);}};
}
