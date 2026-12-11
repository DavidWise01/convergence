"""CONVERGENCE-057 — multi-boundary process-interruption qualification.

Observation-only verifier for process-exit before BEGIN, after BEGIN, after
INSERT (pre-COMMIT), and after COMMIT. No production signing or destructive
operation. The caller must supply the *previously trusted* predecessor tip;
the expected successor commitment is derived from an authentic 055 proof.
"""
import sqlite3
from compare043 import canonical,hashbytes,digest
from reconcile055 import qualify as qualify055,Ledger as Ledger055,Hold as Hold055
from recovery056 import audit_inflight,Hold as Hold056
from reconcile055 import original as load_original,authenticate as auth055,statement as stmt055

DOMAIN="convergence.multi-boundary-interruption/057"
PRE={"BEFORE_BEGIN","AFTER_BEGIN","AFTER_INSERT"}
POST={"AFTER_COMMIT"}
class Hold(ValueError):pass

def verify(ledger_path,previous_tip,original055_args,checkpoint,nonce,
           phase,loopback_test=False):
    """Fail closed if committed history differs at the named process boundary."""
    if phase not in PRE|POST:raise Hold("057 unsupported interruption boundary")
    if type(original055_args)!=dict or "loopback_test" in original055_args:
        raise Hold("057 immutable 055 signed original inputs required")
    if type(previous_tip)!=str or len(previous_tip)!=64:
        raise Hold("057 trusted original highwater required")
    if type(nonce)!=str or not nonce:raise Hold("057 interrupted challenge required")
    try:
        proof=qualify055(**dict(original055_args,loopback_test=loopback_test))
        original,_=load_original(original055_args["reconciliation_path"],
            original055_args["reconciliation_sha"],"signed reconciliation")
        expected=stmt055(proof["ordinal"],proof["nonce"],proof["predecessor"],
            proof["original054_sha"],proof["proof054_sha"],proof["retained054_tip"],
            proof["recovery054_key_sha"],proof["reconciliation_key_sha"],
            proof["reconciliation_witness_id"])
        auth055(original,expected,proof["reconciliation_public_key"],
                proof["reconciliation_key_sha"])
    except (Hold055,KeyError,TypeError,ValueError,OSError) as exc:
        raise Hold("057 authentic signed predecessor missing: "+str(exc)) from exc
    if proof["nonce"]!=nonce or proof["predecessor"]!=previous_tip:
        raise Hold("057 signed nonce or predecessor substituted")
    if (proof["independent_custody"]!="UNVERIFIED" or proof["external_finality"]!="HOLD"
            or proof["deployment"]!="HOLD"):
        raise Hold("057 unapproved custody promotion")
    # The only possible expected post-commit tip is determined from the
    # verified original and prior trusted external checkpoint.
    successor=hashbytes(canonical(proof)+previous_tip.encode())
    expected_tip=previous_tip if phase in PRE else successor
    if checkpoint!=expected_tip:
        raise Hold("057 caller checkpoint contradicts signed boundary outcome")
    # The precommit path performs two separate source and database readbacks;
    # it checks that no row with this nonce was accidentally retained.
    if phase in PRE:
        try:
            recovered=audit_inflight(ledger_path,previous_tip,original055_args,
                                     nonce,loopback_test)
        except (Hold056,Hold055,sqlite3.DatabaseError) as exc:
            raise Hold("057 uncommitted boundary not recovered: "+str(exc)) from exc
        count=recovered["committed_count"]
    else:
        try:
            with Ledger055(ledger_path,original055_args["witness_public"],
                           original055_args["witness_pin"]) as db:
                state=db.audit(checkpoint)
                row=db.db.execute("SELECT original,commitment FROM reconciliations WHERE nonce=?",
                                  (nonce,)).fetchone()
                if (row is None or row[0]!=canonical(proof) or row[1]!=successor or
                        state["count"]!=proof["ordinal"]):
                    raise Hold("057 exact signed successor not committed")
            with Ledger055(ledger_path,original055_args["witness_public"],
                           original055_args["witness_pin"]) as db:
                second=db.audit(checkpoint)
                if second!=state:
                    raise Hold("057 postcommit cross-connection readback differed")
        except (Hold055,sqlite3.DatabaseError) as exc:
            raise Hold("057 postcommit highwater invalid: "+str(exc)) from exc
        count=state["count"]
    result={"domain":DOMAIN,"status":"PROCESS_BOUNDARY_RECOVERY_VERIFIED",
            "phase":phase,"previous_tip":previous_tip,"expected_tip":expected_tip,
            "committed_count":count,"source055_sha":original055_args["reconciliation_sha"],
            "authentic_candidate_sha":hashbytes(canonical(proof)),
            "nonce":nonce,"candidate_committed":phase in POST,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD",
            "deployment":"HOLD"}
    return {**result,"audit_sha":digest(result)}
