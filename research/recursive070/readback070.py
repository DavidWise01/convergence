"""CONVERGENCE-070: original-byte witness readback and retained checkpoint audit.

Caller supplies immutable readback bytes from independently authenticated sources.
A simulated fetch callback is not evidence of independent administration.
"""
import sqlite3
from pathlib import Path
from checkpoint069 import Reject, digest, verify

class ReadbackRegistry:
    def __init__(self, path):
        self.db = sqlite3.connect(str(Path(path)), isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS publications (
            witness TEXT NOT NULL,
            ordinal INTEGER NOT NULL CHECK(ordinal > 0),
            source TEXT NOT NULL,
            version TEXT NOT NULL,
            original BLOB NOT NULL,
            signature BLOB NOT NULL,
            public_key BLOB NOT NULL,
            pin TEXT NOT NULL,
            previous TEXT,
            nonce TEXT NOT NULL,
            source_tip TEXT NOT NULL,
            snapshot_a TEXT NOT NULL,
            snapshot_b TEXT NOT NULL,
            PRIMARY KEY(witness, ordinal),
            UNIQUE(witness, nonce),
            UNIQUE(witness, pin))""")
    def audit(self, trusted_tips, witness_keys, source_tip, snapshot_a, snapshot_b):
        if set(trusted_tips) != set(witness_keys) or len(set(witness_keys.values())) != len(witness_keys):
            raise Reject("untrusted witness enrollment")
        high = {name: None for name in witness_keys}
        counters = {name: 0 for name in witness_keys}
        rows = self.db.execute("""SELECT witness,ordinal,source,version,original,signature,public_key,
            pin,previous,nonce,source_tip,snapshot_a,snapshot_b
            FROM publications ORDER BY witness,ordinal""").fetchall()
        for witness,ordinal,source,version,original,signature,key,pin,previous,nonce,st,a,b in rows:
            if witness not in witness_keys or key != witness_keys[witness] or not source or not version:
                raise Reject("substituted witness or source")
            if ordinal != counters[witness] + 1 or previous != high[witness]:
                raise Reject("missing predecessor or rollback")
            if (st,a,b) != (source_tip,snapshot_a,snapshot_b):
                raise Reject("retained 068 source mismatch")
            verify(original, signature, key, pin, witness, source_tip, snapshot_a, snapshot_b,
                   ordinal, previous, nonce)
            high[witness] = pin
            counters[witness] = ordinal
        if high != trusted_tips:
            raise Reject("caller-pinned retained highwater mismatch")
        return counters

    def admit(self, *, witness, source, version, read_once, read_twice,
              original_pin, signature, nonce, ordinal, previous, witness_keys,
              trusted_tips, source_tip, snapshot_a, snapshot_b,
              external_finality=False):
        if external_finality:
            raise Reject("local readback cannot promote external finality")
        if witness not in witness_keys or not isinstance(source, str) or not source or not isinstance(version, str) or not version:
            raise Reject("invalid witness publication")
        if not callable(read_once) or not callable(read_twice):
            raise Reject("readback requires explicit source reads")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            counters = self.audit(trusted_tips, witness_keys, source_tip, snapshot_a, snapshot_b)
            if ordinal != counters[witness] + 1 or previous != trusted_tips[witness]:
                raise Reject("nonmonotonic checkpoint")
            original = read_once()
            second = read_twice()
            if type(original) is not bytes or type(second) is not bytes or original != second:
                raise Reject("original publication equivocation")
            pin = verify(original, signature, witness_keys[witness], original_pin, witness,
                         source_tip, snapshot_a, snapshot_b, ordinal, previous, nonce)
            if pin != digest(second):
                raise Reject("second read mismatch")
            self.db.execute("INSERT INTO publications VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (witness,ordinal,source,version,original,signature,witness_keys[witness],
                             pin,previous,nonce,source_tip,snapshot_a,snapshot_b))
            self.db.execute("COMMIT")
            return pin
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
    def close(self):
        self.db.close()
