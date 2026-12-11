# CONVERGENCE-067 — Signed Issuer Enrollment and Persistent Highwater

## Design

The verification-only CONVERGENCE-067 stage requalifies the entire original CONVERGENCE-066 signed dual-anchor chain and requires **two further original signed issuer-enrollment certificates**. Each certificate binds an issuer signing-key fingerprint, its peer issuer fingerprint, the enrolled anchor key fingerprint, the exact source 066 anchor SHA-256, a role (A/B), and a one-use enrollment nonce. Both certificate originals are SHA-256-pinned canonical documents and must match two published-byte readbacks per issuer over allowlisted endpoints.

The protocol refuses absent or changed originals, competing signatures, duplicated issuer key roles, stale source anchors, and incorrectly reported highwaters. The output records both signed originals, their issuer signatures and key pins, and preserves explicit `independent_administration_proven=false` and `external_finality=HOLD`.

A new SQLite WAL/FULL one-use registry accepts only correctly structured successor receipts over a caller-supplied trusted predecessor tip. Each historical audit rechecks *both* original issuer signatures, exact enrollment hashes, chain commitment and nonpromoting trust flags. Reopening the registry rejects rollback, erased history, replay, competing ancestry and altered retained signatures. It is not an independently retained third-party highwater.

## Test scope

Sixteen focused adversarial tests use **locally generated synthetic** issuer keys and localhost HTTP sources, plus the complete historical 066 fixture sources back through 047. Tests cover original signed issuer enrollment, missing/changed originals, forged signatures, substituted signing keys, unavailable/duplicate publication, first and second authentic successors, cross-session replay, deleted history, retained signature corruption, missing original anchor B, and false finality promotion.

No issuer has been proven to be operated outside the local test environment. Multiple signing keys, distinct source IDs, two URLs and a local WAL database do not demonstrate independent institutional administration, hardware power-loss recovery or an authenticated production external checkpoint. Production verifier functions sign nothing, modify no source history, retry no missing evidence, and deploy nothing.

## Constitutional status

`independent_custody=UNVERIFIED`; `external_finality=HOLD`; `deployment=HOLD`; `independent_administration_proven=false`.

## Reproduction

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/recursive063:research/recursive064:research/recursive065:research/recursive066:research/recursive067:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive067 -p 'test_*.py' -v
```

## Next bound — CONVERGENCE-068

Require an actual independently administered issuer origin and a separately governed, original-signed highwater readback, preserving HOLD until genuine externally retained custody is produced. Do not infer organizational independence from key or URL diversity.
