# BRACE v45 — Dual-Issuer Signed Cross-Host Highwater

BRACE v45 closes the unsigned-origin authentication gap in v44. It **first** executes the complete v44 two-origin double HTTPS readback and v43 read-only SQLite retained-ledger audit, then verifies two separately published Ed25519-signed highwater statements against **independently caller-pinned** public keys. Each role has a distinct public signing key and a separately caller-supplied 16–128-character challenge. Both signing originals are double-read, pinned by SHA-256, strictly checked for canonical JSON and source hostname, and Ed25519 verified.

Each signed message must bind: role, issuer, exact original v44 highwater URL and SHA, locally trusted SQLite highwater tip, expected epoch and record count, exact expected predecessor, and the caller-pinned challenge. Distinct issuers, hosts, signer roots, signed URLs and caller challenges are mandatory. Missing, substituted, repinned-forged, stale, mutated or inconsistent evidence fails closed.

## Explicit trust limit

A fresh caller-supplied challenge provides equality/freshness binding but is **not a durable, cross-session consumed challenge**. Persistently refusing replay across independent invocations will need its own caller-pinned one-use registry and a retained anti-rollback highwater. The v45 protocol does not prove a signer is independently administered. Even true signatures by two keys hosted under different domain names could be produced by one operator. The v44 upstream sources are unsigned but their exact bytes are authenticated indirectly by the v45 signatures binding their URL/SHA pins.

The new 15-test fixture generates temporary Ed25519 signing pairs inside a single test process and uses synthetic HTTPS responses. These tests are protocol qualifications only, **not evidence of real external custody, physical reboots, legal identity or auditor independence**.

- Full historical v1–v45 CI: pending.
- Two role-distinct Ed25519 signatures and original SHA binding: implemented.
- Durable cross-session one-use challenge registry: NOT IMPLEMENTED in v45.
- Actual independently operated custody hosts: NOT ENROLLED.
- Physical cold-start, independent off-host retention: UNVERIFIED.
- External finality: HOLD.
- Local `A:/brace-i-id.html`: unchanged; autonomous self-modification disabled.
- On errors: `{{ why? [[ d i d (( u stop )) ]] }}`.

## Verification path

```text
trusted caller pins -> v44 double-read two original highwater claims
                    -> v43 read-only SQLite highwater + hash-chain
                    -> v45 two source-signed claims under distinct pinned Ed25519 keys
                    -> exact original hashes, epochs, predecessors, challenges
                    -> signed source readback qualified (external finality HOLD)
```

The next evidence boundary is a **durable one-use challenge register** and independent physical readback from genuinely separate operators. Stop on any historical CI failure before treating this stage as qualified.

## Production CLI (native HTTPS, no key generation)

Supply a private, local configuration file containing **public** external pins and a SQLite path. Keys are public Ed25519 hex and SHA-256 fingerprints only; do not supply secret/private keys. The CLI refuses any extra input fields and does not permit a synthetic transport.

```sh
node research/brace/brace-signed-crosshost-v45.cli.mjs /path/to/public-v45-config.json
```

The configuration must contain exactly these nine fields:
`databasePath`, `trustedStoredTip`, `expectedEpoch`, `expectedRecordCount`,
`expectedPreviousTip`, `pinnedOriginals`, `signerRoots`, `signedOriginals`,
and `expectedChallenges`. The `source-a` and `source-b` entries for `pinnedOriginals` contain `issuer`, `host`, `url`, `sha`; for `signerRoots`, `publicHex` and `fingerprint`; for `signedOriginals`, `url`, `host`, `sha`. Each challenge is provided by the caller, not the remote host.

No inputs: exit 2 with machine-readable HOLD. Invalid inputs or failed verification: exit 1 with machine-readable HOLD. Valid local and signed network verification: output `SIGNED_CROSSHOST_HIGHWATER_VERIFIED_FINALITY_HOLD` (exit 0). Exit 0 means cryptographic qualification of the supplied evidence only, **never external finality**.

The dedicated CLI test file adds four refusal tests, giving 19 new v45 tests and 736 cumulative tests per runtime.
