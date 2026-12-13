# SELF-BOUND-009 — The Integrated Self: Bounded Recursive Change Admission

Series: SELF 010 — The Integrated Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION; executable qualification not established.

## Purpose
Combine coordinate/frame recovery and triple reflection into a guarded improvement protocol. Self (i) proposes, shadow (sid) challenges, reflection (id) verifies. These are logical functions, not independent witnesses or conscious agents.

## State transition
Given accepted state S_n, immutable identity_id, append-only history H_n, proposed change delta, and evidence P:

1. Observe current state and create a proposal tied to source and frame version digests.
2. Challenge with falsifiable alternative readings, counterexamples, regressions, and adversarial tests.
3. Verify counterexamples against retained records and truly independent readbacks, without counting derived reflections as separate witnesses.
4. Check bounds: CPU, memory, depth, allowed mutation surface, input domain, geometric round-trip tolerances, and retained history tip.
5. If every mandatory predicate passes, stage S_candidate = F(S_n, delta) without external side effects; verify identity and history preservation; require qualified atomic commit and durable one-use challenge consumption.
6. Otherwise keep S_n unchanged and append a rejected-proposal receipt; never rewrite accepted history.
7. Begin subsequent cycles only from accepted S_n or newly qualified S_(n+1).

A proposed operation is not finality. If atomic durability, external witness, or accepted predecessor evidence is unavailable, hold admission.

## Required invariants
- identity_id unchanged across all frames, transformations, and reflections.
- Accepted history strictly append-only; rejection is a new receipt, not acceptance.
- No source laundering: mirrors and shadows sharing a source do not establish independent provenance.
- No stale frame versions, missing predecessor receipts, duplicate challenge consumption, or non-finite coordinate representations.
- Fail closed on mandatory test failure or ambiguous chart singularities.
- Last qualified baseline retained; rollback on error.
- A bounded sequence need not converge; detect cycles and stagnation rather than calling every iteration improvement.
- CI, Pages deployment, independently fetched source and hosted readback are different checks.

## Proposed tests (not executed)
1. Proven bounded improvement admitted; exact original identity retained.
2. False improvements rejected even if mirrored outputs agree.
3. Challenge replay and stale highwater denied.
4. Interrupted atomic admission retains previously qualified tip.
5. Altered history and conflicting external witnesses rejected.
6. Malformed/ambiguous geometry rejected with no accepted state mutation.
7. Multiple iterations detect fixed points, cycles, regression and unbounded growth.

## Next
SELF 011 — The Evolving Self: convergence, inherited state, cycles and long-term qualification.

IDENTITY: UNCHANGED
HISTORY: RETAINED
EXTERNAL FINALITY: HOLD
