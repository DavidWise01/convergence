"""CONVERGENCE-058: externally pinned signed crash-boundary checkpoint.

Re-runs 057 original-signature and SQLite recovery qualification and verifies
a separately pinned signer acknowledgement plus exact published bytes.
No signing, execution, promotion or source modification.
"""
import json,re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned
from boundaries057 import verify as verify057,Hold as Hold057

DOMAIN="convergence.pinned-boundary-highwater/058"
SHA=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
class Hold(ValueError):pass

def pin(s):
    if type(s)!=str or SHA.fullmatch(s) is None:raise Hold("058 exact out-of-band SHA256 required")
    return s

def statement(ordinal,nonce,previous,phase,audit057_sha,source055_sha,
              recovered_tip,witness_id,witness_pin,source_witness_pin):
    if type(ordinal)!=int or ordinal<1:raise Hold("058 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("058 invalid nonce")
    if type(witness_id)!=str or IDENT.fullmatch(witness_id) is None:raise Hold("058 invalid witness identity")
    if phase not in ("BEFORE_BEGIN","AFTER_BEGIN","AFTER_INSERT","AFTER_COMMIT"):
        raise Hold("058 unsupported boundary")
    for s in (previous,audit057_sha,source055_sha,recovered_tip,witness_pin,source_witness_pin):pin(s)
    if witness_pin==source_witness_pin:raise Hold("058 witness key not separate")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,"predecessor":previous,
        "phase":phase,"audit057_sha":audit057_sha,"source055_sha":source055_sha,
        "recovered_tip":recovered_tip,"witness_id":witness_id,
        "witness_key_sha":witness_pin,"source_witness_key_sha":source_witness_pin,
        "scope":"READBACK_ONLY","execute":False,"independent_custody":"UNVERIFIED",
        "external_finality":"HOLD"}

def authenticate(record,expected,pub,pub_pin):
    pin(pub_pin)
    if type(pub)!=str or len(pub)!=64:raise Hold("058 witness key malformed")
    try:key=bytes.fromhex(pub)
    except ValueError as e:raise Hold("058 witness key malformed") from e
    if hashbytes(key)!=pub_pin:raise Hold("058 witness key substituted")
    if type(record)!=dict or set(record)!={"statement","public_key_hex","signature_hex","receipt_sha"}:
        raise Hold("058 original acknowledgment schema invalid")
    if record["statement"]!=expected or record["public_key_hex"]!=pub:
        raise Hold("058 original highwater source, phase or scope changed")
    sig=record["signature_hex"]
    try:
        if type(sig)!=str or len(sig)!=128:raise ValueError("length")
        Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(sig),canonical(expected))
    except (InvalidSignature,ValueError) as e:raise Hold("058 witness signature rejected") from e
    expected_sha=digest({"statement":expected,"public_key_hex":pub,"signature_hex":sig})
    if record["receipt_sha"]!=expected_sha:raise Hold("058 signed acknowledgment digest altered")
    return expected_sha

def qualify(boundary_args,original_file,original_sha,witness_id,witness_public,witness_pin,
            ordinal,nonce,previous,remote_a,host_a,remote_b,host_b,loopback_test=False):
    if type(boundary_args)!=dict or "loopback_test" in boundary_args:
        raise Hold("058 immutable original boundary inputs required")
    try:result=verify057(**dict(boundary_args,loopback_test=loopback_test))
    except (Hold057,KeyError,TypeError,ValueError) as e:
        raise Hold("058 original 057 boundary failed: "+str(e)) from e
    if (result["independent_custody"]!="UNVERIFIED" or
        result["external_finality"]!="HOLD" or result["deployment"]!="HOLD"):
        raise Hold("058 unauthorized status promotion")
    expected=statement(ordinal,nonce,previous,result["phase"],result["audit_sha"],
        result["source055_sha"],result["expected_tip"],witness_id,witness_pin,
        boundary_args["original055_args"]["witness_pin"])
    pin(original_sha)
    try:raw=read_pinned(original_file,original_sha,"058 signed highwater original",120000)
    except (ReadHold,OSError) as e:raise Hold("058 signed original missing or changed") from e
    try:record=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise Hold("058 signed original JSON invalid") from e
    if type(record)!=dict or canonical(record)!=raw:raise Hold("058 signed original noncanonical")
    receipt_sha=authenticate(record,expected,witness_public,witness_pin)
    if remote_a==remote_b:raise Hold("058 duplicate publication")
    try:
        a=fetch_pinned(remote_a,original_sha,[host_a],loopback_test)
        b=fetch_pinned(remote_b,original_sha,[host_b],loopback_test)
    except ReadHold as e:raise Hold("058 original remote readback missing or changed") from e
    if a!=raw or b!=raw:raise Hold("058 competing highwater publication")
    result={"domain":DOMAIN,"status":"SIGNED_BOUNDARY_HIGHWATER_MATCHED",
        "phase":expected["phase"],"ordinal":ordinal,"nonce":nonce,
        "previous":previous,"boundary_audit_sha":expected["audit057_sha"],
        "recovered_tip":expected["recovered_tip"],"source055_sha":expected["source055_sha"],
        "original058_sha":original_sha,"signed_receipt_sha":receipt_sha,
        "witness_key_sha":witness_pin,"independent_custody":"UNVERIFIED",
        "external_finality":"HOLD","deployment":"HOLD"}
    return {**result,"receipt_sha":digest(result)}
