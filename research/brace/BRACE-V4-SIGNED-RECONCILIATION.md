# BRACE v4 — Signed Contradiction Reconciliation (Sidecar)

## Purpose
Two contradictory v3 claims remain immutable originals. A separately enrolled Ed25519 evaluator can sign an exact statement referring to **both original claim hashes**, the pinned v3 Shadow tip, a one-use nonce, an ordinal and the previous v4 receipt tip. The sidecar retains this signature and re-verifies it after restart.

## Rules
- Domain-separated canonical statement: `BRACE/RECONCILE/v4`.
- Only real conflicting claims under the same exact subject key are eligible.
- Verdict must be `prefer-left`, `prefer-right`, or `unresolved`. A preference is an evaluator *opinion*, not truth or autonomous authorization.
- The evaluator key is caller-enrolled and fingerprint-pinned, not learned from a remote answer.
- One-use nonce, conflict pair uniqueness, predecessor continuity and exact source highwater are enforced.
- Every v4 receipt is append-only. Every reopen revalidates the entire v3 hash ledger, v3 Shadow semantics, and each signed v4 evaluation.
- Replacing records, rolling back source history, reusing a nonce, replaying a conflict or substituting keys causes `{{ why? [[ d i d (( u stop )) ]] }}`.
- Memory-only test stores simulate retained readback; production crash-safe durability and independently administered key custody have not been established.

## Honest trust boundary
The GitHub test suite generates local Ed25519 keys and signs synthetic evaluator decisions. A cryptographic signature binds bytes to a key, but cannot establish independent administrative control or factual correctness by itself.

`external_finality=HOLD`
`independent_administration=UNVERIFIED`
`automatic_refinement=DISABLED`

The source file `A:/brace-i-id.html` has **not** been modified. Integration into the existing tier/clock/toroid UI remains a separate task.

## Next natural bound — BRACE v5
Add independently governed evaluator enrollment, an immutable published original receipt, separately retained highwater and authenticated re-read across sessions. Requiring actual independent administrators remains a mandatory gate.
