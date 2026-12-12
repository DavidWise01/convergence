import test from "node:test";
import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {canonical,BraceHold} from "./brace-ledger.mjs";
import {corroborateHighwaterV52} from "./brace-external-highwater-v52.mjs";
const A="a".repeat(64),B="b".repeat(64),C="c".repeat(64);
const sha=b=>createHash("sha256").update(b).digest("hex");
async function fixture(){
 const map=new Map(),pinnedSources={},signerRoots={};
 const expectedChallenge="fresh-caller-highwater-v52-0001";
 for(const [role,host,issuer] of [
  ["source-a","v52-alpha.example.org","operator-alpha"],
  ["source-b","v52-beta.example.net","operator-beta"]]){
  const key=await webcrypto.subtle.generateKey("Ed25519",true,["sign","verify"]);
  const publicHex=Buffer.from(await webcrypto.subtle.exportKey("raw",key.publicKey)).toString("hex");
  signerRoots[role]={publicHex,fingerprint:sha(publicHex)};
  const statement=canonical({domain:"BRACE/EXTERNAL-HIGHWATER/v52",role,issuer,
   registryTip:C,localTip:A,localCount:1,challenge:expectedChallenge});
  const signature=Buffer.from(await webcrypto.subtle.sign("Ed25519",key.privateKey,
   new TextEncoder().encode(statement))).toString("hex");
  const data=Buffer.from(canonical({statement,signature}));
  const url="https://"+host+"/original.json";
  map.set(url,data);pinnedSources[role]={url,host,issuer,sha:sha(data)};
 }
 const fetchImpl=(url,opts)=>{
  assert.equal(opts.redirect,"error");
  const data=map.get(url);if(!data)throw Error("missing source");
  return {ok:true,status:200,url,redirected:false,type:"basic",headers:{get:()=>null},
   arrayBuffer:async()=>data.buffer.slice(data.byteOffset,data.byteOffset+data.length)};
 };
 const config={registryPath:"synthetic-test-only.sqlite",expectedLocalTip:A,
  expectedLocalCount:1,expectedRegistryTip:C,expectedChallenge,pinnedSources,signerRoots,
  fetchImpl,allowInjectedTransport:true,allowSyntheticLocalReadback:true,
  syntheticLocalReadback:async()=>({tip:A,count:1,externalFinality:"HOLD"})};
 return {map,config};
}
const rejects=async c=>assert.rejects(corroborateHighwaterV52(c),BraceHold);
test("missing sources HOLD",async()=>{
 const r=await corroborateHighwaterV52();assert.equal(r.externalFinality,"HOLD");
});
test("synthetic signed pair remains explicitly nonfinal",async()=>{
 const {config}=await fixture();const r=await corroborateHighwaterV52(config);
 assert.equal(r.signedSourcesVerified,2);assert.equal(r.syntheticTestMode,true);
 assert.equal(r.independentAdministrationProven,false);
 assert.equal(r.physicalColdRecoveryProven,false);
 assert.equal(r.externalFinality,"HOLD");
});
test("wrong local highwater refused",async()=>{
 const {config}=await fixture();
 await rejects({...config,expectedLocalTip:B});
});
test("wrong local count refused",async()=>{
 const {config}=await fixture();
 await rejects({...config,expectedLocalCount:2});
});
test("wrong external registry tip refused",async()=>{
 const {config}=await fixture();
 await rejects({...config,expectedRegistryTip:B});
});
test("stale challenge refused",async()=>{
 const {config}=await fixture();
 await rejects({...config,expectedChallenge:"different-caller-challenge-v52"});
});
test("duplicate issuer refused",async()=>{
 const {config}=await fixture(),pins=structuredClone(config.pinnedSources);
 pins["source-b"].issuer=pins["source-a"].issuer;
 await rejects({...config,pinnedSources:pins});
});
test("duplicate root refused",async()=>{
 const {config}=await fixture(),roots=structuredClone(config.signerRoots);
 roots["source-b"]=roots["source-a"];
 await rejects({...config,signerRoots:roots});
});
test("tampered first original refused",async()=>{
 const {config,map}=await fixture();const url=config.pinnedSources["source-a"].url;
 map.set(url,Buffer.from("tampered"));
 await rejects(config);
});
test("forged signature repinned refused",async()=>{
 const {config,map}=await fixture(),pins=structuredClone(config.pinnedSources);
 const url=pins["source-b"].url,env=JSON.parse(map.get(url).toString());
 env.signature="0".repeat(128);const changed=Buffer.from(canonical(env));
 map.set(url,changed);pins["source-b"].sha=sha(changed);
 await rejects({...config,pinnedSources:pins});
});
test("test transport requires explicit opt-in",async()=>{
 const {config}=await fixture();
 await rejects({...config,allowInjectedTransport:false});
});
test("missing external original refused",async()=>{
 const {config,map}=await fixture();map.delete(config.pinnedSources["source-b"].url);
 await assert.rejects(corroborateHighwaterV52(config));
});
