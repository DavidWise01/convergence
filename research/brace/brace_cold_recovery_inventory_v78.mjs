#!/usr/bin/env node
// BRACE v78: production path does not accept fixtures as independent proof.
import {readFileSync} from 'node:fs';
import {realInventoryHold} from './brace_cold_recovery_v78.mjs';
try {
 const path=process.argv[2]||'research/brace/brace_v75_external_inventory.json';
 const inventory=JSON.parse(readFileSync(path,'utf8'));
 console.log(JSON.stringify(realInventoryHold(inventory)));
}catch(error){console.error(error.message);process.exitCode=1;}
