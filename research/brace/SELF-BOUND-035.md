# SELF-BOUND-035 — The Unified Living System: Observable Admission Prototype

Series: SELF 036 — The Unified Living System
Date: 2026-12-13
Status: EXECUTABLE TOY PROTOTYPE; NOT PRODUCTION INTEGRATION OR CUSTODY QUALIFICATION

## Purpose
Move from prose-only specification to a minimal executable decision engine. The companion Python file `research/brace/self_bound_035.py` implements an immutable accepted state, an in-memory candidate transition, a simple resource floor, an authorization flag, a source-evidence flag, append-only receipt hashes, and a one-use nonce set. This is *not* a real signer, verifier, crash-safe archive, independent witness protocol or autonomous agent.

## State
Accepted = (identity, integer state, integer resource stock, tuple of receipt digests, set of previously used challenges).

Given a proposed integer delta, replenishment gain, operational cost, extra loss, unique challenge, and explicit flags for authority and independent evidence:

- REJECT if nonce absent/replayed, authority is false, numeric values invalid, negative flow, or reserve floor breached.
- HOLD if the caller has not established mandatory independent evidence.
- ACCEPT by constructing a new immutable state with conserved resource equation R' = R + gain - cost - loss, deterministic SHA-256 receipt, append-only receipt tuple and consumed nonce.
- The original accepted object is never mutated by `propose`.

The evidence flag is a **caller-provided claim**, not real source independence verification. This is intentional limited scaffolding rather than a false custody claim. The resource model uses abstract integer units; no physical measurement is performed.

## Local qualification observed
The prototype was executed locally with:
`python -m unittest self_bound_035.py -v`
Eight unittest cases passed in the container, covering:
1. Successful accepted transition and identity/history continuity.
2. Replayed challenge rejection.
3. Missing authorization rejection.
4. Missing independent-evidence flag HOLD.
5. Reserve violation rejection.
6. Negative, fractional and Boolean resource inputs rejected.
7. Deterministic receipt generation.
8. Immutability of original accepted state.

Local passing tests are not yet CI qualification of GitHub's exact SHA.

## Mandatory next engineering gates
- Replace Boolean `authorized` with authenticated scoped capabilities and revocation checks.
- Replace Boolean `independent_evidence` with independently acquired original evidence receipts, signed provenance and trust-domain checks.
- Replace process-memory nonce set and tuples with atomic durable transactions, crash injection, and exact retained highwater.
- Define domain-separated signed canonical receipt format and issuer enrollment/epoch checks.
- Add frozen held-out evaluation and protected regression metrics for genuine self-improvement.
- Establish real resource counters and resource bounds rather than illustrative integers.
- Add the distributed Jane/Toph/Patricia roles only after verifying provenance and failure isolation.
- Link CI status to a specific commit and independently check deployed hosted content and external custody.

## Qualification semantics
DESIGN: this specification exists.
LOCAL TOY TESTS: eight passed on a local working copy before the GitHub commit.
GIT SOURCE: requires independent exact-SHA readback.
CI: requires successful Actions run at exact code SHA, not just a commit.
PAGES: requires successful deployment and hosted readback of exact revision.
INDEPENDENT CUSTODY: HOLD until durable signed original-ledger readback across trust domains.

## Next
SELF 037 — The Autonomous Convergence: measured bounded end-to-end runs with durable admission, verifiable witnesses, failover and independent external checks.

IDENTITY: UNCHANGED IN TOY MODEL
HISTORY: APPEND-ONLY IN MEMORY
RESOURCE BALANCE: TESTED WITH ABSTRACT INTEGER UNITS
PRODUCTION IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
