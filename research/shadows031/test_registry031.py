"""CONVERGENCE-031 local synthetic fixture, restart and mutation controls."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from registry031 import Registry,Hold,GENESIS
from certificate029 import read_bundle,certify
from replay030 import Hold as ReplayHold

N1="convergence031-challenge-000001"
N2="convergence031-challenge-000002"

def projector(n,discard):
    return [["0" if i==j==discard else "1" if i==j else "0" for j in range(n)] for i in range(n)]
def sha(data):return hashlib.sha256(data).hexdigest()

class Registry031Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.source_path=self.dir/"source.json"
        self.cert_path=self.dir/"certificate.json"
        self.dbpath=self.dir/"registry.sqlite"
        self.make_fixture()
        self.reg=Registry(self.dbpath)
        self.addCleanup(self.reg.close)
    def make_fixture(self,discards=(2,3)):
        source={"schema":"convergence.original-projections/1",
          "source":{"repository":"synthetic/fixtures","artifact":"fake","commit":"fixture",
                    "original_artifact_sha256":"0"*64},
          "projections":[projector(4,d) for d in discards]}
        b=json.dumps(source,sort_keys=True).encode()
        self.source_path.write_bytes(b);self.source_sha=sha(b)
        rows,prov=read_bundle(self.source_path,self.source_sha,2,4,3)
        certificate=certify(rows)
        certificate.update(source=prov,bundle_sha256=self.source_sha)
        b=json.dumps(certificate,sort_keys=True).encode()
        self.cert_path.write_bytes(b);self.cert_sha=sha(b)
    def restart(self):
        self.reg.close();self.reg=Registry(self.dbpath)
    def admit(self,nonce=N1,expected_tip=GENESIS):
        return self.reg.admit(self.source_path,self.source_sha,self.cert_path,
                              self.cert_sha,nonce,expected_tip,2,4,3)
    def test_001_valid_first_receipt(self):
        a=self.admit()
        self.assertEqual((a["joint_rank"],a["common_kernel_dimension"]),(4,0))
        self.assertEqual(self.reg.audit(a["tip"])["count"],1)
    def test_002_restart_preserves_highwater(self):
        a=self.admit();self.restart()
        self.assertEqual(self.reg.audit(a["tip"])["count"],1)
    def test_003_duplicate_nonce_after_restart_denied(self):
        a=self.admit();self.restart()
        with self.assertRaisesRegex(Hold,"challenge replay"):
            self.admit(expected_tip=a["tip"])
    def test_004_new_nonce_same_source_pair_denied(self):
        a=self.admit()
        with self.assertRaisesRegex(Hold,"pair replay"):
            self.admit(N2,a["tip"])
    def test_005_stale_external_tip_denied(self):
        self.admit()
        with self.assertRaisesRegex(Hold,"highwater rollback"):
            self.admit(N2,GENESIS)
    def test_006_mutated_source_rejected_before_write(self):
        self.source_path.write_bytes(self.source_path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ReplayHold,"source digest mismatch"):
            self.admit()
        self.assertEqual(self.reg.audit()["count"],0)
    def test_007_mutated_certificate_rejected_before_write(self):
        self.cert_path.write_bytes(self.cert_path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ReplayHold,"certificate digest mismatch"):
            self.admit()
        self.assertEqual(self.reg.audit()["count"],0)
    def test_008_altered_retained_rank_fails_audit(self):
        a=self.admit()
        self.reg.db.execute("UPDATE accepted SET joint_rank=3 WHERE ordinal=1")
        with self.assertRaisesRegex(Hold,"commitment changed"):
            self.reg.audit(a["tip"])
    def test_009_deleted_history_detected_by_pinned_tip(self):
        a=self.admit()
        self.reg.db.execute("DELETE FROM accepted")
        with self.assertRaisesRegex(Hold,"highwater rollback"):
            self.reg.audit(a["tip"])
    def test_010_wrong_predecessor_detected(self):
        a=self.admit()
        self.reg.db.execute("UPDATE accepted SET predecessor=? WHERE ordinal=1",("f"*64,))
        with self.assertRaisesRegex(Hold,"predecessor"):
            self.reg.audit(a["tip"])
    def test_011_noninjective_source_retained_without_false_finality(self):
        self.make_fixture((3,3))
        a=self.admit()
        self.assertEqual(a["common_kernel_dimension"],1)
        self.assertFalse(a["unique_reconstruction"])
        self.assertEqual(a["original_HJC125"],"HOLD")
    def test_012_failed_replay_not_consumed(self):
        self.cert_path.write_bytes(b"tampered")
        with self.assertRaises(ReplayHold):self.admit()
        self.make_fixture()
        a=self.admit()
        self.assertEqual(self.reg.audit(a["tip"])["count"],1)
if __name__=="__main__":unittest.main(verbosity=2)
