# BRACE v5 — Pinned Published Evaluator Originals

This release adds a verification adapter for exact, commit-addressed HTTPS publication of a pre-existing **signed BRACE v4 reconciliation receipt**. It preserves all BRACE v1–v4 originals and retains a v5 append-only publication receipt that references the exact signed v4 hash.

## Gate
The caller supplies: immutable GitHub HTTPS URL, SHA-256 of the publication bytes from a separately trusted channel, pinned Shadow and v4 highwater, enrolled Ed25519 verification key fingerprint and a separately retained publication highwater. Every v5 reopening requalifies the v4 signatures and Shadow originals. Every admission fetches the immutable URL twice, compares exact original bytes, compares the SHA-256 and requires the publication to equal the canonical wrapper of a retained v4 signed original.

Only a signed v4 evaluation already present in the pinned source ledger can be published. Repeated publication of the same evaluation is rejected. Missing source, key substitution, changed bytes, stale highwater, non-canonical wrapper, mutable URL, failed readback and replay all cause HOLD.

The included regression suite uses synthetic transport and locally generated Ed25519 signing keys. The GitHub Actions workflow separately retrieves this very report twice over actual HTTPS at a pinned commit, comparing its bytes to the checked-out original. That demonstrates public publication only, not independent evaluator administration.

## Unresolved trust boundary
A public HTTPS file cannot attest that a different organization administers its signing keys. GitHub-hosted storage is not necessarily independently retained witness highwater. Production crash-safe persistence and externally governed enrollment require separate evidence and external trust roots.

- independent_administration = UNVERIFIED
- external_finality = HOLD
- deployment = HOLD
- autonomous_refinement = DISABLED
- local A:/brace-i-id.html = NOT MODIFIED

## Next step — BRACE v6
Document and verify separate real evaluator enrollment and custody provenance, original signed enrollment challenges, non-equivocating independent witness highwater and cross-session retained publication receipts. Preserve HOLD until a real separate administrator provides those originals.
