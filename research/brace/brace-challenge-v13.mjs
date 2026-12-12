/* BRACE v13 — signed, challenge-bound custody responses.
 * An append-only issue/consume register survives restart ONLY if supplied
 * storage and external pins are actually durable. No automatic independence.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
const DOMAIN="BRACE/CHALLENGE-CONSUMPTION/v13",HEX=/^[0-9a-f]{64}$/;
const fail=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const must=(x,m)=>{if(!x)fail(m);};
const raw=s=>new TextEncoder().encode(s);
const fromHex=x=>{must(typeof x==="string"&&/^(?:[0-9a-f]{2})+$/.test(x),"invalid hex");return Uint8Array.from(x.match(/../g).map(v=>parseInt(v,16)));};
const obj=(x,fields)=>must(x&&Object.getPrototypeOf(x)===Object.prototype &&
 Object.keys(x).sort().join("|")===fields.slice().sort().join("|"),"unexpected metadata fields");
const parse=x=>{let a;try{a=JSON.parse(x);}catch{fail("invalid JSON");}
 must(canonical(a)===x,"noncanonical JSON");return a;};
const members=["administrator-a","administrator-b"];
export function challengeResponse({administrator,nonce,sourceTip,challengeReceipt,retainedTip}){
 must(members.includes(administrator),"unknown administrator");
 must(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"invalid challenge");
 must(HEX.test(sourceTip)&&HEX.test(challengeReceipt)&&HEX.test(retainedTip),"missing signed pointers");
 return canonical({domain:DOMAIN,administrator,nonce,sourceTip,challengeReceipt,retainedTip});
}
async function verifyEnvelope(original,anchor,request){
 const envelope=parse(original);obj(envelope,["statement","signature"]);
 must(typeof envelope.statement==="string"&&typeof envelope.signature==="string"&&/^[0-9a-f]{128}$/.test(envelope.signature),"invalid envelope");
 const statement=parse(envelope.statement);
 obj(statement,["domain","administrator","nonce","sourceTip","challengeReceipt","retainedTip"]);
 must(challengeResponse(statement)===envelope.statement,"wrong statement domain");
 must(statement.administrator===request.administrator&&statement.nonce===request.nonce &&
 statement.sourceTip===request.sourceTip&&statement.challengeReceipt===request.challengeReceipt &&
 statement.retainedTip===request.sourceTip,"stale or substituted response");
 let ok=false;
 try{const key=await crypto.subtle.importKey("raw",fromHex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
 ok=await crypto.subtle.verify("Ed25519",key,fromHex(envelope.signature),raw(envelope.statement));}
 catch{fail("Ed25519 verification error");}
 must(ok,"invalid original signature");
 return statement;
}
async function pinnedKey(anchor){
 obj(anchor,["publicHex","fingerprint"]);
 must(typeof anchor.publicHex==="string"&&/^[0-9a-f]{64}$/.test(anchor.publicHex) &&
 HEX.test(anchor.fingerprint) && await sha256(anchor.publicHex)===anchor.fingerprint,
 "caller key fingerprint mismatch");
}
export class SignedCustodyV13{
 constructor({sourceTip,sourceVerify,anchors,store,trustedTip,fetchSigned,maxRecords=1311}){
  must(HEX.test(sourceTip)&&typeof sourceVerify==="function","v12 highwater and source requalification required");
  must(anchors&&Object.keys(anchors).sort().join("|")==="administrator-a|administrator-b","two enrollment slots required");
  must(anchors["administrator-a"].publicHex!==anchors["administrator-b"].publicHex,"same enrolled signing key");
  must(store?.read&&store?.write&&typeof fetchSigned==="function","storage and signed-response adapter required");
  must(trustedTip===null||HEX.test(trustedTip),"invalid caller highwater");
  this.sourceTip=sourceTip;this.sourceVerify=sourceVerify;this.anchors=anchors;
  this.store=store;this.tip=trustedTip;this.fetchSigned=fetchSigned;
  this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  must(!this.hold,"session held");
  try{
   must(await this.sourceVerify(this.sourceTip)===true,"source v12 original requalification failed");
   for(const w of members)await pinnedKey(this.anchors[w]);
   const snapshot=await this.store.read();
   must(snapshot?.trustedTip===this.tip&&snapshot.maxRecords===this.maxRecords,"retained challenge highwater mismatch");
   const ledger=new BraceLedger(snapshot);await ledger.verify();
   const issues=new Map(),used=new Set(),consumed=new Set();
   for(const record of ledger.records){
    const note=parse(record.note);
    if(note.type==="issue"){
     obj(note,["domain","type","administrator","nonce","sourceTip"]);
     must(record.kind==="observe"&&record.evidence.length===0&&note.domain===DOMAIN&&
       members.includes(note.administrator)&&note.sourceTip===this.sourceTip&&
       typeof note.nonce==="string"&&note.nonce.length>=16&&note.nonce.length<=128,"bad issue");
     must(!used.has(note.nonce),"challenge replay");used.add(note.nonce);
     issues.set(record.hash,{administrator:note.administrator,nonce:note.nonce});
    } else if(note.type==="consume"){
     obj(note,["domain","type","issue","original"]);
     must(note.domain===DOMAIN&&record.kind==="write"&&record.evidence.length===1&&
       record.evidence[0]===note.issue&&!consumed.has(note.issue),"replayed or unissued consumption");
     const issue=issues.get(note.issue);must(issue,"consumption missing issue");
     await verifyEnvelope(note.original,this.anchors[issue.administrator],{
       ...issue,sourceTip:this.sourceTip,challengeReceipt:note.issue});
     consumed.add(note.issue);
    } else fail("unknown challenge record type");
   }
   return {ledger,issues,consumed,used};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async append(event){
  const {ledger}=await this.reopen();
  try{
   const record=await ledger.append(event);
   // Verify all event semantics before writing any new bytes.
   const snap=ledger.snapshot();
   const old=await this.store.read();
   await this.store.write(snap);
   try{
    must(canonical(await this.store.read())===canonical(snap),"challenge store readback mismatch");
    this.tip=record.hash;
    await this.reopen();
    return record;
   }catch(e){this.hold=true;fail(e.message);}
  }catch(e){this.hold=true;fail(e.message);}
 }
 async issue(administrator,nonce){
  const {used}=await this.reopen();
  must(members.includes(administrator)&&typeof nonce==="string"&&nonce.length>=16&&
   nonce.length<=128&&!used.has(nonce),"invalid or replayed one-use challenge");
  return this.append({kind:"observe",note:canonical({domain:DOMAIN,type:"issue",administrator,nonce,sourceTip:this.sourceTip})});
 }
 async consume(issueHash){
  const {issues,consumed}=await this.reopen();
  must(HEX.test(issueHash)&&issues.has(issueHash)&&!consumed.has(issueHash),"missing or consumed challenge");
  const issue=issues.get(issueHash);
  try{
   const original1=await this.fetchSigned(issue.administrator,{...issue,sourceTip:this.sourceTip,challengeReceipt:issueHash});
   const original2=await this.fetchSigned(issue.administrator,{...issue,sourceTip:this.sourceTip,challengeReceipt:issueHash});
   must(typeof original1==="string"&&original1.length<=1048576&&original1===original2,"signed endpoint equivocation");
   await verifyEnvelope(original1,this.anchors[issue.administrator],{...issue,sourceTip:this.sourceTip,challengeReceipt:issueHash});
   return this.append({kind:"write",evidence:[issueHash],note:canonical({domain:DOMAIN,type:"consume",issue:issueHash,original:original1})});
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const {issues,consumed}=await this.reopen();
  return {issued:issues.size,consumed:consumed.size,pending:issues.size-consumed.size,
   independentAdministrationProven:false,crashSafeConsumptionProven:false,externalFinality:"HOLD"};
 }
}
export function memoryChallengeStore(maxRecords=1311){
 let s={trustedTip:null,records:[],maxRecords};
 return {async read(){return structuredClone(s)},async write(x){s=structuredClone(x)}};
}
