"""CONVERGENCE-052 — pinned cross-session external archive highwater.

A verification-only layer over the complete CONVERGENCE-051 archive and 050
historical audit. An additional custodian signature binds the 051 retained tip
and exact original receipt. No signing keys are issued by this module.
Distinct keys/URLs do not establish separately governed physical custody.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,digest,hashbytes
from archive051 import qualify as qualify051,Archive as Archive051,Hold as Hold051
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned

DOMAIN="convergence.external-archive-highwater/052"
GENESIS=hashbytes(b"CONVERGENCE-052/external-archive-highwater-genesis")
SHA=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
class Hold(ValueError):pass

def pin(value):
    if type(value)!=str or SHA.fullmatch(value) is None:
        raise Hold("052 exact SHA256 pin required")
    return value

def ident(value):
    if type(value)!=str or IDENT.fullmatch(value) is None:
        raise Hold("052 invalid external custodian identity")
    return value

def public_key(pub,pub_sha):
    pin(pub_sha)
    if type(pub)!=str or len(pub)!=64:
        raise Hold("052 malformed custodian public key")
    try:raw=bytes.fromhex(pub)
    except ValueError as exc:raise Hold("052 malformed custodian public key") from exc
    if len(raw)!=32 or hashbytes(raw)!=pub_sha:
        raise Hold("052 substituted pinned custodian identity")
    return raw

def statement(ordinal,nonce,previous,archive051_tip,archive051_receipt,
              audit050_sha,catalog_sha,historical049_tip,
              custodian_id,external_key_sha,witness051_key_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("052 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("052 invalid nonce")
    for x in (previous,archive051_tip,archive051_receipt,audit050_sha,
              catalog_sha,historical049_tip,external_key_sha,witness051_key_sha):pin(x)
    ident(custodian_id)
    if external_key_sha==witness051_key_sha:
        raise Hold("052 external and archive witness key pins identical")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
            "predecessor":previous,"archive051_tip":archive051_tip,
            "archive051_receipt_sha":archive051_receipt,
            "historical050_audit_sha":audit050_sha,
            "catalog_sha":catalog_sha,"historical049_tip":historical049_tip,
            "external_custodian_id":custodian_id,
            "external_key_sha":external_key_sha,"witness051_key_sha":witness051_key_sha,
            "scope":"RETAIN_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def authenticate(original,pub,pub_sha):
    key=public_key(pub,pub_sha)
    if type(original)!=dict or set(original)!={"statement","public_key_hex","signature_hex","receipt_sha"}:
        raise Hold("052 external signed receipt schema invalid")
    stmt=original["statement"]
    if type(stmt)!=dict or set(stmt)!={
        "domain","ordinal","nonce","predecessor","archive051_tip","archive051_receipt_sha",
        "historical050_audit_sha","catalog_sha","historical049_tip",
        "external_custodian_id","external_key_sha","witness051_key_sha",
        "scope","execute","independent_custody","external_finality"}:
        raise Hold("052 signed scope or schema invalid")
    expected=statement(stmt["ordinal"],stmt["nonce"],stmt["predecessor"],
        stmt["archive051_tip"],stmt["archive051_receipt_sha"],stmt["historical050_audit_sha"],
        stmt["catalog_sha"],stmt["historical049_tip"],stmt["external_custodian_id"],
        pub_sha,stmt["witness051_key_sha"])
    if (stmt!=expected or original["public_key_hex"]!=pub or
        stmt["scope"]!="RETAIN_ONLY" or stmt["execute"] is not False or
        stmt["independent_custody"]!="UNVERIFIED" or stmt["external_finality"]!="HOLD"):
        raise Hold("052 external signed authority changed")
    signature=original["signature_hex"]
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("signature")
        Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(signature),canonical(stmt))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("052 external custodian signature invalid") from exc
    received=digest({"statement":stmt,"public_key_hex":pub,"signature_hex":signature})
    if original["receipt_sha"]!=received:
        raise Hold("052 original signed acknowledgment altered")
    return received

def load(path,expected):
    pin(expected)
    try:raw=read_pinned(path,expected,"052 original external archive highwater",150000)
    except (ReadHold,OSError) as exc:raise Hold("052 original external highwater missing or altered") from exc
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("052 original JSON malformed") from exc
    if type(obj)!=dict or canonical(obj)!=raw:raise Hold("052 original not canonical")
    return obj,raw

def qualify(archive051_args,archive051_db,trusted_051_tip,
            external_original,external_original_sha,external_witness_id,
            external_pub,external_pub_sha,ordinal,nonce,expected_052_previous,
            url_a,host_a,url_b,host_b,loopback_test=False):
    if type(archive051_args)!=dict or "loopback_test" in archive051_args:
        raise Hold("052 immutable 051 audit inputs required")
    pin(trusted_051_tip);pin(expected_052_previous)
    public_key(external_pub,external_pub_sha)
    try:
        proof051=qualify051(**dict(archive051_args,loopback_test=loopback_test))
        with Archive051(archive051_db,archive051_args["pub_sha"]) as archive:
            state=archive.audit(trusted_051_tip)
            row=archive.db.execute(
                "SELECT raw FROM records WHERE ordinal=?",(proof051["ordinal"],)).fetchone()
        if state["count"]<1 or row is None or json.loads(row[0])!=proof051:
            raise Hold("052 original 051 receipt not retained in trusted archive")
    except (Hold051,KeyError,TypeError,ValueError,OSError) as exc:
        raise Hold("052 complete 051 history or retained tip invalid: "+str(exc)) from exc
    if (proof051["witness_key_sha"]==external_pub_sha or
        proof051["independent_custody"]!="UNVERIFIED" or proof051["external_finality"]!="HOLD"):
        raise Hold("052 distinct key and historical HOLD required")
    original,raw=load(external_original,external_original_sha)
    expected=statement(ordinal,nonce,expected_052_previous,trusted_051_tip,
        proof051["archive_receipt_sha"],proof051["history050_sha"],
        proof051["catalog_sha"],proof051["historical049_tip"],
        external_witness_id,external_pub_sha,proof051["witness_key_sha"])
    if original.get("statement")!=expected:
        raise Hold("052 signed predecessor, historical source or nonce differs")
    receipt_sha=authenticate(original,external_pub,external_pub_sha)
    if url_a==url_b:raise Hold("052 duplicate original-source URL")
    try:
        a=fetch_pinned(url_a,external_original_sha,[host_a],loopback_test)
        b=fetch_pinned(url_b,external_original_sha,[host_b],loopback_test)
    except ReadHold as exc:
        raise Hold("052 external publication missing, redirected or altered") from exc
    if a!=raw or b!=raw:raise Hold("052 competing external publication bytes")
    return {"domain":DOMAIN,"status":"SIGNED_EXTERNAL_HIGHWATER_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"predecessor":expected_052_previous,
            "archive051_tip":trusted_051_tip,
            "archive051_receipt_sha":proof051["archive_receipt_sha"],
            "historical050_audit_sha":proof051["history050_sha"],
            "catalog_sha":proof051["catalog_sha"],
            "historical049_tip":proof051["historical049_tip"],
            "witness051_key_sha":proof051["witness_key_sha"],
            "external_witness_id":external_witness_id,
            "external_public_hex":external_pub,
            "external_key_sha":external_pub_sha,
            "external_original_sha":external_original_sha,
            "external_receipt_sha":receipt_sha,
            "signature_hex":original["signature_hex"],
            "independent_custody":"UNVERIFIED",
            "external_finality":"HOLD","deployment":"HOLD"}

class Ledger:
    def __init__(self,path,external_pub,external_key_pin):
        self.pub=external_pub;self.pin=external_key_pin
        public_key(external_pub,external_key_pin)
        p=Path(path)
        if p.is_symlink():raise Hold("052 ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS succession(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          predecessor TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM succession ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commitment) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("052 retained succession discontinuity")
            try:proof=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("052 retained original unreadable") from exc
            if (type(proof)!=dict or canonical(proof)!=raw or proof.get("domain")!=DOMAIN or
                proof.get("status")!="SIGNED_EXTERNAL_HIGHWATER_MATCHED" or
                proof.get("ordinal")!=i or proof.get("nonce")!=nonce or
                proof.get("predecessor")!=tip or proof.get("external_key_sha")!=self.pin or
                proof.get("external_public_hex")!=self.pub or
                proof.get("independent_custody")!="UNVERIFIED" or
                proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
                raise Hold("052 retained custodian evidence changed")
            stmt=statement(i,nonce,tip,proof["archive051_tip"],proof["archive051_receipt_sha"],
                proof["historical050_audit_sha"],proof["catalog_sha"],proof["historical049_tip"],
                proof["external_witness_id"],self.pin,proof["witness051_key_sha"])
            receipt=authenticate({"statement":stmt,"public_key_hex":self.pub,
                "signature_hex":proof["signature_hex"],"receipt_sha":proof["external_receipt_sha"]},
                self.pub,self.pin)
            if receipt!=proof["external_receipt_sha"] or hashbytes(raw+tip.encode())!=commitment:
                raise Hold("052 retained signature or original commitment changed")
            tip=commitment
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("052 externally pinned highwater rollback")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if type(proof)!=dict or proof.get("domain")!=DOMAIN or proof.get("status")!="SIGNED_EXTERNAL_HIGHWATER_MATCHED" or proof.get("independent_custody")!="UNVERIFIED" or proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD":
            raise Hold("052 non-promoting proof required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("052 stale or competing successor")
            if self.db.execute("SELECT 1 FROM succession WHERE nonce=?",(proof.get("nonce"),)).fetchone():
                raise Hold("052 one-use challenge replay")
            if proof.get("external_key_sha")!=self.pin or proof.get("external_public_hex")!=self.pub:
                raise Hold("052 substituted custodian anchor")
            stmt=statement(proof["ordinal"],proof["nonce"],state["tip"],
                proof["archive051_tip"],proof["archive051_receipt_sha"],
                proof["historical050_audit_sha"],proof["catalog_sha"],
                proof["historical049_tip"],proof["external_witness_id"],
                self.pin,proof["witness051_key_sha"])
            received=authenticate({"statement":stmt,"public_key_hex":self.pub,
                "signature_hex":proof["signature_hex"],
                "receipt_sha":proof["external_receipt_sha"]},self.pub,self.pin)
            if received!=proof["external_receipt_sha"]:raise Hold("052 altered signed acknowledgment")
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO succession VALUES(?,?,?,?,?)",
                (state["count"]+1,proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"SIGNED_HIGHWATER_CONSUMED","ordinal":state["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
