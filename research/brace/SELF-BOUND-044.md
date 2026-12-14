# SELF-BOUND-044 — The Anchored Source

Series: SELF 045 — The Anchored Source
Date: 2026-12-14
Status: Local signed-source demonstration; not independently qualified external custody.

## Implementation
The file `research/brace/self_bound_044.py` is the prior SELF 045 signed genesis/highwater and HTTP original-byte retrieval prototype, now committed from its retained conversation artifact. It tests Ed25519 signatures against supplied keys, source SHA-256 commitments and multiple local test origins. Separate local origins do not establish operator independence.

The prior user-visible local run reported 16/16 successful tests. This earlier result is not transferred to the exact Git commit until GitHub Actions qualifies this committed source.

## Trust limits
- Test signer keys and read-only loopback servers are generated in one local testing environment.
- Keys, source hashes and expected highwater are verifier inputs, not independently enrolled and witnessed original ledger records.
- HTTP localhost origin differences do not establish separate real-world source acquisition.
- No crash-safe remote custody admission or independent retained external highwater is established.
- A successful CI or Pages workflow is evidence of build/test execution or deployment, not cryptographic third-party finality.

## Next
SELF 046 — The Anchored Succession: signer-epoch handoff bound to a pinned genesis and retained history with denial of replay and competing successors.

INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
