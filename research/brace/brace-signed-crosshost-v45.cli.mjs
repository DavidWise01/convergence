#!/usr/bin/env node
/* BRACE v45 — native-HTTPS signed retention inspection.
 * Input JSON supplies only public pins, URLs, expected coordinates and
 * a local SQLite path. No remote identity is inferred and no keys generated.
 */
import {readFile} from "node:fs/promises";
import {webcrypto} from "node:crypto";
import {verifySignedRetainedOriginsV45} from "./brace-signed-crosshost-v45.mjs";
globalThis.crypto??=webcrypto;
const output=(stream,obj)=>stream.write(JSON.stringify(obj)+"\n");
if(process.argv.length!==3){
 output(process.stdout,{status:"HOLD",externalFinality:"HOLD",
  usage:"node research/brace/brace-signed-crosshost-v45.cli.mjs /path/to/public-v45-config.json",
  reason:"explicit public witness pins and local database path required"});
 process.exitCode=2;
}else{
 try{
  const config=JSON.parse(await readFile(process.argv[2],"utf8"));
  const accepted=["databasePath","trustedStoredTip","expectedEpoch","expectedRecordCount",
   "expectedPreviousTip","pinnedOriginals","signerRoots","signedOriginals","expectedChallenges"];
  if(!config||typeof config!=="object"||Array.isArray(config)||
   Object.keys(config).sort().join("|")!==accepted.sort().join("|"))
   throw Error("invalid or unexpected CLI config fields; private keys and test adapters forbidden");
  const result=await verifySignedRetainedOriginsV45(config);
  output(process.stdout,result);
  if(result.status==="HOLD")process.exitCode=2;
 }catch(e){
  output(process.stderr,{status:"HOLD",externalFinality:"HOLD",
   error:String(e?.message??e)});
  process.exitCode=1;
 }
}
