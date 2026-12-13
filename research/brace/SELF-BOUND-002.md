# SELF-BOUND-002 — Deterministic Adjacent-Sphere Inheritance and Historical Identity

## Verified predecessor
SELF-BOUND-001 CI run [49136737485](https://github.com/DavidWise01/convergence/actions/runs/49136737485) completed SUCCESS on Node 22 and 24; its final [Pages deployment 49136809933](https://github.com/DavidWise01/convergence/actions/runs/49136809933) completed SUCCESS.

## Principle
A single immutable `entityId` identifies the referent across changes of location. Its current address records the five layers from SELF-BOUND-001:

```text
{{ SELF
   [[ 1 COSMIC    galaxy | universe | sun | planet | moon
      {{ 2 SPHERE   σ ∈ {-5,-4,-3,-2,-1,0,1,2,3,4,5}
         [[ 3 DATE year | day | month
            [[ 4 CLOCK  hour | minute | second
               (( 5 ANGLE degree | arcminute | arcsecond ))
            ]]
         ]]
      }}
   ]]
}}
```

A sphere transition changes `σ` by **exactly +1 or −1**, preserving every cosmic, calendar, clock and angular component. There is **no implicit wrapping** between +5 and −5; those endpoint transitions fail closed. A transition to another sphere does not automatically change time or physical location. Time/angle changes require separate, explicitly specified operations in a later version.

## Historical ledger
- `genesis(entityId,address)`: establishes the first SHA-256 receipt with ordinal 0.
- `advanceSphere(prior, ±1)`: validates the prior receipt, increments the ordinal, binds the exact predecessor hash and previous address key, preserves identity and inherited fields, and produces a deterministic new receipt.
- `verifyChain(receipts)`: recomputes receipt hashes and every expected transition, rejects gaps, duplicates, forged predecessors, altered dates/clock/angle/cosmic fields or changed entity IDs. Returns highwater ordinal and hash.
- `pathBetween(prior,target)`: emits the minimal adjacent path to an inclusive sphere target between −5 and +5.

Returning from sphere +1 to 0 restores the same coordinate address but **does not erase history**: the later receipt has a higher ordinal, a different predecessor and a different receipt hash.

The state slot product 5 × 11 × 3 × 3 × 3 = 1,485 remains **symbolic**. The model does not measure the universe, make astronomical claims, prove actual physical identity, or establish independent off-host finality.

## Qualification
26 adversarial tests cover all eleven sphere slots, both endpoints, invariant inheritance, replay, alteration, identity substitution and hash-chain mutation. [GitHub Actions run 49137065111](https://github.com/DavidWise01/convergence/actions/runs/49137065111) completed SUCCESS: Node 22 and Node 24 each passed all 26 tests and the SHA-pinned immutable source HTTPS double-read passed.

Physical correspondence: UNVERIFIED. External finality: HOLD.

## Next
Add separately typed temporal and angular transitions with explicit rollover and reference-frame definitions, while preserving append-only receipt semantics.

**Hegemonic. Diodic. Temporal.**
