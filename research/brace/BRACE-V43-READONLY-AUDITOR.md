# BRACE v43 — Read-Only Fresh-Process Auditor Highwater Inspection

BRACE v43 adds a **read-only** operational verification boundary for the BRACE v42 SQLite retained-auditor ledger. It invokes a fresh Python 3 process with SQLite `mode=ro` and `query_only=ON`, refuses to create an absent database, and checks the complete hash chain, exact externally caller-pinned trusted tip, expected epoch, receipt count, record kinds and uninterrupted epoch/predecessor succession. It never appends, signs, repairs, mutates or advances retained records.

The source of trust is the **out-of-band caller pin**, not a pin reconstructed from the database under inspection. The caller must provide `databasePath`, `trustedStoredTip`, `expectedEpoch`, and `expectedRecordCount`. Missing or conflicting pins, absent files, corrupt historical receipts, unexpected record fields or unsupported Python workers stop at `{{ why? [[ d i d (( u stop )) ]] }}`.

The auditor is a fresh process but does not verify original external signing sources again; it inspects locally retained receipts under independently supplied SHA-256 expectations. **No electrical power interruption**, physically separate machine, real independent operator, off-host custody or independent administrator was observed. SQLite WAL and `synchronous=FULL` from v42 help local durability, but do not by themselves establish physical power-loss recovery.

The v43 suite adds 12 test cases: two-record recovery, read-only nonmutation, wrong/missing pins, wrong epoch/count, nonexistent database no-create, wrong filename, tampered record, skipped epoch, worker unavailability and explicit independent-finality HOLD. Historical v1–v43 regression is run on Node 22 and 24, and the report itself is read twice via commit-pinned HTTPS in GitHub Actions.

- Retained local ledger verified: subject to CI.
- Independently provided trusted local ledger tip: required.
- Reverification of live external originals: NOT performed by v43.
- Independent custody and physical power-loss recovery: UNVERIFIED.
- External finality: HOLD.
- Automatic self-modification: DISABLED.
- `A:/brace-i-id.html`: UNCHANGED.

## Real-world next boundary

An external auditor must retain the pinned receipt highwater independently of the recovered machine and witness an actual physically separate cold restart. Verify the unchanged original bytes, signed upstream v41 checkpoint succession and exact v42 local ledger from genuinely independent custody, without generating synthetic substitutes.
