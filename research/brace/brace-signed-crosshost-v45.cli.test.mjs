import test from "node:test";
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {mkdtempSync,writeFileSync,rmSync,existsSync} from "node:fs";
import {tmpdir} from "node:os";
import {join,dirname} from "node:path";
import {fileURLToPath} from "node:url";
const CLI=join(dirname(fileURLToPath(import.meta.url)),"brace-signed-crosshost-v45.cli.mjs");
const invoke=args=>spawnSync(process.execPath,[CLI,...args],{encoding:"utf8",timeout:10000});
test("CLI no inputs yields machine-readable HOLD and exit 2",()=>{
 const r=invoke([]);
 assert.equal(r.status,2);
 assert.equal(JSON.parse(r.stdout).externalFinality,"HOLD");
});
test("CLI absent public config yields error HOLD without creating it",()=>{
 const dir=mkdtempSync(join(tmpdir(),"brace-v45-cli-"));
 try{
  const path=join(dir,"missing.json"),r=invoke([path]);
  assert.equal(r.status,1);
  assert.equal(existsSync(path),false);
  assert.equal(JSON.parse(r.stderr).status,"HOLD");
 }finally{rmSync(dir,{recursive:true,force:true});}
});
test("CLI rejects private key field, even with all required pins",()=>{
 const dir=mkdtempSync(join(tmpdir(),"brace-v45-cli-"));
 try{
  const path=join(dir,"bad.json");
  writeFileSync(path,JSON.stringify({
   databasePath:"/not-present.sqlite",trustedStoredTip:"a".repeat(64),
   expectedEpoch:2,expectedRecordCount:1,expectedPreviousTip:"b".repeat(64),
   pinnedOriginals:{},signerRoots:{},signedOriginals:{},expectedChallenges:{},
   privateKey:"should-not-be-accepted"}));
  const r=invoke([path]);
  assert.equal(r.status,1);
  assert.match(JSON.parse(r.stderr).error,/private keys/);
 }finally{rmSync(dir,{recursive:true,force:true});}
});
test("CLI incomplete config returns HOLD before attempting network access",()=>{
 const dir=mkdtempSync(join(tmpdir(),"brace-v45-cli-"));
 try{
  const path=join(dir,"partial.json");
  writeFileSync(path,JSON.stringify({databasePath:"/not-present.sqlite"}));
  const r=invoke([path]);
  assert.equal(r.status,1);
  assert.equal(JSON.parse(r.stderr).externalFinality,"HOLD");
 }finally{rmSync(dir,{recursive:true,force:true});}
});
