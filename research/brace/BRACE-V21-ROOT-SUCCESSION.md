# BRACE v21 — Root Rotation, Terminal Revocation and Retained Historical Succession

BRACE v21 adds additive authority-root lifecycle verification above retained BRACE v20 enrollment. It requires the original caller-enrolled v20 root keys, both authenticated authority identities, the exact retained v20 highwater and independently pinned v21 journal highwater. On each reopen it revalidates the v20 enrollment, which in turn revalidates the underlying v19 signed issuer/custodian originals. The v21 journal uses a separate SQLite WAL/transactional CAS store and preserves an append-only receipt of every root-change original.

Each v21 change contains the authorized role, existing authority, pinned source, per-role sequence number, exact global predecessor receipt, globally unique nonce, previous root fingerprint, and either a replacement root with fingerprint or a terminal revocation. The current root must sign the original. A replacement root must **also countersign an exact acknowledgment**, binding the previous change original SHA-256, same nonce, authority, role and predecessor. The initial root anchors are independently supplied and cannot be silently substituted; previous root fingerprints cannot be reintroduced. Revocation is terminal for its role, and an absent successor cannot be automatically inferred.

Every retained change is independently re-fetched twice at its commit-SHA-addressed publication URL, checked against the caller-supplied exact SHA-256, verified using the then-active Ed25519 root, and replayed in historical order. An invalid original, reused nonce, stale predecessor, revoked signing role, conflicting key, missing countersignature, competing SQLite CAS, mutated receipt or missing independently pinned highwater triggers fail-closed HOLD.

## Evidence limits

The fixtures synthesize the initial roots, replacement keys, original-byte fetch adapters, and upstream v19/v20 history in a single process, while using actual SQLite subprocess transactions. That proves the tested protocol behavior **only**, not independent administration or independently durable checkpoints. Distinct keys, named authorities or URLs do not establish different ownership. No real external root rotation, root revocation service, independent signed highwater, or separate host has been attached.

- Signed lifecycle/regression qualification: subject to GitHub Actions.
- Independent administrative custody: UNVERIFIED.
- Actual independently retained highwater: HOLD.
- External finality: HOLD.
- Automatic self-modification: DISABLED.
- `A:/brace-i-id.html`: UNCHANGED.

## Next natural bound — BRACE v22

Collect and compare retained highwater from separately administered signing domains. Require authenticated original-byte publication of both the current and former root succession chains, verify negative/revoked-authority responses, and test independent external checkpoint readback after real restarts. Do not elevate custody or finality from synthetic signatures alone.
