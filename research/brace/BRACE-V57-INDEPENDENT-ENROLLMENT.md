# BRACE v57 — Independent Custodian Enrollment Readiness

## Intent
Stop accumulating simulated recovery signatures as if they were proof of independent custody. v57 defines an explicit human-operated intake contract for two genuine custodians and a read-only validator that screens the *shape* of the submitted evidence references.

`assessEnrollmentReadinessV57` checks canonical caller-controlled highwater, fresh ceremony challenge, epoch, distinct operator IDs, claimed organizations, signer-key fingerprints and storage namespaces. It also requires SHA-256 pointers to external identity, retention, recovery, physical power-cycle, durable challenge-consumption, and separate witness-attestation evidence for both custodians. A pointer is **not** a fetched original or verified real-world event.

## Human-required enrollment steps
1. Recruit two independent custodians who explicitly consent to operate the retention and recovery systems. Confirm legal identities and organizational control using trustworthy sources outside the applicants' own statements.
2. Establish key fingerprints and independently controlled storage endpoints in a trusted record that precedes the ceremony. Keep private keys private; only public fingerprints and nonsecret evidence hashes are published.
3. Issue a fresh, caller-controlled nonce and record the retained local and registry highwater separately from the candidate sources.
4. Each custodian archives the exact original independently, signs its immutable retention receipt, and records the predecessor commitment.
5. An independently authorized witness observes a **real physical device shutdown and restoration**, records device/medium identity, power-loss evidence and restored SHA-256, and signs an exact nonsecret attestation.
6. Each custodian durably consumes the same fresh challenge in its *own* atomic registry. After restoration, separately attempt reuse and retain rejection evidence.
7. An independent auditor double-reads the immutable originals and signed evidence. Review all contradictory, substituted, replayed and stale records.
8. Only an externally supported audit may consider qualifying custody and physical recovery; never infer success from test fixture results.

## Qualification limits
- Code and 14 adversarial tests: COMMITTED; CI result pending.
- Intake shape can be SCREENED FOR HUMAN REVIEW, but no custodian is enrolled by this code.
- External identities or administrator control: UNVERIFIED.
- Real off-host storage and physical power-loss recovery: UNVERIFIED.
- External finality: HOLD.
- Signed claims without external originals: NOT ADMISSIBLE AS PHYSICAL PROOF.

## Next meaningful step
Obtain genuine, consenting custodian and witness enrollment and evidence originals. An additional simulated evidence round is not a substitute.

**Hegemonic. Diodic. Temporal.**
