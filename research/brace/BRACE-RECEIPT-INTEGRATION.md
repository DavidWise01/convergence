# BRACE i / id / sid — Receipt Bridge v1

The screenshot shows a local `A:/brace-i-id.html` page with three tiers, sections 1–3, a clock witness, a continuity toroid, and separate past-life/present-read/future-write counters. The exact HTML is not in the connected GitHub source. This document describes an **optional integration bridge** without replacing the local page or its visual layout.

## Roles and events

- `i` (actor): proposes an observation, refinement or future write. The actor is not automatically authorized to mutate a model.
- `id` (time witness): records observed clock readings as explicit *claims*, never as externally authenticated time. A timestamp supplied by the page is informational.
- `sid` (continuity witness): validates the local hash receipt chain, retained observations and caller-pinned predecessor tip. The toroid can visualize that continuity but does not prove it.

Import `research/brace/brace-ledger.mjs` using an ES module. Keep its trustedTip and all retained receipts in an explicit application-owned persistence mechanism, then reopen and reverify on every startup. The library itself is memory-only; its `snapshot()` output is serializable. Never silently replace an invalid ledger with an empty ledger.

## Minimal integration example

```js
import { BraceLedger, BraceHold } from "./brace-ledger.mjs";

// This starts an EMPTY demo ledger. In production, load the last externally
// retained trusted tip and exact archived records before constructing.
const ledger = new BraceLedger({ maxRecords: 1311 });
const observed = await ledger.append({
  kind: "observe",
  note: "id clock observation: 2026-12-11 17:53:52 (untrusted local wall clock)",
  stamp: "2026-12-11T17:53:52"
});
const refinement = await ledger.append({
  kind: "refine",
  note: "i proposed refinement, based on id observation",
  evidence: [observed.hash]
});
const reading = await ledger.verify();
console.log(reading.tier, reading.refinements, reading.reads, reading.tip);
const exportForExplicitStorage = ledger.snapshot();
```

The demo has no independent cryptographic signature, authority, remote write or autonomous model change. A verified local hash-chain is tamper-evident only relative to a separately preserved trusted tip.

## Display mapping

The interface can display `tier`, `refinements`, and `reads` from `verify()`. A `write` entry means a proposal was logged, not that a future task, code update, or deployment happened. Do not count speculative past lives as externally verified historical lives; only count stored records under that UI label.

The screen's existing balance score is a **display metric** unless a separately versioned scoring contract and independent evaluator define its semantics. Never turn a visual score threshold into unrestricted self-modification.

## Fail closed

Stop and surface `{{ why? [[ d i d (( u stop )) ]] }}` when digest, predecessor, retained highwater, evidence reference, capacity or canonical encoding fails. No reset-on-error; no implicit reconciliation; no finality, external custody or autonomous improvement promotion.

## Boundary

- Browser receipt verification: **implemented**, CI qualification separate.
- Actual local HTML modified: **NO**.
- Local persistent store connected: **NO**.
- Independent witness signatures: **NO**.
- External custody: **HOLD**.
- Automatic self-modification: **DISABLED**.
