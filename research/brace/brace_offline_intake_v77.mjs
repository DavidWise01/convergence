#!/usr/bin/env node
// BRACE v77: offline dossier input requires separately supplied absolute external paths.
// No claim of independent custodian identity or physical cold recovery is made.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {absentInventory,readOutsideRepository,screenDossier} from './brace_offline_evidence_v77.mjs';
const fail=m=>{throw new Error('BRACE v77 HOLD: '+m);};
try {
 const args=process.argv.slice(2);
 let result;
 if(args.length===0||args.length===2&&args[0]==='--inventory'){
  const path=args.length?args[1]:'research/brace/brace_v75_external_inventory.json';
  const inventory=JSON.parse(readFileSync(path,'utf8'));
  result=absentInventory(inventory);
 }else if(args.length===8&&args[0]==='--anchor'&&args[2]==='--recovery'&&
  args[4]==='--retained'&&args[6]==='--now-ms'){
  const root=process.cwd();
  const anchor=JSON.parse(readOutsideRepository(root,args[1]).toString('utf8'));
  const recovery=JSON.parse(readOutsideRepository(root,args[3]).toString('utf8'));
  const retainedBytes=readOutsideRepository(root,args[5]);
  const nowMs=Number(args[7]);
  if(!Number.isSafeInteger(nowMs))fail('non-integer clock');
  result=screenDossier({anchor,recovery,retainedBytes,nowMs});
 }else fail('usage: --inventory <repo-inventory> or --anchor /outside/anchor.json --recovery /outside/recovery.json --retained /outside/bytes --now-ms integer');
 console.log(JSON.stringify(result));
}catch(e){console.error(e.message);process.exitCode=1;}
