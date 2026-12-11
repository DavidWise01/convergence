# CONVERGENCE-036 — Signed Epoch/Highwater and Cross-Session Replay

CONVERGENCE-036 binds local witness-key succession to an append-only sequence of Ed25519-signed highwater checkpoints. The active signer is selected only through CONVERGENCE-035's dual-signed key ledger.

## Protocol

Each checkpoint signs a domain-separated statement binding sequence, one-use challenge nonce, exact active key epoch, key-ledger commitment, active public key, and preceding checkpoint commitment.

A separate SQLite WAL/FULL checkpoint ledger retains original statement bytes, signature and SHA-256 commitment. Reading the chain replays exact original Ed25519 signatures against key history, checks key epochs never move backwards, and checks that every claimed authority tip belongs to the specified historical epoch. A caller may supply an independently retained expected checkpoint tip and authority tip: any mismatch must return HOLD. A checkpoint for a superseded epoch may be examined historically but does not authorize current highwater.

Issuing a new checkpoint requires the current signer private key to correspond to the currently enrolled public key. The proof of authority is the existing rotation chain, not a key fingerprint supplied by the signer.

## Scope, caveats and custody

The tests use generated ephemeral keys, two SQLite databases, and synthetic authority chains. All components remain in a shared execution and administrative domain. A privileged attacker who can rewrite the key database, checkpoint database and both externally supplied pins can invent a self-consistent alternate history. A self-asserted highwater is not independent custody.

No original HJC-125 six projection matrices or historical HJC-132 ZIP have been recovered. Original joint rank and scientific conclusions remain HOLD. Hardware power-loss survival remains untested.

## Test program

Sixteen adversarial controls: genesis, initial signature, restart, duplicate nonce, stale checkpoint, stale key authority, revoked signer, successful successor, substituted public key, signature forgery, missing history, altered authority history, competing signer, two successive rotations with historical readback, false external highwater pin, and absent current-epoch checkpoint.

Run:

```sh
PYTHONPATH=research/shadows035:research/shadows036 python -m unittest discover -s research/shadows036 -p 'test_*.py' -v
```

Requires cryptography >=46 and <47.

## Next natural bound — CONVERGENCE-037

Separate trust-domain enrollment and signed cross-session source receipt export; refuse actual independent finality until a genuinely separately controlled signing key and independently retained checkpoint participate.
