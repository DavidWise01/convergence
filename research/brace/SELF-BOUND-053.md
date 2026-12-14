# SELF-BOUND-053 — The Retained Provenance Witness

**SELF artwork sequence:** 054. **Date:** 2026-12-14.

## Intended invariant

Previously pinned signed genesis, separately root-signed enrollments, and witness-signed historical observations are inputs to a **local** append-only SQLite chain.

```
R[0] = SHA256(canonical(signed_genesis))
R[n] = SHA256(UTF8(R[n-1]) || 0x00 || canonical(signed_observation[n]))
```

This uses Ed25519 signatures over deterministic canonical JSON. The SQLite observation table includes sequential serial, domain, original signed envelope, predecessor digest, and record digest. Reopening the ledger validates every retained signature and every chain edge. A separately retained expected `tip` and `length` detect truncation or rollback *provided that those values remain intact outside the possibly altered ledger*.

## Qualification gates

- Root signature and externally provided genesis digest must match.
- At least two enrolled named domains must have distinct signing keys; enrollment signatures are checked against the pinned genesis root key.
- Each historical observation is signed by its enrolled domain's epoch key.
- Same-domain equivocation and cross-domain disagreements return `HOLD_CONFLICT`, preserving all recorded claims, not accepting a replacement history.
- Invalid signatures, duplicate receipts, stale signing epochs, modified content and tampered chain links fail closed.
- Reopened SQLite retains previously appended conflict evidence.
- SQLite uses `BEGIN IMMEDIATE` and `PRAGMA synchronous=FULL` with WAL journal mode, but the tests do not demonstrate physical power-failure durability.

## Local evidence

The local full suite reported **20/20 PASS** with `python -W error::ResourceWarning -m unittest self_bound_053.py -v`. The first development run failed because duplicate detection encoded bytes as JSON and the enrollment-key deduplication compared the wrong structures. Both were corrected and retested. A later run exposed unclosed test mutation connections; those were corrected, and the final 20 tests completed without warnings.

## Explicit limits

This is synthetic fixture evidence. All generated signing keys, root enrollment claims and SQLite files remain under one test operator's control. Distinct domain strings do not prove separate organizational custody. The root public key is derived from test genesis and its signed digest is provisioned by the test harness; genuine external key enrollment is not demonstrated. External finality and independent custody remain **HOLD**. The model does not issue custody authority or autonomously promote any state. A locally mutable expected tip is insufficient to prove rollback resistance against an attacker who can alter both ledger and pin.

## Next

**SELF 055 — The External Highwater Witness:** real separate storage/readback of retained root key, highwater and tip, with replay and substitution refusal.
