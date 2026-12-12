/* BRACE v26 — issuer-signed one-use recovery challenge plus dual operator responses.
 * Historical v25 is requalified before each admission and restart. Each
 * response binds the exact issuer original, challenge, and retained v25 tip.
 * Synthetic key roles are NOT independently operated custody.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {OperatorCustodyV25} from "./brace-operator-custody-v25.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/RECOVERY-CHALLENGE/v26",H=/^[a-f0-9]{64}$/,ROLES=["witness-a","witness-b"];
const halt=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const must=(v,m)=>{if(!v)halt(m);};
const exact=(x,keys)=>must(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"unexpected recovery fields");
const parse=s=>{let o;try{o=JSON.parse(s);}catch{halt("invalid JSON");}
 must(canonical(o)===s,"noncanonical recovery original");return o;};
const hex=s=>{must(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid hex");
 return Uint8Array.from(s.match(/../g).map(v=>parseInt(v,16)));};
export function challengeStatement({issuer,sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce}){
 must(typeof issuer==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(issuer),"issuer identity");
 must(H.test(sourceTip)&&H.test(snapshotSha)&&Number.isSafeInteger(sourceVersion)&&sourceVersion>=1,
  "source commitment invalid");
 must(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),
  "challenge epoch/predecessor invalid");
 must(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"challenge nonce invalid");
 return canonical({domain:D+"/ISSUE",issuer,sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce});
}
export function recoveryStatement({role,operator,issuerSha,issuer,sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce}){
 must(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),
 "recovery role/operator invalid");
 challengeStatement({issuer,sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce});
 must(H.test(issuerSha),"original issuer digest absent");
 return canonical({domain:D+"/RESPONSE",role,operator,issuerSha,issuer,
  sourceTip,sourceVersion,snapshotSha,epoch,previous,nonce});
}
async function signed(url,sha,host,anchor,fetchBytes,domain){
 strictWitnessUrl(url,host);
 exact(anchor,["publicHex","fingerprint"]);
 must(H.test(sha)&&H.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
  await sha256(anchor.publicHex)===anchor.fingerprint,"missing out-of-band signing key");
 const a=await fetchBytes(url,host),b=await fetchBytes(url,host);
 must(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&
  b.length<=65536&&Buffer.from(a).equals(Buffer.from(b)),"original response equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}catch{halt("invalid UTF-8 original");}
 must(await sha256(raw)===sha,"original SHA-256 mismatch");
 const env=parse(raw);exact(env,["statement","signature"]);
 must(typeof env.statement==="string"&&typeof env.signature==="string"&&
  /^[a-f0-9]{128}$/.test(env.signature),"signature shape");
 const s=parse(env.statement);
 must(s.domain===domain,"signed domain substitution");
 let valid=false;try{
  const key=await crypto.subtle.importKey("raw",hex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  valid=await crypto.subtle.verify("Ed25519",key,hex(env.signature),
   new TextEncoder().encode(env.statement));
 }catch{halt("signature verifier unavailable");}
 must(valid,"invalid original signature");
 return {s,text:env.statement};
}
export class RecoveryChallengeV26 {
 constructor({v25Config,v25Tip,issuerAnchor,issuerName,issuerHost,fetchBytes,
  databasePath,trustedTip=null,maxRecords=1311}){
  must(v25Config&&H.test(v25Tip)&&issuerAnchor&&typeof fetchBytes==="function"&&
   typeof databasePath==="string"&&databasePath!==v25Config.databasePath,"pinned v25 recovery required");
  must(typeof issuerName==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(issuerName),"issuer required");
  strictWitnessUrl("https://"+issuerHost+"/challenge",issuerHost);
  must(issuerHost!==v25Config.v24Config.v23Config.hosts["witness-a"]&&
   issuerHost!==v25Config.v24Config.v23Config.hosts["witness-b"],"issuer host reused");
  must(issuerAnchor.publicHex!==v25Config.v24Config.roots["witness-a"].publicHex&&
   issuerAnchor.publicHex!==v25Config.v24Config.roots["witness-b"].publicHex,"issuer key reused");
  must(trustedTip===null||H.test(trustedTip),"caller highwater missing");
  Object.assign(this,{v25Config,v25Tip,issuerAnchor,issuerName,issuerHost,fetchBytes,
   databasePath,tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new OperatorCustodyV25({...this.v25Config,trustedTip:this.v25Tip}).reopen();
  const x=sqliteCommand(this.v25Config.databasePath,{op:"read"});
  must(x.snapshot?.trustedTip===this.v25Tip&&x.version>=1,"v25 source highwater mismatch");
  return {version:x.version,snapshotSha:await sha256(canonical(x.snapshot))};
 }
 async verifyBundle(bundle,epoch,previous,seen,src){
  exact(bundle,["issue","witness-a","witness-b"]);
  for(const role of ["issue",...ROLES])exact(bundle[role],["url","sha"]);
  const issue=await signed(bundle.issue.url,bundle.issue.sha,this.issuerHost,
    this.issuerAnchor,this.fetchBytes,D+"/ISSUE");
  exact(issue.s,["domain","issuer","sourceTip","sourceVersion","snapshotSha","epoch","previous","nonce"]);
  must(challengeStatement(issue.s)===issue.text&&issue.s.issuer===this.issuerName&&
   issue.s.sourceTip===this.v25Tip&&issue.s.sourceVersion===src.version&&
   issue.s.snapshotSha===src.snapshotSha&&issue.s.epoch===epoch&&
   issue.s.previous===previous&&!seen.has(issue.s.nonce),"stale or replayed issuer challenge");
  for(const role of ROLES){
   const root=this.v25Config.v24Config.roots[role];
   const host=this.v25Config.v24Config.v23Config.hosts[role];
   must(bundle[role].url!==bundle.issue.url&&bundle[role].sha!==bundle.issue.sha,
    "issuer response reused");
   const response=await signed(bundle[role].url,bundle[role].sha,host,root,
    this.fetchBytes,D+"/RESPONSE");
   exact(response.s,["domain","role","operator","issuerSha","issuer","sourceTip","sourceVersion",
    "snapshotSha","epoch","previous","nonce"]);
   must(recoveryStatement(response.s)===response.text&&response.s.role===role&&
    response.s.operator===this.v25Config.v24Config.operators[role]&&
    response.s.issuerSha===bundle.issue.sha&&
    response.s.issuer===issue.s.issuer&&response.s.nonce===issue.s.nonce&&
    response.s.sourceTip===issue.s.sourceTip&&response.s.sourceVersion===issue.s.sourceVersion&&
    response.s.snapshotSha===issue.s.snapshotSha&&response.s.epoch===epoch&&
    response.s.previous===previous,"operator response not bound to exact challenge");
  }
  must(bundle["witness-a"].url!==bundle["witness-b"].url&&
   bundle["witness-a"].sha!==bundle["witness-b"].sha,"operators share original");
  return issue.s.nonce;
 }
 async reopen(){
  must(!this.hold,"session HOLD");
  try{
   const src=await this.source();
   const x=sqliteCommand(this.databasePath,{op:"read"});
   must(x.snapshot?.trustedTip===this.tip&&x.snapshot.maxRecords===this.maxRecords,
    "recovery highwater rollback");
   const ledger=new BraceLedger(x.snapshot);await ledger.verify();
   const seen=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i];
    must(r.kind==="observe"&&r.evidence.length===2,"invalid recovery receipt");
    const note=parse(r.note);exact(note,["domain","issueUrl","issueSha","aUrl","aSha","bUrl","bSha"]);
    must(note.domain===D&&note.issueSha===r.evidence[0]&&
     await sha256(canonical([note.aSha,note.bSha]))===r.evidence[1],
      "recovery digest registry mismatch");
    const nonce=await this.verifyBundle({issue:{url:note.issueUrl,sha:note.issueSha},
     "witness-a":{url:note.aUrl,sha:note.aSha},
     "witness-b":{url:note.bUrl,sha:note.bSha}},i+1,r.previous,seen,src);
    seen.add(nonce);
   }
   return {ledger,version:x.version,seen,src};
  }catch(e){this.hold=true;halt(e.message);}
 }
 async consume(bundle){
  const {ledger,version,seen,src}=await this.reopen();
  try{
   await this.verifyBundle(bundle,ledger.records.length+1,ledger.trustedTip,seen,src);
   const a=bundle["witness-a"],b=bundle["witness-b"],issue=bundle.issue;
   const r=await ledger.append({kind:"observe",
    evidence:[issue.sha,await sha256(canonical([a.sha,b.sha]))],
    note:canonical({domain:D,issueUrl:issue.url,issueSha:issue.sha,
      aUrl:a.url,aSha:a.sha,bUrl:b.url,bSha:b.sha})});
   const snap=ledger.snapshot();
   must(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,
    "competing challenge consumption");
   const back=sqliteCommand(this.databasePath,{op:"read"});
   must(back.version===version+1&&canonical(back.snapshot)===canonical(snap),
    "ambiguous recovery consumption acknowledgment");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;halt(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {consumedChallenges:ledger.records.length,authenticatedThreeRoleProtocol:true,
   independentlyOperatedServicesProven:false,externalFinality:"HOLD"};
 }
}
