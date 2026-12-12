#!/usr/bin/env node
/* BRACE v39: verify externally supplied signed custody bundle.
 * Usage: node research/brace/brace-signed-bundle-v39.cli.mjs manifest.json auditor-public-pin.json
 * Never writes a private key or admits independent finality.
 */
import {readFile} from "node:fs/promises";
import {webcrypto} from "node:crypto";
import {verifySignedWitnessBundleV39} from "./brace-signed-bundle-v39.mjs";
globalThis.crypto??=webcrypto;
if(process.argv.length!==4){
 process.stdout.write(JSON.stringify({
  status:"HOLD",reason:"external witness manifest and independent auditor public pin required",
  usage:"node research/brace/brace-signed-bundle-v39.cli.mjs manifest.json auditor-public-pin.json",
  externalFinality:"HOLD"})+"\n");
 process.exitCode=2;
}else{
 try{
  const manifest=JSON.parse(await readFile(process.argv[2],"utf8"));
  const auditorRoot=JSON.parse(await readFile(process.argv[3],"utf8"));
  const result=await verifySignedWitnessBundleV39({manifest,auditorRoot});
  process.stdout.write(JSON.stringify(result)+"\n");
  if(result.status==="HOLD")process.exitCode=2;
 }catch(e){
  process.stderr.write(JSON.stringify({status:"HOLD",error:String(e.message??e),
   externalFinality:"HOLD"})+"\n");
  process.exitCode=1;
 }
}
