# CONVERGENCE-066 — Signed External-Anchor Highwater Admission

## Goal

Add a verification-only gate above the original CONVERGENCE-065 bilateral recovery chain. The verifier requalifies both consumed original 063 receipts, full 062 signed custody sources, retained SQLite A/B highwaters, and 065 post-commit recovery before considering new anchoring evidence.

It then requires two additional original, domain-separated Ed25519 attestations: one for custodian A's exact highwater and one for custodian B's. Every attestation binds the immutable 065 verdict SHA-256, A or B role, one-use nonce, exact witness tip, independent caller-supplied public-key fingerprint, and original 062 custodian source-key fingerprint. Both are canonical SHA-256-pinned original files whose bytes must match two allowlisted HTTP(S) publication readbacks per original. Changed highwaters, missing originals, forged signatures, substituted keys, missing/duplicate publications, deleted A/B history and missing B signed consumption fail closed.

## Evidence boundary

The term 'external anchor' describes the acceptance interface for outside-issued evidence, not a claim that any external organization actually issued the fixture receipts. The tests generate all extra signing keys in one CI process and publish to local loopback servers. No independently administered root, authentic third-party statement, production power-loss recovery, or real separately held highwater is established. Both anchor outputs preserve `independent_custody=UNVERIFIED`, `external_finality=HOLD`, `deployment=HOLD`, and `independent_administration_proven=false`.

The production path is observation-only. It does not generate or store production signatures, mutate ledgers, retry missing witness consumption, promote finality, execute tools, or deploy applications.

## Qualification

Sixteen adversarial tests cover valid dual signed original anchors, forged A/B signatures, incorrect highwater, key fingerprint substitution, missing original files, modified canonical bytes, duplicate or unavailable remote publications, erased A/B receipts, and missing B historical signed original. All checks re-run historical 065 qualification.

## Reproduction

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/recursive063:research/recursive064:research/recursive065:research/recursive066:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive066 -p 'test_*.py' -v
```

## Next bound — CONVERGENCE-067

Qualify durable independent issuer enrollment and separately persisted original witness highwater, rejecting fixture-only claims as external-finality evidence. No release of custody HOLD without an authentic outside administrator.
