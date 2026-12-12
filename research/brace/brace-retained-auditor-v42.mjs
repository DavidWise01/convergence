/* BRACE v42 — SQLite CAS retained auditor succession highwater.
 * v41 qualification is compulsory before every retained admission.
 * Trusted SQLite tip MUST be supplied out-of-band by caller on every reopen.
 * Hard process exit != power-loss evidence; off-host finality stays HOLD.
 */
import {BraceHold,BraceLedger,canonical} from "./brace-ledger.mjs";
import {sqliteCASStore} from "./brace-sqlite-v15.mjs";
import {verifyAuditorSuccessionV41} from "./brace-auditor-succession-v41.mjs";
const H=/^[0-9a-f]{64}$/;
const stop=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const ck=(x,m)=>{if(!x)stop(m);};
const parse=s=>{let v;try{v=JSON.parse(s);}catch{stop("invalid retained auditor receipt");}
 ck(canonical(v)===s,"noncanonical retained auditor receipt");return v;};
export class RetainedAuditorHighwaterV42{
 constructor({databasePath,trustedStoredTip,sourceArgs,sourceVerifier=verifyAuditorSuccessionV41,allowInjectedVerifier=false}){
  ck(typeof databasePath==="string"&&databasePath.endsWith(".sqlite"),
    "durable SQLite path required");
  ck(trustedStoredTip===null||H.test(trustedStoredTip),
    "caller-pinned retained database tip invalid");
  ck(sourceArgs&&typeof sourceArgs==="object"&&typeof sourceVerifier==="function",
    "signed source verification missing");
  ck(sourceVerifier===verifyAuditorSuccessionV41||allowInjectedVerifier===true,
    "injected verifier requires explicit test mode");
  this.store=sqliteCASStore(databasePath);
  this.trustedStoredTip=trustedStoredTip;
  this.sourceArgs=sourceArgs;this.sourceVerifier=sourceVerifier;
  this.held=false;
 }
 async reopen(){
  ck(!this.held,"session HOLD");
  try{
   const state=await this.store.read();
   const l=new BraceLedger({...state.snapshot});
   ck(l.trustedTip===this.trustedStoredTip,
     "retained SQLite highwater differs from independent caller pin");
   await l.verify();
   let last=null;
   for(let i=0;i<l.records.length;i++){
    const record=l.records[i];
    ck(record.kind==="observe"&&record.evidence.length===0,
      "unexpected retained auditor record kind");
    const n=parse(record.note);
    ck(Object.keys(n).sort().join("|")==="epoch|previousCheckpoint|retainedTip|sourceASha|sourceBSha",
      "unexpected retained auditor data");
    ck(Number.isSafeInteger(n.epoch)&&n.epoch>=2&&n.epoch<=1311&&
      H.test(n.previousCheckpoint)&&H.test(n.retainedTip)&&
      H.test(n.sourceASha)&&H.test(n.sourceBSha),"invalid retained successor fields");
    if(last)ck(n.epoch===last.epoch+1&&n.previousCheckpoint===l.records[i-1].hash,
      "retained auditor succession fork or missing epoch");
    last=n;
   }
   return {state,ledger:l,last};
  }catch(e){this.held=true;stop(e.message);}
 }
 async consume(){
  ck(!this.held,"session HOLD");
  try{
   const qualified=await this.sourceVerifier(this.sourceArgs);
   ck(qualified?.status==="SIGNED_AUDITOR_SUCCESSION_VERIFIED_FINALITY_HOLD"&&
     qualified.predecessorVerified===true&&qualified.signedSuccessorOriginals===2,
     "upstream v41 source not fully qualified");
   const {state,ledger,last}=await this.reopen();
   const source=this.sourceArgs;
   ck(H.test(source.previousCheckpoint)&&H.test(source.manifest?.retainedTip)&&
     Number.isSafeInteger(source.expectedEpoch)&&source.expectedEpoch>=2&&
     source.expectedEpoch<=1311,"untrusted source pins");
   ck(source.successors&&H.test(source.successors["source-a"]?.sha)&&
     H.test(source.successors["source-b"]?.sha),"source original pins absent");
   ck(source.expectedEpoch===(last?last.epoch+1:2),
     "stale or skipped retained auditor epoch");
   ck(source.previousCheckpoint===(last?ledger.records.at(-1).hash:source.previousCheckpoint),
     "signed source predecessor differs from retained local highwater");
   const note=canonical({epoch:source.expectedEpoch,
     previousCheckpoint:source.previousCheckpoint,retainedTip:source.manifest.retainedTip,
     sourceASha:source.successors["source-a"].sha,sourceBSha:source.successors["source-b"].sha});
   ck(!ledger.records.some(r=>r.note===note),"replayed retained source original");
   const appended=await ledger.append({kind:"observe",note,evidence:[]});
   ck(await this.store.compareAndSwap(state.version,{
    trustedTip:ledger.trustedTip,records:ledger.records,maxRecords:ledger.maxRecords
   }),"retained SQLite CAS conflict (no source acknowledged)");
   return {retainedReceiptHash:appended.hash,epoch:source.expectedEpoch,
    localDurabilityProtocol:"SQLITE_WAL_FULL_CAS",syntheticSourceMode:
     qualified.syntheticTestMode===true,
    independentPhysicalRetentionProven:false,externalFinality:"HOLD"};
  }catch(e){this.held=true;stop(e.message);}
 }
}
