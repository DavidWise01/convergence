import os
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from publication071 import EvidenceRegistry, Hold, sha, read_exact, validated_url

URL="https://raw.githubusercontent.com/DavidWise01/convergence/8799c886435377cd83996509b2938b1324ebdec2/research/recursive071/publication071.py"
WITNESS="a"*64
DATA=b"original publication bytes\n"

class Publication071Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=os.path.join(self.tmp.name,"receipts.sqlite")
        self.registry=EvidenceRegistry(self.path)
        self.tip=None
        self.calls=0
    def tearDown(self):
        self.registry.close()
        self.tmp.cleanup()
    def fetch(self, url):
        self.calls+=1
        return DATA
    def args(self, ordinal=1,previous=None,nonce=None):
        return dict(ordinal=ordinal,url=URL,original_sha=sha(DATA),
                    witness_tip=WITNESS,previous=previous,
                    nonce=nonce or "one-use-nonce-"+str(ordinal)+"-"+("z"*10),
                    trusted_tip=self.tip,trusted_witness_tip=WITNESS,fetch=self.fetch)
    def admit(self, **updates):
        kw=self.args(ordinal=1 if self.tip is None else 2,previous=self.tip)
        kw.update(updates)
        self.tip=self.registry.admit(**kw)
        return self.tip
    def test_01_exact_double_read(self):
        self.admit()
        self.assertEqual(self.calls,2)
    def test_02_reopen_highwater(self):
        self.admit()
        self.registry.close()
        self.registry=EvidenceRegistry(self.path)
        self.assertEqual(self.registry.audit(self.tip,WITNESS),1)
    def test_03_two_successors(self):
        self.admit()
        self.admit()
        self.assertEqual(self.registry.audit(self.tip,WITNESS),2)
    def test_04_mismatching_second_fetch(self):
        def inconsistent(url):
            self.calls+=1
            return DATA if self.calls%2 else b"fork"
        with self.assertRaises(Hold):
            self.registry.admit(**(self.args() | dict(fetch=inconsistent)))
    def test_05_wrong_out_of_band_pin(self):
        with self.assertRaises(Hold):
            self.registry.admit(**(self.args() | dict(original_sha="f"*64)))
    def test_06_mutated_original_retained(self):
        self.admit()
        self.registry.db.execute("UPDATE evidence SET original=?",(b"tamper",))
        with self.assertRaises(Hold):
            self.registry.audit(self.tip,WITNESS)
    def test_07_erased_history(self):
        self.admit()
        self.registry.db.execute("DELETE FROM evidence")
        with self.assertRaises(Hold):
            self.registry.audit(self.tip,WITNESS)
    def test_08_replay(self):
        self.admit()
        with self.assertRaises(Hold):
            self.registry.admit(**self.args())
    def test_09_fork_predecessor(self):
        self.admit()
        with self.assertRaises(Hold):
            self.registry.admit(**(self.args(2, "f"*64)))
    def test_10_wrong_witness_pin(self):
        with self.assertRaises(Hold):
            self.registry.admit(**(self.args() | dict(witness_tip="b"*64)))
    def test_11_mutable_url(self):
        with self.assertRaises(Hold):
            validated_url("https://raw.githubusercontent.com/DavidWise01/convergence/main/x.py")
    def test_12_host_substitution(self):
        with self.assertRaises(Hold):
            validated_url("https://evil.example/thing")
    def test_13_finality_denied(self):
        with self.assertRaises(Hold):
            self.registry.admit(**(self.args() | dict(promote=True)))
    def test_14_duplicate_nonce(self):
        self.admit()
        with self.assertRaises(Exception):
            self.registry.admit(**(self.args(2,self.tip,nonce="one-use-nonce-1-"+"z"*10)))
        self.assertEqual(self.registry.audit(self.tip,WITNESS),1)
    def test_15_retained_receipt_mutation(self):
        self.admit()
        self.registry.db.execute("UPDATE evidence SET receipt_sha=?",("f"*64,))
        with self.assertRaises(Hold):
            self.registry.audit(self.tip,WITNESS)
    def test_16_nonbytes_rejected(self):
        with self.assertRaises(Hold):
            read_exact(URL,sha(DATA),lambda _: "not bytes")
    def test_17_oversize_rejected(self):
        with self.assertRaises(Hold):
            read_exact(URL,sha(DATA),lambda _:b"x"*(1024*1024+1))
    def test_18_rollback_after_restart(self):
        self.admit()
        self.registry.close()
        self.registry=EvidenceRegistry(self.path)
        with self.assertRaises(Hold):
            self.registry.audit(None,WITNESS)
        self.assertEqual(self.registry.audit(self.tip,WITNESS),1)

if __name__=="__main__":
    unittest.main()
