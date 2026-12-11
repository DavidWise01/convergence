"""CONVERGENCE-032: real subprocess exits, fresh-process readback.

Process termination != hardware loss. Fixture certificates are synthetic.
"""
import hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from certificate029 import read_bundle,certify
from checkpoint032 import initialize,recover,read_checkpoint,Hold
from registry031 import Registry,GENESIS

def sha(b):return hashlib.sha256(b).hexdigest()
def proj(n,d):
    return [["0" if i==j==d else "1" if i==j else "0" for j in range(n)] for i in range(n)]
class Crash032Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.db=self.root/"registry.sqlite"
        self.cp=self.root/"checkpoint.json";self.src=self.root/"source.json"
        self.cert=self.root/"cert.json"
        self.script=Path(__file__).with_name("checkpoint032.py")
        self.fixture()
        initialize(self.db,self.cp)
    def fixture(self):
        obj={"schema":"convergence.original-projections/1",
             "source":{"repository":"synthetic/tests","artifact":"synthetic",
                        "commit":"synthetic","original_artifact_sha256":"0"*64},
             "projections":[proj(4,2),proj(4,3)]}
        body=json.dumps(obj,sort_keys=True).encode()
        self.src.write_bytes(body);self.source_pin=sha(body)
        rows,source=read_bundle(self.src,self.source_pin,2,4,3)
        c=certify(rows);c.update(source=source,bundle_sha256=self.source_pin)
        b=json.dumps(c,sort_keys=True).encode()
        self.cert.write_bytes(b);self.cert_pin=sha(b)
    def execute(self,action="recover",point="none",nonce="convergence032-once-00000001"):
        args=[sys.executable,str(self.script),action,str(self.db),str(self.cp)]
        if action=="admit":
            args += [str(self.src),self.source_pin,str(self.cert),self.cert_pin,nonce,point,"2","4","3"]
        env=os.environ.copy()
        # GitHub Actions installs the module paths. Re-export as subprocess environment.
        return subprocess.run(args,env=env,capture_output=True,text=True,timeout=15)
    def test_001_genesis_checkpoint_matches(self):
        self.assertEqual(recover(self.db,self.cp),{"count":0,"tip":GENESIS})
    def test_002_before_commit_hard_exit_rolls_back(self):
        p=self.execute("admit","before_commit")
        self.assertEqual(p.returncode,71,p.stderr)
        self.assertEqual(recover(self.db,self.cp)["count"],0)
    def test_003_after_commit_hard_exit_divergence_holds(self):
        p=self.execute("admit","after_commit")
        self.assertEqual(p.returncode,72,p.stderr)
        with self.assertRaisesRegex(Hold,"divergence"):recover(self.db,self.cp)
    def test_004_after_checkpoint_hard_exit_recovers(self):
        p=self.execute("admit","after_checkpoint")
        self.assertEqual(p.returncode,73,p.stderr)
        self.assertEqual(recover(self.db,self.cp)["count"],1)
    def test_005_normal_commit_and_checkpoint_pass(self):
        p=self.execute("admit")
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(recover(self.db,self.cp)["count"],1)
    def test_006_restart_after_commit_respects_consumed_nonce(self):
        self.assertEqual(self.execute("admit").returncode,0)
        second=self.execute("admit",nonce="convergence032-once-00000001")
        self.assertEqual(second.returncode,2)
        self.assertIn("challenge replay",second.stderr)
        self.assertEqual(recover(self.db,self.cp)["count"],1)
    def test_007_different_nonce_duplicate_pair_rejected(self):
        self.assertEqual(self.execute("admit").returncode,0)
        p=self.execute("admit",nonce="convergence032-once-00000002")
        self.assertEqual(p.returncode,2)
        self.assertIn("pair replay",p.stderr)
    def test_008_checkpoint_deletion_holds(self):
        self.cp.unlink()
        with self.assertRaisesRegex(Hold,"missing"):recover(self.db,self.cp)
    def test_009_local_checkpoint_tamper_holds(self):
        self.cp.write_bytes(self.cp.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"noncanonical"):recover(self.db,self.cp)
    def test_010_database_rollback_detected_from_checkpoint(self):
        self.assertEqual(self.execute("admit").returncode,0)
        with Registry(self.db) as reg:
            reg.db.execute("DELETE FROM accepted")
        with self.assertRaisesRegex(Hold,"divergence"):recover(self.db,self.cp)
    def test_011_existing_checkpoint_cannot_reinitialize(self):
        with self.assertRaisesRegex(Hold,"already exists"):
            initialize(self.db,self.cp)
    def test_012_failure_before_commit_nonce_can_be_retried(self):
        self.assertEqual(self.execute("admit","before_commit").returncode,71)
        p=self.execute("admit")
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(recover(self.db,self.cp)["count"],1)
    def test_013_bad_source_digest_rejected_without_consumption(self):
        self.src.write_bytes(self.src.read_bytes()+b"x")
        p=self.execute("admit")
        self.assertEqual(p.returncode,2)
        self.assertEqual(recover(self.db,self.cp)["count"],0)
    def test_014_fresh_subprocess_readback(self):
        self.assertEqual(self.execute("admit").returncode,0)
        p=self.execute("recover")
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["count"],1)

if __name__=="__main__":unittest.main(verbosity=2)
