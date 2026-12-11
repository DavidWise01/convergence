# CONVERGENCE-060 — Second-Custodian Reconciliation of Retained 059 Highwater

## Protocol

CONVERGENCE-060 introduces a verification-only, separately signed reconciliation acknowledgment above original CONVERGENCE-059 monotonic highwater. The operator supplies the entire 059 historical verification inputs, caller-pinned trusted 059 retained tip, 060 original signed acknowledgment and its SHA-256 byte digest, a distinct custodian public-key fingerprint, exact expected 060 predecessor and nonce, plus two allowlisted original publication URLs.

The verifier requalifies 059, including all signed original historical source ancestors and 058 four-boundary evidence, and audits a retained 059 SQLite WAL/FULL ledger against the **operator-supplied trusted tip**. It checks the exact requalified 059 receipt is present in the archive; closes and reopens that archive to reconfirm the tip. The additional custodian signature binds the original 059 verdict SHA-256, signed 059 original SHA-256, retained 059 highwater, 060 predecessor, ordinal and one-use challenge. Its key must differ from the existing 059 witness and enrollment authority keys. The 060 original must be canonical JSON, match its SHA-256 pin, and be identical to two separately specified HTTP(S) publication readbacks.

The successor registry reauthenticates all retained Ed25519 signatures and exact predecessor commitments, enforces one-use nonces and ordinals, and rejects rollback when a separately supplied trusted 060 highwater does not match. It never signs, installs, modifies model weights, self-promotes, or deploys.

## Qualification evidence

Twenty-four adversarial tests construct **synthetic** signed originals from CONVERGENCE-047 through 059, then add a distinct ephemeral 060 custodian key. HTTP requests are real loopback GETs against fixture-controlled servers. Tests reject unavailable or tampered source files, missing 059 retained highwater, stale tips, forged second-custodian signatures, wrong keys or claimed identities, changed original bytes, competing/redirected/duplicate publication, repeated nonces, altered retained signatures, deleted history, and unauthorized execution. Valid two-step 060 succession is exercised.

Distinct keys and claimed custodian identities still reside under local test control. This is a protocol qualification, **not proof of independent organizational administration**. A GitHub publication source is not a third-party highwater service. Production requires externally supplied key enrollment, original signed records, separately governed custody and a retained highwater from an independent system; those remain HOLD.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive060 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-061

Require the *actual* separate custodian to supply signed enrollment provenance and original persisted highwater from outside the repository. Validate that two separately controlled authorities have cryptographically consistent ancestry and reject competing checkpoint branches. Until independently controlled evidence exists, external finality remains **HOLD** and autonomous deployment remains **DISABLED**.
