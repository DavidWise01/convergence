/* BRACE v6: two-key, caller-pinned signed witness succession.
 * No key creation or signing in production verifier. No independence inference.
 * Modelled store and source callback must be replaced by independently governed evidence.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
const DOMAIN="BRACE/WITNESS/v6",HEX=/^[a-f0-9]{64}$/;
const fail=why=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+why);};
const check=(v,why)=>{if(!v)fail(why);};
const toBytes=s=>new TextEncoder().encode(s);
const fromHex=s=>{check(typeof s==="string"&&/^(?:[0-9a-f]{2})+$/.test(s),"bad hex");return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
const exact=(v,keys)=>check(v!==null&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===keys.slice().sort().join("|"),"unexpected fields");
async function keyFor(pub,fp){
 check(typeof pub==="string"&&/^[a-f0-9]{64}$/.test(pub)&&HEX.test(fp),"invalid enrolled key");
 check(await sha256(pub)===fp,"caller key fingerprint mismatch");
 try{return await crypto.subtle.importKey("raw",fromHex(pub),{name:"Ed25519"},false,["verify"]);}
 catch{fail("unavailable Ed25519 verifier");}
}
async function verifySig(key,statement,signature){
 check(typeof signature==="string"&&/^[a-f0-9]{128}$/.test(signature),"signature encoding");
 let ok=false;
 try{ok=await crypto.subtle.verify({name:"Ed25519"},key,fromHex(signature),toBytes(statement));}
 catch{fail("signature verification error");}
 check(ok,"invalid signature");
}
export function challengeStatement({witness,nonce,sourceTip}){
 check(typeof witness==="string"&&/^[a-z0-9_-]{2,64}$/.test(witness),"witness identity");
 check(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"challenge nonce");
 check(HEX.test(sourceTip),"source highwater");
 return canonical({domain:DOMAIN+"/ENROLL",witness,nonce,sourceTip});
}
export function checkpointStatement({witness,ordinal,previous,nonce,sourceTip}){
 check(typeof witness==="string"&&/^[a-z0-9_-]{2,64}$/.test(witness),"witness identity");
 check(Number.isSafeInteger(ordinal)&&ordinal>0&&ordinal<=1311,"checkpoint ordinal");
 check(previous===null||HEX.test(previous),"previous checkpoint digest");
 check(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"checkpoint nonce");
 check(HEX.test(sourceTip),"pinned v5 source");
 return canonical({domain:DOMAIN+"/CHECKPOINT",witness,ordinal,previous,nonce,sourceTip});
}
const parse=r=>{let v;try{v=JSON.parse(r.note);}catch{fail("malformed record");}
 check(canonical(v)===r.note,"record must be canonical");return v;};

export class CustodyV6{
 constructor({sourceTip,sourceVerify,store,trustedTip,anchors,maxRecords=1311}){
  check(HEX.test(sourceTip)&&typeof sourceVerify==="function","caller v5 source required");
  check(store?.read&&store?.write,"explicit witness archive required");
  check(trustedTip===null||HEX.test(trustedTip),"caller highwater");
  check(anchors&&Object.keys(anchors).sort().join("|")==="witness-a|witness-b","two distinct witness names required");
  check(anchors["witness-a"].publicHex!==anchors["witness-b"].publicHex,"same public key");
  this.sourceTip=sourceTip;this.sourceVerify=sourceVerify;this.store=store;
  this.tip=trustedTip;this.anchors=anchors;this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  check(!this.hold,"session HOLD");
  try{
   // Caller must actually revalidate the original v1-v5 chain here.
   check(await this.sourceVerify(this.sourceTip)===true,"source v5 validation failed");
   const keys={};
   for(const witness of ["witness-a","witness-b"]){
    const a=this.anchors[witness];
    exact(a,["publicHex","fingerprint","challengeNonce","challengeSignature"]);
    keys[witness]=await keyFor(a.publicHex,a.fingerprint);
    await verifySig(keys[witness],challengeStatement({witness,nonce:a.challengeNonce,
       sourceTip:this.sourceTip}),a.challengeSignature);
   }
   const snap=await this.store.read();
   check(snap?.trustedTip===this.tip&&snap.maxRecords===this.maxRecords,"witness highwater rollback");
   const ledger=new BraceLedger(snap);await ledger.verify();
   const ordinal={"witness-a":0,"witness-b":0},heads={"witness-a":null,"witness-b":null};
   const nonces=new Set(),signed=new Set();
   for(const r of ledger.records){
    check(r.kind==="observe"&&r.evidence.length===0,"invalid witness record");
    const p=parse(r);exact(p,["domain","statement","signature"]);
    check(p.domain===DOMAIN,"record domain mismatch");
    let s;try{s=JSON.parse(p.statement);}catch{fail("invalid signed statement");}
    exact(s,["domain","witness","ordinal","previous","nonce","sourceTip"]);
    check(checkpointStatement(s)===p.statement&&s.domain===DOMAIN+"/CHECKPOINT","signed statement mismatch");
    check(s.sourceTip===this.sourceTip && s.witness in keys,"source or issuer mismatch");
    check(s.ordinal===ordinal[s.witness]+1 && s.previous===heads[s.witness],"per-witness predecessor");
    check(!nonces.has(s.nonce),"one-use nonce replay");nonces.add(s.nonce);
    check(!signed.has(p.statement),"signed original replay");signed.add(p.statement);
    await verifySig(keys[s.witness],p.statement,p.signature);
    ordinal[s.witness]++;heads[s.witness]=r.hash;
   }
   return {ledger,keys,ordinal,heads};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async admit({witness,nonce,signature}){
  const {ledger,keys,ordinal,heads}=await this.reopen();
  try{
   check(witness in keys,"unknown witness");
   check(!ledger.records.some(r=>{const e=parse(r);const signed=JSON.parse(e.statement);return signed.nonce===nonce;}),"one-use nonce replay");
   const statement=checkpointStatement({witness,nonce,sourceTip:this.sourceTip,
     ordinal:ordinal[witness]+1,previous:heads[witness]});
   await verifySig(keys[witness],statement,signature);
   const r=await ledger.append({kind:"observe",note:canonical({domain:DOMAIN,statement,signature})});
   const snap=ledger.snapshot();await this.store.write(snap);
   check(canonical(await this.store.read())===canonical(snap),"witness original readback mismatch");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const {ordinal}=await this.reopen();
  return {ordinal,retainedTip:this.tip,independentAdministrationProven:false,
   independentCustody:"UNVERIFIED",externalFinality:"HOLD",deployment:"HOLD"};
 }
}
export function memoryCustodyStore(maxRecords=1311){
 let snap={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(snap)},async write(next){snap=structuredClone(next)}};
}
