"""CONVERGENCE-053 — cross-domain enrollment and signed successor qualification.

Verifies original 052 historical evidence and its retained tip, separately
pinned authority enrollment, and a distinct custodian's signed checkpoint.
The verifier never signs, generates production keys, deploys or infers real
organizational independence from labels, URLs or synthetic test keys.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from external052 import qualify as verify052,Ledger as Ledger052,Hold as Hold052
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned

DOMAIN="convergence.cross-domain-custodian/053"
ENROLL="convergence.cross-domain-enrollment/053"
GENESIS=hashbytes(b"CONVERGENCE-053/retained-external-custodian-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
NAME=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("053 invalid SHA256 pin")
    return x
def ident(x):
    if type(x)!=str or NAME.fullmatch(x) is None:raise Hold("053 invalid identity")
    return x
def pub_bytes(pub,sha):
    pin(sha)
    if type(pub)!=str or len(pub)!=64:raise Hold("053 invalid public key encoding")
    try:key=bytes.fromhex(pub)
    except ValueError as e:raise Hold("053 invalid public key encoding") from e
    if len(key)!=32 or hashbytes(key)!=sha:raise Hold("053 trust-anchor key substitution")
    return key

def enroll_statement(admin_id,admin_domain,custodian_id,custodian_domain,custodian_sha,nonce):
    for x in (admin_id,admin_domain,custodian_id,custodian_domain):ident(x)
    pin(custodian_sha)
    if admin_domain==custodian_domain or admin_id==custodian_id:
        raise Hold("053 enrollment requires separate authority roles")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("053 invalid enrollment nonce")
    return {"domain":ENROLL,"administrator_id":admin_id,"administrator_domain":admin_domain,
            "custodian_id":custodian_id,"custodian_domain":custodian_domain,
            "custodian_key_sha":custodian_sha,"nonce":nonce,
            "scope":"ENROLL_ONLY","execute":False,"independence":"UNVERIFIED"}

def checkpoint(ordinal,nonce,previous,proof052_sha,retained052_tip,
               enrollment_sha,custodian_id,custodian_domain,custodian_key_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("053 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("053 invalid checkpoint nonce")
    for x in (previous,proof052_sha,retained052_tip,enrollment_sha,custodian_key_sha):pin(x)
    ident(custodian_id);ident(custodian_domain)
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
            "predecessor":previous,"proof052_sha":proof052_sha,
            "retained052_tip":retained052_tip,"enrollment_sha":enrollment_sha,
            "custodian_id":custodian_id,"custodian_domain":custodian_domain,
            "custodian_key_sha":custodian_key_sha,
            "scope":"RETAIN_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def signed(document,expected,key):
    if (type(document)!=dict or set(document)!={"statement","signature_hex"} or
        document["statement"]!=expected):
        raise Hold("053 signed statement source or schema mismatch")
    signature=document["signature_hex"]
    try:
        if type(signature)!=str or len(signature)!=128:raise ValueError("length")
        Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(signature),canonical(expected))
    except (ValueError,InvalidSignature) as e:raise Hold("053 authentic signature invalid") from e
    return digest(document)

def original(path,sha,label):
    pin(sha)
    try:raw=read_pinned(path,sha,"053 "+label,150000)
    except (ReadHold,OSError) as e:raise Hold("053 original "+label+" missing or changed") from e
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise Hold("053 original "+label+" malformed") from e
    if type(doc)!=dict or canonical(doc)!=raw:raise Hold("053 noncanonical "+label)
    return doc,raw

def remote_bytes(raw,sha,url1,host1,url2,host2,allow_loopback_http=False):
    if url1==url2:raise Hold("053 duplicate remote publication")
    try:
        a=fetch_pinned(url1,sha,[host1],allow_loopback_http)
        b=fetch_pinned(url2,sha,[host2],allow_loopback_http)
    except ReadHold as e:raise Hold("053 remote readback refused") from e
    if a!=raw or b!=raw:raise Hold("053 competing remote originals")

def qualify(inputs052,archive052_path,retained052_tip,
            admin_public,admin_pin,admin_id,admin_domain,
            custodian_public,custodian_pin,custodian_id,custodian_domain,
            enrollment_path,enrollment_sha,enrollment_nonce,
            enrollment_url1,enrollment_host1,enrollment_url2,enrollment_host2,
            checkpoint_path,checkpoint_sha,ordinal,nonce,previous053,
            checkpoint_url1,checkpoint_host1,checkpoint_url2,checkpoint_host2,
            loopback_test=False):
    if type(inputs052)!=dict or "loopback_test" in inputs052:
        raise Hold("053 exact immutable 052 inputs required")
    admin_key=pub_bytes(admin_public,admin_pin)
    custodian_key=pub_bytes(custodian_public,custodian_pin)
    if admin_pin==custodian_pin or custodian_pin==inputs052.get("external_pub_sha"):
        raise Hold("053 custodian and administrator/source key pins must differ")
    try:
        proof052=verify052(**dict(inputs052,loopback_test=loopback_test))
        with Ledger052(archive052_path,inputs052["external_pub"],inputs052["external_pub_sha"]) as db:
            history=db.audit(retained052_tip)
            row=db.db.execute("SELECT original FROM succession WHERE ordinal=?",
                              (proof052["ordinal"],)).fetchone()
        if history["count"]<1 or row is None or json.loads(row[0])!=proof052:
            raise Hold("053 052 original absent from retained highwater")
    except (Hold052,OSError,KeyError,ValueError,TypeError) as e:
        raise Hold("053 complete 052 history invalid: "+str(e)) from e
    proof_sha=hashbytes(canonical(proof052))
    enroll_doc,enroll_raw=original(enrollment_path,enrollment_sha,"enrollment")
    expected_enroll=enroll_statement(admin_id,admin_domain,custodian_id,
        custodian_domain,custodian_pin,enrollment_nonce)
    signed(enroll_doc,expected_enroll,admin_key)
    remote_bytes(enroll_raw,enrollment_sha,enrollment_url1,enrollment_host1,
        enrollment_url2,enrollment_host2,loopback_test)
    checkpoint_doc,check_raw=original(checkpoint_path,checkpoint_sha,"checkpoint")
    expected=checkpoint(ordinal,nonce,previous053,proof_sha,retained052_tip,
                        enrollment_sha,custodian_id,custodian_domain,custodian_pin)
    signed(checkpoint_doc,expected,custodian_key)
    remote_bytes(check_raw,checkpoint_sha,checkpoint_url1,checkpoint_host1,
        checkpoint_url2,checkpoint_host2,loopback_test)
    return {"domain":DOMAIN,"status":"CROSS_DOMAIN_CHECKPOINT_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"predecessor":previous053,
            "retained052_tip":retained052_tip,"proof052_sha":proof_sha,
            "enrollment_sha":enrollment_sha,"checkpoint_sha":checkpoint_sha,
            "administrator_key_sha":admin_pin,"administrator_public":admin_public,
            "custodian_key_sha":custodian_pin,"custodian_public":custodian_public,
            "custodian_id":custodian_id,"custodian_domain":custodian_domain,
            "signature_hex":checkpoint_doc["signature_hex"],
            "independent_custody":"UNVERIFIED","external_finality":"HOLD",
            "deployment":"HOLD"}

class Ledger:
    def __init__(self,path,custodian_public,custodian_pin,admin_pin):
        self.key=pub_bytes(custodian_public,custodian_pin)
        self.pub=custodian_public;self.custodian_pin=custodian_pin;self.admin_pin=pin(admin_pin)
        if custodian_pin==admin_pin:raise Hold("053 identical authority pins")
        p=Path(path)
        if p.is_symlink():raise Hold("053 registry symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
            ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
            previous TEXT NOT NULL,body BLOB NOT NULL,commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,body,commitment FROM receipts ORDER BY ordinal").fetchall()
        for i,(n,nonce,previous,raw,commit) in enumerate(rows,1):
            if n!=i or previous!=tip or type(raw)!=bytes:raise Hold("053 retained ancestry changed")
            try:doc=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("053 retained original unreadable") from e
            if (type(doc)!=dict or canonical(doc)!=raw or
                doc.get("domain")!=DOMAIN or doc.get("status")!="CROSS_DOMAIN_CHECKPOINT_MATCHED" or
                doc.get("ordinal")!=i or doc.get("nonce")!=nonce or doc.get("predecessor")!=tip or
                doc.get("administrator_key_sha")!=self.admin_pin or
                doc.get("custodian_key_sha")!=self.custodian_pin or
                doc.get("custodian_public")!=self.pub or
                doc.get("independent_custody")!="UNVERIFIED" or
                doc.get("external_finality")!="HOLD" or doc.get("deployment")!="HOLD"):
                raise Hold("053 retained authority or original changed")
            expected=checkpoint(i,nonce,tip,doc["proof052_sha"],doc["retained052_tip"],
                                doc["enrollment_sha"],doc["custodian_id"],
                                doc["custodian_domain"],self.custodian_pin)
            signed({"statement":expected,"signature_hex":doc["signature_hex"]},expected,self.key)
            if hashbytes(raw+tip.encode())!=commit:raise Hold("053 retained commitment altered")
            tip=commit
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("053 retained highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if (type(proof)!=dict or proof.get("status")!="CROSS_DOMAIN_CHECKPOINT_MATCHED" or
            proof.get("domain")!=DOMAIN or proof.get("independent_custody")!="UNVERIFIED" or
            proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
            raise Hold("053 verified non-promoting proof required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("053 stale or competing highwater")
            if self.db.execute("SELECT 1 FROM receipts WHERE nonce=?",(proof.get("nonce"),)).fetchone():
                raise Hold("053 consumed one-use nonce")
            if (proof.get("administrator_key_sha")!=self.admin_pin or
                proof.get("custodian_key_sha")!=self.custodian_pin or
                proof.get("custodian_public")!=self.pub):
                raise Hold("053 substituted enrollment authority")
            stmt=checkpoint(proof["ordinal"],proof["nonce"],state["tip"],
                proof["proof052_sha"],proof["retained052_tip"],proof["enrollment_sha"],
                proof["custodian_id"],proof["custodian_domain"],self.custodian_pin)
            signed({"statement":stmt,"signature_hex":proof["signature_hex"]},stmt,self.key)
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (state["count"]+1,proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"EXTERNAL_CHECKPOINT_RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
