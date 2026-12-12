# BRACE v7 — Original Signed Witness Publication and Retained Highwater

## Objective
Bind the exact original bytes of each signed v6 witness checkpoint to a caller-pinned immutable publication URL and SHA-256, then retain a v7 append-only receipt referencing that source's exact hash. The v6 verifier must requalify its enrolled Ed25519 witness keys, signed challenges, per-witness predecessor chain and caller-pinned source highwater on every reopen.

## Two-read gate
The caller supplies original URLs and hashes from an out-of-band trusted channel, a bounded read-only transport, original v6 retained receipts, and a separate caller-pinned v7 highwater. The verifier double-reads the publication, requires exact byte identity and SHA-256 equality, and compares the returned canonical wrapper byte-for-byte with the original v6 signed checkpoint receipt. The resulting v7 receipt is appended and re-read after storage.

The verifier rejects stale tips, missing originals, replayed publication of one original, changed bytes, mutable refs, unauthorized key substitutions, source rollback and modified receipt history. It does not sign anything, deploy, or autonomously alter the model.

## Evidence boundary
Locally generated witness keys in tests are **synthetic**. Different keys or publication paths do **not** prove distinct administrators. The in-memory test journal is not durable external retention. A callback that reports a valid v5 source must genuinely revalidate the prior chain in production; tests model that predicate only.

No live independent witness administrator has supplied a signed enrollment challenge, publication, or durable highwater attestation. The local BRACE HTML interface has not been changed.

- independentAdministrationProven: false
- independentCustody: HOLD
- externalFinality: HOLD
- deployment: HOLD

## Next boundary — BRACE v8
Independently governed signing/enrollment endpoints and external retained highwater attestations with original HTTPS readback from different administrative domains. Qualify each administrative separation claim with direct evidence, not matching test fixtures.
