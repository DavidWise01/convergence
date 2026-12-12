/* BRACE v17 — signed recovery pin with caller-enrolled external authority.
 * A signature authenticates an enrolled key, not administrative independence.
 * The pin is read twice; source, nonce, SQLite version, tip and full snapshot
 * digest are bound. No automatic rollback or authorization to modify.
 */
import {readFileSync} from "node:fs";
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
const DOMAIN="BRACE/SIGNED-RECOVERY/v17",H=/^[0-9a-f]{64}$/;
const fail=x=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+x);};
const check=(v,x)=>{if(!v)fail(x);};
const exact=(o,k)=>check(o&&typeof o==="object"&&!Array.isArray(o)&&
 Object.keys(o).sort().join("|")===k.slice().sort().join("|"),"unexpected signed pin fields");
const parse=s=>{let x;try{x=JSON.parse(s);}catch{fail("malformed original");}
 check(canonical(x)===s,"noncanonical original");return x;};
const hex=s=>{check(typeof s==="string"&&/^(?:[a-f0-9]{2})+$/.test(s),"invalid hex");
 return Uint8Array.from(s.match(/../g).map(x=>parseInt(x,16)));};
export function signedPinStatement({custodian,sourceTip,trustedTip,version,snapshotSha,nonce}){
 check(typeof custodian==="string"&&/^[a-z][a-z0-9-]{2,63}$/.test(custodian),"custodian identity");
 check(H.test(sourceTip)&&H.test(trustedTip)&&H.test(snapshotSha),"missing historical hashes");
 check(Number.isSafeInteger(version)&&version>=1,"invalid committed version");
 check(typeof nonce==="string"&&nonce.length>=16&&nonce.length<=128,"invalid challenge");
 return canonical({domain:DOMAIN,custodian,sourceTip,trustedTip,version,snapshotSha,nonce});
}
export async function verifySignedRecovery({databasePath,pinPath,anchor,
 sourceTip,expectedNonce,expectedCustodian,expectedOriginalSha}){
 try{
  exact(anchor,["publicHex","fingerprint"]);
  check(/^[a-f0-9]{64}$/.test(anchor.publicHex)&&H.test(anchor.fingerprint)&&
    await sha256(anchor.publicHex)===anchor.fingerprint,"untrusted signer enrollment");
  check(H.test(expectedOriginalSha),"out-of-band original digest missing");
  const first=readFileSync(pinPath,"utf8"),second=readFileSync(pinPath,"utf8");
  check(Buffer.byteLength(first)<=4096 && first===second &&
     await sha256(first)===expectedOriginalSha,"changed or substituted signed original");
  const envelope=parse(first);exact(envelope,["statement","signature"]);
  check(typeof envelope.statement==="string"&&
    typeof envelope.signature==="string"&&/^[a-f0-9]{128}$/.test(envelope.signature),
    "malformed signature");
  const s=parse(envelope.statement);
  exact(s,["domain","custodian","sourceTip","trustedTip","version","snapshotSha","nonce"]);
  check(s.domain===DOMAIN&&signedPinStatement(s)===envelope.statement,"invalid signed domain");
  check(s.custodian===expectedCustodian&&s.nonce===expectedNonce&&s.sourceTip===sourceTip,
    "untrusted identity or challenge");
  let verified=false;
  try{
   const key=await crypto.subtle.importKey("raw",hex(anchor.publicHex),{name:"Ed25519"},false,["verify"]);
   verified=await crypto.subtle.verify("Ed25519",key,hex(envelope.signature),
      new TextEncoder().encode(envelope.statement));
  }catch{fail("signature verifier unavailable");}
  check(verified,"signature invalid");
  const disk=sqliteCommand(databasePath,{op:"read"});
  check(disk.version===s.version&&disk.snapshot?.trustedTip===s.trustedTip,
    "disk version or highwater differs from signed original");
  check(await sha256(canonical(disk.snapshot))===s.snapshotSha,"signed snapshot digest differs");
  return {version:s.version,trustedTip:s.trustedTip,custodian:s.custodian,
   authenticatedEnrolledKey:true,independentCustodyProven:false,
   powerLossDurabilityProven:false,externalFinality:"HOLD"};
 }catch(e){if(e instanceof BraceHold)throw e;fail(e.message);}
}
