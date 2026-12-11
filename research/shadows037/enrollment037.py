"""CONVERGENCE-037: independently pinned external witness receipt admission.

This module contains NO signing endpoint and NO key-generation function.
An upstream custodian must separately retain the enrolled identity, pins and
receipt. These tests use synthetic keys; external finality is ALWAYS HOLD.
"""
import hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN="convergence.external-witness-receipt/037"
ENROLL="convergence.external-witness-enrollment/037"
HEX=re.compile(r"[0-9a-f]{64}\Z")
class Hold(ValueError): pass

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def digest(b):return hashlib.sha256(b).hexdigest()

def pin(v):
    if type(v)!=str or HEX.fullmatch(v) is None:
        raise Hold("037 trusted SHA-256 pin required")
    return v

def read_pinned(path,expected,label,maximum=1_000_000):
    pin(expected)
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise Hold("037 "+label+" unavailable or symlink")
    if path.stat().st_size>maximum:
        raise Hold("037 "+label+" exceeds size ceiling")
    contents=path.read_bytes()
    if digest(contents)!=expected:
        raise Hold("037 "+label+" digest mismatch")
    return contents

def load_json_bytes(contents,label):
    try:doc=json.loads(contents)
    except (ValueError,UnicodeError) as err:
        raise Hold("037 invalid "+label+" JSON") from err
    if type(doc)!=dict or canonical(doc)!=contents:
        raise Hold("037 noncanonical "+label+" bytes")
    return doc

def enrolled(enrollment):
    if type(enrollment)!=dict or set(enrollment)!={
        "schema","witness_id","public_key_hex","authority_domain"} or enrollment["schema"]!=ENROLL:
        raise Hold("037 malformed witness enrollment")
    witness=enrollment["witness_id"]
    domain=enrollment["authority_domain"]
    key=enrollment["public_key_hex"]
    if (type(witness)!=str or not re.fullmatch("[A-Za-z0-9_.:-]{8,120}",witness)
        or type(domain)!=str or not re.fullmatch("[A-Za-z0-9_.:-]{8,120}",domain)):
        raise Hold("037 missing witness identity or domain")
    if type(key)!=str or len(key)!=64:
        raise Hold("037 invalid public key encoding")
    try:raw=bytes.fromhex(key)
    except ValueError as err:raise Hold("037 invalid public key encoding") from err
    if len(raw)!=32:raise Hold("037 wrong public key length")
    return raw

def expected_statement(enrollment,source_sha,certificate_sha,
                       authority_tip,checkpoint_tip,nonce):
    for value in (source_sha,certificate_sha,authority_tip,checkpoint_tip):
        pin(value)
    if type(nonce)!=str or not re.fullmatch("[A-Za-z0-9_-]{16,128}",nonce):
        raise Hold("037 invalid one-use nonce")
    return {"schema":DOMAIN,"witness_id":enrollment["witness_id"],
            "authority_domain":enrollment["authority_domain"],"nonce":nonce,
            "source_sha256":source_sha,"certificate_sha256":certificate_sha,
            "authority_highwater":authority_tip,
            "checkpoint_highwater":checkpoint_tip}

def verify(enrollment_path,enrollment_pin,receipt_path,receipt_pin,
           source_path,source_pin,certificate_path,certificate_pin,
           authority_tip,checkpoint_tip,nonce):
    enrollment=load_json_bytes(read_pinned(enrollment_path,enrollment_pin,"enrollment"),
                               "enrollment")
    public=enrolled(enrollment)
    receipt=load_json_bytes(read_pinned(receipt_path,receipt_pin,"receipt"),"receipt")
    read_pinned(source_path,source_pin,"source",8_000_000)
    read_pinned(certificate_path,certificate_pin,"certificate",8_000_000)
    expected=expected_statement(enrollment,source_pin,certificate_pin,
                                authority_tip,checkpoint_tip,nonce)
    if type(receipt)!=dict or set(receipt)!={"statement","signature_hex"}:
        raise Hold("037 malformed signed receipt")
    if receipt["statement"]!=expected:
        raise Hold("037 source, checkpoint, nonce or enrollment binding mismatch")
    signature=receipt["signature_hex"]
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("signature length")
        sig=bytes.fromhex(signature)
        Ed25519PublicKey.from_public_bytes(public).verify(sig,canonical(expected))
    except (InvalidSignature,ValueError,TypeError) as err:
        raise Hold("037 external witness signature invalid") from err
    return {"status":"PINNED_WITNESS_SIGNATURE_VALID",
            "source_sha256":source_pin,"certificate_sha256":certificate_pin,
            "enrollment_sha256":enrollment_pin,"receipt_sha256":receipt_pin,
            "authority_highwater":authority_tip,"checkpoint_highwater":checkpoint_tip,
            "independent_domain_control":"UNVERIFIED",
            "external_finality":"HOLD","original_HJC125":"HOLD"}

def main(argv):
    if len(argv)!=12:
        print("HOLD: enroll.json enroll_sha receipt.json receipt_sha source source_sha certificate cert_sha authority_tip checkpoint_tip nonce",file=sys.stderr)
        return 2
    try:
        print(json.dumps(verify(*argv[1:]),sort_keys=True))
        return 0
    except (Hold,OSError,KeyError,TypeError) as err:
        print("HOLD: "+str(err),file=sys.stderr)
        return 2

if __name__=="__main__":sys.exit(main(sys.argv))
