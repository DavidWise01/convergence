"""CONVERGENCE-060 — second-custodian original and retained 059 reconciliation.

Production path verifies only. Distinct Ed25519 signatures, a claimed domain
and two network URLs do not establish actually independent governance.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned
from monotonic059 import qualify as verify059,Ledger as Ledger059,Hold as Hold059

DOMAIN="convergence.second-custodian-reconciliation/060"
GENESIS=hashbytes(b"CONVERGENCE-060/second-custodian-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass
def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("060 trusted SHA256 pin required")
    return x
def public(pub,sha):
    pin(sha)
    if type(pub)!=str or len(pub)!=64:raise Hold("060 malformed custodian public key")
    try:raw=bytes.fromhex(pub)
    except ValueError as e:raise Hold("060 malformed custodian public key") from e
    if len(raw)!=32 or hashbytes(raw)!=sha:raise Hold("060 substituted custodian key")
    return raw

def statement(ordinal,nonce,previous,proof059_sha,retained059_tip,
              signed059_original_sha,custodian_id,custodian_sha,source059_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("060 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("060 nonce malformed")
    if type(custodian_id)!=str or ID.fullmatch(custodian_id) is None:
        raise Hold("060 custodian ID invalid")
    for x in (previous,proof059_sha,retained059_tip,
              signed059_original_sha,custodian_sha,source059_sha):pin(x)
    if custodian_sha==source059_sha:raise Hold("060 distinct custodian key required")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,"predecessor":previous,
            "proof059_sha":proof059_sha,"retained059_tip":retained059_tip,
            "original059_sha":signed059_original_sha,"custodian_id":custodian_id,
            "custodian_key_sha":custodian_sha,"source059_key_sha":source059_sha,
            "scope":"RECONCILE_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def authenticate(doc,expected,pub,pub_sha):
    key=public(pub,pub_sha)
    if (type(doc)!=dict or set(doc)!={"statement","public_key_hex","signature_hex","receipt_sha"}
        or doc["statement"]!=expected or doc["public_key_hex"]!=pub):
        raise Hold("060 original signed reconciliation substituted")
    sig=doc["signature_hex"]
    try:
        if type(sig)!=str or len(sig)!=128:raise ValueError("signature")
        Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(sig),canonical(expected))
    except (ValueError,InvalidSignature) as e:raise Hold("060 signature rejected") from e
    sha=digest({"statement":expected,"public_key_hex":pub,"signature_hex":sig})
    if doc["receipt_sha"]!=sha:raise Hold("060 signed digest mismatch")
    return sha

def original(path,sha):
    pin(sha)
    try:raw=read_pinned(path,sha,"060 signed original",160000)
    except (ReadHold,OSError) as e:raise Hold("060 signed original unavailable") from e
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise Hold("060 original malformed") from e
    if type(doc)!=dict or canonical(doc)!=raw:raise Hold("060 noncanonical original")
    return doc,raw

def published(raw,sha,url_a,host_a,url_b,host_b,test):
    if url_a==url_b:raise Hold("060 duplicate remote source")
    try:
        a=fetch_pinned(url_a,sha,[host_a],test)
        b=fetch_pinned(url_b,sha,[host_b],test)
    except ReadHold as e:raise Hold("060 original remote readback failed") from e
    if a!=raw or b!=raw:raise Hold("060 conflicting published original")

def qualify(inputs059,archive059_path,trusted059_tip,
            original060_path,original060_sha,custodian_id,
            custodian_public,custodian_pin,ordinal,nonce,previous060,
            url_a,host_a,url_b,host_b,loopback_test=False):
    if type(inputs059)!=dict or "loopback_test" in inputs059:
        raise Hold("060 exact 059 historical inputs required")
    for x in (trusted059_tip,previous060):pin(x)
    public(custodian_public,custodian_pin)
    try:
        proof=verify059(**dict(inputs059,loopback_test=loopback_test))
        with Ledger059(archive059_path,inputs059["witness_pub"],
                       inputs059["witness_pin"],inputs059["authority_pin"]) as db:
            retained=db.audit(trusted059_tip)
            row=db.db.execute("SELECT original FROM receipts WHERE ordinal=?",
                (proof["ordinal"],)).fetchone()
        if retained["count"]<1 or row is None or row[0]!=canonical(proof):
            raise Hold("060 original 059 absent from trusted retained history")
        with Ledger059(archive059_path,inputs059["witness_pub"],
                       inputs059["witness_pin"],inputs059["authority_pin"]) as db:
            if db.audit(trusted059_tip)!=retained:
                raise Hold("060 original retained tip changed on reopen")
    except (Hold059,KeyError,TypeError,ValueError,OSError) as e:
        raise Hold("060 059 full original or trusted highwater invalid: "+str(e)) from e
    if (custodian_pin in {proof["witness_key_sha"],proof["authority_key_sha"]} or
        proof["independent_custody"]!="UNVERIFIED" or proof["external_finality"]!="HOLD"):
        raise Hold("060 independent key roles not satisfied")
    expected=statement(ordinal,nonce,previous060,hashbytes(canonical(proof)),
        trusted059_tip,proof["checkpoint_sha"],custodian_id,
        custodian_pin,proof["witness_key_sha"])
    doc,raw=original(original060_path,original060_sha)
    receipt=authenticate(doc,expected,custodian_public,custodian_pin)
    published(raw,original060_sha,url_a,host_a,url_b,host_b,loopback_test)
    return {"domain":DOMAIN,"status":"SECOND_CUSTODIAN_RECONCILED",
        "ordinal":ordinal,"nonce":nonce,"predecessor":previous060,
        "proof059_sha":expected["proof059_sha"],"retained059_tip":trusted059_tip,
        "original059_sha":proof["checkpoint_sha"],"original060_sha":original060_sha,
        "receipt_sha":receipt,"custodian_id":custodian_id,
        "custodian_key_sha":custodian_pin,"custodian_pub":custodian_public,
        "source059_key_sha":proof["witness_key_sha"],"signature_hex":doc["signature_hex"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}

class Ledger:
    def __init__(self,path,custodian_pub,custodian_pin):
        self.pub=custodian_pub;self.pin=custodian_pin;public(custodian_pub,custodian_pin)
        p=Path(path)
        if p.is_symlink():raise Hold("060 ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
            ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
            previous TEXT NOT NULL,original BLOB NOT NULL,
            commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,original,commitment FROM receipts ORDER BY ordinal").fetchall()
        for n,(ordinal,nonce,previous,raw,commit) in enumerate(rows,1):
            if ordinal!=n or previous!=tip or type(raw)!=bytes:
                raise Hold("060 historical ancestry discontinuity")
            try:proof=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("060 retained original unreadable") from e
            if (type(proof)!=dict or canonical(proof)!=raw or
                proof.get("domain")!=DOMAIN or proof.get("status")!="SECOND_CUSTODIAN_RECONCILED" or
                proof.get("ordinal")!=n or proof.get("nonce")!=nonce or
                proof.get("predecessor")!=tip or proof.get("custodian_pub")!=self.pub or
                proof.get("custodian_key_sha")!=self.pin or
                proof.get("independent_custody")!="UNVERIFIED" or
                proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
                raise Hold("060 retained custodian evidence altered")
            s=statement(n,nonce,tip,proof["proof059_sha"],proof["retained059_tip"],
                proof["original059_sha"],proof["custodian_id"],
                self.pin,proof["source059_key_sha"])
            authenticate({"statement":s,"public_key_hex":self.pub,
                "signature_hex":proof["signature_hex"],"receipt_sha":proof["receipt_sha"]},
                s,self.pub,self.pin)
            if hashbytes(raw+tip.encode())!=commit:raise Hold("060 retained commitment changed")
            tip=commit
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("060 trusted highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if (type(proof)!=dict or proof.get("domain")!=DOMAIN or
            proof.get("status")!="SECOND_CUSTODIAN_RECONCILED" or
            proof.get("external_finality")!="HOLD" or
            proof.get("independent_custody")!="UNVERIFIED" or proof.get("deployment")!="HOLD"):
            raise Hold("060 nonpromoting verified original required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("060 stale or competing predecessor")
            if (proof.get("custodian_pub")!=self.pub or
                proof.get("custodian_key_sha")!=self.pin):
                raise Hold("060 substituted trusted custodian")
            s=statement(proof["ordinal"],proof["nonce"],state["tip"],
                proof["proof059_sha"],proof["retained059_tip"],proof["original059_sha"],
                proof["custodian_id"],self.pin,proof["source059_key_sha"])
            authenticate({"statement":s,"public_key_hex":self.pub,
                "signature_hex":proof["signature_hex"],"receipt_sha":proof["receipt_sha"]},
                s,self.pub,self.pin)
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (state["count"]+1,proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"SECOND_CUSTODIAN_RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
