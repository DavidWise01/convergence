"""CONVERGENCE-064 — interrupted bilateral consumption and recovery.

Observe separately retained A and B ledgers after an abrupt process exit.
A valid A-only commit is PARTIAL_HOLD, never a compensating transaction.
A bilateral result requires full 063 original-source requalification and
independent reopen of both pinned witness journals.

No signing keys or automatic repair exist in this production module.
"""
import json,sqlite3
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from dual062 import qualify as qualify062,Hold as Hold062,Ledger as Ledger062
from consumption063 import (Witness,Hold as Hold063,statement,
                            signed_original,qualify as qualify063)
from enrollment061 import authenticate as auth061

DOMAIN="convergence.interrupted-bilateral-recovery/064"
class Hold(ValueError):pass

def inspect(source062,archive062_path,trusted062_tip,
            db_a,db_b,trusted_a_tip,trusted_b_tip,
            receipt_a_path,receipt_a_sha,urls_a,
            receipt_b_path,receipt_b_sha,urls_b,
            ordinal,nonce,previous_a,previous_b,
            loopback_test=False):
    """Fail closed: recognize partial state but never grant it finality.

    Every readback tip must be provided by the caller and be verified against
    that journal; a missing receipt on either side is not fabricated.
    """
    from consumption063 import pin
    for p in (trusted062_tip,trusted_a_tip,trusted_b_tip,previous_a,previous_b):
        pin(p)
    if type(source062)!=dict or "loopback_test" in source062:
        raise Hold("064 original dual-source inputs required")
    if Path(db_a).resolve()==Path(db_b).resolve():
        raise Hold("064 custodian journals not separate")
    try:
        proof=qualify062(**dict(source062,loopback_test=loopback_test))
        with Ledger062(archive062_path,proof["custodian_a_public"],
                       proof["custodian_a_key_sha"],proof["custodian_b_public"],
                       proof["custodian_b_key_sha"]) as original:
            original.audit(trusted062_tip)
            row=original.db.execute("SELECT original FROM receipts WHERE ordinal=?",
                                    (proof["ordinal"],)).fetchone()
        if row is None or row[0]!=canonical(proof):
            raise Hold("064 original signed 062 ancestry missing")
        with Ledger062(archive062_path,proof["custodian_a_public"],
                       proof["custodian_a_key_sha"],proof["custodian_b_public"],
                       proof["custodian_b_key_sha"]) as original:
            original.audit(trusted062_tip)
    except (Hold062,KeyError,ValueError,TypeError,OSError,sqlite3.DatabaseError) as exc:
        raise Hold("064 historical 062 qualification failed: "+str(exc)) from exc
    if (proof["independent_custody"]!="UNVERIFIED" or
        proof["external_finality"]!="HOLD" or proof["deployment"]!="HOLD"):
        raise Hold("064 external finality promotion prohibited")
    original_sha=hashbytes(canonical(proof))
    sa=statement("A",ordinal,nonce,previous_a,original_sha,trusted062_tip,
                 proof["custodian_a_key_sha"],proof["custodian_b_key_sha"])
    sb=statement("B",ordinal,nonce,previous_b,original_sha,trusted062_tip,
                 proof["custodian_b_key_sha"],proof["custodian_a_key_sha"])
    try:
        a,raw_a=signed_original(receipt_a_path,receipt_a_sha,sa,
            proof["custodian_a_public"],proof["custodian_a_key_sha"],urls_a,loopback_test)
        b,raw_b=signed_original(receipt_b_path,receipt_b_sha,sb,
            proof["custodian_b_public"],proof["custodian_b_key_sha"],urls_b,loopback_test)
    except (Hold063,KeyError,ValueError,TypeError,OSError) as exc:
        raise Hold("064 exact signed custodian original unavailable: "+str(exc)) from exc
    states=[]
    for role,path,key,pub,peer,tip,raw in (
        ("A",db_a,proof["custodian_a_key_sha"],proof["custodian_a_public"],
         proof["custodian_b_key_sha"],trusted_a_tip,raw_a),
        ("B",db_b,proof["custodian_b_key_sha"],proof["custodian_b_public"],
         proof["custodian_a_key_sha"],trusted_b_tip,raw_b)):
        try:
            with Witness(path,role,pub,key,peer) as store:
                first=store.audit(tip)
                row=store.db.execute("SELECT original FROM consumed WHERE ordinal=?",
                                     (ordinal,)).fetchone()
            with Witness(path,role,pub,key,peer) as store:
                second=store.audit(tip)
                row2=store.db.execute("SELECT original FROM consumed WHERE ordinal=?",
                                      (ordinal,)).fetchone()
        except (Hold063,sqlite3.DatabaseError,OSError) as exc:
            raise Hold("064 "+role+" trusted retained witness readback failed: "+str(exc)) from exc
        if first!=second or row!=row2:
            raise Hold("064 "+role+" competing readbacks")
        present=(row is not None)
        if present and (row[0]!=raw or first["count"]!=ordinal):
            raise Hold("064 "+role+" original consumption differs from signed source")
        if not present and (first["count"]!=ordinal-1 or tip!=(previous_a if role=="A" else previous_b)):
            raise Hold("064 "+role+" unaccounted partial predecessor")
        states.append(present)
    # Matching original 062 signatures + two isolated, externally-pinned
    # A/B receipt journals. Never interpret a single-sided commit as PASS.
    status=("BILATERAL_RETAINED" if all(states) else
            "PARTIAL_HOLD" if any(states) else "UNCONSUMED_HOLD")
    result={"domain":DOMAIN,"status":status,"ordinal":ordinal,"nonce":nonce,
        "retained062_tip":trusted062_tip,"proof062_sha":original_sha,
        "a_consumed":states[0],"b_consumed":states[1],
        "a_tip":trusted_a_tip,"b_tip":trusted_b_tip,
        "receipt_a_sha":receipt_a_sha,"receipt_b_sha":receipt_b_sha,
        "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}
    return {**result,"audit_sha":digest(result)}

def reconcile(**inputs):
    """Only both retained originals can qualify the full 063 reconciliation."""
    current=inspect(**inputs)
    if current["status"]!="BILATERAL_RETAINED":
        raise Hold("064 bilateral reconciliation HOLD: missing retained acknowledgment")
    try:
        signed=qualify063(**inputs)
    except (Hold063,KeyError,ValueError,TypeError,OSError,sqlite3.DatabaseError) as exc:
        raise Hold("064 complete dual original reconciliation rejected: "+str(exc)) from exc
    if signed["status"]!="DUAL_CONSUMPTION_RECONCILED":
        raise Hold("064 source finality mismatch")
    return {"domain":DOMAIN,"status":"INTERRUPTED_BILATERAL_RECONCILED",
        "audit064_sha":current["audit_sha"],"audit063_sha":signed["audit_sha"],
        "a_tip":current["a_tip"],"b_tip":current["b_tip"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}
