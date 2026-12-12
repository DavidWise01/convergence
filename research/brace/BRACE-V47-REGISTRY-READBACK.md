# BRACE v47 — Read-Only Recovery of Consumed-Challenge Highwater

BRACE v47 performs an **independently caller-pinned, fresh-process, read-only SQLite readback** of the complete v46 one-use challenge registry. Its Python worker opens the existing registry with SQLite `mode=ro` and `PRAGMA query_only=ON`; it never creates missing databases, appends records, consumes challenges, repairs history or generates source keys.

The worker validates every retained receipt in sequence, recomputing the original v46 SHA-256 canonical receipt hash and predecessor link, and rejecting any duplicate challenge hash **across either issuer role and across all retained sessions**. The JavaScript verifier requires a separately supplied exact `expectedRegistryTip` and `expectedRecordCount`; it compares both to the read-only recovered registry and also checks two challenges per retained receipt. Missing pins, partial histories, stale tips, deleted or altered records, gaps, duplicated challenges, non-SQLite files, absent databases and readback worker failures stop at `{{ why? [[ d i d (( u stop )) ]] }}`.

## Purpose

v46 writes an atomic two-challenge registry receipt. v47 independently reopens it without write privilege and verifies the same immutable evidence from a **new process**. This provides local replay and rollback detection relative to a trusted caller-held tip. If an adversary changes both database content and every external caller pin, this local check alone cannot detect that compromise.

## Evidence boundaries

- v47 does not re-fetch original v45 signed HTTPS sources; those are a prerequisite to a real v46 admission, not part of this read-only recovery.
- v47 does not compare a truly independently managed off-host registry. The caller-supplied trusted tip is *assumed* independently retained, not independently proven.
- SQLite process recreation is **not** a genuine electrical power-loss or physical cold-start test.
- Physical source and administrator independence remain UNVERIFIED.
- External finality remains HOLD.
- No automatic self-modification; no changes to `A:/brace-i-id.html`.
- Source tests: 12 new read-only recovery and adversarial cases; complete v1–v47 regression must pass independently.

## Next actual-custody boundary

Acquire externally controlled, separately administered original highwater pins and an independently retained off-host registry. Then corroborate recovery from that registry under a freshly signed challenge after a witnessed actual host cold restart. Distinct hostnames or public-key labels are insufficient proof of independent custody.
