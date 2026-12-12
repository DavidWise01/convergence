/* BRACE v29 — cold-start challenge/response above pinned v28 escrow.
 * Checks an externally pinned v28 snapshot on every reopen, signs a fresh
 * challenge with an independently enrolled recovery key, and requires two
 * escrow-root countersignatures. Operator independence remains unverified.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {ReciprocalEscrowV28} from "./brace-reciprocal-escrow-v28.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const D="BRACE/COLD-START/v29",H=/^[a-f0-9]{64}$/,ROLES=["escrow-a","escrow-b"];
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(v,m)=>{if(!v)stop(m);};
const exact=(o,k)=>ck(o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join("|")===k.slice().sort().join("|"),"unexpected original fields");
const parse=s=>{let v;try{v=JSON.parse(s);}catch{stop("invalid JSON");}ck(canonical(v)===s,"noncanonical original");return v;};
const bin=h=>{ck(typeof h==="string"&&/^(?:[a-f0-9]{2})+$/.test(h),"invalid hex");return Uint8Array.from(h.match(/../g).map(n=>parseInt(n,16)));};
export function coldStartChallenge({issuer,tip,version,snapshotSha,epoch,previous,nonce}){
 ck(typeof issuer==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(issuer),"issuer");
 ck(H.test(tip)&&H.test(snapshotSha)&&Number.isSafeInteger(version)&&version>=1,"source");
 ck(Number.isSafeInteger(epoch)&&epoch>=1&&epoch<=1311&&(previous===null||H.test(previous)),"epoch");
 ck(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"nonce");
 return canonical({domain:D+"/ISSUE",issuer,tip,version,snapshotSha,epoch,previous,nonce});
}
export function coldStartResponse({role,operator,issueSha,issuer,tip,version,snapshotSha,epoch,previous,nonce}){
 ck(ROLES.includes(role)&&typeof operator==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(operator),"role");
 coldStartChallenge({issuer,tip,version,snapshotSha,epoch,previous,nonce});
 ck(H.test(issueSha),"challenge commitment");
 return canonical({domain:D+"/RESPONSE",role,operator,issueSha,issuer,tip,version,snapshotSha,epoch,previous,nonce});
}
async function original(entry,host,anchor,transport,domain){
 exact(entry,["url","sha"]);exact(anchor,["publicHex","fingerprint"]);
 strictWitnessUrl(entry.url,host);
 ck(H.test(entry.sha)&&H.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
  await sha256(anchor.publicHex)===anchor.fingerprint,"untrusted signer");
 const a=await transport(entry.url,host),b=await transport(entry.url,host);
 ck(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length<=65536&&b.length<=65536&&
   Buffer.from(a).equals(Buffer.from(b)),"original equivocation");
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(a);}catch{stop("UTF-8");}
 ck(await sha256(raw)===entry.sha,"original SHA mismatch");
 const env=parse(raw);exact(env,["statement","signature"]);
 ck(typeof env.statement==="string"&&/^[a-f0-9]{128}$/.test(env.signature),"signature shape");
 const s=parse(env.statement);ck(s.domain===domain,"wrong signed domain");
 let verified=false;try{
  const key=await crypto.subtle.importKey("raw",bin(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  verified=await crypto.subtle.verify("Ed25519",key,bin(env.signature),new TextEncoder().encode(env.statement));
 }catch{stop("Ed25519 unavailable");}
 ck(verified,"forged original");return {s,statement:env.statement};
}
export class ColdStartRecoveryV29{
 constructor({v28Config,v28Tip,issuerName,issuerHost,issuerAnchor,fetchBytes,databasePath,trustedTip=null,maxRecords=1311}){
  ck(v28Config&&H.test(v28Tip)&&typeof fetchBytes==="function"&&typeof databasePath==="string"&&
    databasePath!==v28Config.databasePath,"pinned v28 source");
  ck(typeof issuerName==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(issuerName),"issuer");
  strictWitnessUrl("https://"+issuerHost+"/issue",issuerHost);
  const upstreamHosts=[...Object.values(v28Config.escrowHosts),...Object.values(v28Config.v27Config.holderHosts),
   v28Config.v27Config.v26Config.issuerHost,
   ...Object.values(v28Config.v27Config.v26Config.v25Config.v24Config.v23Config.hosts)];
  ck(!upstreamHosts.includes(issuerHost)&&issuerAnchor&&
    !Object.values(v28Config.escrowKeys).some(x=>x.publicHex===issuerAnchor.publicHex),"issuer reuses escrow authority");
  ck(trustedTip===null||H.test(trustedTip),"audit tip");
  Object.assign(this,{v28Config,v28Tip,issuerName,issuerHost,issuerAnchor,fetchBytes,
    databasePath,tip:trustedTip,maxRecords,hold:false});
 }
 async source(){
  await new ReciprocalEscrowV28({...this.v28Config,trustedTip:this.v28Tip}).reopen();
  const read=sqliteCommand(this.v28Config.databasePath,{op:"read"});
  ck(read.snapshot?.trustedTip===this.v28Tip&&read.version>=1,"v28 source missing/rollback");
  return {version:read.version,snapshotSha:await sha256(canonical(read.snapshot))};
 }
 async verify(bundle,epoch,previous,used,source){
  exact(bundle,["issue","escrow-a","escrow-b"]);
  const issue=await original(bundle.issue,this.issuerHost,this.issuerAnchor,this.fetchBytes,D+"/ISSUE");
  exact(issue.s,["domain","issuer","tip","version","snapshotSha","epoch","previous","nonce"]);
  const s=issue.s;
  ck(coldStartChallenge(s)===issue.statement&&s.issuer===this.issuerName&&
    s.tip===this.v28Tip&&s.version===source.version&&s.snapshotSha===source.snapshotSha&&
    s.epoch===epoch&&s.previous===previous&&!used.has(s.nonce),"issuer challenge replay/stale");
  for(const role of ROLES){
   ck(bundle[role].url!==bundle.issue.url&&bundle[role].sha!==bundle.issue.sha,"same original");
   const r=await original(bundle[role],this.v28Config.escrowHosts[role],
    this.v28Config.escrowKeys[role],this.fetchBytes,D+"/RESPONSE");
   exact(r.s,["domain","role","operator","issueSha","issuer","tip","version","snapshotSha","epoch","previous","nonce"]);
   ck(coldStartResponse(r.s)===r.statement&&r.s.role===role&&
     r.s.operator===this.v28Config.escrowOperators[role]&&r.s.issueSha===bundle.issue.sha&&
     r.s.issuer===s.issuer&&r.s.tip===s.tip&&r.s.version===s.version&&
     r.s.snapshotSha===s.snapshotSha&&r.s.epoch===s.epoch&&
     r.s.previous===s.previous&&r.s.nonce===s.nonce,"response does not name exact issued challenge");
  }
  ck(bundle["escrow-a"].url!==bundle["escrow-b"].url&&
    bundle["escrow-a"].sha!==bundle["escrow-b"].sha,"escrow responses duplicate");
  return s.nonce;
 }
 async reopen(){
  ck(!this.hold,"session HOLD");
  try{
   const source=await this.source();
   const read=sqliteCommand(this.databasePath,{op:"read"});
   ck(read.snapshot?.trustedTip===this.tip&&read.snapshot.maxRecords===this.maxRecords,"cold-start highwater rollback");
   const ledger=new BraceLedger(read.snapshot);await ledger.verify();
   const used=new Set();
   for(let i=0;i<ledger.records.length;i++){
    const r=ledger.records[i],n=parse(r.note);
    exact(n,["domain","issueUrl","issueSha","aUrl","aSha","bUrl","bSha"]);
    ck(r.kind==="observe"&&r.evidence.length===2&&n.domain===D&&
      n.issueSha===r.evidence[0]&&
      await sha256(canonical([n.aSha,n.bSha]))===r.evidence[1],"historical cold-start receipt corrupted");
    const nonce=await this.verify({issue:{url:n.issueUrl,sha:n.issueSha},
      "escrow-a":{url:n.aUrl,sha:n.aSha},"escrow-b":{url:n.bUrl,sha:n.bSha}},i+1,r.previous,used,source);
    used.add(nonce);
   }
   return {ledger,version:read.version,used,source};
  }catch(e){this.hold=true;stop(e.message);}
 }
 async consume(bundle){
  const {ledger,version,used,source}=await this.reopen();
  try{
   await this.verify(bundle,ledger.records.length+1,ledger.trustedTip,used,source);
   const a=bundle["escrow-a"],b=bundle["escrow-b"],issue=bundle.issue;
   const r=await ledger.append({kind:"observe",
    evidence:[issue.sha,await sha256(canonical([a.sha,b.sha]))],
    note:canonical({domain:D,issueUrl:issue.url,issueSha:issue.sha,aUrl:a.url,aSha:a.sha,bUrl:b.url,bSha:b.sha})});
   const snap=ledger.snapshot();
   ck(await sqliteCASStore(this.databasePath).compareAndSwap(version,snap)===true,"competing cold-start CAS");
   const check=sqliteCommand(this.databasePath,{op:"read"});
   ck(check.version===version+1&&canonical(check.snapshot)===canonical(snap),"ambiguous cold-start readback");
   this.tip=r.hash;return r;
  }catch(e){this.hold=true;stop(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {coldStartReceipts:ledger.records.length,issuerAndTwoEscrowSignaturesVerified:true,
   independentAdministrationProven:false,independentColdStartProven:false,externalFinality:"HOLD"};
 }
}
