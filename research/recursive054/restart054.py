"""CONVERGENCE-054 — out-of-band identity provenance and restart highwater.

This module verifies original 053 evidence, a separately signed administrator
identity certificate, and a recovery witness's domain-separated acknowledgment.
Production code never signs, creates identities, or claims independent custody.
"""
import json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from compare043 import canonical,hashbytes,digest
from crossdomain053 import qualify as qualify053,Ledger as Ledger053,Hold as Hold053
from enrollment037 import read_pinned,Hold as ReadHold
from remote039 import fetch_pinned

DOMAIN="convergence.restart-highwater/054"
IDENTITY="convergence.out-of-band-identity/054"
GENESIS=hashbytes(b"CONVERGENCE-054/restart-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_.:-]{8,120}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("054 invalid SHA256 pin")
    return x
def name(x):
    if type(x)!=str or ID.fullmatch(x) is None:raise Hold("054 invalid identity")
    return x
def key(pub,sha):
    pin(sha)
    if type(pub)!=str or len(pub)!=64:raise Hold("054 invalid public key")
    try:raw=bytes.fromhex(pub)
    except ValueError as exc:raise Hold("054 invalid public key") from exc
    if len(raw)!=32 or hashbytes(raw)!=sha:raise Hold("054 substituted trust anchor")
    return raw

def identity_statement(issuer,issuer_domain,administrator,administrator_domain,
                       administrator_sha,recovery_sha,nonce):
    for x in (issuer,issuer_domain,administrator,administrator_domain):name(x)
    for x in (administrator_sha,recovery_sha):pin(x)
    if len({administrator_sha,recovery_sha})!=2 or issuer==administrator or issuer_domain==administrator_domain:
        raise Hold("054 out-of-band identity separation violated")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("054 identity nonce invalid")
    return {"domain":IDENTITY,"issuer_id":issuer,"issuer_domain":issuer_domain,
            "administrator_id":administrator,"administrator_domain":administrator_domain,
            "administrator_key_sha":administrator_sha,"recovery_key_sha":recovery_sha,
            "nonce":nonce,"scope":"IDENTITY_ONLY","execute":False,
            "independence":"UNVERIFIED"}

def checkpoint(ordinal,nonce,predecessor,proof053_sha,retained053_tip,
               checkpoint053_sha,retained052_tip,identity_sha,
               administrator_sha,recovery_sha,issuer_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("054 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("054 invalid one-use nonce")
    for x in (predecessor,proof053_sha,retained053_tip,checkpoint053_sha,
              retained052_tip,identity_sha,administrator_sha,recovery_sha,issuer_sha):pin(x)
    if len({administrator_sha,recovery_sha,issuer_sha})!=3:
        raise Hold("054 separate key pins required")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,"predecessor":predecessor,
            "proof053_sha":proof053_sha,"retained053_tip":retained053_tip,
            "checkpoint053_sha":checkpoint053_sha,"retained052_tip":retained052_tip,
            "identity_sha":identity_sha,"administrator_key_sha":administrator_sha,
            "recovery_key_sha":recovery_sha,"issuer_key_sha":issuer_sha,
            "scope":"RESTART_READBACK_ONLY","execute":False,
            "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def verify_signature(doc,expected,pub,pubpin):
    raw=key(pub,pubpin)
    if type(doc)!=dict or set(doc)!={"statement","signature_hex"} or doc["statement"]!=expected:
        raise Hold("054 signed source or authority changed")
    sig=doc["signature_hex"]
    try:
        if type(sig)!=str or len(sig)!=128:raise ValueError("signature encoding")
        Ed25519PublicKey.from_public_bytes(raw).verify(bytes.fromhex(sig),canonical(expected))
    except (ValueError,InvalidSignature) as exc:raise Hold("054 signature rejected") from exc
    return digest(doc)

def original(path,sha,label):
    pin(sha)
    try:raw=read_pinned(path,sha,"054 "+label,180000)
    except (ReadHold,OSError) as exc:raise Hold("054 pinned "+label+" original unavailable") from exc
    try:doc=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("054 original "+label+" malformed") from exc
    if type(doc)!=dict or canonical(doc)!=raw:raise Hold("054 noncanonical original "+label)
    return doc,raw

def remote(raw,sha,url_a,host_a,url_b,host_b,loopback=False):
    if url_a==url_b:raise Hold("054 duplicate publication URL")
    try:
        a=fetch_pinned(url_a,sha,[host_a],loopback)
        b=fetch_pinned(url_b,sha,[host_b],loopback)
    except ReadHold as exc:raise Hold("054 original remote readback failed") from exc
    if raw!=a or raw!=b:raise Hold("054 original remote readback conflict")

def qualify(inputs053,archive053_path,trusted_053_tip,
            identity_path,identity_sha,identity_nonce,
            issuer_id,issuer_domain,issuer_pub,issuer_pin,
            administrator_id,administrator_domain,
            recovery_pub,recovery_pin,
            identity_url_a,identity_host_a,identity_url_b,identity_host_b,
            recovery_path,recovery_sha,ordinal,nonce,previous054,
            recovery_url_a,recovery_host_a,recovery_url_b,recovery_host_b,
            loopback_test=False):
    if type(inputs053)!=dict or "loopback_test" in inputs053:raise Hold("054 immutable 053 inputs required")
    for x in (trusted_053_tip,previous054):pin(x)
    key(issuer_pub,issuer_pin);key(recovery_pub,recovery_pin)
    if len({issuer_pin,recovery_pin,inputs053.get("admin_pin")})!=3:
        raise Hold("054 independent pin separation violated")
    try:
        proof053=qualify053(**dict(inputs053,loopback_test=loopback_test))
        with Ledger053(archive053_path,inputs053["custodian_public"],
                       inputs053["custodian_pin"],inputs053["admin_pin"]) as ledger:
            ledger.audit(trusted_053_tip)
            row=ledger.db.execute("SELECT body FROM receipts WHERE ordinal=?",
                                  (proof053["ordinal"],)).fetchone()
        if row is None or json.loads(row[0])!=proof053:
            raise Hold("054 original 053 evidence absent from retained highwater")
        # Explicitly reopen rather than accepting a still-open writer connection.
        with Ledger053(archive053_path,inputs053["custodian_public"],
                       inputs053["custodian_pin"],inputs053["admin_pin"]) as ledger:
            ledger.audit(trusted_053_tip)
    except (Hold053,KeyError,ValueError,TypeError,OSError) as exc:
        raise Hold("054 053 historical restart verification failed: "+str(exc)) from exc
    if proof053["administrator_key_sha"]!=inputs053["admin_pin"]:
        raise Hold("054 substituted original administrator")
    identity_doc,identity_raw=original(identity_path,identity_sha,"identity")
    identity_expected=identity_statement(issuer_id,issuer_domain,administrator_id,
        administrator_domain,proof053["administrator_key_sha"],recovery_pin,identity_nonce)
    # The claimed administrator identity is separately supplied, not learned
    # by adopting a self-asserted label from the signed document.
    if administrator_id!=inputs053["admin_id"] or administrator_domain!=inputs053["admin_domain"]:
        raise Hold("054 administrator identity provenance mismatch")
    verify_signature(identity_doc,identity_expected,issuer_pub,issuer_pin)
    remote(identity_raw,identity_sha,identity_url_a,identity_host_a,
           identity_url_b,identity_host_b,loopback_test)
    proofsha=hashbytes(canonical(proof053))
    receipt,raw=original(recovery_path,recovery_sha,"restart")
    expected=checkpoint(ordinal,nonce,previous054,proofsha,trusted_053_tip,
        proof053["checkpoint_sha"],proof053["retained052_tip"],identity_sha,
        proof053["administrator_key_sha"],recovery_pin,issuer_pin)
    verify_signature(receipt,expected,recovery_pub,recovery_pin)
    remote(raw,recovery_sha,recovery_url_a,recovery_host_a,
           recovery_url_b,recovery_host_b,loopback_test)
    return {"domain":DOMAIN,"status":"RESTART_WITNESS_CHECKPOINT_MATCHED",
            "ordinal":ordinal,"nonce":nonce,"predecessor":previous054,
            "proof053_sha":proofsha,"retained053_tip":trusted_053_tip,
            "checkpoint053_sha":proof053["checkpoint_sha"],
            "retained052_tip":proof053["retained052_tip"],
            "identity_sha":identity_sha,"recovery_original_sha":recovery_sha,
            "administrator_key_sha":proof053["administrator_key_sha"],
            "recovery_key_sha":recovery_pin,"issuer_key_sha":issuer_pin,
            "recovery_pub":recovery_pub,"signature_hex":receipt["signature_hex"],
            "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}

class Ledger:
    def __init__(self,path,recovery_pub,recovery_pin,issuer_pin,administrator_pin):
        self.pub=recovery_pub;self.recovery_pin=recovery_pin
        self.issuer_pin=pin(issuer_pin);self.admin_pin=pin(administrator_pin)
        self.public=key(recovery_pub,recovery_pin)
        if len({recovery_pin,issuer_pin,administrator_pin})!=3:raise Hold("054 duplicate trust anchor")
        path=Path(path)
        if path.is_symlink():raise Hold("054 recovery ledger symlink")
        self.db=sqlite3.connect(str(path),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
          ordinal INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
          previous TEXT NOT NULL,raw BLOB NOT NULL,commitment TEXT NOT NULL UNIQUE)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,previous,raw,commitment FROM receipts ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commitment) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("054 historical restart ancestry lost")
            try:doc=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("054 retained restart unreadable") from exc
            if (type(doc)!=dict or canonical(doc)!=raw or
                doc.get("domain")!=DOMAIN or doc.get("status")!="RESTART_WITNESS_CHECKPOINT_MATCHED" or
                doc.get("ordinal")!=i or doc.get("nonce")!=nonce or doc.get("predecessor")!=tip or
                doc.get("administrator_key_sha")!=self.admin_pin or
                doc.get("issuer_key_sha")!=self.issuer_pin or
                doc.get("recovery_key_sha")!=self.recovery_pin or
                doc.get("recovery_pub")!=self.pub or
                doc.get("independent_custody")!="UNVERIFIED" or
                doc.get("external_finality")!="HOLD" or doc.get("deployment")!="HOLD"):
                raise Hold("054 retained witness trust anchor changed")
            expected=checkpoint(i,nonce,tip,doc["proof053_sha"],doc["retained053_tip"],
                doc["checkpoint053_sha"],doc["retained052_tip"],doc["identity_sha"],
                self.admin_pin,self.recovery_pin,self.issuer_pin)
            verify_signature({"statement":expected,"signature_hex":doc["signature_hex"]},
                             expected,self.pub,self.recovery_pin)
            if hashbytes(raw+tip.encode())!=commitment:raise Hold("054 retained restart commitment changed")
            tip=commitment
        if expected_tip is not None and pin(expected_tip)!=tip:
            raise Hold("054 cross-session trusted highwater rollback")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        if (type(proof)!=dict or proof.get("domain")!=DOMAIN or
            proof.get("status")!="RESTART_WITNESS_CHECKPOINT_MATCHED" or
            proof.get("independent_custody")!="UNVERIFIED" or
            proof.get("external_finality")!="HOLD" or proof.get("deployment")!="HOLD"):
            raise Hold("054 non-promoting original required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current=self.audit(expected_tip)
            if proof.get("ordinal")!=current["count"]+1 or proof.get("predecessor")!=current["tip"]:
                raise Hold("054 stale or competing recovery predecessor")
            if self.db.execute("SELECT 1 FROM receipts WHERE nonce=?",(proof.get("nonce"),)).fetchone():
                raise Hold("054 one-use recovery nonce replay")
            if (proof.get("administrator_key_sha")!=self.admin_pin or
                proof.get("issuer_key_sha")!=self.issuer_pin or
                proof.get("recovery_key_sha")!=self.recovery_pin or proof.get("recovery_pub")!=self.pub):
                raise Hold("054 substituted recovery witness")
            expected=checkpoint(proof["ordinal"],proof["nonce"],current["tip"],
                proof["proof053_sha"],proof["retained053_tip"],proof["checkpoint053_sha"],
                proof["retained052_tip"],proof["identity_sha"],
                self.admin_pin,self.recovery_pin,self.issuer_pin)
            verify_signature({"statement":expected,"signature_hex":proof["signature_hex"]},
                expected,self.pub,self.recovery_pin)
            raw=canonical(proof);commitment=hashbytes(raw+current["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (current["count"]+1,proof["nonce"],current["tip"],raw,commitment))
            self.db.execute("COMMIT")
            return {"status":"RESTART_HIGHWATER_RETAINED","ordinal":current["count"]+1,
                    "tip":commitment,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
