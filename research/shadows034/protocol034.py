"""CONVERGENCE-034: locally simulated Ed25519 signed witness receipts.

Never call a local simulated witness an independent external custodian.
A trusted public-key fingerprint must be supplied separately.
"""
import hashlib,json,os,sqlite3,sys,tempfile
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey,Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from coordinator033 import local_request,exact_witness_ack
from witness033 import canonical,Hold

DOMAIN="convergence.authenticated-ack/034"
def h(b):return hashlib.sha256(b).hexdigest()

def pinned_public(path,pin):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise Hold("034 public key unavailable")
    raw=p.read_bytes()
    if len(raw)!=32 or type(pin)!=str or len(pin)!=64 or h(raw)!=pin:
        raise Hold("034 enrolled public key mismatch")
    return Ed25519PublicKey.from_public_bytes(raw)

def private_key(path,pub_path,pin):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise Hold("034 signer private key unavailable")
    raw=p.read_bytes()
    if len(raw)!=32:raise Hold("034 invalid private key bytes")
    key=Ed25519PrivateKey.from_private_bytes(raw)
    actual=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    pinned_public(pub_path,pin)
    if h(actual)!=pin:raise Hold("034 signer identity substitution")
    return key

def statement(request,ack,pin):
    if (request["local_tip"]!=ack["local_tip"] or
        ack["request_sha"]!=h(canonical(request)) or
        ack["ack_sha"]!=ack["witness_tip"]):
        raise Hold("034 source or witness binding mismatch")
    return {"domain":DOMAIN,"ordinal":request["ordinal"],"nonce":request["nonce"],
            "local_tip":request["local_tip"],"request_sha":ack["request_sha"],
            "witness_tip":ack["witness_tip"],"public_key_sha256":pin,
            "ack_sha256":h(canonical(ack))}

def verify(envelope,request,ack,pub_path,pin):
    pub=pinned_public(pub_path,pin)
    if type(envelope)!=dict or set(envelope)!={"statement","signature_hex"}:
        raise Hold("034 envelope malformed")
    if envelope["statement"]!=statement(request,ack,pin):
        raise Hold("034 signed statement differs from original source")
    try:
        signature=bytes.fromhex(envelope["signature_hex"])
        if len(signature)!=64:raise ValueError("length")
        pub.verify(signature,canonical(envelope["statement"]))
    except (InvalidSignature,ValueError,TypeError) as e:
        raise Hold("034 signature invalid") from e
    return True

