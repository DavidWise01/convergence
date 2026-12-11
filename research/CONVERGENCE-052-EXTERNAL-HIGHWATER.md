# CONVERGENCE-052 — Separately Signed Archive Highwater and Cross-Session Consumption

## Purpose and authority boundary

CONVERGENCE-052 introduces an additional, separately pinned Ed25519 custodian public key over an exact, fully reconstructed CONVERGENCE-051 signed archive receipt and its retained 051 highwater. The new verifier has **no production key-generation or signing function**. The original signed 052 acknowledgment, trusted 051 highwater and expected 052 predecessor are all supplied rather than fabricated by the protocol.

## Exact protocol

1. Re-execute the entire CONVERGENCE-051 verification including 050 historical originals, original 047/048/049 source receipts, signed archive witness and pinned HTTP(S) readbacks. Open the 051 archive and demand a caller-supplied exact trusted highwater; the specific signed 051 original must also already be retained in that archive.
2. Require an externally supplied 052 custodian Ed25519 public key pinned independently by its SHA-256 fingerprint. It must differ from the 051 archive witness's key.
3. Verify the original 052 domain-separated signature over ordinal, one-use nonce, exact prior 052 highwater, exact retained 051 highwater, signed 051 original receipt digest, 050 audit digest, original catalog digest and historical 049 highwater. All authority stays `RETAIN_ONLY`, `execute=false`, `external_finality=HOLD` and `independent_custody=UNVERIFIED`.
4. Read the original signed 052 acknowledgment from a SHA-256 pinned local file and read identical bytes from two distinct pinned HTTP(S) URLs. Missing originals, redirects, changed bytes or competing publications return HOLD.
5. Consume only verified 052 evidence into a SQLite WAL/FULL predecessor chain using an operator-supplied exact prior 052 tip. Every audit re-verifies all original signed 052 statements and enforces exact ordinal, one-use nonce, pinned custodian identity and trusted terminal highwater. Durable replay and rollback are rejected.

## Qualification and limitations

The 24 adversarial tests regenerate authentic **synthetic** 047–051 signed history using the real prior test fixtures, then sign 052 highwater acknowledgments with a different locally generated ephemeral key. Both 051 and 052 original publications are retrieved through actual HTTP requests against loopback servers. Tests refuse original source removal, missing retained 051 history, stale 051 or 052 pins, altered original, forged signatures, key substitution, wrong nonce, absent/redirected/conflicting remote bytes, repeated consumption, deleted history and altered retained signature. Two valid 052 successors are admitted with exact predecessor linkage.

The third-party independence requirement is **not satisfied by synthetic keys, loopback HTTP, separate URLs or GitHub readback**. The local 052 registry's hash chain depends on a caller supplying a truly independently retained trusted tip; without that external control it is not independently durable. Production HTTPS enforces certificate validation, SHA-256 byte pins, no redirects and bounded read size; loopback HTTP is for tests only.

Real outside custodian enrollment, physical administration and separately retained highwater: **HOLD**. Original HJC-125 and HJC-132 archives: **HOLD**. Autonomous software/model self-modification and deployment: **DISABLED**.

## Test command

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive052 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-053

Require truly external signer enrollment and independently retained highwater, and verify an out-of-band, signed original custody acknowledgment against two separately administered publication services. If external evidence is missing, keep admission on HOLD; do not substitute CI-generated signatures.
