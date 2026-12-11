# CONVERGENCE-051 — Signed Full-History Archive Witness

## Objective

Extend CONVERGENCE-050's complete historical-source auditor with a **separately pinned, externally issued archive-witness acknowledgment**. Every admission must reconstruct the 050 full original-history audit first; it cannot accept the latest 049 highwater verdict alone. The 051 verifier contains **no signing or key-generation operation**.

A domain-separated Ed25519 statement binds:
- Entire reconstructed 050 audit digest;
- Exact original source catalog SHA-256 and historical 049 highwater;
- Separately supplied 051 archive predecessor, ordinal, bounded one-use nonce;
- Externally pinned archive witness identity and Ed25519 public-key fingerprint;
- `ARCHIVE_ONLY`, `execute=false`, `independent_custody=UNVERIFIED` and `external_finality=HOLD`.

The signed original is read against a separate SHA-256-pinned local file and fetched from two different allowlisted network URLs with pinned byte readback. Production uses HTTPS with certificate validation and no redirect; loopback HTTP is test-only. Distinct URLs and keys do not prove independent control of infrastructure or signing authority.

The 051 SQLite WAL/FULL append-only registry retains verified signatures and exact historical commitments. Its audits recompute every signed statement against each original predecessor, verify original Ed25519 signatures and enforce an operator-supplied expected highwater. It cannot promote itself to independent finality, execute code or deploy a candidate.

## Adversarial qualification

The 24-case regression suite constructs real **synthetic** signed 047, 048 and 049 historical ancestors using the prior 050 fixture and a locally controlled ephemeral 051 witness key. It uses actual local HTTP GETs for the antecedent and archive-witness publications. Tests reject missing original source/catalog, altered signatures, wrong witness ID/key pin, stale archive predecessor, wrong nonce, missing/tampered publication, remote conflict, redirect, replay, deleted history, altered retained signature, wrong historical highwater, and forbidden execution. Two valid signed archive successors are checked.

These locally generated keys and sources do **not** constitute authentic independent external custody, legal identity provenance, real HJC-125 matrices or the HJC-132 archive. Those remain **HOLD**. This qualification demonstrates protocol behavior, not autonomous recursive software/model improvement.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive051 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-052

Require a genuinely independently administered signing identity and an externally retained, cross-session original archive highwater. Reject incomplete out-of-band custody rather than treating a cryptographic fixture as an independently issued witness.
