# CONVERGENCE-048 — Out-of-Band Trust-Anchor Provenance and Persistent Highwater

## Objective

Extend CONVERGENCE-047 beyond two signed administrator enrollments. This is a verification-only gate accepting a third, separately pinned **provenance authority** signature that binds exact original source/highwater enrollment bytes, the original 047 admitted evidence digest, the historical highwater predecessor, a one-use challenge and the caller-retained current 048 tip. It never generates private keys or promotes a local test fixture to independent finality.

## Original-source verification

At each candidate admission the verifier re-runs 047 source/highwater administrator attestation signature checks and original 046 signed highwater verification with exact supplied identities and pins. It then reads the original canonical 047 admission file and compares its contents against that derived 047 output. The out-of-band provenance public key and public-key SHA-256 are passed separately and must be distinct from both administrator public-key fingerprints. A signed domain-separated provenance statement binds the 047 admission, both enrollment file digests, both administrator trust anchors, 046 predecessor, current 048 predecessor and nonce. Its exact signed original is read from an independently pinned local file.

Actual HTTP(S) GET retrieves the exact 047 admission from two separate URLs under allowlisted hosts, enforcing TLS and full SHA-256 pinning for production HTTPS. Local-loopback HTTP is enabled only for deterministic test fixtures. Distinct URLs, keys and labels are insufficient to establish organizational independence.

## Retained highwater

The SQLite WAL/FULL local registry retains every accepted 048 digest, exact original verification result, predecessor, and nonce as an append-only SHA-256 commitment chain. At every admission the caller must supply the previously retained 048 highwater tip, which is checked before writing. Restart readback, deleted history against a trusted pin, conflicting predecessor, replay and changed administrator/provenance pins return HOLD.

The 048 registry rechecks canonical preserved verdicts and the commitment chain on each audit. For a full audit of external administrator and provenance signatures, original signed source documents, certificates, published readbacks and all independently retained public-key pins must also be retained and revalidated. The local registry alone cannot prove such external custody.

## Qualification and limitations

22 synthetic unit tests cover the three pinned key roles, authentic signatures, 047 source revalidation, live local HTTP readbacks, wrong signatures and pins, stale predecessors, changed source enrollment, competing publication bytes, redirects, deleted originals, durable cross-session replay and rollback, corrupted local commitments, two valid successors and forbidden finality. Cryptographic signers are locally generated ephemeral test identities, not outside administrators.

The CI runs on Python 3.12 and 3.13 and also performs an actual pinned GitHub HTTPS readback of this immutable-commit report. That proves byte identity on GitHub, not external authentication of the project's historical HJC evidence.

**Independent administrative provenance, separately administered highwater and real outside witness signatures: HOLD.** Historical original HJC-125 matrices and HJC-132 archive: HOLD. Real software self-modification or automatic deployment: DISABLED.

## Next natural bound — CONVERGENCE-049

Publish an explicit original-source provenance package with remote, independently governed key enrollment and a trusted highwater held outside the project's control. Until separately administered signatures and custody are actually observed, stop on HOLD rather than infer independence.
