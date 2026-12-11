"""CONVERGENCE-031 — local durable reconstruction-witness succession.

Every admission replays source and certificate independently (replay030).
SQLite WAL FULL writes preserve local transaction behavior, but not external
custody, historical originality, or protection against whole-file rollback.
A caller MUST retain/pin the returned chain tip outside this database.
"""
import hashlib,json,re,sqlite3
from pathlib import Path
from replay030 import replay

GENESIS=hashlib.sha256(b"CONVERGENCE-031/local-witness-genesis/v1").hexdigest()
DOMAIN="CONVERGENCE-031/reconstruction-witness/v1"
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
HEX=re.compile(r"[0-9a-f]{64}\Z")

class Hold(ValueError):pass

def hash_obj(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()

def check_sha(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("031 invalid pinned SHA-256")
    return x

class Registry:
    def __init__(self,path):
        self.path=Path(path)
        if self.path.is_symlink():raise Hold("031 registry symlink forbidden")
        self.db=sqlite3.connect(str(self.path),timeout=10,isolation_level=None)
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("""CREATE TABLE IF NOT EXISTS accepted(
                ordinal INTEGER PRIMARY KEY,
                nonce TEXT NOT NULL UNIQUE,
                predecessor TEXT NOT NULL,
                source_sha TEXT NOT NULL,
                certificate_sha TEXT NOT NULL,
                pair_sha TEXT NOT NULL UNIQUE,
                joint_rank INTEGER NOT NULL,
                common_kernel INTEGER NOT NULL,
                unique_reconstruction INTEGER NOT NULL,
                commitment TEXT NOT NULL UNIQUE
            )""")
        except BaseException:
            self.db.close();raise
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def audit(self,expected_tip=None):
        rows=self.db.execute("""SELECT ordinal,nonce,predecessor,
            source_sha,certificate_sha,pair_sha,joint_rank,common_kernel,
            unique_reconstruction,commitment FROM accepted ORDER BY ordinal""").fetchall()
        prev=GENESIS
        for i,row in enumerate(rows,1):
            ordinal,nonce,predecessor,source,cert,pair,rank,nullity,unique,commit=row
            if type(ordinal)!=int or ordinal!=i or predecessor!=prev:
                raise Hold("031 retained predecessor/ordinal discontinuity")
            if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
                raise Hold("031 malformed historical nonce")
            for value in (source,cert,pair,commit):check_sha(value)
            if pair!=hash_obj({"source_sha":source,"certificate_sha":cert}):
                raise Hold("031 source-certificate pair corruption")
            if (type(rank)!=int or type(nullity)!=int or
                type(unique)!=int or unique not in (0,1) or
                rank<0 or nullity<0 or unique!=int(nullity==0)):
                raise Hold("031 rank/nullity inconsistency")
            body={"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
                "predecessor":predecessor,"source_sha":source,
                "certificate_sha":cert,"pair_sha":pair,
                "joint_rank":rank,"common_kernel":nullity,
                "unique_reconstruction":bool(unique)}
            if hash_obj(body)!=commit:
                raise Hold("031 retained entry commitment changed")
            prev=commit
        if expected_tip is not None and check_sha(expected_tip)!=prev:
            raise Hold("031 retained highwater rollback")
        return {"count":len(rows),"tip":prev}
    def admit(self,source_path,source_sha,cert_path,cert_sha,nonce,expected_tip,
              count=6,dimension=32,individual_rank=29):
        if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
            raise Hold("031 invalid one-use challenge")
        check_sha(expected_tip);check_sha(source_sha);check_sha(cert_sha)
        for p in (source_path,cert_path):
            if self.path.resolve()==Path(p).resolve():
                raise Hold("031 registry cannot be source or certificate")
        # Independent 030 replays and calculates exact rank before local admission.
        verdict=replay(source_path,source_sha,cert_path,cert_sha,
                       count=count,dim=dimension,individual_rank=individual_rank)
        pair=hash_obj({"source_sha":source_sha,"certificate_sha":cert_sha})
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if self.db.execute("SELECT 1 FROM accepted WHERE nonce=?",(nonce,)).fetchone():
                raise Hold("031 one-use challenge replay")
            if self.db.execute("SELECT 1 FROM accepted WHERE pair_sha=?",(pair,)).fetchone():
                raise Hold("031 source-certificate pair replay")
            ordinal=state["count"]+1
            body={"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,
                  "predecessor":state["tip"],"source_sha":source_sha,
                  "certificate_sha":cert_sha,"pair_sha":pair,
                  "joint_rank":verdict["joint_rank"],
                  "common_kernel":verdict["common_kernel_dimension"],
                  "unique_reconstruction":verdict["unique_reconstruction"]}
            commitment=hash_obj(body)
            self.db.execute("INSERT INTO accepted VALUES(?,?,?,?,?,?,?,?,?,?)",(
                ordinal,nonce,state["tip"],source_sha,cert_sha,pair,
                verdict["joint_rank"],verdict["common_kernel_dimension"],
                int(verdict["unique_reconstruction"]),commitment))
            self.db.execute("COMMIT")
            return {"status":"LOCAL_EXACT_WITNESS_RETAINED",
                    "ordinal":ordinal,"tip":commitment,
                    "joint_rank":verdict["joint_rank"],
                    "common_kernel_dimension":verdict["common_kernel_dimension"],
                    "unique_reconstruction":verdict["unique_reconstruction"],
                    "independent_custody":"HOLD","original_HJC125":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
