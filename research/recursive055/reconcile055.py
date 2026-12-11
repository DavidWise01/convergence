"""CONVERGENCE-055 — interrupted original-receipt recovery and highwater reconciliation.

Read-only upstream 054 verification, original signed recovery byte readback,
and one-use signed reconciliation. Production verifier has no signing keys.
A simulated hard exit and distinct local signers do NOT constitute independent
external custody or full machine power-loss durability.
"""
import json,sqlite3,re
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,digest,hashbytes
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned
from restart054 import qualify as qualify054,Ledger as Ledger054,Hold as Hold054

DOMAIN="convergence.interruption-reconciliation/055"
GENESIS=hashbytes(b"CONVERGENCE-055/original-interruption-genesis")
SHA=re.compile(r"[0-9a-f]{64}\Z")
NAME=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(value):
    if type(value)!=str or SHA.fullmatch(value) is None:
        raise Hold("055 externally supplied exact SHA256 pin required")
    return value

def identity(value):
    if type(value)!=str or NAME.fullmatch(value) is None:
        raise Hold("055 reconciliation witness identity invalid")
    return value

def key(public_hex,key_sha):
    pin(key_sha)
    if type(public_hex)!=str or len(public_hex)!=64:
        raise Hold("055 reconciliation witness key malformed")
    try:raw=bytes.fromhex(public_hex)
    except ValueError as exc:raise Hold("055 reconciliation witness key malformed") from exc
    if len(raw)!=32 or hashbytes(raw)!=key_sha:
        raise Hold("055 substituted independent witness key pin")
    return raw

