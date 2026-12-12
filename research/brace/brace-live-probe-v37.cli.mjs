#!/usr/bin/env node
/* BRACE v37 public-source inspector. Never uploads keys or claims finality.
 * Usage: node research/brace/brace-live-probe-v37.cli.mjs path/to/manifest.json
 * Absence of manifest exits 2 with a machine-readable HOLD, not success.
 */
import {readFile} from "node:fs/promises";
import {webcrypto} from "node:crypto";
import {probeLiveWitnessManifest,absentExternalManifest} from "./brace-live-probe-v37.mjs";
globalThis.crypto??=webcrypto;
const output=x=>process.stdout.write(JSON.stringify(x)+"\n");
const failure=e=>{process.stderr.write(JSON.stringify({
 status:"HOLD",error:String(e?.message??e),externalFinality:"HOLD"})+"\n");};
if(process.argv.length!==3){
 output({...absentExternalManifest(),status:"HOLD",
  usage:"node research/brace/brace-live-probe-v37.cli.mjs /absolute/path/manifest.json"});
 process.exitCode=2;
}else{
 try{
  const manifest=JSON.parse(await readFile(process.argv[2],"utf8"));
  const result=await probeLiveWitnessManifest(manifest);
  output({...result,status:"READBACK_VERIFIED_FINALITY_HOLD"});
 }catch(e){failure(e);process.exitCode=1;}
}
