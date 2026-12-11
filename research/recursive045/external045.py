"""CONVERGENCE-045 external-key enrollment, remote signed checkpoint readback.

Verifier only: NO key generation, NO signing function, NO deployment.
A cryptographically valid local fixture is NOT independent witness custody.
"""
import json,re,sqlite3
from pathlib import Path
from checkpoint044 import (Hold as Hold044,verify_signature_receipt,
                           pinned_comparison,GENESIS as GENESIS044)
from remote039 import fetch_pinned,address
from compare043 import canonical,digest,hashbytes
from enrollment037 import Hold as Hold037,read_pinned,load_json_bytes
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN="convergence.external-checkpoint-consumption/045"
ENROLL="convergence.externally-enrolled-witness/045"
GENESIS=hashbytes(b"CONVERGENCE-045/external-consumption-genesis")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
SHA=re.compile(r"[0-9a-f]{64}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
class Hold(ValueError):pass

def pin(value):
    if type(value)!=str or SHA.fullmatch(value) is None:raise Hold("045 invalid SHA256 pin")
    return value

def read_exact(path,expected,label,max_bytes=2_000_000):
    pin(expected)
    try:return read_pinned(path,expected,label,max_bytes)
    except (Hold037,OSError) as exc:raise Hold("045 "+label+" exact readback failed: "+str(exc)) from exc

def enrollment(path,expected_pin,expected_witness_id,expected_authority):
    doc=load_json_bytes(read_exact(path,expected_pin,"enrollment"),"enrollment")
    if type(doc)!=dict or set(doc)!={"schema","witness_id","authority_domain","public_key_hex"} or doc["schema"]!=ENROLL:
        raise Hold("045 enrollment schema mismatch")
    if (type(expected_witness_id)!=str or IDENT.fullmatch(expected_witness_id) is None or
        type(expected_authority)!=str or IDENT.fullmatch(expected_authority) is None):
        raise Hold("045 trusted identity and authority required")
    if doc["witness_id"]!=expected_witness_id or doc["authority_domain"]!=expected_authority:
        raise Hold("045 substituted enrolled witness or authority")
    key=doc["public_key_hex"]
    if type(key)!=str or len(key)!=64:raise Hold("045 enrollment public key malformed")
    try:pub=bytes.fromhex(key)
    except ValueError as exc:raise Hold("045 enrollment public key malformed") from exc
    if len(pub)!=32:raise Hold("045 enrollment public key length")
    return doc,hashbytes(pub)

def receipt(path,expected):
    raw=read_exact(path,expected,"signed checkpoint")
    try:doc=json.loads(raw)
    except (UnicodeError,ValueError) as exc:raise Hold("045 signed receipt malformed") from exc
    if type(doc)!=dict or canonical(doc)!=raw:
        raise Hold("045 signed receipt not canonical")
    return doc,raw

def qualify(enroll_path,enroll_pin,witness_id,authority_domain,
            signed_path,signed_sha,comparison_path,comparison_sha,
            env_a,env_b,expected_previous,expected_nonce,
            url_a,host_a,url_b,host_b,allow_loopback_http=False):
    """Return exact, non-promoting verification of a single signed checkpoint."""
    for v in (enroll_pin,signed_sha,comparison_sha,expected_previous):pin(v)
    if type(expected_nonce)!=str or NONCE.fullmatch(expected_nonce) is None:
        raise Hold("045 invalid one-use nonce")
    if url_a==url_b:raise Hold("045 distinct readback URLs required")
    enrolled,pub_sha=enrollment(enroll_path,enroll_pin,witness_id,authority_domain)
    original,raw=receipt(signed_path,signed_sha)
    statement=original.get("statement")
    if (type(statement)!=dict or original.get("public_key_hex")!=enrolled["public_key_hex"] or
        statement.get("enrollment_key_sha256")!=pub_sha):
        raise Hold("045 enrolled witness public key mismatch")
    if statement.get("predecessor")!=expected_previous or statement.get("nonce")!=expected_nonce:
        raise Hold("045 replayed nonce or predecessor mismatch")
    try:
        verified_sha=verify_signature_receipt(original)
        baseline=pinned_comparison(env_a,env_b,comparison_path,comparison_sha)
    except (Hold044,KeyError,TypeError) as exc:
        raise Hold("045 signed checkpoint or historical comparison invalid: "+str(exc)) from exc
    if verified_sha!=original.get("receipt_sha256"):
        raise Hold("045 retained signature receipt commitment mismatch")
    if statement.get("comparison_sha256")!=baseline["comparison_sha"]:
        raise Hold("045 signed comparison substitution")
    disposition="QUALIFIED_FOR_REVIEW" if baseline["qualified"] is True else "REJECTED_RETAINED"
    if statement.get("disposition")!=disposition:
        raise Hold("045 signed disposition contradicts original evidence")
    try:
        a=fetch_pinned(url_a,signed_sha,[host_a],allow_loopback_http)
        b=fetch_pinned(url_b,signed_sha,[host_b],allow_loopback_http)
    except Hold037 as exc:raise Hold("045 remote publication failed: "+str(exc)) from exc
    if a!=raw or b!=raw:raise Hold("045 remote original bytes differ")
    return {"domain":DOMAIN,"status":"EXACT_SIGNED_REMOTE_CHECKPOINT_MATCHED",
            "enrollment_sha":enroll_pin,"witness_id":witness_id,
            "authority_domain":authority_domain,"signed_sha":signed_sha,
            "comparison_sha":baseline["comparison_sha"],
            "predecessor":expected_previous,"nonce":expected_nonce,
            "origin_urls":[url_a,url_b],"disposition":disposition,
            "separate_domain_control":"UNVERIFIED",
            "independent_finality":"HOLD","deployment":"HOLD"}

class Consumption:
    def __init__(self,path):
        p=Path(path)
        if p.is_symlink():raise Hold("045 archive symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS consumed(
            ordinal INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
            predecessor TEXT NOT NULL,raw BLOB NOT NULL,
            digest TEXT NOT NULL UNIQUE)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,raw,digest FROM consumed ORDER BY ordinal").fetchall()
        for i,(n,nonce,previous,raw,commitment) in enumerate(rows,1):
            if n!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("045 retained predecessor continuity lost")
            try:body=json.loads(raw)
            except (UnicodeError,ValueError) as exc:raise Hold("045 retained evidence malformed") from exc
            if (type(body)!=dict or canonical(body)!=raw or body.get("domain")!=DOMAIN or
                body.get("nonce")!=nonce or body.get("independent_finality")!="HOLD" or
                body.get("deployment")!="HOLD" or
                body.get("disposition") not in ("QUALIFIED_FOR_REVIEW","REJECTED_RETAINED") or
                hashbytes(raw+tip.encode())!=commitment):
                raise Hold("045 retained evidence altered")
            for key in ("enrollment_sha","signed_sha","comparison_sha","predecessor"):
                pin(body.get(key))
            tip=commitment
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("045 independent highwater mismatch or rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,verdict,expected_tip):
        pin(expected_tip)
        if type(verdict)!=dict or verdict.get("domain")!=DOMAIN or verdict.get("status")!="EXACT_SIGNED_REMOTE_CHECKPOINT_MATCHED":
            raise Hold("045 prior signed verification required")
        if verdict.get("independent_finality")!="HOLD" or verdict.get("deployment")!="HOLD":
            raise Hold("045 false authority promotion")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if self.db.execute("SELECT 1 FROM consumed WHERE nonce=?",(verdict["nonce"],)).fetchone():
                raise Hold("045 consumed external nonce replay")
            raw=canonical(verdict)
            commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO consumed VALUES(?,?,?,?,?)",
                (state["count"]+1,verdict["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"EXTERNAL_BYTE_EVIDENCE_RETAINED",
                    "ordinal":state["count"]+1,"tip":commit,
                    "independent_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
