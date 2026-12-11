"""CONVERGENCE-048: out-of-band pinned provenance and highwater consumption.

No key issuance, no network enrollment, no autonomous promotion.
Cryptographic validity is distinct from independent administrative control.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from crossadmin047 import qualify as qualify047,Hold as Hold047
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned

DOMAIN="convergence.out-of-band-provenance/048"
GENESIS=hashbytes(b"CONVERGENCE-048/original-custody-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("048 exact SHA256 pin required")
    return x

def load(path,expected,label):
    pin(expected)
    try:raw=read_pinned(path,expected,label,150000)
    except (ReadHold,OSError) as exc:raise Hold("048 "+label+" unavailable or changed") from exc
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("048 invalid "+label+" JSON") from exc
    if type(doc)!=dict or canonical(doc)!=raw:
        raise Hold("048 noncanonical "+label)
    return doc,raw

def provenance_statement(admission_sha,source_enrollment_sha,high_enrollment_sha,
                         source_admin_sha,high_admin_sha,highwater_predecessor,
                         expected_local_tip,nonce,provenance_pub_sha):
    for x in (admission_sha,source_enrollment_sha,high_enrollment_sha,
              source_admin_sha,high_admin_sha,highwater_predecessor,
              expected_local_tip,provenance_pub_sha):pin(x)
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("048 malformed one-use challenge")
    if len({source_admin_sha,high_admin_sha,provenance_pub_sha})!=3:
        raise Hold("048 provenance trust anchor not key-distinct")
    return {"domain":DOMAIN,"nonce":nonce,
            "admission_sha":admission_sha,
            "source_enrollment_sha":source_enrollment_sha,
            "high_enrollment_sha":high_enrollment_sha,
            "source_admin_key_sha":source_admin_sha,
            "high_admin_key_sha":high_admin_sha,
            "highwater_predecessor":highwater_predecessor,
            "local_predecessor":expected_local_tip,
            "provenance_key_sha":provenance_pub_sha,
            "permission":"OBSERVATION_ONLY","execute":False,
            "external_finality":"HOLD"}

def verify_provenance(record,pinned_pub_hex,pinned_pub_sha):
    pin(pinned_pub_sha)
    if type(pinned_pub_hex)!=str or len(pinned_pub_hex)!=64:
        raise Hold("048 invalid provenance key")
    try:raw=bytes.fromhex(pinned_pub_hex)
    except ValueError as exc:raise Hold("048 invalid provenance key") from exc
    if hashbytes(raw)!=pinned_pub_sha:raise Hold("048 provenance trust anchor substituted")
    if type(record)!=dict or set(record)!={"statement","public_key_hex","signature_hex","receipt_sha"}:
        raise Hold("048 signed provenance schema invalid")
    stmt=record["statement"]
    if type(stmt)!=dict or set(stmt)!={
        "domain","nonce","admission_sha","source_enrollment_sha","high_enrollment_sha",
        "source_admin_key_sha","high_admin_key_sha","highwater_predecessor",
        "local_predecessor","provenance_key_sha","permission","execute","external_finality"}:
        raise Hold("048 provenance statement schema invalid")
    expected=provenance_statement(stmt["admission_sha"],stmt["source_enrollment_sha"],
        stmt["high_enrollment_sha"],stmt["source_admin_key_sha"],
        stmt["high_admin_key_sha"],stmt["highwater_predecessor"],
        stmt["local_predecessor"],stmt["nonce"],pinned_pub_sha)
    if stmt!=expected or record["public_key_hex"]!=pinned_pub_hex or stmt["permission"]!="OBSERVATION_ONLY" or stmt["execute"] is not False or stmt["external_finality"]!="HOLD":
        raise Hold("048 provenance scope or signer substituted")
    signature=record["signature_hex"]
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("signature")
        Ed25519PublicKey.from_public_bytes(raw).verify(bytes.fromhex(signature),canonical(stmt))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("048 provenance signature invalid") from exc
    receipt_sha=digest({"statement":stmt,"public_key_hex":pinned_pub_hex,
                        "signature_hex":signature})
    if record["receipt_sha"]!=receipt_sha:raise Hold("048 provenance receipt commitment invalid")
    return expected

def verify(source_path,source_sha,source_admin_pub,source_admin_sha,source_witness_pub,
           high_path,high_sha,high_admin_pub,high_admin_sha,high_witness_pub,
           highwater_proof,highwater_predecessor,
           admission_path,admission_sha,
           provenance_path,provenance_sha,provenance_pub,provenance_pub_sha,
           expected_local_tip,nonce,url_a,host_a,url_b,host_b,loopback_test=False):
    pin(expected_local_tip)
    try:actual=qualify047(source_path,source_sha,source_admin_pub,source_admin_sha,
                          source_witness_pub,high_path,high_sha,high_admin_pub,
                          high_admin_sha,high_witness_pub,highwater_proof,
                          highwater_predecessor)
    except (Hold047,KeyError,TypeError) as exc:
        raise Hold("048 original administrator or highwater evidence rejected") from exc
    admission,raw=load(admission_path,admission_sha,"047 admission")
    if admission!=actual:
        raise Hold("048 original 047 admission substitution")
    provenance,_=load(provenance_path,provenance_sha,"signed provenance")
    stmt=verify_provenance(provenance,provenance_pub,provenance_pub_sha)
    expected=provenance_statement(admission_sha,source_sha,high_sha,
        source_admin_sha,high_admin_sha,highwater_predecessor,
        expected_local_tip,nonce,provenance_pub_sha)
    if stmt!=expected:raise Hold("048 provenance predecessor or source mismatch")
    if url_a==url_b:raise Hold("048 duplicate remote admission source")
    try:
        a=fetch_pinned(url_a,admission_sha,[host_a],loopback_test)
        b=fetch_pinned(url_b,admission_sha,[host_b],loopback_test)
    except ReadHold as exc:
        raise Hold("048 remote admission readback unavailable") from exc
    if a!=raw or b!=raw:raise Hold("048 competing remote admission bytes")
    body={"domain":DOMAIN,"status":"PINNED_PROVENANCE_AND_ADMISSION_MATCHED",
          "nonce":nonce,"predecessor":expected_local_tip,
          "admission_sha":admission_sha,"provenance_sha":provenance_sha,
          "provenance_public_key":provenance_pub,
          "provenance_public_key_sha":provenance_pub_sha,
          "source_admin_key_sha":source_admin_sha,
          "high_admin_key_sha":high_admin_sha,
          "source_enrollment_sha":source_sha,
          "high_enrollment_sha":high_sha,
          "highwater_predecessor":highwater_predecessor,
          "signed_highwater_sha":actual["signed_highwater_sha"],
          "witness_nonce":actual["nonce"],"witness_ordinal":actual["ordinal"],
          "remote_urls":[url_a,url_b],"administrative_independence":"UNVERIFIED",
          "external_finality":"HOLD","deployment":"HOLD"}
    return {**body,"receipt_sha":digest(body)}

class Archive:
    def __init__(self,path,expected_provenance_pub_sha,source_admin_sha,high_admin_sha):
        self.provenance_pin=pin(expected_provenance_pub_sha)
        self.source_pin=pin(source_admin_sha)
        self.high_pin=pin(high_admin_sha)
        if len({self.provenance_pin,self.source_pin,self.high_pin})!=3:
            raise Hold("048 administrative trust pins not distinct")
        p=Path(path)
        if p.is_symlink():raise Hold("048 archive symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS succession(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          predecessor TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM succession ORDER BY ordinal").fetchall()
        for ordinal,(position,nonce,previous,raw,commitment) in enumerate(rows,1):
            if position!=ordinal or previous!=tip or type(raw)!=bytes:
                raise Hold("048 original custody predecessor discontinuity")
            try:body=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("048 original custody unreadable") from exc
            if (type(body)!=dict or canonical(body)!=raw or
                body.get("domain")!=DOMAIN or body.get("status")!="PINNED_PROVENANCE_AND_ADMISSION_MATCHED" or
                body.get("nonce")!=nonce or body.get("predecessor")!=tip or
                body.get("receipt_sha")!=digest({k:v for k,v in body.items() if k!="receipt_sha"}) or
                body.get("provenance_public_key_sha")!=self.provenance_pin or
                body.get("source_admin_key_sha")!=self.source_pin or
                body.get("high_admin_key_sha")!=self.high_pin or
                body.get("administrative_independence")!="UNVERIFIED" or
                body.get("external_finality")!="HOLD" or body.get("deployment")!="HOLD" or
                hashbytes(raw+tip.encode())!=commitment):
                raise Hold("048 retained admission bytes or provenance changed")
            for field in ("admission_sha","provenance_sha","highwater_predecessor",
                          "signed_highwater_sha","source_enrollment_sha","high_enrollment_sha"):
                pin(body.get(field))
            tip=commitment
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("048 trusted retained highwater rollback")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def append(self,proof,expected_tip):
        pin(expected_tip)
        if (type(proof)!=dict or proof.get("domain")!=DOMAIN or
            proof.get("status")!="PINNED_PROVENANCE_AND_ADMISSION_MATCHED" or
            proof.get("receipt_sha")!=digest({k:v for k,v in proof.items() if k!="receipt_sha"}) or
            proof.get("administrative_independence")!="UNVERIFIED" or
            proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
            raise Hold("048 original verified provenance required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current=self.audit(expected_tip)
            if proof.get("predecessor")!=current["tip"]:
                raise Hold("048 stale or competing provenance predecessor")
            if self.db.execute("SELECT 1 FROM succession WHERE nonce=?",(proof["nonce"],)).fetchone():
                raise Hold("048 one-use provenance challenge replay")
            if (proof.get("provenance_public_key_sha")!=self.provenance_pin or
                proof.get("source_admin_key_sha")!=self.source_pin or
                proof.get("high_admin_key_sha")!=self.high_pin):
                raise Hold("048 substituted external trust anchors")
            raw=canonical(proof);commit=hashbytes(raw+current["tip"].encode())
            self.db.execute("INSERT INTO succession VALUES(?,?,?,?,?)",(
                current["count"]+1,proof["nonce"],current["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"PROVENANCE_CONSUMED","ordinal":current["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
