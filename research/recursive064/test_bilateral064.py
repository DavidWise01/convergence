"""CONVERGENCE-064 interrupted A/B witnesses; no independent custody claims.

A separate Python process makes an authentic committed A acknowledgment,
then invokes os._exit(79) before B. Parent reopens both local journals.
"""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from compare043 import canonical
import test_consumption063 as previous
from consumption063 import Witness,GENESIS_A,GENESIS_B
from bilateral064 import Hold,inspect,reconcile

CHILD=r"""
import json,os,sys
from pathlib import Path
from consumption063 import Witness
path,original,pub,pin,peer,previous,marker=sys.argv[1:]
document=json.loads(Path(original).read_bytes())
with Witness(path,"A",pub,pin,peer) as db:
    result=db.consume(document,previous)
    Path(marker).write_text(result["tip"])
    os._exit(79)
"""

class Bilateral064Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):previous.Consumption063Tests.setUpClass()
    @classmethod
    def tearDownClass(cls):previous.Consumption063Tests.tearDownClass()
    def setUp(self):
        self.f=previous.Consumption063Tests("test_001_both_origins_and_retained_consumption")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
    def args(self):return self.f.inputs()
    def observed(self,**changes):
        d=self.args();d.update(changes);return inspect(**d)
    def complete(self,**changes):
        d=self.args();d.update(changes);return reconcile(**d)
    def commit_a(self):
        with self.f.wita() as db:
            self.f.tip_a=db.consume(self.f.docs[0],self.f.prev_a)["tip"]
    def commit_b(self):
        with self.f.witb() as db:
            self.f.tip_b=db.consume(self.f.docs[1],self.f.prev_b)["tip"]
    def crash_after_a(self):
        marker=self.root/"committed_a.tip"
        run=subprocess.run([sys.executable,"-c",CHILD,str(self.f.db_a),
            str(self.f.path_a),self.f.f.f.wpub,self.f.f.f.wpin,self.f.f.wpin,
            self.f.prev_a,str(marker)],capture_output=True,text=True,
            env=dict(os.environ),timeout=40)
        self.assertEqual(run.returncode,79,run.stderr)
        self.f.tip_a=marker.read_text().strip()
    def test_001_no_acknowledgments_is_hold(self):
        self.assertEqual(self.observed()["status"],"UNCONSUMED_HOLD")
    def test_002_a_only_has_explicit_partial_hold(self):
        self.commit_a()
        r=self.observed()
        self.assertEqual((r["status"],r["a_consumed"],r["b_consumed"]),
                         ("PARTIAL_HOLD",True,False))
    def test_003_b_only_has_explicit_partial_hold(self):
        self.commit_b()
        r=self.observed()
        self.assertEqual((r["status"],r["a_consumed"],r["b_consumed"]),
                         ("PARTIAL_HOLD",False,True))
    def test_004_a_only_may_not_reconcile(self):
        self.commit_a()
        with self.assertRaisesRegex(Hold,"bilateral reconciliation HOLD"):self.complete()
    def test_005_actual_process_exit_after_a_commit(self):
        self.crash_after_a()
        self.assertEqual(self.observed()["status"],"PARTIAL_HOLD")
    def test_006_recover_signed_b_after_process_exit(self):
        self.crash_after_a()
        self.assertEqual(self.observed()["status"],"PARTIAL_HOLD")
        self.commit_b()
        self.assertEqual(self.complete()["status"],"INTERRUPTED_BILATERAL_RECONCILED")
    def test_007_second_b_attempt_replay_rejected(self):
        self.crash_after_a();self.commit_b()
        with self.f.witb() as db:
            with self.assertRaisesRegex(Exception,"stale or competing one-use predecessor"):
                db.consume(self.f.docs[1],self.f.tip_b)
        self.assertEqual(self.complete()["external_finality"],"HOLD")
    def test_008_missing_signed_b_original_after_a(self):
        self.commit_a();self.f.path_b.unlink()
        with self.assertRaisesRegex(Hold,"exact signed custodian original unavailable"):self.observed()
    def test_009_untrusted_a_highwater_is_refused(self):
        self.commit_a()
        with self.assertRaisesRegex(Hold,"A trusted retained witness readback failed"):
            self.observed(trusted_a_tip=GENESIS_A)
    def test_010_missing_committed_a_after_restart(self):
        self.commit_a();self.commit_b()
        with self.f.wita() as db:db.db.execute("DELETE FROM consumed")
        with self.assertRaisesRegex(Hold,"A trusted retained witness readback failed"):
            self.observed()
    def test_011_tampered_retained_b_original(self):
        self.commit_a();self.commit_b()
        with self.f.witb() as db:
            p=json.loads(db.db.execute("SELECT original FROM consumed").fetchone()[0])
            p["signature_hex"]="0"*128
            db.db.execute("UPDATE consumed SET original=?",(canonical(p),))
        with self.assertRaisesRegex(Hold,"B trusted retained witness readback failed"):
            self.observed()
    def test_012_complete_after_both_normal_commits(self):
        self.commit_a();self.commit_b()
        r=self.complete()
        self.assertEqual((r["independent_custody"],r["external_finality"],r["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_013_same_db_refused(self):
        with self.assertRaisesRegex(Hold,"journals not separate"):
            self.observed(db_b=self.f.db_a)
    def test_014_competing_original_062_denied(self):
        self.commit_a();self.commit_b()
        with self.assertRaisesRegex(Hold,"historical 062 qualification failed"):
            self.observed(trusted062_tip="f"*64)
if __name__=="__main__":unittest.main(verbosity=2)
