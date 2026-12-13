# BRACE v75 — External Witness Candidate and Durable One-Use Challenge Gate

## Verified predecessor
BRACE v74 GitHub Actions run 49123756499 completed SUCCESS, and the final v74 GitHub Pages deployment run 49123769566 completed SUCCESS. The provisional **GitHub-only** cross-run checkpoint SHA-256 is `e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`. It is not independently retained or signed by an outside custodian.

## Implemented boundary
`brace_witness_gate_v75.mjs` implements a fail-closed **candidate** admission protocol using Node's Ed25519 verifier. It authenticates:
- The canonical v74 checkpoint digest and its GitHub-only finality classification.
- Witness ID and Ed25519 SPKI SHA-256 fingerprint matching the claimed public key.
- Challenge identity, checkpoint pin, issuance time, maximum five-minute lifetime and fresh-time boundary.
- Origin Ed25519 signature on the challenge, and the witness's Ed25519 signature over a response binding the complete challenge, origin signature and public-key fingerprint.

A separate `consumeLocalOnce()` operation uses an atomic `wx` file creation on a local directory, a fully written/fynced receipt, directory fsync, exact local readback and replay rejection. It is **local-only one-use consumption**, not outside administrative custody. Distinct domain authority and independent off-host checkpoint readback cannot be inferred from a second Ed25519 key generated in CI.

## No fabricated external admission
The `brace_v75_external_inventory.json` file pins the v74 SHA-256 and declares all external fields explicitly null. `brace_witness_inventory_v75.mjs` validates this as **NO INDEPENDENT WITNESS ADMITTED**. If someone populates any of those fields, the read-only CLI fails closed until an authenticated real-world admission and retention workflow is explicitly designed; it never treats a self-declared outside key as independently trusted.

Fifteen adversarial Node tests create synthetic keys only within temporary test fixtures, cover substitution, expiry, replay, invalid signatures, mismatch, local persistence and false external finality. Passing tests establish *software* behavior, not any independent witness's actual participation.

## Hosted verification — December 13, 2026

[BRACE v75 GitHub Actions run 49126236793](https://github.com/DavidWise01/convergence/actions/runs/49126236793) completed **SUCCESS**, including both Node 22 and Node 24 adversarial-test jobs and commit-pinned source/report readback. Node 22 logged 15 tests, 15 passed and 0 failed; Node 24 job also concluded SUCCESS.

The real-deployment, read-only admission inventory returned:
- `independentCustodianAdmitted: false`
- `challengeConsumedExternally: false`
- `physicalColdRecoveryProven: false`
- `externalFinality: HOLD`
- External trust-anchor, enrollment receipt, signed challenge receipt, witness signature, retained checkpoint readback and durable external one-use evidence: all absent.
- Canonical source inventory SHA-256: `64ec9d6a38eccd046ba8ed38cd14d5882b60196a9b51b6ea5387c91e5102ce20`.

This qualifies the *software candidate gate and local replay defense only*, not independent witness enrollment or external physical custody.

## Qualification
- Source commits: published.
- CI tests and readback: pending actual execution.
- Independent external custodian enrollment: NOT PRESENT.
- Authentic origin-to-external challenge consumption: NOT PRESENT.
- External durable retained checkpoint readback: NOT PRESENT.
- Physical power-loss recovery: UNVERIFIED.
- External finality: HOLD.

## Next
Only proceed to real independent witness admission after obtaining externally authenticated identity and public-key control, separate administration, an outside retained checkpoint and a durable one-use consumption receipt. Stop on any mismatch.

**Hegemonic. Diodic. Temporal.**
