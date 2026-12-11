"""CONVERGENCE-071: bounded immutable HTTPS publication evidence.

This is a publication-origin check, NOT independent administrator custody.
The original bytes, witness checkpoint and trusted tip are caller-pinned.
"""
import hashlib
import re
import sqlite3
import urllib.request
from pathlib import Path

class Hold(ValueError):
    pass

COMMIT_URL = re.compile(r"^https://raw[.]githubusercontent[.]com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/([0-9a-f]{40})/([A-Za-z0-9_./-]+)$")
MAX_ORIGINAL = 1024 * 1024

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pin(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise Hold("invalid SHA-256 pin")
    return value

def validated_url(url):
    if not isinstance(url, str):
        raise Hold("invalid URL")
    m = COMMIT_URL.fullmatch(url)
    if not m or ".." in m.group(4).split("/") or "//" in m.group(4):
        raise Hold("URL must name immutable GitHub commit")
    return url

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Hold("redirect forbidden")

def https_read(url):
    validated_url(url)
    opener = urllib.request.build_opener(NoRedirect())
    req = urllib.request.Request(url, headers={"Accept": "application/octet-stream", "User-Agent":"convergence-071/1"})
    with opener.open(req, timeout=15) as response:
        if response.status != 200 or response.geturl() != url:
            raise Hold("unexpected status or destination")
        data = response.read(MAX_ORIGINAL + 1)
    if len(data) > MAX_ORIGINAL:
        raise Hold("oversized publication")
    return data

def read_exact(url, expected, fetch=https_read):
    validated_url(url)
    pin(expected)
    first, second = fetch(url), fetch(url)
    if type(first) is not bytes or type(second) is not bytes:
        raise Hold("non-byte publication")
    if len(first) > MAX_ORIGINAL or len(second) > MAX_ORIGINAL:
        raise Hold("oversized publication")
    if first != second or sha(first) != expected:
        raise Hold("remote mismatch or equivocation")
    return first

def receipt_digest(ordinal, url, original_sha, witness_tip, previous, nonce):
    # Unambiguous length-delimited binary receipt commitment.
    fields = ["CONVERGENCE-071/PUBLICATION-RECEIPT/v1", str(ordinal), url,
              original_sha, witness_tip, previous or "", nonce]
    body = b"".join(len(s.encode()).to_bytes(4,"big") + s.encode() for s in fields)
    return sha(body)

class EvidenceRegistry:
    def __init__(self, path):
        self.db=sqlite3.connect(str(Path(path)), isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS evidence (
          ordinal INTEGER PRIMARY KEY, url TEXT NOT NULL, original BLOB NOT NULL,
          original_sha TEXT NOT NULL, witness_tip TEXT NOT NULL, previous TEXT,
          nonce TEXT NOT NULL UNIQUE, receipt_sha TEXT NOT NULL UNIQUE)""")
    def audit(self, trusted_tip, trusted_witness_tip):
        pin(trusted_witness_tip)
        rows=self.db.execute("""SELECT ordinal,url,original,original_sha,witness_tip,previous,nonce,receipt_sha
                                FROM evidence ORDER BY ordinal""").fetchall()
        prev=None
        for num,(ordinal,url,original,original_sha,witness_tip,previous,nonce,receipt_sha) in enumerate(rows,1):
            validated_url(url)
            if ordinal != num or previous != prev or witness_tip != trusted_witness_tip:
                raise Hold("ledger fork, rollback, or witness tip change")
            if sha(original) != pin(original_sha):
                raise Hold("retained original tampered")
            if receipt_digest(ordinal,url,original_sha,witness_tip,previous,nonce) != receipt_sha:
                raise Hold("retained receipt altered")
            prev=receipt_sha
        if prev != trusted_tip:
            raise Hold("caller-pinned highwater mismatch")
        return len(rows)
    def admit(self, *, ordinal, url, original_sha, witness_tip, previous, nonce,
              trusted_tip, trusted_witness_tip, fetch=https_read, promote=False):
        if promote:
            raise Hold("publication is not independent custody")
        if not isinstance(nonce,str) or len(nonce)<16:
            raise Hold("invalid one-use nonce")
        pin(witness_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            count=self.audit(trusted_tip,trusted_witness_tip)
            if witness_tip != trusted_witness_tip or type(ordinal) is not int or ordinal != count+1 or previous != trusted_tip:
                raise Hold("nonmonotonic receipt")
            original=read_exact(url,original_sha,fetch)
            receipt=receipt_digest(ordinal,url,original_sha,witness_tip,previous,nonce)
            self.db.execute("INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?)",
                            (ordinal,url,original,original_sha,witness_tip,previous,nonce,receipt))
            self.db.execute("COMMIT")
            return receipt
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
    def close(self):
        self.db.close()
