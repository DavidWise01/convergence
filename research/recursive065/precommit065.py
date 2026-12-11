"""CONVERGENCE-065 — pre-COMMIT witness interruption and bilateral recovery.

Read-only verifier. A process-exit test may leave an uncommitted row in one
journal, but recovered state is determined entirely by original signed
receipts, two pinned A/B highwaters, and fresh SQLite readback. No automatic
retry, invented acknowledgment, source mutation, signing, or finality.
"""
from compare043 import digest
from bilateral064 import inspect as inspect064,reconcile as reconcile064,Hold as Hold064

DOMAIN="convergence.precommit-bilateral-recovery/065"
PHASES={
    "BEFORE_A_COMMIT":(False,False),
    "AFTER_A_BEFORE_B_COMMIT":(True,False),
    "AFTER_B_COMMIT":(True,True),
}
class Hold(ValueError):pass

def inspect(source064,phase):
    if type(source064)!=dict or "loopback_test" not in source064:
        raise Hold("065 explicit signed-original source arguments required")
    if phase not in PHASES:raise Hold("065 unsupported interruption boundary")
    try:observed=inspect064(**source064)
    except (Hold064,KeyError,ValueError,TypeError,OSError) as e:
        raise Hold("065 original or trusted highwater verification failed: "+str(e)) from e
    if (observed["a_consumed"],observed["b_consumed"])!=PHASES[phase]:
        raise Hold("065 recovered committed witness set contradicts boundary")
    if observed["independent_custody"]!="UNVERIFIED" or observed["external_finality"]!="HOLD":
        raise Hold("065 unauthorized independent finality")
    result={"domain":DOMAIN,"status":(
        "BILATERAL_READY" if phase=="AFTER_B_COMMIT" else "INTERRUPTED_HOLD"),
        "phase":phase,"proof064_sha":observed["audit_sha"],
        "a_tip":observed["a_tip"],"b_tip":observed["b_tip"],
        "a_consumed":observed["a_consumed"],"b_consumed":observed["b_consumed"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD",
        "deployment":"HOLD"}
    return {**result,"audit_sha":digest(result)}

def reconcile(source064,phase):
    result=inspect(source064,phase)
    if result["status"]!="BILATERAL_READY":
        raise Hold("065 interrupted uncommitted original: bilateral HOLD")
    try:prior=reconcile064(**source064)
    except (Hold064,KeyError,ValueError,TypeError,OSError) as e:
        raise Hold("065 original bilateral reconciliation failed: "+str(e)) from e
    return {"domain":DOMAIN,"status":"PRECOMMIT_INTERRUPTION_RECONCILED",
        "audit065_sha":result["audit_sha"],
        "original064_sha":digest(prior),
        "a_tip":result["a_tip"],"b_tip":result["b_tip"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD",
        "deployment":"HOLD"}
