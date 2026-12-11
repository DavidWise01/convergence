import os
import sys
import tempfile
import unittest
from pathlib import Path
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent / "recursive069")]
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from checkpoint069 import Reject, canonical, digest, DOMAIN
from readback070 import ReadbackRegistry

SOURCE, SA, SB = ("c"*64, "d"*64, "e"*64)

class Qualification070(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "readback.sqlite")
        self.a = Ed25519PrivateKey.generate()
        self.b = Ed25519PrivateKey.generate()
        def pub(k):
            return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.keys = {"A":pub(self.a), "B":pub(self.b)}
        self.tips = {"A":None, "B":None}
        self.registry = ReadbackRegistry(self.path)
    def tearDown(self):
        self.registry.close()
        self.temp.cleanup()
    def packet(self, witness="A", ordinal=1, previous=None, nonce=None):
        nonce = nonce or ("nonce-for-checkpoint-"+witness+"-"+str(ordinal))
        original = canonical(dict(domain=DOMAIN,witness=witness,source_tip=SOURCE,
                                  snapshot_a=SA,snapshot_b=SB,ordinal=ordinal,
                                  previous=previous,nonce=nonce))
        signature = (self.a if witness=="A" else self.b).sign(original)
        return dict(witness=witness, source="https://example.invalid/"+witness,
                    version="pinned-version-1",read_once=lambda:original,read_twice=lambda:original,
                    original_pin=digest(original),signature=signature,nonce=nonce,
                    ordinal=ordinal,previous=previous,witness_keys=self.keys,
                    trusted_tips=dict(self.tips),source_tip=SOURCE,snapshot_a=SA,snapshot_b=SB)
    def add(self, kw=None):
        if kw is None: kw = self.packet()
        pin = self.registry.admit(**kw)
        self.tips[kw["witness"]] = pin
        return pin
    def fail(self, kw):
        with self.assertRaises(Reject):
            self.registry.admit(**kw)
    def test_01_original_a(self):
        self.add()
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)["A"],1)
    def test_02_two_witnesses(self):
        self.add()
        self.add(self.packet(witness="B"))
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB),{"A":1,"B":1})
    def test_03_restart_and_successor(self):
        self.add()
        self.registry.close()
        self.registry = ReadbackRegistry(self.path)
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)["A"],1)
        self.add(self.packet(ordinal=2,previous=self.tips["A"]))
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)["A"],2)
    def test_04_changed_second_read(self):
        kw=self.packet(); kw["read_twice"]=lambda:b"changed"
        self.fail(kw)
    def test_05_changed_first_read(self):
        kw=self.packet(); kw["read_once"]=lambda:b"changed"
        self.fail(kw)
    def test_06_original_digest_substitution(self):
        kw=self.packet(); kw["original_pin"]="f"*64
        self.fail(kw)
    def test_07_signature_forgery(self):
        kw=self.packet(); kw["signature"]=self.b.sign(kw["read_once"]())
        self.fail(kw)
    def test_08_stale_caller_tip(self):
        self.add()
        self.fail(self.packet(ordinal=2,previous=None))
    def test_09_competing_signed_fork(self):
        tip=self.add()
        self.fail(self.packet(ordinal=2,previous="f"*64))
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)["A"],1)
    def test_10_nonce_replay(self):
        self.add()
        kw=self.packet(ordinal=2,previous=self.tips["A"],nonce="nonce-for-checkpoint-A-1")
        with self.assertRaises(Exception):
            self.registry.admit(**kw)
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)["A"],1)
    def test_11_ledger_erasure(self):
        self.add()
        self.registry.db.execute("DELETE FROM publications")
        with self.assertRaises(Reject):
            self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)
    def test_12_ledger_original_mutation(self):
        self.add()
        self.registry.db.execute("UPDATE publications SET original=?",(b"{}",))
        with self.assertRaises(Reject):
            self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)
    def test_13_source_tip_mutation(self):
        self.add()
        with self.assertRaises(Reject):
            self.registry.audit(self.tips,self.keys,"f"*64,SA,SB)
    def test_14_duplicate_witness_keys(self):
        self.keys["B"]=self.keys["A"]
        self.fail(self.packet())
    def test_15_finality_denied(self):
        kw=self.packet(); kw["external_finality"]=True
        self.fail(kw)
    def test_16_missing_publication(self):
        kw=self.packet(); kw["read_once"]=lambda:None
        self.fail(kw)
    def test_17_rollback_after_restart(self):
        tip=self.add()
        self.registry.close()
        self.registry=ReadbackRegistry(self.path)
        with self.assertRaises(Reject):
            self.registry.audit({"A":None,"B":None},self.keys,SOURCE,SA,SB)
        self.assertEqual(self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)["A"],1)
    def test_18_truncated_history(self):
        tip=self.add()
        self.add(self.packet(ordinal=2,previous=tip))
        self.registry.db.execute("DELETE FROM publications WHERE ordinal=1")
        with self.assertRaises(Reject):
            self.registry.audit(self.tips,self.keys,SOURCE,SA,SB)

if __name__=="__main__":
    unittest.main()
