"""CONVERGENCE-049: externally supplied custodian evidence intake.

No private signing, key generation, live deployment or independence assertion.
Two separately pinned source files and signed custodian acknowledgment are
necessary. Their provenance remains unverified without real outside governance.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned

DOMAIN="convergence.external-custodian-intake/049"
ENROLL="convergence.custodian-enrollment/049"
GENESIS=hashbytes(b"CONVERGENCE-049/pinned-external-highwater-genesis")
SHA=re.compile(r"[0-9a-f]{64}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or SHA.fullmatch(x) is None:raise Hold("049 SHA256 pin required")
    return x

def load(path,expected,label):
    pin(expected)
    try:raw=read_pinned(path,expected,"049 "+label,200000)
    except (ReadHold,OSError) as e:raise Hold("049 "+label+" unavailable or changed") from e
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise Hold("049 malformed "+label+" JSON") from e
    if type(doc)!=dict or canonical(doc)!=raw:raise Hold("049 noncanonical "+label)
    return doc,raw

def enrollment(path,sha,expected_id,expected_domain,expected_public_key_pin):
    doc,_=load(path,sha,"enrollment")
    if type(doc)!=dict or set(doc)!={"schema","custodian_id","authority_domain","public_key_hex"} or doc["schema"]!=ENROLL:
        raise Hold("049 enrollment schema changed")
    if (type(expected_id)!=str or IDENT.fullmatch(expected_id) is None or
        type(expected_domain)!=str or IDENT.fullmatch(expected_domain) is None or
        doc["custodian_id"]!=expected_id or doc["authority_domain"]!=expected_domain):
        raise Hold("049 custodian identity substituted")
    key=doc["public_key_hex"]
    if type(key)!=str or len(key)!=64:raise Hold("049 enrolled key malformed")
    try:raw=bytes.fromhex(key)
    except ValueError as e:raise Hold("049 enrolled key malformed") from e
    if len(raw)!=32 or hashbytes(raw)!=pin(expected_public_key_pin):
        raise Hold("049 independently pinned key mismatch")
    return doc,raw

def statement(ordinal,nonce,previous,source048_sha,enroll_sha,custodian_id,authority_domain,pub_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("049 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("049 invalid nonce")
    for x in (previous,source048_sha,enroll_sha,pub_sha):pin(x)
    for x in (custodian_id,authority_domain):
        if type(x)!=str or IDENT.fullmatch(x) is None:raise Hold("049 invalid custodian identity")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
            "predecessor":previous,"source048_sha256":source048_sha,
            "enrollment_sha256":enroll_sha,"custodian_id":custodian_id,
            "authority_domain":authority_domain,"public_key_sha256":pub_sha,
            "permission":"RETAIN_ONLY","execute":False,"external_finality":"HOLD"}

def verify_signed(record,expected_stmt,public_key):
    if type(record)!=dict or set(record)!={"statement","signature_hex","receipt_sha256"}:
        raise Hold("049 signed acknowledgment malformed")
    if record["statement"]!=expected_stmt:
        raise Hold("049 source or predecessor statement mismatch")
    signature=record["signature_hex"]
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("length")
        Ed25519PublicKey.from_public_bytes(public_key).verify(bytes.fromhex(signature),canonical(expected_stmt))
    except (ValueError,InvalidSignature) as e:
        raise Hold("049 custodian signature invalid") from e
    expected=digest({"statement":expected_stmt,"signature_hex":signature})
    if record["receipt_sha256"]!=expected:
        raise Hold("049 signed acknowledgment digest mismatch")
    return expected

def qualify(source048_file,source048_sha,enroll_file,enroll_sha,custodian_id,authority,
            public_pin,ack_file,ack_sha,ordinal,nonce,expected_previous,
            url_a,host_a,url_b,host_b,loopback_test=False):
    source,_=load(source048_file,source048_sha,"048 provenance")
    if (source.get("domain")!="convergence.out-of-band-provenance/048" or
        source.get("status")!="PINNED_PROVENANCE_AND_ADMISSION_MATCHED" or
        source.get("receipt_sha")!=digest({k:v for k,v in source.items() if k!="receipt_sha"}) or
        source.get("external_finality")!="HOLD" or source.get("deployment")!="HOLD" or
        source.get("administrative_independence")!="UNVERIFIED"):
        raise Hold("049 original 048 evidence missing or changed")
    doc,key=enrollment(enroll_file,enroll_sha,custodian_id,authority,public_pin)
    expected=statement(ordinal,nonce,expected_previous,source048_sha,
                       enroll_sha,custodian_id,authority,public_pin)
    record,original=load(ack_file,ack_sha,"signed acknowledgment")
    receipt_sha=verify_signed(record,expected,key)
    if url_a==url_b:raise Hold("049 duplicate remote readback URL")
    try:
        a=fetch_pinned(url_a,ack_sha,[host_a],loopback_test)
        b=fetch_pinned(url_b,ack_sha,[host_b],loopback_test)
    except ReadHold as e:
        raise Hold("049 remote acknowledgment unavailable or changed") from e
    if a!=original or b!=original:
        raise Hold("049 remote acknowledgment differs from original")
    return {"domain":DOMAIN,"status":"SIGNED_CUSTODIAN_READBACK_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"predecessor":expected_previous,
            "source048_sha256":source048_sha,"enrollment_sha256":enroll_sha,
            "acknowledgment_sha256":ack_sha,"receipt_sha256":receipt_sha,
            "custodian_id":custodian_id,"authority_domain":authority,
            "public_key_sha256":public_pin,"public_key_hex":doc["public_key_hex"],
            "signature_hex":record["signature_hex"],
            "administrative_independence":"UNVERIFIED",
            "external_finality":"HOLD","deployment":"HOLD"}

class Intake:
    def __init__(self,path,enrolled_public_key_sha):
        self.key_sha=pin(enrolled_public_key_sha)
        p=Path(path)
        if p.is_symlink():raise Hold("049 archive symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS records(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          previous TEXT NOT NULL,body BLOB NOT NULL,commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,body,commitment FROM records ORDER BY ordinal").fetchall()
        for ordinal,(number,nonce,previous,raw,commit) in enumerate(rows,1):
            if number!=ordinal or previous!=tip or type(raw)!=bytes:
                raise Hold("049 retained ancestry discontinuity")
            try:rec=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("049 retained record invalid") from e
            if (type(rec)!=dict or canonical(rec)!=raw or
                rec.get("domain")!=DOMAIN or rec.get("status")!="SIGNED_CUSTODIAN_READBACK_MATCHED" or
                rec.get("ordinal")!=ordinal or rec.get("nonce")!=nonce or
                rec.get("predecessor")!=tip or rec.get("public_key_sha256")!=self.key_sha or
                rec.get("external_finality")!="HOLD" or rec.get("deployment")!="HOLD" or
                rec.get("administrative_independence")!="UNVERIFIED"):
                raise Hold("049 retained trust boundary altered")
            for k in ("source048_sha256","enrollment_sha256","acknowledgment_sha256","receipt_sha256"):pin(rec.get(k))
            stmt=statement(ordinal,nonce,tip,rec["source048_sha256"],
                           rec["enrollment_sha256"],rec["custodian_id"],
                           rec["authority_domain"],self.key_sha)
            acknowledgment={"statement":stmt,"signature_hex":rec["signature_hex"],
                            "receipt_sha256":rec["receipt_sha256"]}
            try:
                rawkey=bytes.fromhex(rec["public_key_hex"])
            except (ValueError,TypeError) as e:
                raise Hold("049 retained key malformed") from e
            if hashbytes(rawkey)!=self.key_sha:
                raise Hold("049 retained custodian key changed")
            verify_signed(acknowledgment,stmt,rawkey)
            if hashbytes(raw+tip.encode())!=commit:raise Hold("049 retained commitment changed")
            tip=commit
        if expected_tip is not None and pin(expected_tip)!=tip:raise Hold("049 trusted highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,verdict,expected_tip):
        pin(expected_tip)
        if (type(verdict)!=dict or verdict.get("domain")!=DOMAIN or
            verdict.get("status")!="SIGNED_CUSTODIAN_READBACK_MATCHED" or
            verdict.get("external_finality")!="HOLD" or
            verdict.get("deployment")!="HOLD" or
            verdict.get("administrative_independence")!="UNVERIFIED"):
            raise Hold("049 verified non-promoting receipt required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if verdict.get("ordinal")!=state["count"]+1 or verdict.get("predecessor")!=state["tip"]:
                raise Hold("049 competing or stale predecessor")
            if self.db.execute("SELECT 1 FROM records WHERE nonce=?",(verdict.get("nonce"),)).fetchone():
                raise Hold("049 durable nonce replay")
            stmt=statement(verdict["ordinal"],verdict["nonce"],verdict["predecessor"],
                verdict["source048_sha256"],verdict["enrollment_sha256"],
                verdict["custodian_id"],verdict["authority_domain"],self.key_sha)
            if hashbytes(bytes.fromhex(verdict["public_key_hex"]))!=self.key_sha:
                raise Hold("049 retained key substitution")
            verify_signed({"statement":stmt,"signature_hex":verdict["signature_hex"],
                          "receipt_sha256":verdict["receipt_sha256"]},
                          stmt,bytes.fromhex(verdict["public_key_hex"]))
            raw=canonical(verdict);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO records VALUES(?,?,?,?,?)",
                (state["count"]+1,verdict["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"CUSTODIAN_EVIDENCE_RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
