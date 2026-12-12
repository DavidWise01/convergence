import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {BraceHold,canonical} from "./brace-ledger.mjs";
import {screenCustodianIndependenceV53} from "./brace-custodian-independence-v53.mjs";
const A="a".repeat(64),B="b".repeat(64),C="c".repeat(64),D="d".repeat(64);
const hash=x=>createHash("sha256").update(x).digest("hex");
async function key(identity,organization){
 const pair=await webcrypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
 const publicHex=Buffer.from(await webcrypto.subtle.exportKey("raw",pair.publicKey)).toString("hex");
 return {pair,root:{identity,organization,publicHex,fingerprint:hash(publicHex)}};
}
async function sign(pair,statement){
 return Buffer.from(await webcrypto.subtle.sign("Ed25519",pair.privateKey,
  new TextEncoder().encode(statement))).toString("hex");
}
async function fixture(){
 const callerPins={registryTip:A,localTip:B,localCount:1,
  ceremonyChallenge:"independently-pinned-v53-challenge-0001",epoch:3};
 const operatorRoots={},authorityRoots={},custodians={},pairs={};
 for(const [i,role] of ["custodian-a","custodian-b"].entries()){
  const org=i===0?"organization-alpha":"organization-beta";
  const op=await key("operator-"+(i===0?"alpha":"beta"),org);
  const auth=await key("authority-"+(i===0?"alpha":"beta"),org);
  operatorRoots[role]=op.root;authorityRoots[role]=auth.root;pairs[role]={op,auth};
  const statement=canonical({domain:"BRACE/CUSTODIAN-CLAIM/v53",role,
   operator:op.root.identity,organization:org,registryTip:A,localTip:B,
   localCount:1,epoch:3,challenge:callerPins.ceremonyChallenge,
   retentionDigest:i===0?C:D,recoveryDigest:i===0?D:C});
  const authorityStatement=canonical({domain:"BRACE/OPERATOR-AUTHORITY/v53",role,
   authority:auth.root.identity,organization:org,operator:op.root.identity,
   operatorStatementSha256:hash(statement),challenge:callerPins.ceremonyChallenge,epoch:3});
  custodians[role]={operatorStatement:statement,operatorSignature:await sign(op.pair,statement),
   authorityStatement,authoritySignature:await sign(auth.pair,authorityStatement)};
 }
 const evidence={domain:"BRACE/CUSTODIAN-INDEPENDENCE/v53",registryTip:A,localTip:B,
  localCount:1,ceremonyChallenge:callerPins.ceremonyChallenge,epoch:3,custodians};
 return {config:{evidenceText:canonical(evidence),callerPins,operatorRoots,authorityRoots},
  evidence,pairs};
}
const reject=async config=>assert.rejects(screenCustodianIndependenceV53(config),BraceHold);
test("absent external pins produces HOLD",async()=>{
 const r=await screenCustodianIndependenceV53();
 assert.equal(r.externalFinality,"HOLD");assert.equal(r.candidateAttestationsScreened,false);
});
test("four valid signatures still do not establish independent administrators",async()=>{
 const {config}=await fixture(),r=await screenCustodianIndependenceV53(config);
 assert.equal(r.verifiedSignatures,4);
 assert.equal(r.independentAdministratorControlProven,false);
 assert.equal(r.physicallyWitnessedColdRecoveryProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("stale caller challenge refused",async()=>{
 const {config}=await fixture();
 await reject({...config,callerPins:{...config.callerPins,ceremonyChallenge:"another-fresh-challenge-v53-0002"}});
});
test("wrong registry tip refused",async()=>{
 const {config}=await fixture();
 await reject({...config,callerPins:{...config.callerPins,registryTip:D}});
});
test("wrong local count refused",async()=>{
 const {config}=await fixture();
 await reject({...config,callerPins:{...config.callerPins,localCount:2}});
});
test("wrong epoch refused",async()=>{
 const {config}=await fixture();
 await reject({...config,callerPins:{...config.callerPins,epoch:4}});
});
test("duplicate operator authority roots refused",async()=>{
 const {config}=await fixture(),operatorRoots=structuredClone(config.operatorRoots);
 operatorRoots["custodian-b"]=operatorRoots["custodian-a"];
 await reject({...config,operatorRoots});
});
test("shared claimed organization refused",async()=>{
 const {config}=await fixture(),operatorRoots=structuredClone(config.operatorRoots),
 authorityRoots=structuredClone(config.authorityRoots);
 operatorRoots["custodian-b"].organization="organization-alpha";
 authorityRoots["custodian-b"].organization="organization-alpha";
 await reject({...config,operatorRoots,authorityRoots});
});
test("tampered operator statement refused",async()=>{
 const {config,evidence}=await fixture();
 const s=JSON.parse(evidence.custodians["custodian-a"].operatorStatement);
 s.retentionDigest=B;evidence.custodians["custodian-a"].operatorStatement=canonical(s);
 await reject({...config,evidenceText:canonical(evidence)});
});
test("authority claim modified independently of operator refused",async()=>{
 const {config,evidence}=await fixture();
 const s=JSON.parse(evidence.custodians["custodian-b"].authorityStatement);
 s.operatorStatementSha256=A;evidence.custodians["custodian-b"].authorityStatement=canonical(s);
 await reject({...config,evidenceText:canonical(evidence)});
});
test("forged authority signature refused",async()=>{
 const {config,evidence}=await fixture();
 evidence.custodians["custodian-a"].authoritySignature="0".repeat(128);
 await reject({...config,evidenceText:canonical(evidence)});
});
test("noncanonical applicant evidence refused",async()=>{
 const {config}=await fixture();
 await reject({...config,evidenceText:JSON.stringify(JSON.parse(config.evidenceText))});
});
test("duplicate retention receipt digests refused despite signatures",async()=>{
 const {config,evidence,pairs}=await fixture();
 const role="custodian-b",s=JSON.parse(evidence.custodians[role].operatorStatement);
 s.retentionDigest=C;s.recoveryDigest=D;
 const statement=canonical(s);
 evidence.custodians[role].operatorStatement=statement;
 evidence.custodians[role].operatorSignature=await sign(pairs[role].op.pair,statement);
 const a=JSON.parse(evidence.custodians[role].authorityStatement);
 a.operatorStatementSha256=hash(statement);
 const as=canonical(a);
 evidence.custodians[role].authorityStatement=as;
 evidence.custodians[role].authoritySignature=await sign(pairs[role].auth.pair,as);
 await reject({...config,evidenceText:canonical(evidence)});
});
