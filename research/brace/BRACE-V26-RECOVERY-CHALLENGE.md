# BRACE v26 — Three-Role Recovery Challenge and One-Use Consumption

BRACE v26 extends the retained v25 operator custody journal with a third, caller-enrolled challenge issuer role. The issuer must use a separately pinned Ed25519 public key and distinct HTTPS hostname from both operator roles. Its signed original commits to the exact retained v25 receipt tip, real SQLite version, full canonical source snapshot SHA-256, recovery epoch, immediate predecessor v26 receipt and nonce.

The two operator roots separately sign response originals that explicitly bind the issuer original SHA-256, identical nonce, source tip, source version, full snapshot SHA, epoch and predecessor. The verifier re-reads every original twice, checks immutable bytes, canonical statement and exact caller-supplied SHA-256, validates all three Ed25519 signatures and verifies challenge succession across historical epochs.

A **separate SQLite CAS ledger** retains the issuer SHA and combined signed-response SHA commitment, using exact readback before acknowledgment. Reopen requires the independently caller-pinned v26 receipt tip and requalifies all original signed custody evidence through v25, v24 and v23. Reused challenges, substituted issuer keys, forged responses, wrong predecessor, source mutation, lost originals, conflicting transactions or missing pins cause HOLD.

## Evidence scope
The three signing roles and remote publication bytes in the regression tests are locally generated synthetic fixtures. SQLite transaction readback uses actual subprocess persistence. Thus neither the advertised role separation nor independent challenge freshness or independent administration is demonstrated by these tests. Real externally controlled custodian domains remain unconnected. GitHub's HTTPS check is for this public report only.

- Full v1-v26 regression: subject to GitHub Actions results.
- Authenticated three-role *protocol* qualification: subject to CI.
- Real independent operators and remote nonce issuer: UNVERIFIED.
- Independent external highwater: HOLD.
- Physical power-loss durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Existing `A:/brace-i-id.html`: UNCHANGED.

Errors produce `{{ why? [[ d i d (( u stop )) ]] }}` and no silent retry or branch promotion.

## Next natural bound — BRACE v27
Establish out-of-band independent key administration, live challenge issuance, actual separately retained checkpoint readback and cross-host recovery evidence with signed original responses before considering custody finality.
