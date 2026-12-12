# BRACE v3 — Jungian Shadow: Question, Contradiction, Reversal

BRACE v3 is an additive internal review module for the three-tier BRACE i / id / sid model. It does **not** modify the local `A:/brace-i-id.html` screenshot file, execute model changes, or create an independent actor.

## Meaning of the Shadow
The Jungian Shadow is represented operationally as a **counter-reading** of a retained claim: identify an alternative interpretation, uncertainty, and a possible cognitive bias. This is a modeled review method, not a psychological diagnosis, a sentient witness, or independent authority.

A claim and its counter-reading retain separate SHA-256 receipts. A decision must reference both original receipts. A decision can only be a `candidate` or `hold`; even a candidate is not independently approved.

## Contradictions
For one exact subject key, different asserted values are detected as conflicts. Conflicts block new candidate decisions until a new versioned reconciliation protocol is implemented. Different source strings are not treated as independent evidence, since source identities are not authenticated.

## Reversibility
Append a separate `reversal` receipt referencing the active candidate and naming a reason. Do not erase the original claim, shadow, or candidate. Reversal affects the derived active-candidate projection; it does not undo any real-world side effect, since this module performs none.

## Trust and persistence
`ShadowLedger` uses the v1 append-only hash chain and explicit store adapter, verifies the caller-provided trusted tip upon reopen, checks each v3 record and its references, writes a snapshot, and checks readback. The included memory adapter is **not** durable. A separate highwater pin and transactional external adapter are required for meaningful cross-session rollback resistance.

## Integration sketch
```js
import { ShadowLedger, memoryShadowStore } from "./brace-shadow-v3.mjs";
const store = memoryShadowStore(); // demo only
const shadow = new ShadowLedger({store, trustedTip:null, maxRecords:1311});
const claim = await shadow.claim("clock", "17:43", "browser wall clock (untrusted)");
const question = await shadow.challenge(
  claim.hash,
  "The browser timezone or clock may have shifted",
  "No signed time source",
  "Confirmation bias"
);
const candidate = await shadow.decide(claim.hash, question.hash, "Display uncertainty explicitly");
// Later: append-only deactivation, without deleting history
await shadow.reverse(candidate.hash, "Contradictory observation received");
const status = await shadow.status();
```

## Existing interface
The original local HTML remains untouched. The 3/3 tier layout, time witness, toroidal sid mirror, and past-present-future read/write panel can consume `claims`, `challenges`, `conflicts`, `activeCandidates` and `reversals` as locally verified ledger **counters**.

## Mandatory HOLD
- Unknown event, broken hash chain, wrong predecessor or retained tip, bad evidence pointer, disputed claim, duplicate active candidate, unsupported approval, erased record or mismatched readback: `{{ why? [[ d i d (( u stop )) ]] }}`.
- No claim of external independent witness, signed custody, autonomous recursive improvement, physiological psychology, or production persistence.
- `independent_custody=UNVERIFIED`
- `autonomous_modification=DISABLED`
- `external_finality=HOLD`

## Next bound
BRACE v4: explicit signed external evaluation and contradiction reconciliation, with highwater pins supplied separately from the mutable journal. Do not promote internal Shadow verdicts into external truth.
