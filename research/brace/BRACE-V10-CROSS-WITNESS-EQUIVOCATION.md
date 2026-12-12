# BRACE v10 — Cross-Witness Signed Equivocation Audit

BRACE v10 adds an append-only **cross-view audit** on top of two independently supplied, caller-pinned v9 epoch journals. Each view is requalified through the existing v9 verifier on every read, including pinned v8 source, enrolled Ed25519 signatures, original publication bytes, per-operator epoch/predecessor ordering, one-use nonces, and retained highwater.

The comparator indexes signed *original statements* by `(operator, epoch)`, not by the GitHub URL or the global receipt hash. This avoids treating two differing publication URLs as an equivocation when their signed originals are identical. Conversely, two valid signatures for different originals at the same operator and epoch constitute **SIGNED EQUIVOCATION** and stop admission. No branch is silently selected, no original is overwritten. An unequal coverage set is reported as incomplete, not as a certificate of full cross-view agreement.

The optional comparison receipt captures both pinned v9 tips and the canonical comparison outcome. Its own chain is verified against a caller-supplied highwater on reopen and read back after every append. Duplicate comparison admission, missing original, invalid signature, changed publication, stale highwater, altered report or competing epoch cause fail-closed HOLD with `{{ why? [[ d i d (( u stop )) ]] }}`.

## Evidence limitation
Two independently *supplied* views need not be independently governed. The tests use locally co-administered synthetic Ed25519 keys, in-memory stores and modeled publication reads. A permissive `sourceVerify` callback is not proof of authentic v8 provenance. The verifier can detect cross-view inconsistencies but **cannot certify independent operator control** on its own.

- Independent administrators: UNVERIFIED
- Independent custody: HOLD
- External finality: HOLD
- Autonomous recursive model modification: DISABLED
- Existing local `A:/brace-i-id.html`: UNCHANGED

## Next boundary — BRACE v11
Authenticate administrators and custody services through independently anchored signing policies, then compare real externally retained highwater responses across restarts and competing forks. Keep finality HOLD until an actual independent witness participates.
