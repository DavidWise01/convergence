# SELF-BOUND-059 — Mandelbrot Return

Series: SELF 060. Date: 2026-12-14.

## Purpose
Repeat execution of a deterministic fractal computation never increases the number of distinct authenticated witnesses. Historical authority is gated on separately provisioned signing keys, signed checkpoint claims, a trusted source digest, and an external expected anchor.

## Geometry
Bounded escape-time grid for z(n+1) = z(n)^2 + c, z0=0, with a fixed explicit coordinate grid. SHA-256 of the escape grid yields a deterministic display/computation fingerprint. The fingerprint is metadata, never authority.

## Protocol
- Require at least two distinct pinned domain names with distinct Ed25519 public keys.
- Verify each signed claim using the key assigned by the supplied registry.
- Verify source and fractal digests against separately provided expected bytes/fingerprint.
- Reject duplicated domains, replayed claims, key substitutions, tampering, and invalid canonical field types.
- Preserve competing valid histories in HOLD_CONFLICT; stale otherwise unanimous claims in HOLD_ANCHOR.
- Return MATCHED_SIGNED_HISTORY only on equal signed history and equal separately provided anchor.
- The repetitions parameter, even 1,000,000, changes no witness-count metric.

## Qualification
20 deterministic local unittest cases. Commands:
`python -m pip install 'cryptography>=43,<50'`
`python -W error::ResourceWarning -m unittest research/brace/self_bound_059.py -v`

## Constraints / refusal
Synthetic signing keys and domain labels are all controlled by a single test harness. This does not demonstrate independently operated witnesses, external source acquisition, finality, power-loss durability, or quorum admission. No irreversible action is performed.

External custody: HOLD.
