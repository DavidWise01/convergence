# CONVERGENCE-068 — Original Issuer Highwater Snapshots and Monotonic External Readback

## Objective

CONVERGENCE-068 adds signed, separately published issuer highwater snapshots above the retained CONVERGENCE-067 original issuer-enrollment chain. The read-only qualifier re-runs every 067 original historical signature and remote publication check, verifies the original 067 receipt resides in a local WAL/FULL registry at the independently caller-provided tip, and reopens the registry to check its exact highwater again.

Enrolled issuers A and B each provide a **separately caller-pinned original Ed25519 snapshot**. Its signed canonical statement includes the issuer role, source 067 proof digest, exact 067 retained highwater, issuer and peer signing-key fingerprints, ordinal, one-use nonce and the issuer's previous snapshot SHA-256. The file's SHA-256 must match the out-of-band supplied pin. Two exact published-byte readbacks per original must agree. Neither snapshot key may differ from its originally enrolled 067 issuer key. Conflicting, stale or missing snapshot originals fail closed.

A local SQLite WAL/FULL retained receipt ledger stores both original snapshot signatures and their exact byte hashes. It requires an explicit trusted previous 068 ledger tip. Each subsequent successor must advance one ordinal and cryptographically link the **A and B previous snapshot SHA-256 values**. Reopened audits reverify both retained Ed25519 signatures, snapshot identity and the complete one-use predecessor chain. Erased records, substituted historical original bytes, duplicate ordinals, replay and invalid external-finality promotion are denied.

## Evidence boundary

The term *external snapshot* describes the interface accepting externally published evidence. The actual CI test publishers, cryptographic private keys, and both source snapshots are generated and operated by **one local fixture environment**. The qualification does not prove independent organizational control, original HJC-125/HJC-132 custody, physical power-loss durability or an external retention administrator. A local SQLite journal and two separate network paths are not sufficient for independent custody.

No production key generation, signature creation, retries, self-modification or deployment occurs. `independent_custody=UNVERIFIED`; `external_finality=HOLD`; `deployment=HOLD`; `independent_administration_proven=false`.

## Regression tests

Sixteen cases verify the complete source chain, separate original issuer signatures, missing/changed signed snapshots, forged keys, stale 067 highwater, a correctly signed but competing highwater, missing/duplicated remote publications, exact receipt admission, replay rejection after restart, erased snapshots, retained signature tampering, two valid linked A/B successors, erased source 067 history and refusal of finality promotion.

## Reproduction

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/recursive063:research/recursive064:research/recursive065:research/recursive066:research/recursive067:research/recursive068:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive068 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-069

Introduce separately governed original highwater *attestation channels* and require a retained issuer-authenticated monotonic checkpoint from each external service after a process restart. Continue to deny finality when only local synthetic witnesses exist.
