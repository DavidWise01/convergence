/* BRACE v2: mirror-gated refinements and explicit retained-store readback.
 * Not an autonomous agent. Its local hash receipts are not external signatures.
 */
import {BraceLedger, BraceHold, canonical} from "./brace-ledger.mjs";
const HOLD = reason => { throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: " + reason); };
const check = (ok, why) => { if (!ok) HOLD(why); };
const HEX = /^[0-9a-f]{64}$/;
const parse = r => { try { return JSON.parse(r.note); } catch { return null; } };
function validateMirror(records) {
  const seen = new Map();
  let reflections=0, refinements=0;
  for (const r of records) {
    const note=parse(r);
    check(note && typeof note==="object" && !Array.isArray(note), "invalid mirror metadata");
    if (r.kind==="observe" && note.type==="observation") {
      check(typeof note.claim==="string" && note.claim.length>0 && note.claim.length<=500, "invalid observation");
      check(r.evidence.length===0, "untrusted observation dependencies");
    } else if (r.kind==="observe" && note.type==="reflection") {
      const target=seen.get(note.target);
      check(target?.type==="observation", "mirror must reflect retained observation");
      check(["support","question","reject"].includes(note.verdict), "mirror verdict invalid");
      check(typeof note.alternative==="string" && note.alternative.length>=3, "missing counter-reading");
      check(typeof note.uncertainty==="string" && note.uncertainty.length>=3, "missing uncertainty");
      check(r.evidence.length===1 && r.evidence[0]===note.target, "reflection target mismatch");
      reflections++;
    } else if (r.kind==="refine" && note.type==="refinement") {
      const target=seen.get(note.target), mirror=seen.get(note.mirror);
      check(target?.type==="observation" && mirror?.type==="reflection", "refinement lacks mirror");
      check(mirror.target===note.target && mirror.verdict==="support", "reflection does not support refinement");
      check(r.evidence.length===2 && r.evidence[0]===note.target && r.evidence[1]===note.mirror, "refinement evidence mismatch");
      check(typeof note.change==="string" && note.change.length>0, "missing proposed change");
      refinements++;
    } else if (r.kind==="write" && note.type==="future-write") {
      check(typeof note.proposal==="string" && note.proposal.length>0, "invalid future proposal");
    } else HOLD("unknown mirror record kind");
    seen.set(r.hash, note);
  }
  return {reflections,approvedRefinements:refinements};
}
function note(value) {
  const json=canonical(value);
  check(json.length<=1024, "metadata too long");
  return json;
}
export class BraceMirror {
  constructor({store, trustedTip, maxRecords=1311}) {
    check(store && typeof store.read==="function" && typeof store.write==="function", "explicit store required");
    check(trustedTip===null || (typeof trustedTip==="string" && HEX.test(trustedTip)), "caller tip invalid");
    this.store=store; this.trustedTip=trustedTip; this.maxRecords=maxRecords; this.hold=false;
  }
  async reopen() {
    check(!this.hold,"session held after persistence error");
    try {
      const saved=await this.store.read();
      check(saved && Array.isArray(saved.records) && saved.trustedTip===this.trustedTip, "retained tip does not match caller pin");
      check(saved.maxRecords===this.maxRecords, "capacity contract changed");
      const ledger=new BraceLedger(saved);
      const base=await ledger.verify();
      const mirror=validateMirror(ledger.records);
      return {ledger, state:{...base,...mirror}};
    } catch(err) { this.hold=true; HOLD(err.message); }
  }
  async _append(event) {
    const {ledger}=await this.reopen();
    try {
      const record=await ledger.append(event);
      validateMirror(ledger.records);
      const snapshot=ledger.snapshot();
      await this.store.write(snapshot);
      const readback=await this.store.read();
      check(canonical(readback)===canonical(snapshot), "persistence readback mismatch");
      const checked=new BraceLedger(readback);
      await checked.verify();
      validateMirror(checked.records);
      this.trustedTip=record.hash;
      return record;
    } catch(err) { this.hold=true; HOLD(err.message); }
  }
  async observe(claim, stamp=null) {
    return this._append({kind:"observe",note:note({type:"observation",claim}),stamp});
  }
  async reflect(target, {verdict,alternative,uncertainty}) {
    check(HEX.test(target),"observation pointer invalid");
    return this._append({kind:"observe",evidence:[target],
      note:note({type:"reflection",target,verdict,alternative,uncertainty})});
  }
  async refine(target, mirror, change) {
    check(HEX.test(target) && HEX.test(mirror),"evidence pointers invalid");
    return this._append({kind:"refine",evidence:[target,mirror],
      note:note({type:"refinement",target,mirror,change})});
  }
  async proposeWrite(proposal) {
    return this._append({kind:"write",note:note({type:"future-write",proposal})});
  }
  async status() { return (await this.reopen()).state; }
}
// Memory-only adapter for tests and demos. For browser persistence, supply a
// separately retained trusted tip and a transactional, audited storage adapter.
export function demoStore(maxRecords=1311) {
  let saved={trustedTip:null,records:[],maxRecords};
  return {
    async read(){return structuredClone(saved);},
    async write(snapshot){saved=structuredClone(snapshot);}
  };
}
