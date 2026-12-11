"""CONVERGENCE-046: separately pinned witness-highwater succession.

Verification-only. Private signing keys never enter production module.
Remote matching bytes and separate key labels do not prove independent custody.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from remote039 import fetch_pinned
from enrollment037 import read_pinned,Hold as ReadHold

DOMAIN="convergence.witness-highwater-succession/046"
GENESIS=hashbytes(b"CONVERGENCE-046/external-highwater-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
class Hold(ValueError):pass

def pin(value):
    if type(value)!=str or HEX.fullmatch(value) is None:raise Hold("046 invalid pinned SHA256")
    return value

def key(public_hex,public_fingerprint):
    pin(public_fingerprint)
    if type(public_hex)!=str or len(public_hex)!=64:
        raise Hold("046 witness public key malformed")
    try:raw=bytes.fromhex(public_hex)
    except ValueError as exc:raise Hold("046 witness public key malformed") from exc
    if len(raw)!=32 or hashbytes(raw)!=public_fingerprint:
        raise Hold("046 independently pinned witness identity mismatch")
    return raw

def statement(ordinal,nonce,predecessor,receipt_sha,comparison_sha,
              enrollment_sha,source_witness,highwater_witness,public_fingerprint):
    if type(ordinal)!=int or ordinal<1:raise Hold("046 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("046 invalid nonce")
    for value in (predecessor,receipt_sha,comparison_sha,enrollment_sha,public_fingerprint):
        pin(value)
    for value in (source_witness,highwater_witness):
        if type(value)!=str or IDENT.fullmatch(value) is None:
            raise Hold("046 invalid witness identity")
    if source_witness==highwater_witness:
        raise Hold("046 source and highwater signers not separately enrolled")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
            "predecessor":predecessor,"source_receipt_sha":receipt_sha,
            "comparison_sha":comparison_sha,"source_enrollment_sha":enrollment_sha,
            "source_witness_id":source_witness,
            "highwater_witness_id":highwater_witness,
            "highwater_key_sha":public_fingerprint,
            "permission":"RETAIN_ONLY","execute":False,"external_finality":"HOLD"}

def signed_receipt(statement_doc,public_hex,signature_hex,public_fingerprint):
    raw=key(public_hex,public_fingerprint)
    if type(statement_doc)!=dict or statement_doc.get("domain")!=DOMAIN or set(statement_doc)!={
        "domain","ordinal","nonce","predecessor","source_receipt_sha","comparison_sha",
        "source_enrollment_sha","source_witness_id","highwater_witness_id",
        "highwater_key_sha","permission","execute","external_finality"}:
        raise Hold("046 signed statement schema mismatch")
    expected=statement(statement_doc["ordinal"],statement_doc["nonce"],
        statement_doc["predecessor"],statement_doc["source_receipt_sha"],
        statement_doc["comparison_sha"],statement_doc["source_enrollment_sha"],
        statement_doc["source_witness_id"],statement_doc["highwater_witness_id"],
        public_fingerprint)
    if statement_doc!=expected or statement_doc["permission"]!="RETAIN_ONLY" or statement_doc["execute"] is not False or statement_doc["external_finality"]!="HOLD":
        raise Hold("046 unauthorized or substituted statement")
    try:
        if type(signature_hex)!=str or len(signature_hex)!=128:
            raise ValueError("invalid signature")
        signature=bytes.fromhex(signature_hex)
        Ed25519PublicKey.from_public_bytes(raw).verify(signature,canonical(statement_doc))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("046 independent highwater signature invalid") from exc
    return {"statement":statement_doc,"public_key_hex":public_hex,"signature_hex":signature_hex,
            "receipt_sha":digest({"statement":statement_doc,"public_key_hex":public_hex,
                                  "signature_hex":signature_hex})}

def load_original(path,sha):
    pin(sha)
    try:raw=read_pinned(path,sha,"046 signed highwater",1_000_000)
    except (ReadHold,OSError) as exc:raise Hold("046 original highwater unavailable or changed") from exc
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("046 highwater malformed JSON") from exc
    if type(obj)!=dict or canonical(obj)!=raw:
        raise Hold("046 highwater not canonical")
    return obj,raw

def verify_remote(original_path,original_sha,url_a,host_a,url_b,host_b,loopback_test=False):
    if url_a==url_b:raise Hold("046 duplicate remote URL")
    record,raw=load_original(original_path,original_sha)
    try:
        a=fetch_pinned(url_a,original_sha,[host_a],loopback_test)
        b=fetch_pinned(url_b,original_sha,[host_b],loopback_test)
    except ReadHold as exc:raise Hold("046 remote witness publication unavailable or changed") from exc
    if raw!=a or raw!=b:
        raise Hold("046 remote witness bytes disagree with original")
    return record

def qualify(source_evidence,ordinal,nonce,predecessor,original_path,original_sha,
            trusted_witness_id,trusted_pubhex,trusted_pubpin,
            url_a,host_a,url_b,host_b,loopback_test=False):
    if type(source_evidence)!=dict or source_evidence.get("domain")!="convergence.external-checkpoint-consumption/045" or source_evidence.get("status")!="EXACT_SIGNED_REMOTE_CHECKPOINT_MATCHED" or source_evidence.get("independent_finality")!="HOLD" or source_evidence.get("deployment")!="HOLD":
        raise Hold("046 original 045 verification absent")
    for field in ("signed_sha","comparison_sha","enrollment_sha"):
        pin(source_evidence.get(field))
    # Validate the trusted witness enrollment independently before comparing
    # the statement, so a substituted key pin has an exact HOLD cause.
    key(trusted_pubhex,trusted_pubpin)
    original=verify_remote(original_path,original_sha,url_a,host_a,url_b,host_b,loopback_test)
    if type(original)!=dict or set(original)!={"statement","public_key_hex","signature_hex","receipt_sha"}:
        raise Hold("046 signed witness receipt required")
    stmt=statement(ordinal,nonce,predecessor,source_evidence["signed_sha"],
        source_evidence["comparison_sha"],source_evidence["enrollment_sha"],
        source_evidence["witness_id"],trusted_witness_id,trusted_pubpin)
    if original["statement"]!=stmt:
        raise Hold("046 signed highwater has wrong source or predecessor")
    if original["public_key_hex"]!=trusted_pubhex:
        raise Hold("046 substituted witness key")
    checked=signed_receipt(stmt,trusted_pubhex,original["signature_hex"],trusted_pubpin)
    if original!=checked:
        raise Hold("046 original signed receipt commitment changed")
    return {"status":"SIGNED_REMOTE_HIGHWATER_MATCHED","domain":DOMAIN,
            "ordinal":ordinal,"nonce":nonce,"predecessor":predecessor,
            "original_sha":original_sha,"signed_receipt_sha":checked["receipt_sha"],
            "source_receipt_sha":source_evidence["signed_sha"],
            "comparison_sha":source_evidence["comparison_sha"],
            "highwater_witness_id":trusted_witness_id,
            "highwater_public_key":trusted_pubhex,
            "highwater_key_sha":trusted_pubpin,
            "signature_hex":original["signature_hex"],
            "source_enrollment_sha":source_evidence["enrollment_sha"],
            "source_witness_id":source_evidence["witness_id"],
            "external_finality":"HOLD","deployment":"HOLD"}

class Highwater:
    def __init__(self,path,pinned_witness_pubhex,pinned_witness_fingerprint):
        self.pubhex=pinned_witness_pubhex;self.fingerprint=pinned_witness_fingerprint
        key(self.pubhex,self.fingerprint)
        path=Path(path)
        if path.is_symlink():raise Hold("046 ledger symlink")
        self.db=sqlite3.connect(str(path),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS witness (
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          predecessor TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM witness ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commit) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("046 witness succession discontinuity")
            try:record=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("046 witness record malformed") from exc
            if type(record)!=dict or canonical(record)!=raw or record.get("domain")!=DOMAIN or record.get("status")!="SIGNED_REMOTE_HIGHWATER_MATCHED":
                raise Hold("046 signed record substituted")
            if (record.get("ordinal")!=i or record.get("nonce")!=nonce or
                record.get("predecessor")!=tip or record.get("highwater_key_sha")!=self.fingerprint or
                record.get("highwater_public_key")!=self.pubhex or
                record.get("external_finality")!="HOLD" or record.get("deployment")!="HOLD"):
                raise Hold("046 trust anchor or predecessor changed")
            stmt=statement(i,nonce,tip,record["source_receipt_sha"],
                record["comparison_sha"],record["source_enrollment_sha"],
                record["source_witness_id"],record["highwater_witness_id"],self.fingerprint)
            signed=signed_receipt(stmt,self.pubhex,record["signature_hex"],self.fingerprint)
            if signed["receipt_sha"]!=record["signed_receipt_sha"] or hashbytes(raw+tip.encode())!=commit:
                raise Hold("046 witnessed evidence commitment mismatch")
            tip=commit
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("046 trusted highwater mismatch or rollback")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if type(proof)!=dict or proof.get("domain")!=DOMAIN or proof.get("status")!="SIGNED_REMOTE_HIGHWATER_MATCHED":
            raise Hold("046 exact verified highwater required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("046 stale or competing highwater")
            if self.db.execute("SELECT 1 FROM witness WHERE nonce=?",(proof["nonce"],)).fetchone():
                raise Hold("046 consumed highwater nonce replay")
            if proof.get("highwater_public_key")!=self.pubhex or proof.get("highwater_key_sha")!=self.fingerprint:
                raise Hold("046 substituted retained highwater witness")
            stmt=statement(proof["ordinal"],proof["nonce"],proof["predecessor"],
                proof["source_receipt_sha"],proof["comparison_sha"],
                proof["source_enrollment_sha"],proof["source_witness_id"],
                proof["highwater_witness_id"],self.fingerprint)
            original=signed_receipt(stmt,self.pubhex,proof["signature_hex"],self.fingerprint)
            if original["receipt_sha"]!=proof["signed_receipt_sha"] or proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD":
                raise Hold("046 altered signed proof or false authority")
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO witness VALUES(?,?,?,?,?)",
                (proof["ordinal"],proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"SIGNED_HIGHWATER_RETAINED","ordinal":proof["ordinal"],
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
