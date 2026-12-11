"""CONVERGENCE-051: signed independent-archive witness verification.

No signing capability here. The operator supplies externally pinned keys,
historical 050 source inputs, signed original and exact remote publications.
Separate signing keys do not by themselves establish independent custody.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from history050 import audit_full,Hold as Hold050
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned

DOMAIN="convergence.signed-historical-archive/051"
GENESIS=hashbytes(b"CONVERGENCE-051/archive-witness-genesis-v1")
SHA=re.compile(r"[0-9a-f]{64}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or SHA.fullmatch(x) is None:raise Hold("051 malformed SHA256 pin")
    return x
def ident(x):
    if type(x)!=str or IDENT.fullmatch(x) is None:raise Hold("051 invalid witness identity")
    return x

def statement(audit_sha,catalog_sha,historical_tip,archive_previous,
              witness_id,witness_key_sha,nonce,ordinal):
    for x in (audit_sha,catalog_sha,historical_tip,archive_previous,witness_key_sha):pin(x)
    ident(witness_id)
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("051 invalid one-use nonce")
    if type(ordinal)!=int or ordinal<1:raise Hold("051 invalid ordinal")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
            "audit050_sha":audit_sha,"catalog_sha":catalog_sha,
            "historical049_tip":historical_tip,"archive_predecessor":archive_previous,
            "archive_witness_id":witness_id,"archive_witness_key_sha":witness_key_sha,
            "permission":"ARCHIVE_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def key_bytes(public_hex,pub_sha):
    pin(pub_sha)
    if type(public_hex)!=str or len(public_hex)!=64:raise Hold("051 witness key malformed")
    try:raw=bytes.fromhex(public_hex)
    except ValueError as exc:raise Hold("051 witness key malformed") from exc
    if len(raw)!=32 or hashbytes(raw)!=pub_sha:
        raise Hold("051 witness trust-anchor substitution")
    return raw

def signed_original(obj,public_hex,public_pin):
    pub=key_bytes(public_hex,public_pin)
    if type(obj)!=dict or set(obj)!={"statement","public_key_hex","signature_hex","receipt_sha"}:
        raise Hold("051 original signed archive schema invalid")
    s=obj["statement"]
    if type(s)!=dict or set(s)!={"domain","ordinal","nonce","audit050_sha",
        "catalog_sha","historical049_tip","archive_predecessor",
        "archive_witness_id","archive_witness_key_sha","permission",
        "execute","independent_custody","external_finality"}:
        raise Hold("051 archive signature statement malformed")
    expected=statement(s["audit050_sha"],s["catalog_sha"],s["historical049_tip"],
        s["archive_predecessor"],s["archive_witness_id"],public_pin,s["nonce"],s["ordinal"])
    if (s!=expected or obj["public_key_hex"]!=public_hex or
        s["permission"]!="ARCHIVE_ONLY" or s["execute"] is not False or
        s["independent_custody"]!="UNVERIFIED" or s["external_finality"]!="HOLD"):
        raise Hold("051 unauthorized or substituted archive statement")
    signature=obj["signature_hex"]
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("signature format")
        Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(signature),canonical(s))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("051 archive witness signature invalid") from exc
    receipt_sha=digest({"statement":s,"public_key_hex":public_hex,"signature_hex":signature})
    if obj["receipt_sha"]!=receipt_sha:raise Hold("051 original archive receipt changed")
    return receipt_sha

def read(path,expected):
    pin(expected)
    try:raw=read_pinned(path,expected,"051 original signed archive",150000)
    except (ReadHold,OSError) as exc:raise Hold("051 original archive unavailable") from exc
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("051 original archive JSON unreadable") from exc
    if type(obj)!=dict or canonical(obj)!=raw:raise Hold("051 noncanonical archive")
    return obj,raw

def qualify(history_args,original_path,original_sha,expected_archive_tip,
            witness_id,public_hex,pub_sha,ordinal,nonce,
            url_a,host_a,url_b,host_b,loopback_test=False):
    if type(history_args)!=dict or "loopback_test" in history_args:
        raise Hold("051 immutable history inputs required")
    pin(expected_archive_tip)
    try:
        history=audit_full(**dict(history_args,loopback_test=loopback_test))
    except (Hold050,KeyError,TypeError,ValueError) as exc:
        raise Hold("051 complete 050 historical originals failed: "+str(exc)) from exc
    if (history.get("status")!="ALL_PINNED_ORIGINALS_REVERIFIED" or
        history.get("external_finality")!="HOLD" or
        history.get("administrative_independence")!="UNVERIFIED"):
        raise Hold("051 historical auditor unsupported finality")
    original,raw=read(original_path,original_sha)
    expected=statement(history["audit_sha"],history["catalog_sha"],history["tip"],
                       expected_archive_tip,witness_id,pub_sha,nonce,ordinal)
    if original.get("statement")!=expected:
        raise Hold("051 signed witness binds competing history or predecessor")
    receipt_sha=signed_original(original,public_hex,pub_sha)
    if url_a==url_b:raise Hold("051 duplicate publication URL")
    try:
        a=fetch_pinned(url_a,original_sha,[host_a],loopback_test)
        b=fetch_pinned(url_b,original_sha,[host_b],loopback_test)
    except ReadHold as exc:raise Hold("051 original archive publication unavailable") from exc
    if a!=raw or b!=raw:
        raise Hold("051 competing published archive bytes")
    return {"domain":DOMAIN,"status":"HISTORICAL_ARCHIVE_SIGNATURE_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"archive_predecessor":expected_archive_tip,
            "history050_sha":history["audit_sha"],"catalog_sha":history["catalog_sha"],
            "historical049_tip":history["tip"],"original_archive_sha":original_sha,
            "archive_receipt_sha":receipt_sha,
            "witness_id":witness_id,"witness_public_hex":public_hex,
            "witness_key_sha":pub_sha,"signature_hex":original["signature_hex"],
            "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}

class Archive:
    def __init__(self,path,trusted_witness_key_pin):
        self.witness_pin=pin(trusted_witness_key_pin)
        p=Path(path)
        if p.is_symlink():raise Hold("051 archive ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS records(
             ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
             previous TEXT NOT NULL,raw BLOB NOT NULL,commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    def audit(self,trusted_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,raw,commitment FROM records ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commitment) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("051 retained archive ancestry lost")
            try:proof=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("051 retained archive unreadable") from exc
            if type(proof)!=dict or canonical(proof)!=raw or proof.get("domain")!=DOMAIN or proof.get("status")!="HISTORICAL_ARCHIVE_SIGNATURE_MATCHED" or proof.get("ordinal")!=i or proof.get("nonce")!=nonce or proof.get("archive_predecessor")!=tip or proof.get("witness_key_sha")!=self.witness_pin or proof.get("independent_custody")!="UNVERIFIED" or proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD":
                raise Hold("051 retained archive altered")
            s=statement(proof["history050_sha"],proof["catalog_sha"],proof["historical049_tip"],
                tip,proof["witness_id"],self.witness_pin,nonce,i)
            signed={"statement":s,"public_key_hex":proof["witness_public_hex"],
                    "signature_hex":proof["signature_hex"],
                    "receipt_sha":proof["archive_receipt_sha"]}
            signed_original(signed,proof["witness_public_hex"],self.witness_pin)
            if hashbytes(raw+tip.encode())!=commitment:
                raise Hold("051 retained archive commitment changed")
            tip=commitment
        if trusted_tip is not None and pin(trusted_tip)!=tip:
            raise Hold("051 independently retained highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,proof,trusted_tip):
        pin(trusted_tip)
        if type(proof)!=dict or proof.get("domain")!=DOMAIN or proof.get("status")!="HISTORICAL_ARCHIVE_SIGNATURE_MATCHED" or proof.get("external_finality")!="HOLD" or proof.get("independent_custody")!="UNVERIFIED" or proof.get("deployment")!="HOLD":
            raise Hold("051 non-promoting verified archive evidence required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current=self.audit(trusted_tip)
            if proof.get("ordinal")!=current["count"]+1 or proof.get("archive_predecessor")!=current["tip"]:
                raise Hold("051 stale or conflicting archive predecessor")
            if self.db.execute("SELECT 1 FROM records WHERE nonce=?",(proof.get("nonce"),)).fetchone():
                raise Hold("051 reused archive witness nonce")
            s=statement(proof["history050_sha"],proof["catalog_sha"],proof["historical049_tip"],
                current["tip"],proof["witness_id"],self.witness_pin,
                proof["nonce"],proof["ordinal"])
            original=signed_original({"statement":s,"public_key_hex":proof["witness_public_hex"],
                "signature_hex":proof["signature_hex"],
                "receipt_sha":proof["archive_receipt_sha"]},
                proof["witness_public_hex"],self.witness_pin)
            if original!=proof["archive_receipt_sha"]:raise Hold("051 archive receipt mismatch")
            raw=canonical(proof);commitment=hashbytes(raw+current["tip"].encode())
            self.db.execute("INSERT INTO records VALUES(?,?,?,?,?)",
                (current["count"]+1,proof["nonce"],current["tip"],raw,commitment))
            self.db.execute("COMMIT")
            return {"status":"HISTORICAL_WITNESS_RETAINED","ordinal":current["count"]+1,
                    "tip":commitment,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
