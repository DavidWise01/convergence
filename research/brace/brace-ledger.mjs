/* BRACE i / id / sid — observation-only refinement receipts, v1.
 * Browser ES module. No implicit writes, networking, model modification or autoplay.
 * A caller explicitly supplies the storage adapter; default is memory-only.
 * Hash-chain detects alterations relative to a caller-retained trusted tip.
 */
const utf8 = new TextEncoder();
const HEX = /^[0-9a-f]{64}$/;
export class BraceHold extends Error {}
export const DOMAIN = "BRACE/i-id-sid/receipt/v1";
export function canonical(value) {
  const write = (v) => {
    if (v === null) return "null";
    if (typeof v === "boolean" || (typeof v === "number" && Number.isFinite(v))) return JSON.stringify(v);
    if (typeof v === "string") return JSON.stringify(v);
    if (Array.isArray(v)) return "[" + v.map(write).join(",") + "]";
    if (v && typeof v === "object" && Object.getPrototypeOf(v) === Object.prototype) {
      return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + write(v[k])).join(",") + "}";
    }
    throw new BraceHold("noncanonical input");
  };
  return write(value);
}
export async function sha256(message) {
  if (!globalThis.crypto?.subtle) throw new BraceHold("SubtleCrypto unavailable");
  const data = await crypto.subtle.digest("SHA-256", utf8.encode(message));
  return Array.from(new Uint8Array(data), n => n.toString(16).padStart(2, "0")).join("");
}
function assert(ok, why) { if (!ok) throw new BraceHold(why); }
function stateOf(events) {
  let tier = 1, refinements = 0, reads = 0, writes = 0;
  for (const e of events) {
    if (e.kind === "observe") reads++;
    if (e.kind === "refine") {
      assert(e.evidence.length >= 1, "refinement needs observation");
      refinements++;
      tier = Math.min(3, 1 + refinements);
    }
    if (e.kind === "write") writes++;
  }
  return {tier, refinements, reads, writes};
}
export class BraceLedger {
  constructor({trustedTip = null, records = [], maxRecords = 1311} = {}) {
    assert(trustedTip === null || HEX.test(trustedTip), "invalid tip");
    assert(Number.isSafeInteger(maxRecords) && maxRecords > 0, "invalid capacity");
    this.records = structuredClone(records);
    this.trustedTip = trustedTip;
    this.maxRecords = maxRecords;
  }
  async verify() {
    let prev = null, events = [];
    for (let j = 0; j < this.records.length; j++) {
      const r = this.records[j];
      assert(r.seq === j + 1 && r.previous === prev, "missing/competing predecessor");
      const {hash, ...body} = r;
      assert(HEX.test(hash) && await sha256(canonical(body)) === hash, "receipt mutation");
      assert(body.domain === DOMAIN, "domain substitution");
      assert(["observe", "refine", "write"].includes(body.kind), "unexpected event kind");
      assert(typeof body.note === "string" && body.note.length <= 1024, "note invalid");
      assert(Array.isArray(body.evidence) && body.evidence.every(h => HEX.test(h)), "invalid evidence hash");
      if (body.kind === "refine") {
        assert(body.evidence.length > 0 && body.evidence.every(h => events.some(e => e.hash === h && e.kind === "observe")), "unsupported refinement");
      }
      events.push(r);
      prev = hash;
    }
    assert(prev === this.trustedTip, "caller trusted highwater mismatch");
    return {tip: prev, count: this.records.length, ...stateOf(events)};
  }
  async append({kind, note = "", evidence = [], stamp = null}) {
    await this.verify(); // fail closed before adding a record
    assert(this.records.length < this.maxRecords, "receipt capacity reached");
    assert(["observe", "refine", "write"].includes(kind), "event must be observe/refine/write");
    assert(typeof note === "string" && note.length <= 1024, "invalid note");
    assert(Array.isArray(evidence) && evidence.every(h => HEX.test(h)), "invalid evidence");
    if (kind === "refine") {
      assert(evidence.length > 0 && evidence.every(h => this.records.some(r => r.hash === h && r.kind === "observe")), "no retained observation for refinement");
    }
    if (stamp !== null) assert(typeof stamp === "string" && stamp.length <= 100, "invalid clock");
    const body = {domain: DOMAIN, seq: this.records.length + 1, previous: this.trustedTip,
                  kind, note, evidence: [...evidence], stamp};
    const record = {...body, hash: await sha256(canonical(body))};
    this.records.push(record);
    this.trustedTip = record.hash;
    return structuredClone(record);
  }
  snapshot() { return structuredClone({trustedTip:this.trustedTip, records:this.records, maxRecords:this.maxRecords}); }
}
