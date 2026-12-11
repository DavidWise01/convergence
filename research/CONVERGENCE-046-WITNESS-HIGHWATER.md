# CONVERGENCE-046 — Separately Pinned Witness Highwater Succession

## Architectural boundary

CONVERGENCE-046 extends the signed checkpoint and remote byte-verification chain with an *additional*, separately named highwater witness. A source-witness signed CONVERGENCE-045 receipt is not by itself a durable independent highwater anchor. The 046 verifier expects a separate, externally supplied Ed25519 public key and trusted fingerprint, a one-use signed successor, and an expected predecessor that the verifier **does not invent or silently advance**.

The source receipt (045) must first be checked by the 045 qualification gate; 046 consumes its canonical exact source receipt SHA-256, comparison SHA-256, enrollment SHA-256, and declared source witness identity. An additional domain-separated signed statement binds:

- successor ordinal and one-use nonce;
- trusted predecessor highwater commitment;
- original 045 signed source receipt digest and 043 comparison commitment;
- source witness enrollment digest and source witness identity;
- separately enrolled highwater witness identity and public-key fingerprint;
- strictly nonexecuting retain-only authority and external_finality=HOLD.

The original 046 signed statement must be read against a separate pinned SHA-256 and matched to *two actual HTTP(S) GET readbacks*. HTTPS is mandatory in production: loopback HTTP is a test-only explicit override. In every case, the signed bytes must match the enrolled highwater public key, trusted predecessor, and source receipt evidence exactly.

An append-only local SQLite WAL/FULL highwater ledger verifies original Ed25519 signatures on **each full audit**, detects altered original statements, enforces predecessor succession and a unique nonce, and checks the caller-supplied expected highwater tip for whole-database rollback. A forged or stale successor cannot silently become current.

## Qualification and boundaries

The 22-test suite uses locally generated ephemeral private keys as two *synthetic* signer identities. The separate labels and test keys demonstrate protocol checks only. They are **not proof that two separate organizations control custody**, nor evidence of an independently retained external highwater. The actual source is fabricated 045-shaped test data, not a recovered original HJC-125 signed artifact.

- No 046 production signing key is generated or held inside the verifier.
- No signing authority or live model/source modification is delegated to the controller.
- Two HTTP paths served by one loopback process do not constitute independent publication origins.
- A user- or CI-controlled public-key fingerprint does not attest a genuinely independent custodian.
- Real external signing and independently retained trusted highwater are HOLD.
- Original historical HJC-125 six matrices and HJC-132 archive remain unavailable; original reconstruction remains HOLD.

The CI runs the suite on Python 3.12 and Python 3.13 and separately downloads this report over live GitHub HTTPS at the exact source commit with a local SHA-256 pin. Live GitHub byte readback confirms network retrieval, not independent witness finality.

Run:

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive046 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-047

Bind a genuinely externally issued receipt to a separately maintained, cross-session and cross-admin highwater; verify the trust anchor from independent governance rather than test-supplied labels. Reject any update if authentic custody evidence is unavailable.
