# SELF-BOUND-050 — The Original-Source Custody Probe

Series: SELF 051 — The Original-Source Custody Probe
Date: 2026-12-14
Status: LOCAL AND CI TEST PROTOTYPE; AUTHENTICATED THIRD-PARTY CUSTODY HOLD

## Advancement
`research/brace/self_bound_050.py` performs read-only retrieval of **the original source bytes** and a separately signed checkpoint from each of two pinned HTTP test origins. It validates the original bytes against a caller-provided exact SHA-256 digest, validates each Ed25519 checkpoint signature against a caller-provided public key, confirms each checkpoint refers to the fetched original digest, and compares authenticated claims with an independently provided expected identity/tip/highwater/epoch.

The response retains all per-domain observations (domain, origin, content SHA-256, signed checkpoint, signed-record digest). If signed claims disagree the response is HOLD_CONFLICT with both observations retained; if claims agree but diverge from the separately provided expected anchor, the response is HOLD_ANCHOR. Neither case modifies accepted custody state.

## Local observed qualification
16/16 unittest cases passed with resource warnings treated as errors:
1. Both original-byte fetches and signed checkpoints match.
2. Pins survive canonical JSON roundtrip.
3. Modified original bytes rejected.
4. Incorrect independently supplied original digest rejected.
5. Signed checkpoint citing a different source digest rejected.
6. Competing signed tips retained under HOLD_CONFLICT.
7. Competing signed highwater retained under HOLD_CONFLICT.
8. Matching witnesses against stale external anchor return HOLD_ANCHOR.
9. Substitute witness key rejected.
10. Altered signature rejected.
11. Duplicate HTTP origin rejected.
12. Duplicate domain rejected.
13. Disallowed file:// source rejected.
14. Missing original resource rejected.
15. Oversized original rejected.
16. Invalid checkpoint JSON rejected.

Run: `python -W error::ResourceWarning -m unittest research/brace/self_bound_050.py -v`
Dependency: `cryptography>=43,<50`.

## Trust and operational limitations
- Both separate HTTP servers are localhost fixtures under the *same* test harness. Separate network origins here do not mean separate organizations, hardware, operators, or independent source custody.
- HTTP is used in loopback tests, not production authenticated HTTPS. The current verifier is **not hardened for arbitrary untrusted public URLs**, DNS rebinding, SSRF, proxy interception, or production transport policy. Never expose these pinned URLs as user-controlled inputs in a production service.
- Public keys, source digest and expected historical anchor are externally supplied inputs. Their provenance, enrollment, freshness, revocation and independence are unverified.
- A matching hash proves retrieved-byte equality to the pinned digest, not historical truth, trusted issuance or immutable original possession.
- No durable challenge consumption, live production signed succession, independent acquisition logs, power-loss validation, or external custody finality is implemented.
- The companion JPG is an illustration, not measured infrastructure.

## Publication boundaries
Git source readback, exact-commit CI execution, Pages build and actual independent hosted readback are distinct qualifications. Previous SELF-BOUND-049 exact-commit CI run 49298584862 and Pages run 49298581022 both completed successfully at c9cc8b29d5cc87ee8f1b55db3a61e6344fba07ee. This does not establish independent custody.

## Next
SELF 052 — The Authenticated Origin: externally enrolled source operators, signed genesis anchors, HTTPS-only real-domain probing and retained witness acquisition receipts.

IDENTITY: HELD CONSTANT IN TEST MODEL
ORIGINAL SOURCE BYTES: RE-ACQUIRED BY TWO LOCAL ORIGINS
SIGNED CHECKPOINTS: VERIFIED AGAINST PINNED TEST KEYS
FORKS: HELD WITH BOTH OBSERVATIONS
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
