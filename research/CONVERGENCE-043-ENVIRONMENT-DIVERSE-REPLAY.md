# CONVERGENCE-043 — Environment-Diverse Replay and Signed Review

## Architecture

The user-defined brace (i/self), box (id/time), toroid (sid/other) bounded recursive-improvement controller now tests a frozen CONVERGENCE-040 accepted plan and CONVERGENCE-041 deterministic candidate against two distinct **Python versions**, 3.12 and 3.13, each running on a separate GitHub Actions runner job.

Each runner creates *the same deterministic pinned JSON lookup candidate, baseline, test suite and accepted-plan receipt*, evaluates it with 041 and uploads canonical `evaluation.json` and `manifest.json`. Its manifest records the actual Python runtime version and exact SHA-256 commitment to the report. The comparison job downloads both artifacts, verifies canonical encodings and inner evidence digests, demands different versions and environment IDs, and checks the reports are byte-for-byte equivalent in canonical representation.

An exact match with a qualified test report yields only a **reproducible plan-review candidate**. A mismatch retains a rejection report, with `qualified=false`, `rejection_reason=CROSS_ENVIRONMENT_DIVERGENCE` and `deployment=HOLD`. The compare job uploads its evidence even when qualified reproduction fails. The durable SQLite WAL/FULL receipt archive can record both positive and negative comparisons; callers must pin a previously retained tip to detect rollback.

## Signed reviewer boundary

CONVERGENCE-043 can verify a domain-separated Ed25519 signature made by a separately enrolled public key, whose SHA-256 fingerprint must be trusted independently. The signed statement binds the exact comparison commitment, a one-use nonce, and `PLAN_REVIEW_ONLY`; `execute=false`. The CI tests generate an ephemeral local reviewer key and therefore **DO NOT establish independently controlled human review or third-party custody**. No approval signature is generated automatically for CI advancement.

## Important limits

- The two GitHub runner environments are separate processes and Python versions, but the same GitHub service and repository governance. This is version-diverse reproduction, **not independent institutional custody**.
- No arbitrary code candidates or live LLM weights are executed, improved, installed or redeployed. Candidate evaluation is restricted to SHA-256 pinned lookup-function JSON.
- Original HJC-125 evidence, independent external finality, real-world beneficial recursive improvement, and power-loss-safe recovery remain HOLD or UNTESTED.
- GitHub artifact uploads are retained in GitHub's standard CI artifact storage, not externally signed immutable archives.

## Adversarial qualification

24 synthetic tests cover matching reports; distinct runtime identities; pinned report hashes; inner evidence tampering; legitimately rehashed but competing results; retained mismatch; absent/symlinked evidence; retained matching results; nonce reuse; rollback; corrupted archive; signed review; wrong public-key fingerprint; forged signature; review veto on mismatch; changed nonce; modified comparison; execution claim rejection; and noncanonical manifest rejection.

## Next bound

CONVERGENCE-044 — cryptographically signed independently reviewed cross-environment checkpoint, exact two-source external readback, and finite rollback evidence. Do not claim independent custody without a real outside witness.
