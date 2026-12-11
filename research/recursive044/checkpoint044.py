"""CONVERGENCE-044 — signed cross-environment checkpoint + durable rejection succession.

Verifier and ledger only: no private signing key is handled by the protocol.
Human/operator witness identity is explicitly supplied as a trusted key pin.
A signed rejection is retained as evidence, never promoted to authority.
"""
import hashlib,json,re,sqlite3,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import compare,canonical,digest,hashbytes,read,Hold as ParentHold

DOMAIN="convergence.signed-cross-environment-checkpoint/044"
GENESIS=hashbytes(b"CONVERGENCE-044/checkpoint-genesis-v1")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
HEX=re.compile(r"[0-9a-f]{64}\Z")
class Hold(ValueError):pass

def exact_hex(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("044 invalid SHA256")
    return x

def exact_checkpoint(comparison,previous,nonce,enrollment_pin):
    for x in (previous,enrollment_pin):exact_hex(x)
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("044 invalid one-use challenge")
    if type(comparison)!=dict or comparison.get("comparison_sha")!=digest({
          k:v for k,v in comparison.items() if k!="comparison_sha"}):
        raise Hold("044 comparison commitment mismatch")
    if (comparison.get("domain")!="convergence.environment-diverse-replay/043" or
        comparison.get("deployment")!="HOLD" or
        comparison.get("execution")!="NOT_EXECUTED" or
        comparison.get("independent_custody")!="HOLD" or
        type(comparison.get("environments"))!=list or len(comparison["environments"])!=2):
        raise Hold("044 invalid source comparison")
    return {"domain":DOMAIN,"nonce":nonce,"predecessor":previous,
            "comparison_sha256":comparison["comparison_sha"],
            "enrollment_key_sha256":enrollment_pin,
            "disposition":"QUALIFIED_FOR_REVIEW" if comparison.get("qualified") is True else "REJECTED_RETAINED",
            "execution":"NOT_EXECUTED","deployment":"HOLD",
            "independent_custody":"HOLD"}

def verify(comparison,previous,nonce,pubhex,pubpin,signaturehex):
    exact_hex(pubpin)
    if type(pubhex)!=str or len(pubhex)!=64:
        raise Hold("044 enrollment key malformed")
    try:public=bytes.fromhex(pubhex)
    except ValueError as exc:raise Hold("044 enrollment key malformed") from exc
    if len(public)!=32 or hashbytes(public)!=pubpin:
        raise Hold("044 substituted witness identity")
    statement=exact_checkpoint(comparison,previous,nonce,pubpin)
    try:
        if type(signaturehex)!=str or len(signaturehex)!=128:raise ValueError("signature length")
        sig=bytes.fromhex(signaturehex)
        Ed25519PublicKey.from_public_bytes(public).verify(sig,canonical(statement))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("044 invalid witness signature") from exc
    return {"statement":statement,"public_key_hex":pubhex,
            "signature_hex":signaturehex,"receipt_sha256":digest({
                "statement":statement,"public_key_hex":pubhex,"signature_hex":signaturehex})}

def pinned_comparison(environment_a,environment_b,comparison_path,comparison_pin):
    exact_hex(comparison_pin)
    try:
        original=read(comparison_path,comparison_pin)
        expected=compare(environment_a,environment_b)
    except ParentHold as exc:raise Hold("044 predecessor evidence invalid: "+str(exc)) from exc
    if original!=expected:
        raise Hold("044 comparison differs from original environment evidence")
    return expected

def authorize(environment_a,environment_b,comparison_path,comparison_pin,
              previous,nonce,pubhex,pubpin,signaturehex):
    comparison=pinned_comparison(environment_a,environment_b,comparison_path,comparison_pin)
    return verify(comparison,previous,nonce,pubhex,pubpin,signaturehex)

class Succession:
    def __init__(self,path):
        path=Path(path)
        if path.is_symlink():raise Hold("044 receipt database symlink")
        self.db=sqlite3.connect(str(path),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts (
          ordinal INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
          previous TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT NOT NULL UNIQUE)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    def audit(self,expected_tip=None):
        prior=GENESIS;rows=self.db.execute(
            "SELECT ordinal,nonce,previous,original,commitment FROM receipts ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,pred,raw,commitment) in enumerate(rows,1):
            if ordinal!=i or pred!=prior or type(raw)!=bytes:
                raise Hold("044 original checkpoint continuity broken")
            try:receipt=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("044 original checkpoint unavailable") from exc
            if type(receipt)!=dict or canonical(receipt)!=raw or set(receipt)!={"statement","public_key_hex","signature_hex","receipt_sha256"}:
                raise Hold("044 noncanonical original checkpoint")
            stmt=receipt["statement"]
            if type(stmt)!=dict or stmt.get("domain")!=DOMAIN or stmt.get("predecessor")!=prior or stmt.get("nonce")!=nonce or stmt.get("deployment")!="HOLD" or stmt.get("execution")!="NOT_EXECUTED" or stmt.get("independent_custody")!="HOLD" or stmt.get("disposition") not in ("QUALIFIED_FOR_REVIEW","REJECTED_RETAINED"):
                raise Hold("044 retained checkpoint contract broken")
            exact_hex(stmt.get("comparison_sha256"))
            if verify_signature_receipt(receipt)!=receipt["receipt_sha256"]:
                raise Hold("044 retained witness signature mismatch")
            if hashbytes(raw+prior.encode())!=commitment:
                raise Hold("044 retained checkpoint commitment mismatch")
            prior=commitment
        if expected_tip is not None and exact_hex(expected_tip)!=prior:
            raise Hold("044 signed checkpoint highwater rollback")
        return {"count":len(rows),"tip":prior,"external_finality":"HOLD"}
    def append(self,receipt,expected_tip):
        exact_hex(expected_tip)
        if type(receipt)!=dict or set(receipt)!={"statement","public_key_hex","signature_hex","receipt_sha256"}:
            raise Hold("044 signed receipt required")
        stmt=receipt["statement"]
        if type(stmt)!=dict or stmt.get("domain")!=DOMAIN or stmt.get("deployment")!="HOLD" or stmt.get("execution")!="NOT_EXECUTED":
            raise Hold("044 invalid signed statement")
        if verify_signature_receipt(receipt)!=receipt["receipt_sha256"]:
            raise Hold("044 invalid signed receipt")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if stmt["predecessor"]!=state["tip"]:
                raise Hold("044 competing signed checkpoint")
            if self.db.execute("SELECT 1 FROM receipts WHERE nonce=?",(stmt["nonce"],)).fetchone():
                raise Hold("044 replayed signed challenge")
            raw=canonical(receipt)
            commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",(
                state["count"]+1,stmt["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"SIGNED_CHECKPOINT_RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"disposition":stmt["disposition"],
                    "deployment":"HOLD","external_finality":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise

def verify_signature_receipt(receipt):
    stmt=receipt["statement"]
    if type(stmt)!=dict or set(stmt)!={"domain","nonce","predecessor","comparison_sha256",
         "enrollment_key_sha256","disposition","execution","deployment","independent_custody"}:
        raise Hold("044 retained statement schema mismatch")
    if type(stmt.get("nonce"))!=str or NONCE.fullmatch(stmt["nonce"]) is None:
        raise Hold("044 retained nonce malformed")
    if (stmt.get("disposition") not in ("QUALIFIED_FOR_REVIEW","REJECTED_RETAINED") or
        stmt.get("domain")!=DOMAIN or stmt.get("execution")!="NOT_EXECUTED" or
        stmt.get("deployment")!="HOLD" or stmt.get("independent_custody")!="HOLD"):
        raise Hold("044 retained statement authority mismatch")
    for key in ("predecessor","comparison_sha256","enrollment_key_sha256"):exact_hex(stmt.get(key))
    pubhex=receipt["public_key_hex"];signaturehex=receipt["signature_hex"]
    if type(pubhex)!=str or len(pubhex)!=64 or type(signaturehex)!=str or len(signaturehex)!=128:
        raise Hold("044 invalid retained signature encoding")
    try:
        pub=bytes.fromhex(pubhex);sig=bytes.fromhex(signaturehex)
    except ValueError as exc:
        raise Hold("044 invalid retained signature encoding") from exc
    if hashbytes(pub)!=stmt["enrollment_key_sha256"]:
        raise Hold("044 witness identity substituted")
    try:
        Ed25519PublicKey.from_public_bytes(pub).verify(sig,canonical(stmt))
    except (InvalidSignature,ValueError) as exc:
        raise Hold("044 invalid retained witness signature") from exc
    return digest({"statement":stmt,"public_key_hex":pubhex,"signature_hex":signaturehex})

def main(argv):
    if len(argv)!=5 or argv[1]!="compare":
        print("HOLD: checkpoint044.py compare ENV_A ENV_B COMPARISON_FILE",file=sys.stderr)
        return 2
    try:
        comparison=compare(argv[2],argv[3])
        p=Path(argv[4])
        if p.exists() or p.is_symlink():raise Hold("044 output already exists")
        p.write_bytes(canonical(comparison))
        print(json.dumps({"status":"UNSIGNED_EXTERNAL_WITNESS_HOLD",
                          "comparison_sha256":comparison["comparison_sha"],
                          "qualified":comparison["qualified"],
                          "deployment":"HOLD"},sort_keys=True))
        return 0 if comparison["qualified"] else 3
    except (ParentHold,Hold,OSError) as exc:
        print("HOLD: "+str(exc),file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main(sys.argv))
