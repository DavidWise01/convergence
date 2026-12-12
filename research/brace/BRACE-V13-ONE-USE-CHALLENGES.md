# BRACE v13 — Signed One-Use Challenge Consumption

BRACE v13 adds a durable-*adapter-dependent* issue/consume register to the original BRACE i/id/sid chain. A caller pins the v12 source highwater and separately enrolled Ed25519 public keys for two administrator slots. The verifier cannot generate or approve its own trusted signing keys.

## Protocol
1. Verify caller-pinned v12 history through a supplied source-verification adapter.
2. Append an `issue` receipt containing operator, caller-supplied challenge nonce, and source highwater.
3. Fetch the administrator's signed response **twice** through an explicit adapter and require identical original bytes.
4. Require a valid Ed25519 signature over the exact canonical statement binding operator, issued nonce, receipt hash and v12 source highwater.
5. Append a `consume` receipt referencing the original issue. On every reopen, re-verify signatures, predecessors, retained highwater and global nonce uniqueness. Reject repeated consumption, unissued challenges, forged signatures and rollback.

Each operation writes and reads back the append-only receipt chain. This is only as crash-safe as the provided storage adapter and **does not implement atomic cross-service transactions**.

## Evidence and limitations
The tests synthesize both administrator keys, responses and retained storage in one process. A caller-supplied nonce is not independently fresh unless created by an appropriately authenticated challenge issuer. A function reporting valid v12 history cannot replace actual external requalification. No real independent signing service or separately administered durable store is connected.

- Signed local protocol qualification: subject to CI.
- Independently governed custody: UNVERIFIED.
- Cross-session durable challenge consumption: UNVERIFIED with memory adapter.
- External finality: HOLD.
- Automatic recursive modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Mismatch stops at `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next bound — BRACE v14
Require actual external, independently administered challenge-issuer services; atomic transactional one-use admission; authenticated original-byte publication; and independently persisted challenge highwater across real process and power interruption.
