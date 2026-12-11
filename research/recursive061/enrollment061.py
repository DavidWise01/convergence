"""CONVERGENCE-061 — enrolled original external checkpoint and fork refusal.

The verifier is read-only: 060 history and its trusted tip are rechecked,
then a separately pinned enrollment authority and checkpoint signer authenticate
one exact highwater. Any competing checkpoint is an explicit HOLD.
Distinct test keys/URLs do not prove independent administration.
"""
import json,re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned
from custody060 import qualify as qualify060,Ledger as Ledger060,Hold as Hold060

DOMAIN="convergence.enrolled-external-checkpoint/061"
ENROLL="convergence.outside-custodian-enrollment/061"
SHA=re.compile(r"[0-9a-f]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(v):
    if type(v)!=str or SHA.fullmatch(v) is None:raise Hold("061 SHA256 trust pin invalid")
    return v
def name(v):
    if type(v)!=str or ID.fullmatch(v) is None:raise Hold("061 identity invalid")
    return v
def public(pub,pub_sha):
    pin(pub_sha)
    if type(pub)!=str or len(pub)!=64:raise Hold("061 malformed public key")
    try:raw=bytes.fromhex(pub)
    except ValueError as e:raise Hold("061 malformed public key") from e
    if len(raw)!=32 or hashbytes(raw)!=pub_sha:raise Hold("061 trusted public key substituted")
    return raw

def enrollment(authority_id,authority_domain,custodian_id,custodian_domain,
               custodian_key_sha,authority_key_sha,nonce):
    for x in (authority_id,authority_domain,custodian_id,custodian_domain):name(x)
    for x in (custodian_key_sha,authority_key_sha):pin(x)
    if authority_id==custodian_id or authority_domain==custodian_domain or authority_key_sha==custodian_key_sha:
        raise Hold("061 enrollment requires distinct authority roles")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("061 enrollment nonce invalid")
    return {"domain":ENROLL,"authority_id":authority_id,"authority_domain":authority_domain,
        "custodian_id":custodian_id,"custodian_domain":custodian_domain,
        "custodian_key_sha":custodian_key_sha,"authority_key_sha":authority_key_sha,
        "nonce":nonce,"scope":"ENROLL_ONLY","execute":False,
        "independent_custody":"UNVERIFIED"}

def checkpoint(ordinal,nonce,proof060_sha,retained060_tip,enrollment_sha,
               custodian_key_sha,original060_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("061 ordinal invalid")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("061 checkpoint nonce invalid")
    for x in (proof060_sha,retained060_tip,enrollment_sha,custodian_key_sha,original060_sha):pin(x)
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
        "proof060_sha":proof060_sha,"retained060_tip":retained060_tip,
        "enrollment_sha":enrollment_sha,"custodian_key_sha":custodian_key_sha,
        "original060_sha":original060_sha,"scope":"HIGHWATER_READBACK_ONLY",
        "execute":False,"independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def authenticate(document,expected,pub,pin_sha):
    raw=public(pub,pin_sha)
    if (type(document)!=dict or set(document)!={"statement","public_key_hex","signature_hex","receipt_sha"}
        or document["statement"]!=expected or document["public_key_hex"]!=pub):
        raise Hold("061 original signed statement mismatch")
    sig=document["signature_hex"]
    try:
        if type(sig)!=str or len(sig)!=128:raise ValueError("length")
        Ed25519PublicKey.from_public_bytes(raw).verify(bytes.fromhex(sig),canonical(expected))
    except (ValueError,InvalidSignature) as e:raise Hold("061 original signature invalid") from e
    receipt=digest({"statement":expected,"public_key_hex":pub,"signature_hex":sig})
    if document["receipt_sha"]!=receipt:raise Hold("061 original signed digest mismatch")
    return receipt

def load(path,sha):
    pin(sha)
    try:raw=read_pinned(path,sha,"061 original",160000)
    except (ReadHold,OSError) as e:raise Hold("061 pinned original missing or altered") from e
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise Hold("061 original malformed") from e
    if type(doc)!=dict or canonical(doc)!=raw:raise Hold("061 original noncanonical")
    return doc,raw

def published(raw,sha,url1,host1,url2,host2,test):
    if url1==url2:raise Hold("061 duplicate publication URL")
    try:
        a=fetch_pinned(url1,sha,[host1],test)
        b=fetch_pinned(url2,sha,[host2],test)
    except ReadHold as e:raise Hold("061 original publication missing or altered") from e
    if a!=raw or b!=raw:raise Hold("061 competing publication bytes")

def qualify(inputs060,archive060_path,trusted060_tip,
            authority_pub,authority_pin,authority_id,authority_domain,
            custodian_pub,custodian_pin,custodian_id,custodian_domain,
            enrollment_path,enrollment_sha,enrollment_nonce,
            enroll_url1,enroll_host1,enroll_url2,enroll_host2,
            checkpoint_path,checkpoint_sha,ordinal,nonce,
            checkpoint_url1,checkpoint_host1,checkpoint_url2,checkpoint_host2,
            competing_path=None,competing_sha=None,loopback_test=False):
    if type(inputs060)!=dict or "loopback_test" in inputs060:
        raise Hold("061 immutable signed 060 inputs required")
    pin(trusted060_tip)
    public(authority_pub,authority_pin);public(custodian_pub,custodian_pin)
    if len({authority_pin,custodian_pin,inputs060.get("custodian_pin")})!=3:
        raise Hold("061 distinct custodian and administrator keys required")
    try:
        proof=qualify060(**dict(inputs060,loopback_test=loopback_test))
        with Ledger060(archive060_path,inputs060["custodian_public"],
                       inputs060["custodian_pin"]) as db:
            state=db.audit(trusted060_tip)
            row=db.db.execute("SELECT original FROM receipts WHERE ordinal=?",
                              (proof["ordinal"],)).fetchone()
        if row is None or row[0]!=canonical(proof):
            raise Hold("061 original signed 060 receipt not retained")
        with Ledger060(archive060_path,inputs060["custodian_public"],
                       inputs060["custodian_pin"]) as db:
            if db.audit(trusted060_tip)!=state:
                raise Hold("061 060 original highwater changed on reopen")
    except (Hold060,KeyError,TypeError,ValueError,OSError) as e:
        raise Hold("061 original 060 highwater failed: "+str(e)) from e
    enrolled,raw=load(enrollment_path,enrollment_sha)
    s=enrollment(authority_id,authority_domain,custodian_id,custodian_domain,
                 custodian_pin,authority_pin,enrollment_nonce)
    authenticate(enrolled,s,authority_pub,authority_pin)
    published(raw,enrollment_sha,enroll_url1,enroll_host1,enroll_url2,enroll_host2,loopback_test)
    signed,raw=load(checkpoint_path,checkpoint_sha)
    expected=checkpoint(ordinal,nonce,hashbytes(canonical(proof)),trusted060_tip,
                        enrollment_sha,custodian_pin,proof["original060_sha"])
    receipt_sha=authenticate(signed,expected,custodian_pub,custodian_pin)
    published(raw,checkpoint_sha,checkpoint_url1,checkpoint_host1,
              checkpoint_url2,checkpoint_host2,loopback_test)
    if competing_path is not None or competing_sha is not None:
        if competing_path is None or competing_sha is None:raise Hold("061 incomplete competing branch")
        rival,_=load(competing_path,competing_sha)
        # Even a separately valid signature cannot authorize a competing highwater.
        if rival!=signed or competing_sha!=checkpoint_sha:
            raise Hold("061 competing checkpoint fork")
    return {"domain":DOMAIN,"status":"ENROLLED_HIGHWATER_RECONCILED",
        "ordinal":ordinal,"nonce":nonce,"trusted060_tip":trusted060_tip,
        "proof060_sha":expected["proof060_sha"],"enrollment_sha":enrollment_sha,
        "original060_sha":proof["original060_sha"],"checkpoint_sha":checkpoint_sha,
        "checkpoint_receipt_sha":receipt_sha,
        "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}
