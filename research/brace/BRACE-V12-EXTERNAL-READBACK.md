# BRACE v12 — External Custody Readback Adapter

BRACE v12 extends the signed-highwater receipt verifier with a **two-service readback gate**. Each service is an injected, separately provided adapter with `fetchOriginal()` and `fetchHighwater()`. The verifier independently reopens the pinned v11 signed ledger, requires a retained signed original from each administrator, then retrieves each service's exact signed original twice. The two reads must agree byte-for-byte with the validated original in v11. It also reads the advertised highwater twice, requiring an identical operator, epoch, and caller-pinned v11 receipt tip. If both remote views agree, it may append an observation receipt to a separate audit journal. The audit journal itself is caller-pinned, append-only and read back exactly.

A remote response is **not** accepted merely because its operator name is different. The verifier compares the actual pinned historical signed originals, rechecks the full v11 chain through the supplied v11 source-verification callback and refuses substituted, stale or altered responses.

## What the synthetic tests establish
The Node test fixture creates signed v11 original responses and simulates two separate service adapters. It tests wrong-tip rollback, remote equivocation between the two reads, different original content, damaged v11 history, changed audit receipts, duplicate admission, and adapter substitution. This is protocol testing, **not** a live production connection to separate administrators.

## What is NOT established
- No actual separately administered witness service has been connected.
- Two different adapter objects do not establish different administrators.
- The in-memory adapter does not establish power-loss, process-crash or independently persisted durability.
- The remote highwater structure in this version is **read but not separately signed**: its comparison is meaningful only when the transport/administrator's authenticity is independently established.
- A permissive `sourceVerify` callback does not establish v1–v10 source custody.
- No actual local `A:/brace-i-id.html` modification, autonomous self-improvement or external finality.

**Independent administration = UNVERIFIED. Independent durable custody = HOLD. External finality = HOLD.**

## Next bound — BRACE v13

Add externally authenticated, signed highwater responses from distinct administrators with challenge-bound freshness and independent secure retention. Only then consider a separately audited custody-state transition; never infer administrative independence from two local signing fixtures.
