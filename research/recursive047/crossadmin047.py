"""CONVERGENCE-047: cross-administrator enrollment and retained-highwater gate.

Two independently PINNED administrator public keys attest separate source and
highwater witnesses. No private signing keys, automatic enrollment, deployment,
or assertion of actual organizational independence. CI keys are test fixtures.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,digest,hashbytes
from enrollment037 import read_pinned,Hold as ReadHold
from highwater046 import (signed_receipt as verify_highwater,statement as highwater_statement,
                           DOMAIN as HIGHWATER_DOMAIN,Hold as HighwaterHold)

DOMAIN="convergence.cross-admin-enrollment/047"
GENESIS=hashbytes(b"CONVERGENCE-047/persistent-admission-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("047 invalid SHA256 pin")
    return x

def identity(x):
    if type(x)!=str or IDENT.fullmatch(x) is None:raise Hold("047 invalid identity")
    return x

def public_key(pub,pinned):
    pin(pinned)
    if type(pub)!=str or len(pub)!=64:raise Hold("047 malformed public key")
    try:raw=bytes.fromhex(pub)
    except ValueError as exc:raise Hold("047 malformed public key") from exc
    if len(raw)!=32 or hashbytes(raw)!=pinned:
        raise Hold("047 substituted pinned administrator key")
    return raw

def enrollment_statement(role,administrator,witness,pubkey,authority_domain,nonce):
    if role not in ("source","highwater"):raise Hold("047 invalid witness role")
    identity(administrator);identity(witness);identity(authority_domain)
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("047 invalid enrollment nonce")
    if type(pubkey)!=str or len(pubkey)!=64:raise Hold("047 witness key malformed")
    try:raw=bytes.fromhex(pubkey)
    except ValueError as exc:raise Hold("047 witness key malformed") from exc
    if len(raw)!=32:raise Hold("047 witness key malformed")
    return {"domain":DOMAIN,"role":role,"administrator":administrator,
            "witness_id":witness,"witness_key_sha":hashbytes(raw),
            "authority_domain":authority_domain,"nonce":nonce,
            "scope":"ENROLL_ONLY","execution":False,"finality":"HOLD"}

def attest(statement,admin_pub,admin_fingerprint,signature):
    pub=public_key(admin_pub,admin_fingerprint)
    if type(statement)!=dict or set(statement)!={
        "domain","role","administrator","witness_id","witness_key_sha",
        "authority_domain","nonce","scope","execution","finality"}:
        raise Hold("047 enrollment attestation malformed")
    if statement.get("domain")!=DOMAIN or statement.get("scope")!="ENROLL_ONLY" or statement.get("execution") is not False or statement.get("finality")!="HOLD":
        raise Hold("047 unauthorized enrollment")
    # Revalidate complete canonical statement; witness public key digest is
    # checked against its supplied key in validate_pair.
    for key in ("administrator","witness_id","authority_domain"):identity(statement.get(key))
    for key in ("witness_key_sha",):pin(statement.get(key))
    if type(statement.get("nonce"))!=str or NONCE.fullmatch(statement["nonce"]) is None or statement.get("role") not in ("source","highwater"):
        raise Hold("047 malformed witness role or nonce")
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("signature")
        Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(signature),canonical(statement))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("047 administrator signature invalid") from exc
    return {"statement":statement,"administrator_public_key":admin_pub,
            "signature":signature,"attestation_sha":digest({
                "statement":statement,"administrator_public_key":admin_pub,
                "signature":signature})}

def validate_pair(source_attestation,source_admin_key,source_admin_pin,source_witness_key,
                  high_attestation,high_admin_key,high_admin_pin,high_witness_key):
    source=source_attestation["statement"];high=high_attestation["statement"]
    if (source.get("role")!="source" or high.get("role")!="highwater" or
        source.get("administrator")==high.get("administrator") or
        source.get("authority_domain")==high.get("authority_domain") or
        source.get("witness_id")==high.get("witness_id") or
        source_admin_key==high_admin_key or source_witness_key==high_witness_key):
        raise Hold("047 administrator/witness separation violated")
    for att,key,pin_sha,expect in (
        (source_attestation,source_admin_key,source_admin_pin,source_witness_key),
        (high_attestation,high_admin_key,high_admin_pin,high_witness_key)):
        result=attest(att["statement"],key,pin_sha,att["signature"])
        if (att!=result or result["statement"]["witness_key_sha"]!=
            hashbytes(bytes.fromhex(expect))):
            raise Hold("047 witness enrollment substitution")
    return {"source_attestation_sha":source_attestation["attestation_sha"],
            "highwater_attestation_sha":high_attestation["attestation_sha"],
            "source_witness_id":source["witness_id"],"highwater_witness_id":high["witness_id"],
            "source_witness_key_sha":source["witness_key_sha"],
            "highwater_witness_key_sha":high["witness_key_sha"],
            "administrative_independence":"UNVERIFIED"}

def load_attestation(path,expected_sha):
    pin(expected_sha)
    try:raw=read_pinned(path,expected_sha,"047 enrollment attestation",100000)
    except (ReadHold,OSError) as exc:raise Hold("047 enrollment publication unavailable") from exc
    try:result=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("047 malformed enrollment publication") from exc
    if type(result)!=dict or canonical(result)!=raw:
        raise Hold("047 noncanonical enrollment publication")
    return result

def qualify(source_file,source_sha,source_admin_pub,source_admin_pin,source_witness_pub,
            high_file,high_sha,high_admin_pub,high_admin_pin,high_witness_pub,
            highwater_proof,expected_predecessor):
    pin(expected_predecessor)
    sa=load_attestation(source_file,source_sha)
    ha=load_attestation(high_file,high_sha)
    anchors=validate_pair(sa,source_admin_pub,source_admin_pin,source_witness_pub,
                          ha,high_admin_pub,high_admin_pin,high_witness_pub)
    if (type(highwater_proof)!=dict or
        highwater_proof.get("status")!="SIGNED_REMOTE_HIGHWATER_MATCHED" or
        highwater_proof.get("domain")!=HIGHWATER_DOMAIN or
        highwater_proof.get("external_finality")!="HOLD" or
        highwater_proof.get("deployment")!="HOLD"):
        raise Hold("047 original verified highwater required")
    if highwater_proof.get("predecessor")!=expected_predecessor:
        raise Hold("047 trusted predecessor mismatch")
    if (highwater_proof.get("source_witness_id")!=anchors["source_witness_id"] or
        highwater_proof.get("highwater_witness_id")!=anchors["highwater_witness_id"] or
        highwater_proof.get("highwater_key_sha")!=anchors["highwater_witness_key_sha"] or
        highwater_proof.get("highwater_public_key")!=high_witness_pub):
        raise Hold("047 source or highwater identity mismatch")
    try:
        statement=highwater_statement(
            highwater_proof["ordinal"],highwater_proof["nonce"],
            expected_predecessor,highwater_proof["source_receipt_sha"],
            highwater_proof["comparison_sha"],highwater_proof["source_enrollment_sha"],
            anchors["source_witness_id"],anchors["highwater_witness_id"],
            anchors["highwater_witness_key_sha"])
        signature=highwater_proof["signature_hex"]
        signed=verify_highwater(statement,high_witness_pub,signature,
                                 anchors["highwater_witness_key_sha"])
    except (HighwaterHold,KeyError,TypeError) as exc:
        raise Hold("047 original signed highwater invalid") from exc
    if signed["receipt_sha"]!=highwater_proof.get("signed_receipt_sha"):
        raise Hold("047 signed highwater commitment changed")
    result={"domain":DOMAIN,"status":"CROSS_ADMIN_ATTESTATIONS_VERIFIED",
            "ordinal":highwater_proof["ordinal"],"nonce":highwater_proof["nonce"],
            "predecessor":expected_predecessor,"signed_highwater_sha":signed["receipt_sha"],
            "source_attestation_sha":source_sha,"highwater_attestation_sha":high_sha,
            "source_admin_key_sha":source_admin_pin,"highwater_admin_key_sha":high_admin_pin,
            "source_witness_id":anchors["source_witness_id"],
            "highwater_witness_id":anchors["highwater_witness_id"],
            "source_witness_key_sha":anchors["source_witness_key_sha"],
            "highwater_witness_key_sha":anchors["highwater_witness_key_sha"],
            "highwater_public_key":high_witness_pub,"signature_hex":signature,
            "source_receipt_sha":highwater_proof["source_receipt_sha"],
            "comparison_sha":highwater_proof["comparison_sha"],
            "source_enrollment_sha":highwater_proof["source_enrollment_sha"],
            "administrative_independence":"UNVERIFIED",
            "external_finality":"HOLD","deployment":"HOLD"}
    return {**result,"receipt_sha":digest(result)}

class Registry:
    def __init__(self,path,source_admin_fingerprint,high_admin_fingerprint,highwater_pub):
        self.source_pin=pin(source_admin_fingerprint)
        self.high_pin=pin(high_admin_fingerprint)
        self.highwater_pub=highwater_pub
        if self.source_pin==self.high_pin:raise Hold("047 identical administrator pins")
        p=Path(path)
        if p.is_symlink():raise Hold("047 registry symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS admissions(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          previous TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,original,commitment FROM admissions ORDER BY ordinal").fetchall()
        for i,(number,nonce,previous,raw,commit) in enumerate(rows,1):
            if number!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("047 retained registry continuity lost")
            try:body=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("047 retained evidence unreadable") from exc
            if (type(body)!=dict or canonical(body)!=raw or
                body.get("domain")!=DOMAIN or body.get("status")!="CROSS_ADMIN_ATTESTATIONS_VERIFIED" or
                body.get("ordinal")!=i or body.get("nonce")!=nonce or
                body.get("administrative_independence")!="UNVERIFIED" or
                body.get("external_finality")!="HOLD" or body.get("deployment")!="HOLD" or
                body.get("receipt_sha")!=digest({k:v for k,v in body.items() if k!="receipt_sha"}) or
                hashbytes(raw+tip.encode())!=commit):
                raise Hold("047 retained admission altered")
            for keyname in ("source_attestation_sha","highwater_attestation_sha",
                            "source_admin_key_sha","highwater_admin_key_sha",
                            "signed_highwater_sha","highwater_witness_key_sha"):
                pin(body.get(keyname))
            if body.get("source_admin_key_sha")!=self.source_pin or body.get("highwater_admin_key_sha")!=self.high_pin:
                raise Hold("047 retained administrator enrollment drift")
            if body.get("highwater_public_key")!=self.highwater_pub:
                raise Hold("047 substituted retained highwater key")
            tip=commit
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("047 cross-session highwater rollback")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def append(self,verdict,expected_tip):
        pin(expected_tip)
        if (type(verdict)!=dict or
            verdict.get("receipt_sha")!=digest({k:v for k,v in verdict.items() if k!="receipt_sha"}) or
            verdict.get("status")!="CROSS_ADMIN_ATTESTATIONS_VERIFIED" or
            verdict.get("administrative_independence")!="UNVERIFIED" or
            verdict.get("external_finality")!="HOLD" or
            verdict.get("deployment")!="HOLD"):
            raise Hold("047 signed admission verification required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if verdict.get("ordinal")!=state["count"]+1:
                raise Hold("047 competing or backward admission ordinal")
            if self.db.execute("SELECT 1 FROM admissions WHERE nonce=?",(verdict["nonce"],)).fetchone():
                raise Hold("047 consumed enrollment nonce replay")
            if verdict.get("source_admin_key_sha")!=self.source_pin or verdict.get("highwater_admin_key_sha")!=self.high_pin:
                raise Hold("047 administrator trust anchor substitution")
            if verdict.get("highwater_public_key")!=self.highwater_pub:
                raise Hold("047 retained witness substitution")
            raw=canonical(verdict);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO admissions VALUES(?,?,?,?,?)",
                (state["count"]+1,verdict["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"ENROLLMENT_AND_HIGHWATER_RETAINED",
                    "ordinal":state["count"]+1,"tip":commit,
                    "external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
