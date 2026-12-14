# SELF-BOUND-043 — The Cross-Domain Witness: Bounded HTTP Origin Readback

Series: SELF 044 — The Cross-Domain Witness
Date: 2026-12-13
Status: EXECUTABLE LOCAL HTTP RETRIEVAL PROTOTYPE; INDEPENDENT EXTERNAL CUSTODY HOLD.

## Advancement
The module `research/brace/self_bound_043.py` performs actual read-only HTTP GETs to two separately configured origin URLs. Each origin is restricted to an explicitly supplied URL, and its returned original bytes must match a separately supplied expected SHA-256. The verifier rejects URL redirects, duplicate domain names, duplicate protocol/hostname/port origins, invalid schemes or credentials in URLs, oversized responses, unavailable endpoints, mismatched content and malformed expected digests. Its HTTP retrieval in CI uses separate loopback server ports; different ports and endpoint labels do NOT prove independent organizations.

## Observed local qualification
Twelve unittest cases passed locally with resource warnings treated as errors on a container prototype. The committed implementation contains the equivalent 12 scenarios. Test cases: successful two-origin readback, JSON pin roundtrip, insufficient pins, duplicate domain, duplicate origin, changed second source, wrong digest, body-size bound, invalid scheme, unavailable endpoint, missing original path and invalid digest shape.

Run: `python -W error::ResourceWarning -m unittest research/brace/self_bound_043.py -v`.
The source uses only Python standard library. Network access is restricted in the test to the in-process local HTTP servers; no requests to external witness institutions have been executed.

## Security boundary
- A pair of independent HTTP server processes or endpoints is not proof of separately controlled acquisition or durable archival provenance; both local servers in this test are controlled by the same fixture.
- The expected digest and endpoint pins are externally supplied *inputs*. Their source, signer enrollment, freshness and immutability are not established here.
- HTTP, while sufficient for local testing, is not authenticated against network adversaries. Production external acquisition must require HTTPS with independently trusted server identities, redirect/SSRF policy, domain pinning, expiry and safe DNS resolution.
- An adversary who controls a source may supply matching but fictitious bytes. A digest match proves consistency against a pinned digest, not historical truth.
- The verifier is read-only; it does not install successors, atomically consume real authorization challenges, update retained highwater or fetch independently controlled custody certificates.
- The illustrative JPG is not an operational dashboard.

## Next required gates
1. Obtain externally issued, cryptographically enrolled source anchors and authenticated genesis record.
2. Retrieve original evidence from two genuinely separately operated HTTPS sources with independent control evidence.
3. Compare signed highwater and tip against retained external originals; preserve conflicting branches and stop on split brain.
4. Establish durable cross-session challenge consumption, failure injection and independent witness possession audits.
5. Independently verify Git CI and Pages at the exact commit SHA, and retrieve hosted evidence by HTTPS.

## Previous confirmed publication
SELF-BOUND-042 run 49210579031 and Pages run 49210575888 both completed SUCCESS for commit 1df53541556895f97c186c4f87553bd3dee6d731; this is not independent custody proof.

## Next
SELF 045 — The Anchored Source: domain-separated, independently enrolled original-source signatures and read-only remote checkpoint comparison.

IDENTITY: CONSERVED BY SOURCE CHECKS
ACTUAL HTTP BYTES: TESTED LOCALLY
DISTINCT NETWORK ORIGINS: TESTED
DISTINCT OPERATORS: NOT PROVED
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
