# BRACE v76 — Independent Custodian Evidence Screening (Admission HOLD)

## Verified predecessor
BRACE v75 Actions runs 49126236793 and 49126289079 completed SUCCESS; the final Pages deployment 49126301819 completed SUCCESS. BRACE v74 provisional GitHub-only checkpoint hash remains `e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`.

## What is implemented
`brace_external_custody_v76.mjs` provides a fail-closed Ed25519 evidence-bundle screening function that requires a caller-supplied out-of-band witness trust fingerprint, independently verified operator claim, retention domain claim, and exact retained-byte hash. It checks the origin-signed checkpoint challenge and witness response using the prior v75 verifier, authenticates witness-signed retention and one-use consumption statements, and compares those to a separately supplied retained-highwater record. Mismatching fingerprints, domains, checkpoints, challenges, dates, replay lists and signatures are rejected.

**An important boundary:** the verifier cannot establish the veracity of the *caller-supplied* assertions of independent administration, network retrieval or durable retention. A malicious party with a locally generated key can satisfy cryptographic syntax in synthetic fixtures. The software therefore never returns independent custody PASS or external finality PASS, even for a structurally and cryptographically consistent bundle.

The real read-only CLI `brace_external_inventory_v76.mjs` consumes the existing v75 inventory, whose external trust fields are all null. A successful CLI output must explicitly say `externalWitnessAdmitted:false` and `externalFinality:HOLD`. Any purported new external evidence in the inventory causes this conservative read-only gate to stop until independently verified intake is implemented.

## Verified hosted CI — December 13, 2026

[BRACE v76 Actions run 49127225530](https://github.com/DavidWise01/convergence/actions/runs/49127225530) completed **SUCCESS** on both Node 22 and Node 24. The commit-pinned independent source/report double-read job also completed SUCCESS. Node 22 logged **15/15 adversarial tests passed**, zero failed.

The real, empty witness-inventory screening emitted `NO_EXTERNAL_CUSTODIAN_EVIDENCE_ADMISSION_REFUSED` with `externalWitnessAdmitted:false`, `physicalColdRecoveryProven:false`, and `externalFinality:HOLD`. Byte-level SHA-256 of the inventory file as read in the hosted job: `7fd693d38b1218d3d1658ebc5f21433fa568a5a36f386eba39a4b79091bd7bd8`.

**The successful workflow establishes screening behavior and an honest admission refusal.** It does not provide a signed or independently retained external checkpoint, independent network retrieval, external one-use challenge consumption or a physical cold-restart receipt.

## Qualification
Fifteen synthetic adversarial Node tests target wrong key fingerprints, signature substitution, external-domain mismatch, challenge replay, altered retention/consumption, missing highwater, expiry and fabricated finality. CI runs Node 22 and Node 24 and an independent commit-pinned HTTPS double-read of source, tests, inventory-gate implementation and this report.

No real external witness has been enrolled. No external signed original or independent retained checkpoint has been retrieved. No real physical cold recovery has been observed.

**External finality: HOLD.**

## Next boundary
A real external custodian must provide evidence via an independently authenticated mechanism outside the GitHub administrative domain, with a verified out-of-band trust anchor, fresh challenge, durable one-use consumption and cold-recovery readback. Do not substitute a GitHub CI runner or synthetic fixture for that witness.

**Hegemonic. Diodic. Temporal.**
