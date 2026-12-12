/* BRACE v16 — externally supplied pinned recovery for SQLite v15.
 * Pin is a separately retained caller-controlled FILE, not a trust root
 * created or updated by the SQLite backend. No automatic repair.
 */
import {readFileSync} from "node:fs";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {sqliteCommand} from "./brace-sqlite-v15.mjs";
const HEX=/^[a-f0-9]{64}$/;
const stop=s=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+s);};
const check=(v,s)=>{if(!v)stop(s);};
export function recoveryPin(path) {
 let raw;try{raw=readFileSync(path,{encoding:"utf8"});}catch{stop("separate recovery pin unavailable");}
 check(Buffer.byteLength(raw)<=1024,"oversized recovery pin");
 let x;try{x=JSON.parse(raw);}catch{stop("recovery pin malformed");}
 check(x&&Object.keys(x).sort().join("|")==="sourceTip|trustedTip|version","invalid recovery pin fields");
 check(HEX.test(x.sourceTip)&&HEX.test(x.trustedTip)&&Number.isSafeInteger(x.version)&&x.version>=1,
  "missing enrolled recovery highwater");
 check(canonical(x)===raw,"noncanonical recovery pin");
 return x;
}
export function verifyPinnedRecovery(databasePath,pinPath,sourceTip) {
 const pin=recoveryPin(pinPath);
 check(sourceTip===pin.sourceTip,"recovery source substitution");
 const stored=sqliteCommand(databasePath,{op:"read"});
 check(stored.version===pin.version && stored.snapshot?.trustedTip===pin.trustedTip,
  "rollback, competing commit, or incomplete custody acknowledgment");
 return {version:stored.version,trustedTip:pin.trustedTip,snapshot:stored.snapshot,
  independentCustodyProven:false,externalFinality:"HOLD"};
}
