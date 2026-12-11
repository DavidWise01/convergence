"""CONVERGENCE-035 — locally simulated dual-signed Ed25519 key succession.

Only public keys are retained. Two private-key signatures authorize rotation.
Whole-database rollback needs an independently retained expected chain tip.
No external custody or original HJC-125 evidence is asserted.
"""
import hashlib,json,sqlite3,re
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN="convergence.ed25519-key-succession/035"
HEX=re.compile(r"[0-9a-f]{64}\Z")
class Hold(ValueError):pass

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def sha(data):return hashlib.sha256(data).hexdigest()

def hex64(value):
    if type(value)!=str or HEX.fullmatch(value) is None:
        raise Hold("035 invalid SHA256")
    return value

def key_bytes(value):
    if type(value)!=str or len(value)!=64:
        raise Hold("035 invalid public key")
    try:raw=bytes.fromhex(value)
    except ValueError as exc:raise Hold("035 invalid public key") from exc
    if len(raw)!=32:raise Hold("035 wrong key length")
    return raw

def verify_sig(public_hex,statement,signature_hex):
    try:
        raw=key_bytes(public_hex)
        if type(signature_hex)!=str or len(signature_hex)!=128:
            raise ValueError("signature size")
        sig=bytes.fromhex(signature_hex)
        Ed25519PublicKey.from_public_bytes(raw).verify(sig,canonical(statement))
    except (InvalidSignature,ValueError,TypeError) as exc:
        raise Hold("035 signature invalid") from exc

def rotation_statement(epoch,nonce,old_pub,new_pub,predecessor):
    if type(epoch)!=int or epoch<1:raise Hold("035 invalid epoch")
    if type(nonce)!=str or not (16<=len(nonce)<=128) or not re.fullmatch("[A-Za-z0-9_-]+",nonce):
        raise Hold("035 invalid one-use challenge")
    hex64(predecessor)
    old=key_bytes(old_pub);new=key_bytes(new_pub)
    if old==new:raise Hold("035 same-key rotation forbidden")
    return {"domain":DOMAIN,"epoch":epoch,"nonce":nonce,
            "old_public_key":old_pub,"new_public_key":new_pub,
            "predecessor":predecessor}

def genesis(public_hex):
    return sha(canonical({"domain":DOMAIN,"genesis_public_key":public_hex}))

class KeyLedger:
    def __init__(self,path,genesis_public_hex):
        key_bytes(genesis_public_hex)
        self.path=Path(path)
        if self.path.is_symlink():raise Hold("035 ledger symlink")
        self.genesis_key=genesis_public_hex
        self.db=sqlite3.connect(str(self.path),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS enrollment (
            id INTEGER PRIMARY KEY CHECK(id=1),
            original_public_key TEXT NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS rotations (
            epoch INTEGER PRIMARY KEY, nonce TEXT NOT NULL UNIQUE,
            predecessor TEXT NOT NULL, statement_blob BLOB NOT NULL,
            old_signature TEXT NOT NULL, new_signature TEXT NOT NULL,
            commitment TEXT NOT NULL UNIQUE)""")
        row=self.db.execute("SELECT original_public_key FROM enrollment WHERE id=1").fetchone()
        if row is None:
            self.db.execute("INSERT INTO enrollment VALUES(1,?)",(genesis_public_hex,))
        elif row[0]!=genesis_public_hex:
            self.db.close()
            raise Hold("035 enrolled genesis key substituted")
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*a):self.close()
    def audit(self,expected_tip=None):
        row=self.db.execute("SELECT original_public_key FROM enrollment WHERE id=1").fetchone()
        if row is None or row[0]!=self.genesis_key:
            raise Hold("035 original enrollment missing or substituted")
        prior=genesis(self.genesis_key);current=self.genesis_key
        rows=self.db.execute("""SELECT epoch,nonce,predecessor,statement_blob,
            old_signature,new_signature,commitment FROM rotations ORDER BY epoch""").fetchall()
        history=[current]
        for i,(epoch,nonce,pred,blob,oldsig,newsig,commitment) in enumerate(rows,1):
            if type(epoch)!=int or epoch!=i or pred!=prior or type(blob)!=bytes:
                raise Hold("035 key succession discontinuity")
            try:statement=json.loads(blob)
            except (ValueError,UnicodeError) as exc:raise Hold("035 malformed rotation") from exc
            required=rotation_statement(epoch,nonce,current,
                                        statement.get("new_public_key"),prior)
            if statement!=required or canonical(statement)!=blob:
                raise Hold("035 rotation bytes or former authority substituted")
            verify_sig(current,statement,oldsig)
            verify_sig(statement["new_public_key"],statement,newsig)
            receipt={"statement":statement,"old_signature":oldsig,
                     "new_signature":newsig}
            if sha(canonical(receipt))!=commitment:
                raise Hold("035 retained receipt commitment changed")
            current=statement["new_public_key"];prior=commitment;history.append(current)
        if expected_tip is not None and hex64(expected_tip)!=prior:
            raise Hold("035 highwater rollback or competing checkpoint")
        return {"epoch":len(rows),"tip":prior,"current_public_key":current,
                "historical_public_keys":history}
    def rotate(self,statement,old_signature,new_signature,expected_tip):
        hex64(expected_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if type(statement)==dict and type(statement.get("nonce"))==str and self.db.execute("SELECT 1 FROM rotations WHERE nonce=?",(statement["nonce"],)).fetchone():
                raise Hold("035 one-use challenge replay")
            if type(statement)!=dict or set(statement)!={
                "domain","epoch","nonce","old_public_key","new_public_key","predecessor"}:
                raise Hold("035 rotation schema mismatch")
            required=rotation_statement(state["epoch"]+1,statement["nonce"],
                                        state["current_public_key"],
                                        statement["new_public_key"],state["tip"])
            if statement!=required:
                raise Hold("035 stale or competing key rotation")
            verify_sig(state["current_public_key"],required,old_signature)
            verify_sig(required["new_public_key"],required,new_signature)
            receipt={"statement":required,"old_signature":old_signature,
                     "new_signature":new_signature}
            commitment=sha(canonical(receipt))
            self.db.execute("INSERT INTO rotations VALUES(?,?,?,?,?,?,?)",(
                required["epoch"],required["nonce"],state["tip"],
                canonical(required),old_signature,new_signature,commitment))
            self.db.execute("COMMIT")
            return {"status":"LOCAL_DUAL_SIGNED_ROTATION","epoch":required["epoch"],
                    "tip":commitment,"revoked_for_new_receipts":required["old_public_key"],
                    "active_public_key":required["new_public_key"],
                    "external_custody":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
    def verify_receipt(self,epoch,statement,signature,expected_tip,
                       historical=False):
        state=self.audit(expected_tip)
        if type(epoch)!=int or epoch<0 or epoch>state["epoch"]:
            raise Hold("035 receipt epoch invalid")
        if not historical and epoch!=state["epoch"]:
            raise Hold("035 revoked key not authorized for new receipts")
        key=state["historical_public_keys"][epoch]
        if type(statement)!=dict or statement.get("domain")!="convergence.receipt/035" or statement.get("epoch")!=epoch:
            raise Hold("035 receipt epoch/domain mismatch")
        verify_sig(key,statement,signature)
        return {"status":"HISTORICAL_SIGNATURE_VALID" if historical else "ACTIVE_SIGNATURE_VALID",
                "authority_epoch":epoch,"external_custody":"HOLD"}
