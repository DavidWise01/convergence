import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {BraceLedger, BraceHold} from "./brace-ledger.mjs";

globalThis.crypto ??= webcrypto;

test("empty ledger has no promoted refinement", async () => {
  const b = new BraceLedger();
  assert.deepEqual(await b.verify(), {tip:null,count:0,tier:1,refinements:0,reads:0,writes:0});
});
test("observation is retained before refinement", async () => {
  const b = new BraceLedger();
  const observation = await b.append({kind:"observe",note:"clock read"});
  await b.append({kind:"refine",note:"compare readings",evidence:[observation.hash]});
  assert.equal((await b.verify()).tier,2);
  assert.equal((await b.verify()).reads,1);
});
test("unsupported refinement denied", async () => {
  const b = new BraceLedger();
  await assert.rejects(b.append({kind:"refine",evidence:["a".repeat(64)]}),BraceHold);
});
test("signature-free hashes do not claim external authenticity", async () => {
  const b = new BraceLedger();
  await b.append({kind:"observe",note:"locally observed"});
  assert.equal(Object.hasOwn(b.snapshot(),"signature"),false);
});
test("tampered original denied", async () => {
  const b = new BraceLedger();
  await b.append({kind:"observe",note:"authentic"});
  b.records[0].note="changed";
  await assert.rejects(b.verify(),BraceHold);
});
test("rollback after a restart is denied with pinned tip", async () => {
  const b = new BraceLedger();
  await b.append({kind:"observe",note:"first"});
  const snapshot=b.snapshot();
  const restarted=new BraceLedger(snapshot);
  assert.equal((await restarted.verify()).count,1);
  restarted.records=[];
  await assert.rejects(restarted.verify(),BraceHold);
});
test("forked predecessor denied", async () => {
  const b=new BraceLedger();
  await b.append({kind:"observe",note:"first"});
  await b.append({kind:"observe",note:"second"});
  b.records[1].previous="f".repeat(64);
  await assert.rejects(b.verify(),BraceHold);
});
test("capacity 1311 is explicit and fail closed", async () => {
  const b=new BraceLedger({maxRecords:1});
  await b.append({kind:"observe"});
  await assert.rejects(b.append({kind:"observe"}),BraceHold);
});
test("three-tier ceiling is deterministic", async () => {
  const b=new BraceLedger();
  const a=await b.append({kind:"observe"});
  for(let i=0;i<3;i++) await b.append({kind:"refine",evidence:[a.hash]});
  assert.equal((await b.verify()).tier,3);
});
test("no implicit wall clock timestamp", async () => {
  const b=new BraceLedger();
  const r=await b.append({kind:"observe"});
  assert.equal(r.stamp,null);
});
test("future write is logged but not executed", async () => {
  const b=new BraceLedger();
  await b.append({kind:"write",note:"proposed update"});
  assert.equal((await b.verify()).writes,1);
});
test("noncanonical input denied", async () => {
  const b=new BraceLedger();
  await assert.rejects(b.append({kind:"observe",note:{bad:true}}),BraceHold);
});
