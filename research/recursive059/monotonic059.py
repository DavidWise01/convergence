"""CONVERGENCE-059 — enrolled witness with monotonic signed checkpoints.

Read-only protocol qualification plus a signed-only, SQLite WAL/FULL ledger.
Caller supplies pinned enrollment authority, witness, and trusted predecessor.
Locally distinct keys and domains DO NOT establish outside governance.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned
from checkpoint058 import qualify as qualify058,Hold as Hold058

DOMAIN="convergence.monotonic-witness/059"
ENROLL="convergence.monotonic-witness-enrollment/059"
GENESIS=hashbytes(b"CONVERGENCE-059/monotonic-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
IDENT=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("059 trusted SHA256 pin required")
    return x
def ident(x):
    if type(x)!=str or IDENT.fullmatch(x) is None:raise Hold("059 valid identity required")
    return x
def public(pub,sha):
    pin(sha)
    if type(pub)!=str or len(pub)!=64:raise Hold("059 public key malformed")
    try:raw=bytes.fromhex(pub)
    except ValueError as e:raise Hold("059 public key malformed") from e
    if len(raw)!=32 or hashbytes(raw)!=sha:
        raise Hold("059 substituted public key fingerprint")
    return raw

def enrollment_statement(authority_id,authority_domain,witness_id,witness_domain,
                         witness_key_sha,authority_key_sha,nonce):
    for x in (authority_id,authority_domain,witness_id,witness_domain):ident(x)
    for x in (witness_key_sha,authority_key_sha):pin(x)
    if witness_key_sha==authority_key_sha or witness_id==authority_id or witness_domain==authority_domain:
        raise Hold("059 enrollment authority separation required")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("059 enrollment nonce invalid")
    return {"domain":ENROLL,"authority_id":authority_id,"authority_domain":authority_domain,
            "witness_id":witness_id,"witness_domain":witness_domain,
            "witness_key_sha":witness_key_sha,"authority_key_sha":authority_key_sha,
            "nonce":nonce,"scope":"ENROLL_ONLY","execute":False,
            "independent_custody":"UNVERIFIED"}

def statement(ordinal,nonce,previous,enrollment_sha,
              proof058_sha,source058_sha,recovered_tip,
              authority_key_sha,witness_key_sha,witness_id):
    if type(ordinal)!=int or ordinal<1:raise Hold("059 ordinal invalid")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("059 challenge nonce invalid")
    for x in (previous,enrollment_sha,proof058_sha,source058_sha,recovered_tip,
              authority_key_sha,witness_key_sha):pin(x)
    ident(witness_id)
    if authority_key_sha==witness_key_sha:raise Hold("059 witness and authority keys identical")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,"predecessor":previous,
            "enrollment_sha":enrollment_sha,"proof058_sha":proof058_sha,
            "original058_sha":source058_sha,"recovered_tip":recovered_tip,
            "authority_key_sha":authority_key_sha,"witness_key_sha":witness_key_sha,
            "witness_id":witness_id,"scope":"MONOTONIC_READBACK_ONLY",
            "execute":False,"independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def authenticate(record,stmt,pub,sha):
    key=public(pub,sha)
    if (type(record)!=dict or set(record)!={"statement","public_key_hex","signature_hex","receipt_sha"}
        or record["statement"]!=stmt or record["public_key_hex"]!=pub):
        raise Hold("059 original signed statement substituted")
    sig=record["signature_hex"]
    try:
        if type(sig)!=str or len(sig)!=128:raise ValueError("signature")
        Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(sig),canonical(stmt))
    except (ValueError,InvalidSignature) as e:raise Hold("059 signed witness signature invalid") from e
    expected=digest({"statement":stmt,"public_key_hex":pub,"signature_hex":sig})
    if record["receipt_sha"]!=expected:raise Hold("059 signed original receipt digest altered")
    return expected

def original(path,sha,label):
    pin(sha)
    try:raw=read_pinned(path,sha,"059 "+label,150000)
    except (ReadHold,OSError) as e:raise Hold("059 original "+label+" unavailable") from e
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise Hold("059 original "+label+" invalid JSON") from e
    if type(obj)!=dict or canonical(obj)!=raw:raise Hold("059 noncanonical original "+label)
    return obj,raw

def published(raw,sha,url_a,host_a,url_b,host_b,test):
    if url_a==url_b:raise Hold("059 duplicate publication URL")
    try:
        a=fetch_pinned(url_a,sha,[host_a],test)
        b=fetch_pinned(url_b,sha,[host_b],test)
    except ReadHold as e:raise Hold("059 original publication unavailable") from e
    if raw!=a or raw!=b:raise Hold("059 competing published original")

def qualify(inputs058,
            enrollment_file,enrollment_sha,enrollment_nonce,
            authority_id,authority_domain,authority_pub,authority_pin,
            witness_id,witness_domain,witness_pub,witness_pin,
            enrollment_url_a,enrollment_host_a,enrollment_url_b,enrollment_host_b,
            checkpoint_file,checkpoint_sha,ordinal,nonce,previous059,
            checkpoint_url_a,checkpoint_host_a,checkpoint_url_b,checkpoint_host_b,
            loopback_test=False):
    if type(inputs058)!=dict or "loopback_test" in inputs058:
        raise Hold("059 pinned immutable 058 inputs required")
    public(authority_pub,authority_pin);public(witness_pub,witness_pin)
    if len({authority_pin,witness_pin,inputs058.get("witness_pin")})!=3:
        raise Hold("059 source, enrollment and custodian key separation failed")
    try:prior=qualify058(**dict(inputs058,loopback_test=loopback_test))
    except (Hold058,KeyError,TypeError,ValueError) as e:
        raise Hold("059 original 058 qualification failed: "+str(e)) from e
    if (prior["external_finality"]!="HOLD" or prior["independent_custody"]!="UNVERIFIED"
        or prior["deployment"]!="HOLD"):
        raise Hold("059 unapproved source promotion")
    enrolled,raw=original(enrollment_file,enrollment_sha,"enrollment")
    expected=enrollment_statement(authority_id,authority_domain,witness_id,witness_domain,
                                  witness_pin,authority_pin,enrollment_nonce)
    authenticate(enrolled,expected,authority_pub,authority_pin)
    published(raw,enrollment_sha,enrollment_url_a,enrollment_host_a,
              enrollment_url_b,enrollment_host_b,loopback_test)
    signed,raw=original(checkpoint_file,checkpoint_sha,"checkpoint")
    expected=statement(ordinal,nonce,previous059,enrollment_sha,
        hashbytes(canonical(prior)),prior["original058_sha"],prior["recovered_tip"],
        authority_pin,witness_pin,witness_id)
    auth_sha=authenticate(signed,expected,witness_pub,witness_pin)
    published(raw,checkpoint_sha,checkpoint_url_a,checkpoint_host_a,
              checkpoint_url_b,checkpoint_host_b,loopback_test)
    return {"domain":DOMAIN,"status":"SIGNED_MONOTONIC_CHECKPOINT_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"predecessor":previous059,
            "enrollment_sha":enrollment_sha,"proof058_sha":hashbytes(canonical(prior)),
            "original058_sha":prior["original058_sha"],"recovered_tip":prior["recovered_tip"],
            "authority_key_sha":authority_pin,"witness_key_sha":witness_pin,
            "witness_id":witness_id,"witness_pub":witness_pub,
            "checkpoint_sha":checkpoint_sha,"checkpoint_receipt_sha":auth_sha,
            "signature_hex":signed["signature_hex"],
            "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}

class Ledger:
    def __init__(self,path,witness_pub,witness_pin,authority_pin):
        self.pub=witness_pub;self.pin=witness_pin;self.admin=pin(authority_pin)
        public(witness_pub,witness_pin)
        if witness_pin==authority_pin:raise Hold("059 identity pins identical")
        p=Path(path)
        if p.is_symlink():raise Hold("059 archive ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
           ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
           predecessor TEXT NOT NULL,original BLOB NOT NULL,
           commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM receipts ORDER BY ordinal").fetchall()
        for i,(n,nonce,previous,raw,commit) in enumerate(rows,1):
            if n!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("059 monotonic predecessor gap")
            try:doc=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("059 retained original invalid") from e
            if (type(doc)!=dict or canonical(doc)!=raw or
                doc.get("domain")!=DOMAIN or doc.get("status")!="SIGNED_MONOTONIC_CHECKPOINT_MATCHED" or
                doc.get("ordinal")!=i or doc.get("nonce")!=nonce or doc.get("predecessor")!=tip or
                doc.get("witness_key_sha")!=self.pin or doc.get("witness_pub")!=self.pub or
                doc.get("authority_key_sha")!=self.admin or
                doc.get("independent_custody")!="UNVERIFIED" or
                doc.get("external_finality")!="HOLD" or doc.get("deployment")!="HOLD"):
                raise Hold("059 retained authority changed")
            stmt=statement(i,nonce,tip,doc["enrollment_sha"],doc["proof058_sha"],
                doc["original058_sha"],doc["recovered_tip"],self.admin,self.pin,doc["witness_id"])
            authenticate({"statement":stmt,"public_key_hex":self.pub,
                          "signature_hex":doc["signature_hex"],
                          "receipt_sha":doc["checkpoint_receipt_sha"]},stmt,self.pub,self.pin)
            if hashbytes(raw+tip.encode())!=commit:raise Hold("059 retained commitment altered")
            tip=commit
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("059 trusted monotonic highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if (type(proof)!=dict or proof.get("domain")!=DOMAIN or
            proof.get("status")!="SIGNED_MONOTONIC_CHECKPOINT_MATCHED" or
            proof.get("independent_custody")!="UNVERIFIED" or
            proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
            raise Hold("059 nonpromoting signed original required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("059 stale or competing predecessor")
            if self.db.execute("SELECT 1 FROM receipts WHERE nonce=?",(proof.get("nonce"),)).fetchone():
                raise Hold("059 replayed challenge")
            if (proof.get("witness_key_sha")!=self.pin or proof.get("witness_pub")!=self.pub
                or proof.get("authority_key_sha")!=self.admin):
                raise Hold("059 substituted enrolled witness")
            stmt=statement(proof["ordinal"],proof["nonce"],state["tip"],
                proof["enrollment_sha"],proof["proof058_sha"],proof["original058_sha"],
                proof["recovered_tip"],self.admin,self.pin,proof["witness_id"])
            authenticate({"statement":stmt,"public_key_hex":self.pub,
                          "signature_hex":proof["signature_hex"],
                          "receipt_sha":proof["checkpoint_receipt_sha"]},stmt,self.pub,self.pin)
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (state["count"]+1,proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"MONOTONIC_WITNESS_RETAINED","ordinal":state["count"]+1,
                    "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
