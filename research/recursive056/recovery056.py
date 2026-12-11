"""CONVERGENCE-056: pre-COMMIT crash recovery with exact 055 original evidence.

Read-only recovery gate. No production signing keys, no automatic writing,
no assumption that local process crashes prove power-loss durability.
A caller-supplied trusted tip is mandatory.
"""
import json,re,sqlite3
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from reconcile055 import (qualify as qualify055,Ledger as Ledger055,
                          Hold as Hold055,GENESIS as GENESIS055,
                          original as load_original,authenticate as authenticate055,
                          statement as statement055)

DOMAIN="convergence.inflight-recovery/056"
HEX=re.compile(r"[0-9a-f]{64}\Z")
class Hold(ValueError):pass

def pin(value):
    if type(value)!=str or HEX.fullmatch(value) is None:
        raise Hold("056 trusted SHA256 must be independently pinned")
    return value

def audit_inflight(ledger_path,trusted_previous,original055_args,
                   rejected_nonce,loopback_test=False):
    """Revalidate every 055 original and recover the *committed* ledger state.

    The proposed 055 successor is qualified using original signed documents
    and live published source bytes, but is NOT appended or executed here.
    A prior interrupted uncommitted nonce remains eligible for first admission.
    """
    pin(trusted_previous)
    if type(original055_args)!=dict or "loopback_test" in original055_args:
        raise Hold("056 immutable 055 verification inputs required")
    if type(rejected_nonce)!=str or not rejected_nonce:
        raise Hold("056 interrupted nonce required")
    try:
        proposed=qualify055(**dict(original055_args,loopback_test=loopback_test))
    except (Hold055,KeyError,TypeError,ValueError,OSError) as exc:
        raise Hold("056 original 055 historical verification failed: "+str(exc)) from exc
    if (proposed.get("status")!="SIGNED_INTERRUPTION_RECOVERY_MATCHED" or
        proposed.get("external_finality")!="HOLD" or
        proposed.get("independent_custody")!="UNVERIFIED" or
        proposed.get("deployment")!="HOLD"):
        raise Hold("056 source custody scope changed")
    if proposed["nonce"]!=rejected_nonce or proposed["predecessor"]!=trusted_previous:
        raise Hold("056 original nonce or predecessor mismatch")
    # Reopen original on disk, not a substituted reconstructed record.
    try:
        signed,_=load_original(original055_args["reconciliation_path"],
                               original055_args["reconciliation_sha"],"signed reconciliation")
        stmt=statement055(proposed["ordinal"],proposed["nonce"],
            proposed["predecessor"],proposed["original054_sha"],proposed["proof054_sha"],
            proposed["retained054_tip"],proposed["recovery054_key_sha"],
            proposed["reconciliation_key_sha"],proposed["reconciliation_witness_id"])
        authenticate055(signed,stmt,proposed["reconciliation_public_key"],
                        proposed["reconciliation_key_sha"])
    except (Hold055,KeyError,TypeError,ValueError) as exc:
        raise Hold("056 original recovery signature missing or changed") from exc
    # Two independent file connections are used to force a second readback
    # after the interrupted writer's process is gone.
    public=original055_args["witness_public"]
    keysha=original055_args["witness_pin"]
    try:
        with Ledger055(ledger_path,public,keysha) as ledger:
            initial=ledger.audit(trusted_previous)
            n=ledger.db.execute("SELECT COUNT(*) FROM reconciliations WHERE nonce=?",
                                (rejected_nonce,)).fetchone()[0]
        with Ledger055(ledger_path,public,keysha) as ledger:
            second=ledger.audit(trusted_previous)
            m=ledger.db.execute("SELECT COUNT(*) FROM reconciliations WHERE nonce=?",
                                (rejected_nonce,)).fetchone()[0]
    except (Hold055,OSError,sqlite3.DatabaseError) as exc:
        raise Hold("056 recovered archive mismatches trusted highwater") from exc
    if initial!=second or n or m:
        raise Hold("056 uncommitted candidate leaked or was already consumed")
    if proposed["ordinal"]!=second["count"]+1:
        raise Hold("056 conflicting in-flight ordinal")
    result={"domain":DOMAIN,"status":"UNCOMMITTED_INTERRUPTION_RECOVERED",
            "committed_count":second["count"],"committed_tip":second["tip"],
            "pending_ordinal":proposed["ordinal"],"pending_nonce":rejected_nonce,
            "original055_sha":original055_args["reconciliation_sha"],
            "requalified055_sha":hashbytes(canonical(proposed)),
            "signed_receipt_sha":proposed["reconciliation_receipt_sha"],
            "readback_connections":2,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD",
            "deployment":"HOLD","candidate_committed":False}
    return {**result,"audit_sha":digest(result)}
