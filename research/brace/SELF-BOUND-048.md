# SELF-BOUND-048 — The Independently Recovered Bridge

Series: SELF 049 — The Independently Recovered Bridge
Date: 2026-12-14
Status: LOCAL SYNTHETIC SIGNED-CHECKPOINT TEST MODEL; INDEPENDENT CUSTODY / EXTERNAL FINALITY HOLD

## Advancement
The executable module `research/brace/self_bound_048.py` verifies an Ed25519-signed canonical checkpoint against the recovered SQLite state and the byte-exact SHA-256 digest of supplied original source bytes. It imports the previously qualified `self_bound_047.py` Ledger and subprocess test worker. The signer is locally generated in the test; the trusted public key and original source are separately supplied function arguments. They are **not** independently acquired or third-party enrolled.

A recovered ledger must match the entire signed state, including identity, highwater, epoch, accepted tip and owner key. Under a forced precommit child exit (code 37), its old signed checkpoint must match the recovered baseline. Under a forced postcommit child exit (code 38), the old signed checkpoint must **fail** on mismatch. A newly signed checkpoint for the recovered successor then matches. This intentionally prevents old external witness evidence from being silently promoted to a new state.

## Observed local tests
14/14 PASS with `python -W error::ResourceWarning -m unittest self_bound_048.py -v` executed in the module directory. The first local attempt surfaced a SQLite connection warning in the deleted-receipt test; cleanup was corrected and the final warning-as-error run passed. Cases include valid genesis, certificate JSON roundtrip, substituted public key, modified source bytes, altered signed highwater/signature, precommit exit rollback, postcommit stale-anchor rejection, new checkpoint match, challenge replay after restart, stale predecessor HOLD, byte-length change, digest agreement and missing receipt detection.

## Dependence and explicit proof boundary
- The test depends on the previously committed `research/brace/self_bound_047.py` with process-exit recovery.
- An Ed25519 signature demonstrates possession of a private key matching a supplied public key, not trustworthiness of the source of that public key.
- The example signs a fresh checkpoint using a locally generated test key *after* inspecting the recovered ledger. That proves a cryptographic comparison, not independent external witness acquisition.
- No live external source fetch, historical key enrollment/revocation, separately controlled witness, independent anchor registry, power-failure test or production custody exists here.
- Successful subprocess `os._exit` is not equivalent to kernel crash, actual power loss or multi-machine recovery.
- SHA-256 digest comparison checks bytes, not the original historical truth of their contents.
- The signed state alone cannot certify the completeness of an externally retained ledger without a separately acquired original and highwater commitment.
- The companion JPG is conceptual art, not an observed operational screenshot.

## Qualification ladder
LOCAL TESTS: 14/14 PASS in development environment.
GITHUB SOURCE: must read back the exact SHA and dependency after commit.
CI: requires a completed-success workflow at exact SHA, not a local result.
GITHUB PAGES: requires exact-SHA deployment success and separately verified hosted readback for hosted claims.
INDEPENDENT CUSTODY: HOLD until enrolled anchors, independent source acquisition, real durability and one-use custody succession are verified by externally controlled parties.

## Previous publication
SELF-BOUND-047 GitHub CI run 49295603426 and Pages workflow 49295600080 both completed SUCCESS at commit dd28284f26f0ba9c4c4746dabbda3a4f186d1fc5.

## Next
SELF 050 — The Federated Recovery Witness: separately authenticated checkpoint distribution, independent source retrieval and conflict-preserving reconciliation across trust domains.

IDENTITY: PRESERVED
HIGHWATER: LOCAL SQLITE RECOVERY
STALE EXTERNAL ANCHOR: REFUSED
REAL EXTERNAL FINALITY: HOLD
