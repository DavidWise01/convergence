# CONVERGENCE-044 — Signed Cross-Environment Checkpoints and Durable Rejection Succession

## Objective

Extend CONVERGENCE-043 reproducible Python 3.12/3.13 candidate evaluation into an authenticated checkpoint verification gate. A separately pinned Ed25519 public-key fingerprint is required. The checkpoint signs the exact comparison SHA-256 digest, prior highwater, bounded nonce, and a disposition; positive and rejected comparisons are both retained.

## Structure

A fixed reader reconstructs the exact 043 comparison from two environment bundles (manifest and evaluation report), checks an independently pinned on-disk comparison, and refuses substituted source evidence. Only then can a verification-only 044 checkpoint be authenticated using a separately supplied Ed25519 signature and pinned public key.

The canonical domain-separated signed statement binds:
- Exact 043 comparison commitment.
- Original retained predecessor highwater and one-use nonce.
- Exact signer public-key SHA-256 fingerprint.
- Disposition: QUALIFIED_FOR_REVIEW or REJECTED_RETAINED.
- Non-execution, deployment HOLD and independent-custody HOLD.

A locally retained SQLite WAL/FULL receipt registry validates the original signature on every audit, enforces predecessor continuity, a unique one-use nonce and an exact retained checkpoint body. Failed or divergent comparisons are treated as historical evidence, not erased or upgraded to approval.

## Two separate kinds of CI evidence

1. The 20-test adversarial suite uses synthetic environment bundles and locally generated ephemeral signing keys. It checks exact comparison binding, key substitution, signature tampering, replay, rollback, valid success and signed rejection custody.
2. A GitHub Actions matrix actually generates 043 output independently on Python 3.12 and Python 3.13, uploads both source bundles, then recomputes the exact cross-environment comparison in a third job. The job emits an **unsigned witness request** and never generates a fake independent authority key.

Signing witness key enrollment, independent third-party administration and independent external readback are **HOLD**. GitHub artifact retention is not independent custody. A candidate remains a JSON lookup-function evaluation; no arbitrary self-modifying code runs. Original HJC-125 source evidence and HJC-132 archive are missing; historical reconstruction remains HOLD.

## Qualification

Run with cryptography>=46,<47:

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044 python -m unittest discover -s research/recursive044 -p 'test_*.py' -v
```

## Next bound — CONVERGENCE-045

Enroll a genuinely externally controlled witness public key, consume a separately signed checkpoint from outside the CI domain, and check an independently retrieved exact original receipt against the trusted highwater. No independent-finality promotion until external governance is verified.
