# BRACE v76 — Independent Custodian Evidence Screening (Admission HOLD)

## Verified predecessor
BRACE v75 Actions runs 49126236793 and 49126289079 completed SUCCESS; the final Pages deployment 49126301819 completed SUCCESS. BRACE v74 provisional GitHub-only checkpoint hash remains `e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`.

## What is implemented
`brace_external_custody_v76.mjs` provides a fail-closed Ed25519 evidence-bundle screening function that requires a caller-supplied out-of-band witness trust fingerprint, independently verified operator claim, retention domain claim, and exact retained-byte hash. It checks the origin-signed checkpoint challenge and witness response using the prior v75 verifier, authenticates witness-signed retention and one-use consumption statements, and compares those to a separately supplied retained-highwater record. Mismatching fingerprints, domains, checkpoints, challenges, dates, replay lists and signatures are rejected.

**An important boundary:** the verifier cannot establish the veracity of the *caller-supplied* assertions of independent administration, network retrieval or durable retention. A malicious party with a locally generated key can satisfy cryptographic syntax in synthetic fixtures. The software therefore never returns independent custody PASS or external finality PASS, even for a structurally and cryptographically consistent bundle.

The real read-only CLI `brace_external_inventory_v76.mjs` consumes the existing v75 inventory, whose external trust fields are all null. A successful CLI output must explicitly say `externalWitnessAdmitted:false` and `externalFinality:HOLD`. Any purported new external evidence in the inventory causes this conservative read-only gate to stop until independently verified intake is implemented.

## Qualification
Fifteen synthetic adversarial Node tests target wrong key fingerprints, signature substitution, external-domain mismatch, challenge replay, altered retention/consumption, missing highwater, expiry and fabricated finality. CI runs Node 22 and Node 24 and an independent commit-pinned HTTPS double-read of source, tests, inventory-gate implementation and this report.

No real external witness has been enrolled. No external signed original or independent retained checkpoint has been retrieved. No real physical cold recovery has been observed.

**External finality: HOLD.**

## Next boundary
A real external custodian must provide evidence via an independently authenticated mechanism outside the GitHub administrative domain, with a verified out-of-band trust anchor, fresh challenge, durable one-use consumption and cold-recovery readback. Do not substitute a GitHub CI runner or synthetic fixture for that witness.

**Hegemonic. Diodic. Temporal.**
