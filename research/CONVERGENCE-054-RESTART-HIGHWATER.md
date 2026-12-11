# CONVERGENCE-054 — Out-of-Band Administrator Identity and Restart Highwater

## Qualification boundary

CONVERGENCE-054 adds a separately signed identity-provenance document and a second signed recovery acknowledgment to the exact historical custody chain. It verifies the complete CONVERGENCE-053 result, requires the corresponding 053 original to be retained against a caller-pinned highwater, closes and **reopens** that ledger to recheck its exact tip, and then checks two separately supplied signed originals.

An out-of-band *claimed identity issuer* signs a canonical document binding its issuer ID/domain, the 053 administrator's ID/domain and public-key fingerprint, a distinct recovery witness public-key fingerprint, and a bounded one-use nonce. Its original exact SHA-256-pinned file must match two HTTP(S) readbacks. A second signed recovery statement binds the requalified 053 verdict SHA-256, retained 053 highwater, exact 053 signed-checkpoint digest, retained 052 highwater, identity-provenance original SHA-256, 054 predecessor and nonce. The recovery statement must be signed by the separately pinned recovery witness and agree with two pinned HTTP(S) readbacks.

The verifier rejects substituted public keys, administration claims inconsistent with the original 053 enrollment, stale predecessor, missing evidence, competing publication, forbidden execution and signature forgery. Its retained 054 SQLite WAL/FULL ledger verifies every retained signed successor, one-use nonce, original predecessor and caller-pinned current tip. Tests simulate process-restart recovery by closing/reopening the original 053 SQLite database and 054 archive.

## Evidence boundaries

The claimed issuer, administrator and recovery witness are locally generated synthetic test keys. Neither a claimed "out-of-band" domain nor a second loopback URL proves an independently governed external organization. The 054 protocol contains no signing or key-generation path and does not promote `UNVERIFIED` independence to actual independent custody or `HOLD` finality to PASS.

The current qualification uses original-source reconstruction from synthetic 047–053 fixtures. The missing original HJC-125 matrices, HJC-132 archive, real external highwater custody and live autonomous self-improvement remain HOLD. Automatic execution and deployment remain disabled.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive054 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-055

Require a genuinely out-of-band custodian-controlled highwater before and after an independently interrupted recovery cycle; preserve both signed source challenge and external highwater exact bytes. Refuse any missing independent administrative origin rather than making a simulated independence claim.
