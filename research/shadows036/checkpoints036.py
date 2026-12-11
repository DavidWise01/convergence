"""CONVERGENCE-036 signed epoch/highwater checkpoints (local simulation).

A caller must retain the key-ledger tip AND checkpoint tip independently of
both SQLite files. Same-machine Ed25519 signatures are not external custody.
"""
import json, sqlite3, re
from pathlib import Path
from keyledger035 import KeyLedger,Hold,canonical,sha,genesis,hex64,verify_sig,key_bytes

DOMAIN="convergence.signed-highwater/036"
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")

def statement(sequence,nonce,epoch,authority_tip,public_hex,predecessor):
    if type(sequence)!=int or sequence<1 or type(epoch)!=int or epoch<0:
        raise Hold("036 invalid sequence or epoch")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("036 invalid challenge")
    hex64(authority_tip);hex64(predecessor);key_bytes(public_hex)
    return {"domain":DOMAIN,"sequence":sequence,"nonce":nonce,
            "authority_epoch":epoch,"authority_tip":authority_tip,
            "public_key":public_hex,"predecessor":predecessor}

def checkpoint_genesis(enrolled_public):
    key_bytes(enrolled_public)
    return sha(canonical({"domain":DOMAIN,"genesis_key":enrolled_public}))

class Checkpoints:
    def __init__(self,path,keyledger):
        self.path=Path(path)
        if self.path.is_symlink() or self.path.resolve()==keyledger.path.resolve():
            raise Hold("036 checkpoint path invalid")
        self.keys=keyledger
        self.db=sqlite3.connect(str(self.path),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS checkpoints(
            sequence INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
            payload BLOB NOT NULL,signature TEXT NOT NULL,
            commitment TEXT NOT NULL UNIQUE)""")
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def authority(self,expected_authority_tip=None):
        verified=self.keys.audit(expected_authority_tip)
        tips=[genesis(self.keys.genesis_key)]
        tips.extend(row[0] for row in self.keys.db.execute(
            "SELECT commitment FROM rotations ORDER BY epoch").fetchall())
        return verified,tips
    def audit(self,expected_checkpoint_tip=None,expected_authority_tip=None,
              require_current=False):
        keys,tips=self.authority(expected_authority_tip)
        prior=checkpoint_genesis(self.keys.genesis_key)
        rows=self.db.execute("SELECT sequence,nonce,payload,signature,commitment FROM checkpoints ORDER BY sequence").fetchall()
        previous_epoch=-1
        for i,(seq,nonce,blob,signature,commitment) in enumerate(rows,1):
            if type(blob)!=bytes:
                raise Hold("036 invalid retained checkpoint bytes")
            try:payload=json.loads(blob)
            except (ValueError,UnicodeError) as exc:raise Hold("036 malformed retained checkpoint") from exc
            if type(payload)!=dict or canonical(payload)!=blob:
                raise Hold("036 noncanonical retained checkpoint")
            epoch=payload.get("authority_epoch")
            if type(epoch)!=int or epoch<previous_epoch or epoch>keys["epoch"]:
                raise Hold("036 stale or future checkpoint epoch")
            required=statement(seq,nonce,epoch,tips[epoch],
                               keys["historical_public_keys"][epoch],prior)
            if payload!=required:
                raise Hold("036 substituted epoch, key or predecessor")
            verify_sig(required["public_key"],required,signature)
            if sha(canonical({"statement":required,"signature":signature}))!=commitment:
                raise Hold("036 checkpoint commitment corrupted")
            prior=commitment;previous_epoch=epoch
        if expected_checkpoint_tip is not None and hex64(expected_checkpoint_tip)!=prior:
            raise Hold("036 checkpoint rollback or competing tip")
        if require_current and (not rows or previous_epoch!=keys["epoch"]):
            raise Hold("036 signed checkpoint stale relative to active key")
        return {"count":len(rows),"tip":prior,"active_epoch":keys["epoch"],
                "latest_checkpoint_epoch":previous_epoch,"external_custody":"HOLD"}
    def issue(self,nonce,private_signer,expected_authority_tip,expected_checkpoint_tip):
        hex64(expected_authority_tip);hex64(expected_checkpoint_tip)
        # Signer kept outside this ledger, only its public key checked.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_checkpoint_tip,expected_authority_tip)
            if self.db.execute("SELECT 1 FROM checkpoints WHERE nonce=?",(nonce,)).fetchone():
                raise Hold("036 one-use checkpoint challenge replay")
            keys,_=self.authority(expected_authority_tip)
            current_key=private_signer.public_key().public_bytes_raw().hex()
            if current_key!=keys["current_public_key"]:
                raise Hold("036 signer identity or revoked epoch mismatch")
            payload=statement(state["count"]+1,nonce,keys["epoch"],keys["tip"],
                              current_key,state["tip"])
            sig=private_signer.sign(canonical(payload)).hex()
            verify_sig(current_key,payload,sig)
            commit=sha(canonical({"statement":payload,"signature":sig}))
            self.db.execute("INSERT INTO checkpoints VALUES(?,?,?,?,?)",(
                payload["sequence"],nonce,canonical(payload),sig,commit))
            self.db.execute("COMMIT")
            return {"status":"LOCAL_SIGNED_CHECKPOINT","count":payload["sequence"],
                    "tip":commit,"epoch":payload["authority_epoch"],
                    "external_custody":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
