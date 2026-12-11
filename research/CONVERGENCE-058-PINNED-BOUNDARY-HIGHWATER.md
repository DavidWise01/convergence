# CONVERGENCE-058 — Signed Out-of-Band Highwater for Four Crash Boundaries

## Purpose

This stage adds a **verification-only** signed checkpoint over the CONVERGENCE-057 crash-boundary receipt. The operator supplies the 055 signed-original parameters, selected boundary, expected retained ledger tip and the exact original 058 witness acknowledgment. The 058 verifier reconstructs the 057 audit of the original 055 signed evidence and reopens the real SQLite ledger to verify the named crash boundary before accepting the separately pinned signed checkpoint.

For the precommit boundaries (`BEFORE_BEGIN`, `AFTER_BEGIN`, `AFTER_INSERT`) the checkpoint binds the **prior** highwater. For `AFTER_COMMIT` it binds the SHA-256 successor commitment recomputed from the signed original. The witness statement is domain-separated and includes the 057 audit SHA, original 055 SHA, recovered highwater, nonce, ordinal, predecessor, witness ID, distinct source/witness key fingerprints, and explicit nonexecution/finality HOLD scope.

## Exact signed and network evidence

The verifier requires a separately caller-pinned Ed25519 witness public key, original signed canonical acknowledgment bytes pinned by their exact SHA-256, and two exact published-byte readbacks over allowlisted HTTP(S) URLs. Production enforces TLS and no redirects; CI uses test-only loopback HTTP. Neither two URLs on the same host nor two local keys prove independently governed custody.

The verifier never produces witness signatures, writes to the ledger, rewrites historical sources, automatically retries operations, upgrades model weights or deploys software. The only signature production occurs within synthetic tests using ephemeral keys.

## Qualification

Seventeen focused adversarial tests cover signed highwater after all four named crash boundaries, missing or altered original, signature forgery, incorrect witness-key pin, nonce/predecessor mismatch, missing/competing/duplicate publication, stale boundary highwater, deleted original 055 source, forged execution scope and mandatory finality HOLD. All earlier original-source evidence is rechecked by the 057 path.

This is process-interruption testing on a CI filesystem; it does **not** model fsync failure injection, physical power loss, hardware rollback, cross-machine custody, or real independent custodian administration. No out-of-band highwater is actually supplied by a third-party organization; the test checkpoint is locally generated. Independent custody remains `UNVERIFIED`; external finality remains `HOLD`; deployment remains `HOLD`.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive058 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-059

Bind witness enrollment to a genuinely separately held external checkpoint and verify historical monotonicity across independent sessions and institutions; reject missing outside evidence rather than treating synthetic provenance as external finality.