class SignedReceiptStore:
    def __init__(self,path):
        self.path=Path(path)
        if self.path.is_symlink():raise Hold("034 signed receipt DB symlink")
        self.db=sqlite3.connect(str(self.path),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          request_sha TEXT UNIQUE NOT NULL,public_key_sha TEXT NOT NULL,
          signed_json BLOB NOT NULL,signed_sha TEXT UNIQUE NOT NULL)""")
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def retain_once(self,request,ack,private_path,pub_path,pin):
        key=private_key(private_path,pub_path,pin)
        body=statement(request,ack,pin)
        envelope={"statement":body,"signature_hex":key.sign(canonical(body)).hex()}
        verify(envelope,request,ack,pub_path,pin)
        raw=canonical(envelope)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if self.db.execute("SELECT 1 FROM receipts").fetchone():
                raise Hold("034 signed witness receipt already consumed")
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?)",
                            (request["ordinal"],request["nonce"],ack["request_sha"],pin,raw,h(raw)))
            self.db.execute("COMMIT")
            return envelope
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
    def read_exact(self,request,ack,pub_path,pin):
        rows=self.db.execute("""SELECT ordinal,nonce,request_sha,public_key_sha,
                                signed_json,signed_sha FROM receipts""").fetchall()
        if len(rows)!=1:raise Hold("034 retained signed receipt unavailable or competing")
        ordinal,nonce,request_sha,pinned,raw,digest=rows[0]
        if (ordinal!=request["ordinal"] or nonce!=request["nonce"] or
            request_sha!=ack["request_sha"] or pinned!=pin or h(raw)!=digest):
            raise Hold("034 retained witness bytes or key substituted")
        try:envelope=json.loads(raw)
        except (ValueError,TypeError) as exc:raise Hold("034 corrupt signed receipt") from exc
        if canonical(envelope)!=raw:raise Hold("034 noncanonical signed receipt")
        verify(envelope,request,ack,pub_path,pin)
        return raw

def local_store(path,raw):
    p=Path(path)
    if p.is_symlink() or p.exists():raise Hold("034 local signed acknowledgment already exists")
    fd,tmp=tempfile.mkstemp(prefix=".sig034-",dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if p.exists():raise Hold("034 competing local signed acknowledgment")
        os.replace(tmp,p)
        dfd=os.open(p.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
        try:os.fsync(dfd)
        finally:os.close(dfd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def context(db,cp,witness):
    request=local_request(db,cp)
    ack=exact_witness_ack(witness,request)
    return request,ack

def status(db,cp,witness,signed_db,local_ack,pub_path,pin):
    request,ack=context(db,cp,witness)
    with SignedReceiptStore(signed_db) as store:
        raw=store.read_exact(request,ack,pub_path,pin)
    p=Path(local_ack)
    if not p.exists():return "HOLD_SIGNED_LOCAL_COPY_ABSENT"
    if p.is_symlink() or p.read_bytes()!=raw:
        raise Hold("034 local signed acknowledgment substituted")
    return "SIMULATED_SIGNED_ACK_MATCHED_CUSTODY_HOLD"

def issue(db,cp,witness,signed_db,local_ack,private_path,pub_path,pin,interrupt="none"):
    if interrupt not in ("none","after_witness_sign","after_local_copy"):
        raise Hold("034 unknown interruption point")
    request,ack=context(db,cp,witness)
    with SignedReceiptStore(signed_db) as store:
        store.retain_once(request,ack,private_path,pub_path,pin)
        raw=store.read_exact(request,ack,pub_path,pin)
    if interrupt=="after_witness_sign":os._exit(91)
    local_store(local_ack,raw)
    if interrupt=="after_local_copy":os._exit(92)
    if status(db,cp,witness,signed_db,local_ack,pub_path,pin)!="SIMULATED_SIGNED_ACK_MATCHED_CUSTODY_HOLD":
        raise Hold("034 post-write readback mismatch")
    return {"status":"SIMULATED_SIGNED_ACK_MATCHED_CUSTODY_HOLD","signed_sha256":h(raw)}

def reconcile(db,cp,witness,signed_db,local_ack,pub_path,pin):
    request,ack=context(db,cp,witness)
    with SignedReceiptStore(signed_db) as store:
        raw=store.read_exact(request,ack,pub_path,pin)
    if Path(local_ack).exists():raise Hold("034 acknowledgment already reconciled")
    local_store(local_ack,raw)
    if status(db,cp,witness,signed_db,local_ack,pub_path,pin)!="SIMULATED_SIGNED_ACK_MATCHED_CUSTODY_HOLD":
        raise Hold("034 reconciliation readback mismatch")
    return {"status":"SIMULATED_SIGNED_ACK_MATCHED_CUSTODY_HOLD","signed_sha256":h(raw)}

def cli(args):
    try:
        if len(args)<2:raise Hold("034 usage: issue|reconcile|status ...")
        action=args[1]
        if action=="issue" and len(args) in (10,11):
            _,_,db,cp,witness,signed_db,local_ack,private_path,pub_path,pin,*tail=args
            result=issue(db,cp,witness,signed_db,local_ack,private_path,pub_path,pin,
                         tail[0] if tail else "none")
        elif action in ("reconcile","status") and len(args)==9:
            _,_,db,cp,witness,signed_db,local_ack,pub_path,pin=args
            result=(reconcile if action=="reconcile" else status)(
                db,cp,witness,signed_db,local_ack,pub_path,pin)
        else:raise Hold("034 wrong CLI arguments")
        print(json.dumps(result,sort_keys=True));return 0
    except (Hold,OSError,ValueError,KeyError,TypeError) as exc:
        print("HOLD: "+str(exc),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(cli(sys.argv))
