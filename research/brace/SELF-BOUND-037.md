# SELF-BOUND-037 — The Open Convergence: Portable Proof Bundles

Series: SELF 038 — The Open Convergence
Date: 2026-12-13
Status: LOCAL TOY PROTOTYPE; NOT AUTHENTICATED CUSTODY

## Observed predecessor qualification
The previous SELF-BOUND-036 SQLite qualification workflow 49185493009 completed SUCCESS at SHA 9f8899acd10d03c08dcbcd07adef45bce05f3e49. The corresponding Pages workflow 49185490758 completed SUCCESS. These are separate from any claim of independent hosted readback.

## New executable component
`research/brace/self_bound_037.py` exports an integrity-only portable JSON bundle with fields:
`format`, `genesis`, `accepted`, `receipts`, `manifest_digest`.

Each receipt includes a simple event, a predecessor-bound transition commitment, and a deterministic digest. A separate `verify_bundle` method recomputes the complete lineage and exact accepted state from event data, checks canonical digests, rejects duplicate nonces, unsupported schema, invalid numbers and negative resource stock, and returns a concise verification report. It relies only on the supplied bundle, not the originating process or database.

## Observed local qualification
Twelve local Python unittest cases passed before the GitHub commit:
1. Valid multi-event proof.
2. Portable JSON serialize/deserialize and reverify.
3. Deterministic canonical manifest.
4. Altered event detection.
5. Truncated receipt detection.
6. Reordered receipt detection.
7. Accepted-state mutation detection.
8. Duplicate nonce rejection.
9. Negative stock rejection.
10. Non-finite and Boolean state input rejection.
11. Rehashed manifest with altered event rejected by separately checked receipt chain.
12. Empty history verifies correctly.

Run `python -m unittest research/brace/self_bound_037.py -v` in a clean Python 3.12 environment.

## Critical trust boundary
A self-contained digest chain can be internally consistent even when its creator is dishonest. A malicious creator able to replace all records and hashes can fabricate a *new*, internally consistent history. The format has **no enrolled origin signing key**, independent anchored genesis, trusted external highwater, tamper-resistant record storage, separate witness acquisition, or crash/power-loss verification. Therefore its result MUST be called INTEGRITY-ONLY, not independently authenticated custody, public proof of historical truth, or finality.

The example proof bundle is synthetic and only demonstrates the schema. Do not treat its generated identity, events or digests as real admission receipts.

## Future gates
1. Bind exported manifests to the prior SQLite accepted tip and raw source receipts, including source row digests and exact database snapshot provenance.
2. Enroll authorized issuer public keys, sign domain-separated manifests and verify revocation/authority epochs.
3. Independently fetch original anchors and retained highwater from separately controlled source domains.
4. Recreate corruption/replay/crash scenarios against durable storage and test power-loss behavior.
5. Publish an exact-commit proof artifact and verify its independent hosted HTTPS readback.
6. Add bounded external-client read-only replay, reject external writes and self-issued authority.
7. Establish qualified multi-agent and cross-domain custody only after independently observable tests.

## Next
SELF 039 — The Distributed Convergence: independent runtime replay of pinned original proof bundles and explicit witness-domain provenance with no false quorum credit.

IDENTITY: UNCHANGED IN PROTOTYPE
HISTORY: SELF-CONTAINED REPLAYABLE INTEGRITY
AUTHENTICATION: NOT IMPLEMENTED
EXTERNAL FINALITY: HOLD
