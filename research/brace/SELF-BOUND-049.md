# SELF-BOUND-049 — The Federated Recovery Witness

Series: SELF 050 — The Federated Recovery Witness
Date: 2026-12-14
Status: LOCAL TEST DEMONSTRATION, NOT INDEPENDENT THIRD-PARTY CUSTODY

## Advancement
The module `research/brace/self_bound_049.py` fetches two separately pinned read-only HTTP checkpoint resources, authenticates each Ed25519 signature against a separately provided public key, checks both source-byte digest claims against a separately trusted SHA-256 value, and compares the complete signed checkpoint payloads. The full payload includes identity, tip, ordinal highwater, authority epoch and original-source digest.

When verified payloads disagree, it returns `HOLD_CONFLICT` and retains the complete observed claims in the returned result; it does not choose a winner by request ordering, timestamp or nominal majority. When matching payloads disagree with the caller-provided external anchor, it returns `HOLD_ANCHOR`. Only matching signed payloads consistent with the anchor return `MATCHED_SIGNED_CHECKPOINTS` (not custody finality). The function never modifies a local accepted state.

## Observed local tests
Sixteen tests passed locally on Python 3 with `cryptography`, with resource warnings treated as errors:
1. Two authenticated HTTP checkpoint payloads agree.
2. Caller pins remain unchanged.
3. Two distinct endpoint origins are not promoted to independent custody.
4. Wrong source digest is rejected.
5. Conflicting signed highwater produces HOLD_CONFLICT.
6. Conflicting signed tip produces HOLD_CONFLICT.
7. Old external anchor produces HOLD_ANCHOR.
8. Forged witness signature is rejected.
9. Substituted public key is rejected.
10. Duplicate domain is rejected.
11. Duplicate network origin is rejected.
12. Missing witness is rejected.
13. Invalid URL scheme is rejected.
14. Response size limit is enforced.
15. Non-JSON responses are rejected.
16. JSON portability of trust-pin input.

Run `python -W error::ResourceWarning -m unittest research/brace/self_bound_049.py -v`.
Requires `cryptography>=43,<50`.

## Critical evidence limits
- Both local HTTP fixture servers are under one test process, and both signing keys are generated locally. Distinct ports, signatures, domain labels or origins do NOT prove independent organizations or independently acquired originals.
- Public keys, trusted source digest, and expected external checkpoint are supplied as trusted inputs. Their actual provenance, enrollment, validity epoch, revocation status and durable retention are NOT qualified.
- HTTP is used for loopback tests; deploying this network client to untrusted input would require explicit SSRF restrictions, HTTPS authentication, DNS pinning and endpoint allowlists.
- The function authenticates signed checkpoint statements and source-digest claims, not actual custody possession of source bytes: this prototype fetches signed checkpoint JSON, not an independent original-byte archive.
- Two matching signed checkpoints alone do not establish historical truth, external finality or independent source acquisition.
- No mutable custody admission, signed resolution of forks, crash-safe cross-host atomicity, production autonomous action, physical power-loss test or independent remote attestation is implemented.
- The associated art is illustrative.

## Prior qualification
SELF-BOUND-048 CI run 49296102390 and exact-SHA Pages run 49296102205 both completed successfully for commit fef1155956ec98fb4f5aece9ac6a50de0f0fe540.

## Next
SELF 051 — The Original-Source Custody Probe: connect an independently fetched original-byte archive to signed checkpoint validation, with retained highwater, key enrollment and protected refusal on divergence.

IDENTITY: READ-ONLY VERIFIED WITH SIGNED CLAIMS
HISTORY: FULL CONFLICT CLAIMS RETAINED IN RESULT
LOCAL TESTS: 16/16 PASS
INDEPENDENT SOURCE OWNERSHIP: HOLD
DURABLE EXTERNAL CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
