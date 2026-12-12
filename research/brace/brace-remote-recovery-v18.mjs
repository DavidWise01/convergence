/* BRACE v18 — remote signed recovery-original qualification.
 * Out-of-band trust roots, challenge and immutable HTTPS digest MUST be supplied.
 * Revalidates remote original and actual SQLite snapshot on every reopen.
 * Signature validity does not prove separate administrator control.
 */
import {BraceLedger,BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {originalReadback} from "./brace-published-v5.mjs";
import {sqliteCommand,sqliteCASStore} from "./brace-sqlite-v15.mjs";
const H=/^[a-f0-9]{64}$/, D="BRACE/REMOTE-SIGNED-RECOVERY/v18";
const fail=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const need=(v,m)=>{if(!v)fail(m);};
const exact=(v,n)=>need(v&&typeof v==="object"&&!Array.isArray(v)&&
 Object.keys(v).sort().join("|")===n.slice().sort().join("|"),"unexpected signed original fields");
const parsed=s=>{let v;try{v=JSON.parse(s);}catch{fail("invalid JSON");}need(canonical(v)===s,"noncanonical JSON");return v;};
const decodeHex=s=>{need(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid hex");return Uint8Array.from(s.match(/../g).map(s=>parseInt(s,16)));};
async function verifyRemote({databasePath,url,expectedOriginalSha,anchor,sourceTip,nonce,custodian,fetchBytes}){
 const original=await originalReadback(url,expectedOriginalSha,fetchBytes);
 const env=parsed(original);exact(env,["statement","signature"]);
 need(typeof env.statement==="string"&&typeof env.signature==="string"&&/^[a-f0-9]{128}$/.test(env.signature),"bad signature");
 const stmt=parsed(env.statement);
 exact(stmt,["domain","custodian","sourceTip","trustedTip","version","snapshotSha","nonce"]);
 need(stmt.domain==="BRACE/SIGNED-RECOVERY/v17" && stmt.custodian===custodian &&
   stmt.sourceTip===sourceTip&&stmt.nonce===nonce,"untrusted remote source/challenge");
 need(H.test(stmt.sourceTip)&&H.test(stmt.trustedTip)&&H.test(stmt.snapshotSha)&&
   Number.isSafeInteger(stmt.version)&&stmt.version>=1&&typeof nonce==="string"&&
   nonce.length>=16&&nonce.length<=128,"invalid signed highwater");
 exact(anchor,["publicHex","fingerprint"]);
 need(/^[a-f0-9]{64}$/.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
   await sha256(anchor.publicHex)===anchor.fingerprint,"public-key substitution");
 let verified=false;
 try{
  const key=await crypto.subtle.importKey("raw",decodeHex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
  verified=await crypto.subtle.verify("Ed25519",key,decodeHex(env.signature),
    new TextEncoder().encode(env.statement));
 }catch{fail("Ed25519 verification unavailable");}
 need(verified,"signed remote original invalid");
 const disk=sqliteCommand(databasePath,{op:"read"});
 need(disk.version===stmt.version&&disk.snapshot?.trustedTip===stmt.trustedTip &&
   await sha256(canonical(disk.snapshot))===stmt.snapshotSha,"signed disk snapshot mismatch");
 return {original,originalSha:expectedOriginalSha,snapshotSha:stmt.snapshotSha,version:stmt.version};
}
export class RemoteRecoveryV18{
 constructor({databasePath,auditDatabasePath,sourceTip,anchor,custodian,nonce,url,
  expectedOriginalSha,fetchBytes,auditTip=null,maxRecords=1311}){
  need(H.test(sourceTip)&&H.test(expectedOriginalSha)&&typeof custodian==="string"&&
   typeof nonce==="string"&&typeof fetchBytes==="function","caller-pinned remote identity required");
  need(databasePath!==auditDatabasePath,"separate audit database path required");
  need(auditTip===null||H.test(auditTip),"invalid caller audit pin");
  this.config={databasePath,url,expectedOriginalSha,anchor,sourceTip,nonce,custodian,fetchBytes};
  this.auditDatabasePath=auditDatabasePath;this.auditTip=auditTip;
  this.maxRecords=maxRecords;this.hold=false;
 }
 async reopen(){
  need(!this.hold,"session HOLD");
  try{
   const proof=await verifyRemote(this.config);
   const state=sqliteCommand(this.auditDatabasePath,{op:"read"});
   need(state.snapshot.trustedTip===this.auditTip&&
     state.snapshot.maxRecords===this.maxRecords,"audit highwater mismatch");
   const ledger=new BraceLedger(state.snapshot);await ledger.verify();
   const seen=new Set();
   for(const r of ledger.records){
    need(r.kind==="observe"&&r.evidence.length===2,"invalid audit receipt");
    const x=parsed(r.note);
    exact(x,["domain","originalSha","snapshotSha","version","sourceTip","url","nonce","custodian"]);
    need(x.domain===D&&x.originalSha===r.evidence[0]&&
      x.snapshotSha===r.evidence[1]&&x.originalSha===proof.originalSha&&
      x.snapshotSha===proof.snapshotSha&&x.version===proof.version &&
      x.sourceTip===this.config.sourceTip&&x.url===this.config.url&&
      x.nonce===this.config.nonce&&x.custodian===this.config.custodian,
      "retained remote recovery witness mismatched");
    need(!seen.has(x.originalSha),"duplicate remote original");
    seen.add(x.originalSha);
   }
   return {state,ledger,proof,seen};
  }catch(e){this.hold=true;fail(e.message);}
 }
 async attest(){
  const {state,ledger,proof,seen}=await this.reopen();
  try{
   need(!seen.has(proof.originalSha),"remote original already attested");
   const r=await ledger.append({kind:"observe",evidence:[proof.originalSha,proof.snapshotSha],
    note:canonical({domain:D,originalSha:proof.originalSha,snapshotSha:proof.snapshotSha,
     version:proof.version,sourceTip:this.config.sourceTip,url:this.config.url,
     nonce:this.config.nonce,custodian:this.config.custodian})});
   const snap=ledger.snapshot();
   need(await sqliteCASStore(this.auditDatabasePath).compareAndSwap(state.version,snap)===true,
    "atomic audit CAS rejected");
   const read=sqliteCommand(this.auditDatabasePath,{op:"read"});
   need(read.version===state.version+1&&canonical(read.snapshot)===canonical(snap),
    "audit post-commit readback mismatch");
   this.auditTip=r.hash;return r;
  }catch(e){this.hold=true;fail(e.message);}
 }
 async status(){
  const {ledger}=await this.reopen();
  return {remoteOriginals:ledger.records.length,authenticatedEnrolledKey:true,
   separatelyAdministeredCustodyProven:false,externalFinality:"HOLD",deployment:"HOLD"};
 }
}
