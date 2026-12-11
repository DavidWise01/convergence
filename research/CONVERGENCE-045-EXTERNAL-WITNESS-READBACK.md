# CONVERGENCE-045 — Externally Enrolled Witness Readback and One-Use Consumption

## Purpose

The 044 production checkpoint is still unsigned by an independently governed witness. CONVERGENCE-045 provides a **verification-only** bridge to a future separately signed and published checkpoint; the CI tests do not create an external institution or substitute a local test signer for one.

## Exact admission contract

1. Read a canonical enrollment document against its *separately supplied* SHA-256 pin, exact witness ID and authority-domain string. Its 32-byte Ed25519 public key must be byte-for-byte consistent with the key fingerprint included in the signed 044 checkpoint.
2. Read the original 044 signed receipt against its SHA-256 pin. Check the exact expected one-use nonce, exact predecessor highwater, and original Ed25519 signature.
3. Read and independently rederive the pinned 043 comparison from two version-diverse source evidence bundles. Its digest and qualification outcome must agree with the signed 044 statement, including explicit signed REJECTED_RETAINED disposition on divergence.
4. Retrieve the original signed checkpoint bytes from two distinct URLs using the 039 transport: explicit allowed host, TLS/certificate verification for production HTTPS, SHA-256 pin, bounded size, timeout and no redirects. Distinct URLs alone do not prove independent source ownership.
5. Append the resulting original verification evidence to a SQLite WAL/FULL consumption ledger with one-use challenge and caller-supplied expected retained tip; audit refuses tampering, nonce reuse and rollback against trusted highwater.

## Qualification

20 tests cover cryptographically valid local fixtures and two actual loopback HTTP GETs, substituted identity, substituted public key, invalid signer, wrong original or remote bytes, missing readback, redirect, nonce/predecessor replay, altered comparison, exact durable readback, restart replay, stale highwater, removed history, altered digest, false finality promotion and duplicated URL. Tests use a locally generated ephemeral signing key with no claim of external custody.

The CI also independently performs a live GitHub HTTPS fetch of a tracked immutable commit file with an exact SHA-256, using CONVERGENCE-039's live transport. This proves real network readback only; it cannot replace an actual independent 044 checkpoint signature.

Run:

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive045 -p 'test_*.py' -v
```

**Boundaries:** independently controlled signing key: HOLD; separately administered archive and trusted highwater: HOLD; external finality: HOLD; original historical HJC-125 projection evidence: HOLD; automatic self-modification and deployment: DISABLED.

## Next natural bound — CONVERGENCE-046

Require a publication source whose identity is attested outside the project and a separately pinned checkpoint highwater, with a one-use witness acknowledgment produced and retained by the actual custodian. Do not promote HOLD until those inputs are present.
