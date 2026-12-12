# BRACE v2 — i / id / sid Reflection-Gated Receipt Protocol

This is an **additive module**, not a replacement for the user's local `A:/brace-i-id.html`. The screenshot's 3-tier and 3-section layout, clock readout, and toroidal sid mirror remain unchanged. No local file was opened or edited.

## Proposed state transitions
1. **i / define:** issue a claim as an `observation` with an optional untrusted clock stamp.
2. **id / read:** preserve exact observation bytes under a SHA-256 receipt whose predecessor is the last caller-pinned highwater.
3. **sid / reflect:** retain a separate reflection that names that exact observation receipt, an alternative interpretation, an explicit uncertainty, and a verdict of `support`, `question` or `reject`.
4. **i / refine:** only a `support` reflection linked to the same earlier observation admits a refinement receipt. A `question` or `reject` cannot promote the tier.
5. **future writes:** remain proposed events only. They do not mutate code, publish files or alter behavior automatically.

The mirror is a **protocol gate**, not an independent evaluator or a guarantee that the verdict is true. Observations, judgments and hypothetical self-reflection are locally provided claims.

## Retained store adapter
`BraceMirror` takes `{store, trustedTip, maxRecords}`, where `store.read()` returns the complete archived v1 receipt snapshot and `store.write(snapshot)` writes that snapshot. Readback is mandatory after writing. On any error, the session enters HOLD and will not retry automatically. The caller must supply the trusted highwater separately from the stored record collection; putting both only in the same mutable localStorage blob does not establish rollback protection.

The included `demoStore()` is **memory-only**. An external storage adapter requires atomic write semantics, an independently retained trusted tip, and recovery against partial writes before production use. This module does not prove crash-safe or power-loss durability.

## Optional browser bridge
```js
import {BraceMirror} from "./brace-mirror-v2.mjs";
// Use an application-owned real store. The demo adapter is not persistent.
const bridge = new BraceMirror({store, trustedTip: externalPinnedTip, maxRecords: 1311});
const observed = await bridge.observe("clock reading (untrusted)", "2026-12-11T17:53:52");
const mirrored = await bridge.reflect(observed.hash, {
  verdict: "support",
  alternative: "clock drift or altered browser timezone",
  uncertainty: "no independent signed time anchor",
});
const refinement = await bridge.refine(observed.hash, mirrored.hash, "proposed change");
const state = await bridge.status();
```

For the UI, map `state.tier`, `state.refinements`, `state.reads` and `state.reflections` to labeled, verified **local receipt** counters. Do not present them as evidence of learning quality or of independent authority.

## Fail-closed diagnosis
`{{ why? [[ d i d (( u stop )) ]] }}` is the HALT label. It appears on changed digests, missing original observations, mismatched reflection references, unsupported verdicts, changed trusted tips, altered persistence readback, capacity exhaustion and invalid metadata. No silent rollback, ledger reset, or simulated independent finality.

## Boundaries
- BRACE v1 receipt hash-chain: **implemented**.
- BRACE v2 mirror gate + explicit readback: **implemented**, qualification depends on CI.
- Real browser local file edited: **NO**.
- Durable independent store connected: **NO**.
- Independent signing witness: **NO**.
- Autonomous recursive improvement: **DISABLED**.
- Independent custody and finality: **HOLD**.
