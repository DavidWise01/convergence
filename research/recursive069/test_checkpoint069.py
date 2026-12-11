import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from checkpoint069 import Registry, Reject, canonical, digest, verify, DOMAIN

A, B, SOURCE, SA, SB = ("a"*64, "b"*64, "c"*64, "d"*64, "e"*64)

class Qualification069(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "retained.sqlite3")
        self.k1, self.k2 = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
        self.p1 = self.k1.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.p2 = self.k2.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.keys = {"witness-a": self.p1, "witness-b": self.p2}
        self.reg = Registry(self.path)
    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()
    def packet(self, ordinal=1, previous=None, witness="witness-a", nonce=None, source=SOURCE, a=SA, b=SB, private=None):
        statement = dict(domain=DOMAIN, witness=witness, source_tip=source, snapshot_a=a, snapshot_b=b,
                         ordinal=ordinal, previous=previous, nonce=nonce or ("n"*15+str(ordinal)))
        original = canonical(statement)
        private = private or (self.k1 if witness == "witness-a" else self.k2)
        return dict(original=original, signature=private.sign(original), public_key=self.keys[witness],
                    original_pin=digest(original), witness_id=witness, witness_keys=self.keys, trusted_tip=previous,
                    source_tip=SOURCE, snapshot_a=SA, snapshot_b=SB, ordinal=ordinal, previous=previous, nonce=statement["nonce"])
    def commit(self, **overrides):
        kw=self.packet()
        kw.update(overrides)
        return self.reg.admit(**kw)
    def test_01_first_original(self):
        tip=self.commit()
        self.assertEqual(self.reg.audit(tip,self.keys,SOURCE,SA,SB),1)
    def test_02_two_witness_successors_restart(self):
        tip=self.commit()
        kw=self.packet(ordinal=2,previous=tip,witness="witness-b")
        tip=self.reg.admit(**kw)
        self.reg.close()
        self.reg=Registry(self.path)
        self.assertEqual(self.reg.audit(tip,self.keys,SOURCE,SA,SB),2)
    def test_03_replay(self):
        tip=self.commit()
        with self.assertRaises(Reject):
            self.reg.admit(**self.packet())
        self.assertEqual(self.reg.audit(tip,self.keys,SOURCE,SA,SB),1)
    def test_04_wrong_trusted_tip(self):
        self.commit()
        with self.assertRaises(Reject):
            self.reg.audit(A,self.keys,SOURCE,SA,SB)
    def test_05_forged_signature(self):
        kw=self.packet()
        kw["signature"]=self.k2.sign(kw["original"])
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
    def test_06_original_byte_mutation(self):
        kw=self.packet()
        kw["original"]+=b" "
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
    def test_07_unknown_witness_key(self):
        kw=self.packet()
        kw["public_key"]=self.p2
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
    def test_08_wrong_source_tip(self):
        kw=self.packet(source=A)
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
    def test_09_invalid_ordinal(self):
        kw=self.packet(ordinal=2)
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
    def test_10_independent_finality_denied(self):
        with self.assertRaises(Reject):
            self.commit(independent_custody=True)
    def test_11_retained_history_tampered(self):
        tip=self.commit()
        self.reg.db.execute("UPDATE checkpoints SET original=? WHERE ordinal=1",(b"{}",))
        with self.assertRaises(Reject):
            self.reg.audit(tip,self.keys,SOURCE,SA,SB)
    def test_12_retained_history_erased(self):
        tip=self.commit()
        self.reg.db.execute("DELETE FROM checkpoints WHERE ordinal=1")
        with self.assertRaises(Reject):
            self.reg.audit(tip,self.keys,SOURCE,SA,SB)
    def test_13_duplicate_enrolled_key(self):
        self.keys["witness-b"]=self.p1
        with self.assertRaises(Reject):
            self.commit()
    def test_14_noncanonical_json(self):
        kw=self.packet()
        kw["original"]=b'{ "domain": "x" }'
        kw["original_pin"]=digest(kw["original"])
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
    def test_15_nonce_collision(self):
        tip=self.commit()
        kw=self.packet(ordinal=2, previous=tip, witness="witness-b",nonce="n"*15+"1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.reg.admit(**kw)
        self.assertEqual(self.reg.audit(tip,self.keys,SOURCE,SA,SB),1)
    def test_16_different_pinned_snapshot_denied(self):
        tip=self.commit()
        with self.assertRaises(Reject):
            self.reg.audit(tip,self.keys,SOURCE,SA,A)
    def test_17_signed_competing_fork_denied(self):
        tip=self.commit()
        kw=self.packet(ordinal=2,previous=A,witness="witness-b")
        with self.assertRaises(Reject):
            self.reg.admit(**kw)
        self.assertEqual(self.reg.audit(tip,self.keys,SOURCE,SA,SB),1)

if __name__ == "__main__":
    unittest.main()
