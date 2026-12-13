// BRACE v76 read-only production evidence admission status
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {holdMissingExternalEvidence} from './brace_external_custody_v76.mjs';
const location=process.argv[2]||'research/brace/brace_v75_external_inventory.json';
try {
 const bytes=readFileSync(location);
 const inventory=JSON.parse(bytes.toString('utf8'));
 const result=holdMissingExternalEvidence(inventory);
 console.log(JSON.stringify({...result,sourceInventorySha256:createHash('sha256').update(bytes).digest('hex')}));
} catch(error) {
 console.error(error.message);
 process.exitCode=1;
}
