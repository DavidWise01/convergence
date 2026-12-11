"""CONVERGENCE-065: os._exit before COMMIT in either signed witness journal.

A and B use separate locally controlled test files/keys; this does not
qualify real power-loss durability or independent institutional custody.
"""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from compare043 import canonical
from consumption063 import Witness,GENESIS_A,GENESIS_B
from precommit065 import Hold,inspect,reconcile
import test_bilateral064 as prior

CHILD=r"""
import json,os,sys
from pathlib import Path
from compare043 import canonical,hashbytes
from consumption063 import Witness
role,path,original,pub,key,peer,predecessor,marker=sys.argv[1:]
doc=json.loads(Path(original).read_bytes())
with Witness(path,role,pub,key,peer) as db:
    db.audit(predecessor)
    db.db.execute("BEGIN IMMEDIATE")
    raw=canonical(doc)
    commit=hashbytes(raw+predecessor.encode())
    db.db.execute("INSERT INTO consumed VALUES(?,?,?,?,?)",
        (doc["statement"]["ordinal"],doc["statement"]["nonce"],predecessor,raw,commit))
    Path(marker).write_text(role+"_INSERTED_NOT_COMMITTED")
    os._exit(81)
"""

class Precommit065Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):prior.Bilateral064Tests.setUpClass()
    @classmethod
    def tearDownClass(cls):prior.Bilateral064Tests.tearDownClass()
    def setUp(self):
        self.f=prior.Bilateral064Tests("test_001_no_acknowledgments_is_hold")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)
    def args(self):return self.f.args()
    def checked(self,phase,**changes):
        d=self.args();d.update(changes)
        return inspect(d,phase)
    def completed(self,phase,**changes):
        d=self.args();d.update(changes)
        return reconcile(d,phase)
    def crash(self,role):
        f=self.f.f
        if role=="A":
            args=(str(f.db_a),str(f.path_a),f.f.f.wpub,f.f.f.wpin,f.f.wpin,f.prev_a)
        else:
            args=(str(f.db_b),str(f.path_b),f.f.wpub,f.f.wpin,f.f.f.wpin,f.prev_b)
        marker=self.root/("crash-"+role+".marker")
        run=subprocess.run([sys.executable,"-c",CHILD,role,*args,str(marker)],
            capture_output=True,text=True,env=dict(os.environ),timeout=40)
        self.assertEqual(run.returncode,81,run.stderr)
        self.assertEqual(marker.read_text(),role+"_INSERTED_NOT_COMMITTED")
    def a(self):self.f.commit_a()
    def b(self):self.f.commit_b()
    def test_001_no_commits_before_a(self):
        p=self.checked("BEFORE_A_COMMIT")
        self.assertEqual((p["status"],p["a_consumed"],p["b_consumed"]),
                         ("INTERRUPTED_HOLD",False,False))
    def test_002_real_exit_before_a_commit(self):
        self.crash("A")
        self.assertEqual(self.checked("BEFORE_A_COMMIT")["status"],"INTERRUPTED_HOLD")
    def test_003_uncommitted_a_row_rolled_back(self):
        self.crash("A")
        with self.f.f.wita() as db:
            self.assertEqual(db.audit(GENESIS_A)["count"],0)
    def test_004_after_a_before_b_commit(self):
        self.a()
        self.assertEqual(self.checked("AFTER_A_BEFORE_B_COMMIT")["status"],"INTERRUPTED_HOLD")
    def test_005_real_exit_before_b_commit(self):
        self.a();self.crash("B")
        p=self.checked("AFTER_A_BEFORE_B_COMMIT")
        self.assertTrue(p["a_consumed"]);self.assertFalse(p["b_consumed"])
    def test_006_b_row_rolled_back_with_a_intact(self):
        self.a();self.crash("B")
        with self.f.f.wita() as db:self.assertEqual(db.audit(self.f.f.tip_a)["count"],1)
        with self.f.f.witb() as db:self.assertEqual(db.audit(GENESIS_B)["count"],0)
    def test_007_partial_b_may_not_reconcile(self):
        self.a();self.crash("B")
        with self.assertRaisesRegex(Hold,"bilateral HOLD"):
            self.completed("AFTER_A_BEFORE_B_COMMIT")
    def test_008_b_authenticated_retry_after_exit(self):
        self.a();self.crash("B");self.b()
        p=self.completed("AFTER_B_COMMIT")
        self.assertEqual(p["status"],"PRECOMMIT_INTERRUPTION_RECONCILED")
    def test_009_a_authenticated_retry_after_exit(self):
        self.crash("A");self.a();self.b()
        self.assertEqual(self.completed("AFTER_B_COMMIT")["external_finality"],"HOLD")
    def test_010_replay_after_b_retry_refused(self):
        self.a();self.crash("B");self.b()
        with self.f.f.witb() as db:
            with self.assertRaisesRegex(Exception,"stale or competing one-use predecessor"):
                db.consume(self.f.f.docs[1],self.f.f.tip_b)
    def test_011_false_claim_of_b_commit_refused(self):
        self.a();self.crash("B")
        with self.assertRaisesRegex(Hold,"contradicts boundary"):
            self.checked("AFTER_B_COMMIT")
    def test_012_false_claim_of_no_a_commit_refused(self):
        self.a()
        with self.assertRaisesRegex(Hold,"contradicts boundary"):
            self.checked("BEFORE_A_COMMIT")
    def test_013_modified_b_original_denied(self):
        self.a();self.crash("B")
        self.f.f.path_b.write_bytes(self.f.f.path_b.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original or trusted highwater verification failed"):
            self.checked("AFTER_A_BEFORE_B_COMMIT")
    def test_014_erased_a_history_denied(self):
        self.a();self.crash("B")
        with self.f.f.wita() as db:db.db.execute("DELETE FROM consumed")
        with self.assertRaisesRegex(Hold,"original or trusted highwater verification failed"):
            self.checked("AFTER_A_BEFORE_B_COMMIT")
    def test_015_invalid_boundary_denied(self):
        with self.assertRaisesRegex(Hold,"unsupported interruption boundary"):
            self.checked("SIMULATED_POWER_LOSS")
    def test_016_no_independent_custody_promotion(self):
        self.a();self.b()
        p=self.completed("AFTER_B_COMMIT")
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
if __name__=="__main__":unittest.main(verbosity=2)