def statement(ordinal,nonce,previous055,original054_sha,proof054_sha,
              retained054_tip,recovery054_key_sha,reconciliation_key_sha,
              reconciliation_id):
    if type(ordinal)!=int or ordinal<1:raise Hold("055 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("055 invalid challenge")
    for x in (previous055,original054_sha,proof054_sha,retained054_tip,
              recovery054_key_sha,reconciliation_key_sha):pin(x)
    identity(reconciliation_id)
    if recovery054_key_sha==reconciliation_key_sha:
        raise Hold("055 reconciliation must use separately pinned witness")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
            "predecessor":previous055,"original054_sha":original054_sha,
            "proof054_sha":proof054_sha,"retained054_tip":retained054_tip,
            "recovery054_key_sha":recovery054_key_sha,
            "reconciliation_key_sha":reconciliation_key_sha,
            "reconciliation_witness_id":reconciliation_id,
            "scope":"RECOVERY_READBACK_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def authenticate(record,expected,public_hex,key_sha):
    raw=key(public_hex,key_sha)
    if type(record)!=dict or set(record)!={"statement","public_key_hex","signature_hex","receipt_sha"}:
        raise Hold("055 original signed reconciliation schema invalid")
    if record["statement"]!=expected or record["public_key_hex"]!=public_hex:
        raise Hold("055 original signed recovery source or predecessor changed")
    sig=record["signature_hex"]
    try:
        if type(sig)!=str or len(sig)!=128:raise ValueError("signature length")
        Ed25519PublicKey.from_public_bytes(raw).verify(bytes.fromhex(sig),canonical(expected))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("055 reconciliation signature invalid") from exc
    sha=digest({"statement":expected,"public_key_hex":public_hex,"signature_hex":sig})
    if record["receipt_sha"]!=sha:raise Hold("055 signed reconciliation digest changed")
    return sha

def original(path,sha,label):
    pin(sha)
    try:raw=read_pinned(path,sha,"055 "+label,160000)
    except (ReadHold,OSError) as exc:
        raise Hold("055 original "+label+" missing or modified") from exc
    try:record=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("055 "+label+" invalid JSON") from exc
    if type(record)!=dict or canonical(record)!=raw:
        raise Hold("055 original "+label+" not canonical")
    return record,raw

def readback(raw,sha,url_a,host_a,url_b,host_b,loopback_test):
    if url_a==url_b:raise Hold("055 duplicate publication source")
    try:
        a=fetch_pinned(url_a,sha,[host_a],loopback_test)
        b=fetch_pinned(url_b,sha,[host_b],loopback_test)
    except ReadHold as exc:raise Hold("055 published original missing or changed") from exc
    if a!=raw or b!=raw:raise Hold("055 conflicting original publication bytes")

def qualify(inputs054,archive054_path,trusted_054_tip,
            original054_path,original054_sha,
            reconciliation_path,reconciliation_sha,
            witness_id,witness_public,witness_pin,
            ordinal,nonce,expected_previous055,
            url_a,host_a,url_b,host_b,loopback_test=False):
    if type(inputs054)!=dict or "loopback_test" in inputs054:
        raise Hold("055 immutable 054 inputs required")
    for x in (trusted_054_tip,expected_previous055):pin(x)
    key(witness_public,witness_pin)
    try:
        proof054=qualify054(**dict(inputs054,loopback_test=loopback_test))
        with Ledger054(archive054_path,inputs054["recovery_pub"],
                       inputs054["recovery_pin"],inputs054["issuer_pin"],
                       inputs054["inputs053"]["admin_pin"]) as ledger:
            ledger.audit(trusted_054_tip)
            row=ledger.db.execute(
                "SELECT raw FROM receipts WHERE ordinal=?",(proof054["ordinal"],)).fetchone()
        if row is None or row[0]!=canonical(proof054):
            raise Hold("055 original 054 proof absent from retained archive")
        # Reopen the SQLite file as a new connection and read back the
        # operator-pinned historical tip after the original writer closed.
        with Ledger054(archive054_path,inputs054["recovery_pub"],
                       inputs054["recovery_pin"],inputs054["issuer_pin"],
                       inputs054["inputs053"]["admin_pin"]) as ledger:
            ledger.audit(trusted_054_tip)
    except (Hold054,KeyError,TypeError,ValueError,OSError) as exc:
        raise Hold("055 complete 054 history/restart highwater failed: "+str(exc)) from exc
    doc054,raw054=original(original054_path,original054_sha,"054 recovery")
    if (original054_sha!=inputs054["recovery_sha"] or
        original054_path!=inputs054["recovery_path"] or
        doc054.get("signature_hex")!=proof054["signature_hex"]):
        raise Hold("055 original 054 recovery substituted")
    if witness_pin==proof054["recovery_key_sha"] or witness_pin==proof054["issuer_key_sha"]:
        raise Hold("055 reconciliation witness is not key-distinct")
    proofsha=hashbytes(canonical(proof054))
    expected=statement(ordinal,nonce,expected_previous055,original054_sha,
        proofsha,trusted_054_tip,proof054["recovery_key_sha"],witness_pin,witness_id)
    doc,raw=original(reconciliation_path,reconciliation_sha,"signed reconciliation")
    signature_sha=authenticate(doc,expected,witness_public,witness_pin)
    readback(raw,reconciliation_sha,url_a,host_a,url_b,host_b,loopback_test)
    return {"domain":DOMAIN,"status":"SIGNED_INTERRUPTION_RECOVERY_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"predecessor":expected_previous055,
            "original054_sha":original054_sha,"proof054_sha":proofsha,
            "retained054_tip":trusted_054_tip,
            "recovery054_key_sha":proof054["recovery_key_sha"],
            "reconciliation_key_sha":witness_pin,
            "reconciliation_witness_id":witness_id,
            "reconciliation_public_key":witness_public,
            "reconciliation_original_sha":reconciliation_sha,
            "reconciliation_receipt_sha":signature_sha,
            "signature_hex":doc["signature_hex"],
            "independent_custody":"UNVERIFIED",
            "external_finality":"HOLD","deployment":"HOLD"}

class Ledger:
    def __init__(self,path,witness_public,witness_pin):
        self.public=witness_public;self.pin=witness_pin
        key(witness_public,witness_pin)
        p=Path(path)
        if p.is_symlink():raise Hold("055 ledger symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS reconciliations(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          predecessor TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM reconciliations ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commitment) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("055 retained predecessor discontinuity")
            try:p=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("055 retained original unreadable") from exc
            if (type(p)!=dict or canonical(p)!=raw or
                p.get("domain")!=DOMAIN or p.get("status")!="SIGNED_INTERRUPTION_RECOVERY_MATCHED" or
                p.get("ordinal")!=i or p.get("nonce")!=nonce or
                p.get("predecessor")!=tip or
                p.get("reconciliation_key_sha")!=self.pin or
                p.get("reconciliation_public_key")!=self.public or
                p.get("independent_custody")!="UNVERIFIED" or
                p.get("external_finality")!="HOLD" or p.get("deployment")!="HOLD"):
                raise Hold("055 retained identity or original changed")
            s=statement(i,nonce,tip,p["original054_sha"],p["proof054_sha"],
                p["retained054_tip"],p["recovery054_key_sha"],self.pin,
                p["reconciliation_witness_id"])
            sha=authenticate({"statement":s,"public_key_hex":self.public,
                "signature_hex":p["signature_hex"],
                "receipt_sha":p["reconciliation_receipt_sha"]},s,self.public,self.pin)
            if sha!=p["reconciliation_receipt_sha"] or hashbytes(raw+tip.encode())!=commitment:
                raise Hold("055 retained original commitment changed")
            tip=commitment
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("055 externally pinned highwater rollback")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if (type(proof)!=dict or proof.get("domain")!=DOMAIN or
            proof.get("status")!="SIGNED_INTERRUPTION_RECOVERY_MATCHED" or
            proof.get("independent_custody")!="UNVERIFIED" or
            proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
            raise Hold("055 signed non-promoting original required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("055 competing or stale predecessor")
            if self.db.execute("SELECT 1 FROM reconciliations WHERE nonce=?",(proof.get("nonce"),)).fetchone():
                raise Hold("055 consumed one-use challenge replay")
            if proof.get("reconciliation_key_sha")!=self.pin or proof.get("reconciliation_public_key")!=self.public:
                raise Hold("055 substituted trusted reconciliation witness")
            s=statement(proof["ordinal"],proof["nonce"],state["tip"],
                proof["original054_sha"],proof["proof054_sha"],proof["retained054_tip"],
                proof["recovery054_key_sha"],self.pin,proof["reconciliation_witness_id"])
            sha=authenticate({"statement":s,"public_key_hex":self.public,
                "signature_hex":proof["signature_hex"],
                "receipt_sha":proof["reconciliation_receipt_sha"]},s,self.public,self.pin)
            if sha!=proof["reconciliation_receipt_sha"]:
                raise Hold("055 incompatible signature digest")
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO reconciliations VALUES(?,?,?,?,?)",
                (state["count"]+1,proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"INTERRUPTED_RECOVERY_RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
