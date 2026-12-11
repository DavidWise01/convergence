"""CONVERGENCE-043: environment-diverse deterministic replay comparison.

Exact 041 evaluation reports from two real Python versions are compared.
Evidence (including rejection) is retained; only explicitly enrolled Ed25519
review signatures can attest to a comparison. REVIEW_ONLY is never deploy.
"""
import hashlib,json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN="convergence.environment-diverse-replay/043"
APPROVAL_DOMAIN="convergence.cross-environment-review/043"
GENESIS=hashlib.sha256(b"CONVERGENCE-043/comparison-genesis").hexdigest()
HEX=re.compile(r"[0-9a-f]{64}\Z")
LABEL=re.compile(r"[A-Za-z0-9_.-]{4,60}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def hashbytes(data):return hashlib.sha256(data).hexdigest()
def pin(value):
    if type(value)!=str or HEX.fullmatch(value) is None:raise Hold("043 SHA256 pin malformed")
    return value
def read(path,expected=None,maximum=150000):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>maximum:
        raise Hold("043 missing, linked or oversized evidence")
    data=p.read_bytes()
    if expected is not None and hashbytes(data)!=pin(expected):
        raise Hold("043 pinned evidence byte substitution")
    try:obj=json.loads(data)
    except (ValueError,UnicodeError) as err:raise Hold("043 evidence JSON invalid") from err
    if type(obj)!=dict or canonical(obj)!=data:
        raise Hold("043 evidence noncanonical")
    return obj

def validate_bundle(folder):
    p=Path(folder)
    report_path=p/"evaluation.json";manifest_path=p/"manifest.json"
    report=read(report_path);manifest=read(manifest_path)
    if type(manifest)!=dict or set(manifest)!={"schema","environment","implementation","python_version",
        "evaluation_sha256","evaluation_digest"} or manifest["schema"]!=DOMAIN:
        raise Hold("043 manifest schema invalid")
    for k in ("environment","implementation","python_version"):
        if type(manifest[k])!=str or LABEL.fullmatch(manifest[k]) is None:
            raise Hold("043 environment identity invalid")
    if not re.fullmatch(r"3\.(?:12|13)(?:\.\d+)?",manifest["python_version"]):
        raise Hold("043 unsupported Python version")
    pin(manifest["evaluation_sha256"]);pin(manifest["evaluation_digest"])
    if hashbytes(report_path.read_bytes())!=manifest["evaluation_sha256"]:
        raise Hold("043 report byte digest mismatch")
    if type(report)!=dict or report.get("domain")!="convergence.rsi-evaluation/041":
        raise Hold("043 report domain invalid")
    if report.get("evidence_sha")!=digest({k:v for k,v in report.items() if k!="evidence_sha"}):
        raise Hold("043 report inner commitment mismatch")
    if report["evidence_sha"]!=manifest["evaluation_digest"]:
        raise Hold("043 manifest report commitment mismatch")
    if report.get("execution")!="NOT_EXECUTED" or report.get("baseline_modified") is not False:
        raise Hold("043 attempted execution or modified baseline")
    return manifest,report

def compare(directory_a,directory_b):
    ma,ra=validate_bundle(directory_a);mb,rb=validate_bundle(directory_b)
    if ma["environment"]==mb["environment"] or ma["python_version"]==mb["python_version"]:
        raise Hold("043 distinct Python environments required")
    match=ra==rb and ma["evaluation_sha256"]==mb["evaluation_sha256"]
    qualified=bool(match and ra.get("qualified") is True and rb.get("qualified") is True)
    core={"domain":DOMAIN,"environments":[
        {"environment":ma["environment"],"python_version":ma["python_version"],
         "sha256":ma["evaluation_sha256"]},
        {"environment":mb["environment"],"python_version":mb["python_version"],
         "sha256":mb["evaluation_sha256"]}],
        "parent_evidence_sha":ra["evidence_sha"],"same_evidence":match,
        "qualified":qualified,
        "rejection_reason":None if match else "CROSS_ENVIRONMENT_DIVERGENCE",
        "execution":"NOT_EXECUTED","deployment":"HOLD",
        "review_authority":"NOT_ISSUED",
        "independent_custody":"HOLD"}
    return {**core,"comparison_sha":digest(core)}

def review_statement(comparison,nonce):
    if type(comparison)!=dict or comparison.get("domain")!=DOMAIN:
        raise Hold("043 comparison required")
    if comparison.get("comparison_sha")!=digest({k:v for k,v in comparison.items() if k!="comparison_sha"}):
        raise Hold("043 comparison modified")
    if comparison.get("qualified") is not True or comparison.get("same_evidence") is not True:
        raise Hold("043 divergent or rejected comparison cannot be approved")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("043 review nonce invalid")
    return {"domain":APPROVAL_DOMAIN,"nonce":nonce,
            "comparison_sha":comparison["comparison_sha"],
            "permission":"PLAN_REVIEW_ONLY","execute":False}

def verify_review(comparison,nonce,public_key_hex,public_key_pin,signature_hex):
    pin(public_key_pin)
    if type(public_key_hex)!=str or len(public_key_hex)!=64:
        raise Hold("043 malformed reviewer public key")
    try:key=bytes.fromhex(public_key_hex)
    except ValueError as e:raise Hold("043 malformed reviewer public key") from e
    if len(key)!=32 or hashbytes(key)!=public_key_pin:
        raise Hold("043 reviewer enrollment mismatch")
    statement=review_statement(comparison,nonce)
    try:
        if type(signature_hex)!=str or len(signature_hex)!=128:
            raise ValueError("signature size")
        signature=bytes.fromhex(signature_hex)
        Ed25519PublicKey.from_public_bytes(key).verify(signature,canonical(statement))
    except (ValueError,InvalidSignature) as e:
        raise Hold("043 reviewer signature invalid") from e
    return {"status":"SIGNED_REVIEW_ONLY","statement":statement,
            "signature_sha256":hashbytes(signature),"deployment":"HOLD"}

class Archive:
    def __init__(self,path):
        p=Path(path)
        if p.is_symlink():raise Hold("043 ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS comparisons(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          previous TEXT NOT NULL,body BLOB NOT NULL,commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,body,commitment FROM comparisons ORDER BY ordinal").fetchall()
        for i,(num,nonce,previous,raw,commitment) in enumerate(rows,1):
            if num!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("043 replay ancestry discontinuity")
            try:body=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("043 malformed retained comparison") from e
            if type(body)!=dict or canonical(body)!=raw or body.get("domain")!=DOMAIN or body.get("comparison_sha")!=digest({k:v for k,v in body.items() if k!="comparison_sha"}) or hashbytes(raw+tip.encode())!=commitment:
                raise Hold("043 retained comparison corrupted")
            tip=commitment
        if expected is not None and pin(expected)!=tip:
            raise Hold("043 retained highwater rollback")
        return {"count":len(rows),"tip":tip}
    def retain(self,comparison,nonce,expected_tip):
        pin(expected_tip)
        if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("043 nonce invalid")
        if type(comparison)!=dict or comparison.get("domain")!=DOMAIN or comparison.get("comparison_sha")!=digest({k:v for k,v in comparison.items() if k!="comparison_sha"}):
            raise Hold("043 comparison evidence modified")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if self.db.execute("SELECT 1 FROM comparisons WHERE nonce=?",(nonce,)).fetchone():
                raise Hold("043 consumed comparison nonce")
            raw=canonical(comparison);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO comparisons VALUES(?,?,?,?,?)",
                (state["count"]+1,nonce,state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"qualified":comparison["qualified"],
                    "deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
