#!/usr/bin/env node
import {readFileSync} from 'node:fs';
import {evaluateActualInventory} from './brace_ceremony_succession_v79.mjs';
try{
 const path=process.argv[2]||'research/brace/brace_v75_external_inventory.json';
 console.log(JSON.stringify(evaluateActualInventory(JSON.parse(readFileSync(path,'utf8')))));
}catch(error){console.error(error.message);process.exitCode=1;}
