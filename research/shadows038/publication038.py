"""CONVERGENCE-038: two pinned publication readbacks + retained consumption.

Readbacks are supplied files; declared source labels are metadata, NOT
cryptographic evidence of independent host or third-party control.
No signing, publishing, fetching, or automatic finality in this module.
"""
import hashlib,json,re,sqlite3
from pathlib import Path
from enrollment037 import (Hold,canonical,digest,pin,read_pinned,
                           load_json_bytes,verify as verify037)

SCHEMA="convergence.publication-readback/038"
GENESIS=digest(b"CONVERGENCE-038-consumption-genesis-v1")
LABEL=re.compile(r"[A-Za-z0-9._:/-]{8,180}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")

def read_snapshot(path,trusted_sha):
    raw=read_pinned(path,trusted_sha,"publication snapshot",2_000_000)
    doc=load_json_bytes(raw,"publication snapshot")
    if type(doc)!=dict or set(doc)!={"schema","origin_label","receipt_sha256","receipt_hex"} or doc["schema"]!=SCHEMA:
        raise Hold("038 snapshot schema mismatch")
    if type(doc["origin_label"])!=str or LABEL.fullmatch(doc["origin_label"]) is None:
        raise Hold("038 invalid publication origin label")
    pin(doc["receipt_sha256"])
    if type(doc["receipt_hex"])!=str or len(doc["receipt_hex"])>2_000_000:
        raise Hold("038 invalid published receipt encoding")
    try:receipt=bytes.fromhex(doc["receipt_hex"])
    except ValueError as exc:raise Hold("038 invalid published receipt encoding") from exc
    if digest(receipt)!=doc["receipt_sha256"]:
        raise Hold("038 published receipt byte mismatch")
    return doc,receipt

def compare(snapshot_a,pin_a,snapshot_b,pin_b,receipt_path,receipt_sha):
    first,ra=read_snapshot(snapshot_a,pin_a)
    second,rb=read_snapshot(snapshot_b,pin_b)
    if Path(snapshot_a).resolve()==Path(snapshot_b).resolve() or first["origin_label"]==second["origin_label"]:
        raise Hold("038 separate publication readback sources required")
    if ra!=rb or digest(ra)!=receipt_sha:
        raise Hold("038 competing publication readbacks")
    original=read_pinned(receipt_path,receipt_sha,"original witness receipt")
    if original!=ra:raise Hold("038 published receipt differs from original")
    return {"published_sha256":receipt_sha,
            "snapshot_a_sha256":pin_a,"snapshot_b_sha256":pin_b,
            "readback_labels":[first["origin_label"],second["origin_label"]]}

def qualify(enroll,enroll_sha,receipt,receipt_sha,source,source_sha,cert,cert_sha,
            authority_tip,checkpoint_tip,nonce,snapshot_a,pin_a,snapshot_b,pin_b):
    proof=verify037(enroll,enroll_sha,receipt,receipt_sha,source,source_sha,
                    cert,cert_sha,authority_tip,checkpoint_tip,nonce)
    publication=compare(snapshot_a,pin_a,snapshot_b,pin_b,receipt,receipt_sha)
    return {"status":"TWO_PINNED_PUBLICATION_READBACKS",
            "verified_037":proof["status"],"publication":publication,
            "external_source_independence":"UNVERIFIED",
            "external_finality":"HOLD","original_HJC125":"HOLD"}

def record_body(ordinal,nonce,predecessor,verdict):
    if type(ordinal)!=int or ordinal<1:raise Hold("038 invalid ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("038 invalid nonce")
    pin(predecessor)
    if type(verdict)!=dict or verdict.get("status")!="TWO_PINNED_PUBLICATION_READBACKS":
        raise Hold("038 unqualified publication")
    publication=verdict.get("publication")
    if type(publication)!=dict:return_hold("038 publication missing")
    for k in ("published_sha256","snapshot_a_sha256","snapshot_b_sha256"):
        pin(publication.get(k))
    return {"domain":SCHEMA,"ordinal":ordinal,"nonce":nonce,
            "predecessor":predecessor,"receipt_sha256":publication["published_sha256"],
            "a_sha256":publication["snapshot_a_sha256"],"b_sha256":publication["snapshot_b_sha256"]}

def return_hold(message):raise Hold(message)

class Consumption:
    def __init__(self,path):
        p=Path(path)
        if p.is_symlink():raise Hold("038 consumption database symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS consumed(
            ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
            predecessor TEXT NOT NULL,body BLOB NOT NULL,
            commitment TEXT UNIQUE NOT NULL)""")
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def audit(self,expected_tip=None):
        previous=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,body,commitment FROM consumed ORDER BY ordinal").fetchall()
        for index,(ordinal,nonce,predecessor,blob,commitment) in enumerate(rows,1):
            if ordinal!=index or predecessor!=previous or type(blob)!=bytes:
                raise Hold("038 retained predecessor discontinuity")
            body=load_json_bytes(blob,"consumed record")
            if (type(body)!=dict or set(body)!={
                "domain","ordinal","nonce","predecessor","receipt_sha256","a_sha256","b_sha256"} or
                body["domain"]!=SCHEMA or body["ordinal"]!=ordinal or
                body["nonce"]!=nonce or body["predecessor"]!=previous):
                raise Hold("038 retained consumption body corruption")
            for k in ("receipt_sha256","a_sha256","b_sha256"):pin(body[k])
            if digest(blob)!=commitment:raise Hold("038 retained commitment mismatch")
            previous=commitment
        if expected_tip is not None and pin(expected_tip)!=previous:
            raise Hold("038 consumed highwater rollback or competition")
        return {"count":len(rows),"tip":previous}
    def consume(self,verdict,nonce,expected_tip):
        pin(expected_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if self.db.execute("SELECT 1 FROM consumed WHERE nonce=?",(nonce,)).fetchone():
                raise Hold("038 durable nonce replay")
            body=record_body(state["count"]+1,nonce,state["tip"],verdict)
            raw=canonical(body);commitment=digest(raw)
            self.db.execute("INSERT INTO consumed VALUES(?,?,?,?,?)",
                            (body["ordinal"],nonce,state["tip"],raw,commitment))
            self.db.execute("COMMIT")
            return {"status":"LOCAL_PUBLICATION_CONSUMPTION_RETAINED",
                    "ordinal":body["ordinal"],"tip":commitment,
                    "external_finality":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
