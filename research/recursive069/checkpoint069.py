"""CONVERGENCE-069: fail-closed synthetic witness checkpoint verifier.

No production enrollment, key generation, remote custody or finality promotion.
Trust anchors, predecessor and source pins are supplied by the caller.
"""
import hashlib
import json
import sqlite3
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN = "CONVERGENCE-069/WITNESS-CHECKPOINT/v1"
HEX = set("0123456789abcdef")

class Reject(ValueError):
    pass

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canonical(statement):
    return json.dumps(statement, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()

def check_hex(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in HEX for c in value):
        raise Reject("invalid digest")
    return value

def verify(original, signature, public_key, original_pin, witness_id, source_tip, snapshot_a, snapshot_b, ordinal, previous, nonce):
    if digest(original) != check_hex(original_pin):
        raise Reject("original bytes mismatch")
    if len(public_key) != 32 or len(signature) != 64:
        raise Reject("key/signature size")
    try:
        parsed = json.loads(original.decode("ascii"))
    except (UnicodeError, ValueError) as exc:
        raise Reject("invalid JSON") from exc
    if not isinstance(parsed, dict) or canonical(parsed) != original:
        raise Reject("noncanonical original")
    expected = {
        "domain": DOMAIN, "witness": witness_id, "source_tip": check_hex(source_tip),
        "snapshot_a": check_hex(snapshot_a), "snapshot_b": check_hex(snapshot_b),
        "ordinal": ordinal, "previous": previous, "nonce": nonce,
    }
    if parsed != expected or type(ordinal) is not int or ordinal < 1 or not isinstance(nonce, str) or len(nonce) < 16:
        raise Reject("unexpected statement")
    if previous is not None:
        check_hex(previous)
    elif ordinal != 1:
        raise Reject("missing predecessor")
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature, original)
    except (ValueError, TypeError) as exc:
        raise Reject("invalid signature") from exc
    except Exception as exc:
        raise Reject("signature failure") from exc
    return digest(original)

class Registry:
    """Local WAL/FULL checkpoint retention; external custody is never inferred."""
    def __init__(self, path):
        self.path = str(Path(path))
        self.db = sqlite3.connect(self.path, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS checkpoints (
            ordinal INTEGER PRIMARY KEY, witness TEXT NOT NULL, original BLOB NOT NULL,
            signature BLOB NOT NULL, pubkey BLOB NOT NULL, pin TEXT NOT NULL UNIQUE,
            previous TEXT, nonce TEXT NOT NULL UNIQUE, source_tip TEXT NOT NULL,
            snapshot_a TEXT NOT NULL, snapshot_b TEXT NOT NULL)""")
    def audit(self, trusted_tip, witness_keys, source_tip, snapshot_a, snapshot_b):
        rows = self.db.execute("SELECT ordinal,witness,original,signature,pubkey,pin,previous,nonce,source_tip,snapshot_a,snapshot_b FROM checkpoints ORDER BY ordinal").fetchall()
        preceding = None
        for n, row in enumerate(rows, 1):
            ordinal,witness,original,signature,pubkey,pin,previous,nonce,source,a,b = row
            if ordinal != n or preceding != previous or witness not in witness_keys or pubkey != witness_keys[witness]:
                raise Reject("retained predecessor or key mismatch")
            verify(original, signature, pubkey, pin, witness, source_tip, snapshot_a, snapshot_b, ordinal, previous, nonce)
            if (source,a,b) != (source_tip,snapshot_a,snapshot_b):
                raise Reject("retained source mismatch")
            preceding = pin
        if preceding != trusted_tip:
            raise Reject("trusted highwater mismatch")
        return len(rows)
    def admit(self, *, original, signature, public_key, original_pin, witness_id,
              witness_keys, trusted_tip, source_tip, snapshot_a, snapshot_b,
              ordinal, previous, nonce, independent_custody=False):
        if independent_custody:
            raise Reject("independent custody cannot be promoted by local registry")
        if witness_id not in witness_keys or public_key != witness_keys[witness_id]:
            raise Reject("unenrolled witness")
        if len(set(witness_keys.values())) != len(witness_keys):
            raise Reject("duplicate enrolled signing key")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current = self.audit(trusted_tip, witness_keys, source_tip, snapshot_a, snapshot_b)
            if ordinal != current + 1 or previous != trusted_tip:
                raise Reject("ordinal or predecessor mismatch")
            pin = verify(original, signature, public_key, original_pin, witness_id, source_tip, snapshot_a, snapshot_b, ordinal, previous, nonce)
            self.db.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (ordinal,witness_id,original,signature,public_key,pin,previous,nonce,source_tip,snapshot_a,snapshot_b))
            self.db.execute("COMMIT")
            return pin
        except Exception:
            self.db.execute("ROLLBACK")
            raise
    def close(self):
        self.db.close()
