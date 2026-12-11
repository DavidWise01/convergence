# CONVERGENCE-049 — External Custodian Enrollment and Signed Highwater Intake

## Purpose

An exact verification-only intake gate for a separately supplied Ed25519 custodian enrollment and signature on the original 048 provenance receipt. The verifier does **not** create a custodian, generate any production private key, sign a receipt, grant deployment authority, or infer institutional independence from distinct labels.

## Admission

1. Load the canonical 048 provenance verdict against its independently supplied SHA-256 file pin. Verify its declared 048 domain, original digest, nondeployment and HOLD status. This check alone does not repeat the complete live 048 source-certificate provenance; upstream 048 qualification must separately be retained.
2. Load the custodian's canonical enrollment file, require the exact externally trusted custodian identifier and authority domain, and bind its Ed25519 public key to an independently supplied SHA-256 key fingerprint.
3. Load the separately pinned custodian acknowledgment, validate an Ed25519 signature on a domain-separated statement naming the source 048 file digest, enrollment digest, ordinal, one-use nonce and exact caller-retained predecessor tip.
4. Retrieve acknowledgment bytes from two explicitly allowed HTTP(S) publication URLs. Production uses HTTPS, TLS verification, exact SHA pinning, bounded size and no redirects. Loopback HTTP is enabled only for CI fixtures.
5. Retain accepted evidence in a SQLite WAL/FULL, hash-chained, one-use consumption registry. Audits reverify each signed statement and source acknowledgment digest, then compare the resulting chain tip with a separately retained expected highwater. A deleted registry cannot pass a prior external tip.

## Scope and cautions

Two URLs controlled by the same administrator are not independent sources; a self-declared custodian ID is not proof of outside ownership. The tests deliberately use locally generated ephemeral keys and loopback HTTP. They establish reproducible protocol behavior **not real third-party custody**.

The verifier does not independently establish the real identity, legal authority or control of an outside custodian, actual preservation of its records, original HJC-125 matrices, or HJC-132 frozen archive. All those remain HOLD. No automatic model retraining, source rewriting or deployment occurs.

## Qualification

24 focused adversarial tests validate pinned original evidence, enrolled keys, domain/identity substitution, forged signature, stale ordinal/nonce/highwater, exact HTTP retrieval, redirect and missing-publication refusal, durable replay and rollback detection, signature tampering on retained audit and two correctly chained successors.

CI runs Python 3.12 and 3.13 plus a live SHA-256 pinned GitHub HTTPS readback of this report. The GitHub report is a publication-byte smoke test, **not** an independent custodian's signature.

## Next bound — CONVERGENCE-050

Audit the entire historical chain from original signed source receipts, independently pinned enrollment and externally held custody checkpoints, not merely the retained verdicts. Reject any missing historical source or unverifiable organizational control; do not convert a PASS on synthetic fixtures into external-finality PASS.
