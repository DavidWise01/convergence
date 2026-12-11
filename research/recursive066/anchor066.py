"""CONVERGENCE-066: exact original external-anchor evidence for A/B highwater.

A read-only admission gate: requalify 065, validate two additional original
Ed25519 attestations against caller-pinned keys, and read exact bytes from
two declared publications per anchor. Key/URL diversity is NOT proof of
independent governance. The verifier never signs, mutates, or promotes.
"""
from compare043 import canonical,hashbytes,digest
from enrollment061 import load as load061,authenticate as authenticate061,public as public061
from remote039 import fetch_pinned
from enrollment037 import Hold as ReadHold
from precommit065 import reconcile as reconcile065,Hold as Hold065

DOMAIN="convergence.dual-external-anchor/066"
class Hold(ValueError):pass

def statement(role,nonce,proof065_sha,highwater,authority_pin,peer_pin,source_pin):
    from consumption063 import pin
    if role not in ("A","B"):raise Hold("066 invalid anchor role")
    if type(nonce)!=str or len(nonce)<16 or len(nonce)>128 or not all(c.isalnum() or c in "-_" for c in nonce):
        raise Hold("066 invalid challenge")
    for v in (proof065_sha,highwater,authority_pin,peer_pin,source_pin):pin(v)
    if len({authority_pin,peer_pin,source_pin})!=3:
        raise Hold("066 anchor and custody signers not distinct")
    return {"domain":DOMAIN,"role":role,"nonce":nonce,"proof065_sha":proof065_sha,
            "highwater":highwater,"authority_pin":authority_pin,
            "peer_pin":peer_pin,"source_pin":source_pin,
            "scope":"OBSERVE_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def verify_anchor(path,sha,statement_expected,pub,pin,urls,loopback):
    try:doc,raw=load061(path,sha)
    except (ValueError,TypeError,OSError) as exc:
        raise Hold("066 original anchor absent or modified") from exc
    try:authenticate061(doc,statement_expected,pub,pin)
    except (ValueError,TypeError,KeyError) as exc:
        raise Hold("066 original anchor signature invalid") from exc
    if type(urls) not in (tuple,list) or len(urls)!=4 or urls[0]==urls[2]:
        raise Hold("066 distinct publication URLs required")
    try:
        r1=fetch_pinned(urls[0],sha,[urls[1]],loopback)
        r2=fetch_pinned(urls[2],sha,[urls[3]],loopback)
    except ReadHold as exc:raise Hold("066 pinned remote anchor unavailable") from exc
    if r1!=raw or r2!=raw:raise Hold("066 competing anchor publication")
    return hashbytes(raw)

def qualify(source064,nonce,anchor_a,anchor_b,loopback_test=False):
    if type(source064)!=dict or "loopback_test" not in source064:
        raise Hold("066 explicit historical 064 verification inputs required")
    if type(anchor_a)!=dict or type(anchor_b)!=dict:
        raise Hold("066 both external original anchors required")
    try:prior=reconcile065(source064,"AFTER_B_COMMIT")
    except (Hold065,KeyError,ValueError,TypeError,OSError) as exc:
        raise Hold("066 historical signed recovery failed: "+str(exc)) from exc
    proof_sha=hashbytes(canonical(prior))
    expected_keys={"path","sha","pub","pin","source_pin","urls"}
    for role,anchor,peer,tip in (
        ("A",anchor_a,anchor_b,prior["a_tip"]),
        ("B",anchor_b,anchor_a,prior["b_tip"])):
        if set(anchor)!=expected_keys:
            raise Hold("066 exact anchor input schema required")
        try:
            public061(anchor["pub"],anchor["pin"])
            public061(peer["pub"],peer["pin"])
        except (ValueError,TypeError) as exc:raise Hold("066 anchor key pin invalid") from exc
        if anchor["source_pin"]!=source064["source062"]["source_a" if role=="A" else "source_b"]["custodian_pin"]:
            raise Hold("066 original custody key pin mismatch")
        if anchor["pin"] in (anchor["source_pin"],peer["pin"],peer["source_pin"]):
            raise Hold("066 anchor keys are not separately enrolled")
        expected=statement(role,nonce,proof_sha,tip,anchor["pin"],peer["pin"],anchor["source_pin"])
        verify_anchor(anchor["path"],anchor["sha"],expected,anchor["pub"],anchor["pin"],
                      anchor["urls"],loopback_test)
    result={"domain":DOMAIN,"status":"DUAL_SIGNED_ANCHORS_MATCHED",
        "proof065_sha":proof_sha,"nonce":nonce,
        "a_tip":prior["a_tip"],"b_tip":prior["b_tip"],
        "anchor_a_sha":anchor_a["sha"],"anchor_b_sha":anchor_b["sha"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD",
        "deployment":"HOLD","independent_administration_proven":False}
    return {**result,"audit_sha":digest(result)}
