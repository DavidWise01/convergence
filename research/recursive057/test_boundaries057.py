"""CONVERGENCE-057: actual os._exit at four SQLite transaction boundaries.

Each fixture creates complete original signed 047–055 ancestry. Child exits
at specified point; parent reopens the ledger and authenticates history.
"""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from compare043 import canonical,hashbytes
import test_reconcile055 as prior
from reconcile055 import Ledger as Ledger055,GENESIS as GENESIS055
from boundaries057 import verify,Hold

CHILD=r"""
import json,os,sys
from pathlib import Path
from compare043 import canonical,hashbytes
from reconcile055 import Ledger
path,pending,pub,pin,previous,phase,marker=sys.argv[1:]
proof=json.loads(Path(pending).read_bytes())
with Ledger(path,pub,pin) as db:
    db.audit(previous)
    if phase=="BEFORE_BEGIN":
        Path(marker).write_text(phase);os._exit(71)
    db.db.execute("BEGIN IMMEDIATE")
    if phase=="AFTER_BEGIN":
        Path(marker).write_text(phase);os._exit(72)
    raw=canonical(proof);sha=hashbytes(raw+previous.encode())
    db.db.execute("INSERT INTO reconciliations VALUES(?,?,?,?,?)",
                  (proof["ordinal"],proof["nonce"],previous,raw,sha))
    if phase=="AFTER_INSERT":
        Path(marker).write_text(phase);os._exit(73)
    db.db.execute("COMMIT")
    if phase=="AFTER_COMMIT":
        Path(marker).write_text(phase);os._exit(74)
    raise AssertionError("unrecognized boundary")
"""

class Boundary057Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):prior.Reconcile055Tests.setUpClass()
    @classmethod
    def tearDownClass(cls):prior.Reconcile055Tests.tearDownClass()
    def setUp(self):
        self.fixture=prior.Reconcile055Tests("test_001_full_history_and_signed_reconciliation")
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.ledger_file=self.root/"ledger.sqlite"
        self.previous=GENESIS055
    def args(self):
        f=self.fixture;p=f.parent
        return dict(inputs054=f.upstream(),archive054_path=f.archive054,
            trusted_054_tip=f.trusted054,original054_path=p.restart_file,
            original054_sha=p.restart_sha,reconciliation_path=f.original,
            reconciliation_sha=f.origsha,witness_id="fixture_reconciler_055",
            witness_public=f.pub,witness_pin=f.pubpin,
            ordinal=f.ordinal,nonce=f.nonce,expected_previous055=f.previous,
            url_a=f.url+"/one",host_a="127.0.0.1",
            url_b=f.url+"/two",host_b="127.0.0.1")
    def preexisting(self):
        with Ledger055(self.ledger_file,self.fixture.pub,self.fixture.pubpin) as db:
            out=db.consume(self.fixture.check(),GENESIS055)
        self.previous=out["tip"]
        self.fixture.previous=self.previous
        self.fixture.ordinal=2
        self.fixture.nonce="reconcile_055_nonce_000002"
        self.fixture.sign()
    def crash(self,phase):
        orig=self.fixture.check()
        file=self.root/"candidate.json";file.write_bytes(canonical(orig))
        marker=self.root/"crash.marker"
        env=dict(os.environ)
        run=subprocess.run([sys.executable,"-c",CHILD,str(self.ledger_file),
            str(file),self.fixture.pub,self.fixture.pubpin,self.previous,
            phase,str(marker)],env=env,capture_output=True,text=True,timeout=35)
        expected={"BEFORE_BEGIN":71,"AFTER_BEGIN":72,"AFTER_INSERT":73,"AFTER_COMMIT":74}[phase]
        self.assertEqual(run.returncode,expected,run.stderr)
        self.assertEqual(marker.read_text(),phase)
        return orig
    def checked(self,phase,expected=None,**changes):
        # Do not pre-qualify damaged originals in the test harness:
        # exercise the 057 verifier's own fail-closed source handling.
        if expected is not None:
            tip=expected
        elif phase=="AFTER_COMMIT":
            proof=self.fixture.check()
            tip=hashbytes(canonical(proof)+self.previous.encode())
        else:
            tip=self.previous
        args=dict(ledger_path=self.ledger_file,previous_tip=self.previous,
            original055_args=self.args(),checkpoint=tip,
            nonce=self.fixture.nonce,phase=phase,loopback_test=True)
        args.update(changes)
        return verify(**args)
    def test_001_crash_before_begin(self):
        self.crash("BEFORE_BEGIN")
        p=self.checked("BEFORE_BEGIN")
        self.assertEqual(p["committed_count"],0)
    def test_002_crash_after_begin(self):
        self.crash("AFTER_BEGIN")
        self.assertFalse(self.checked("AFTER_BEGIN")["candidate_committed"])
    def test_003_crash_after_insert_without_commit(self):
        self.crash("AFTER_INSERT")
        self.assertEqual(self.checked("AFTER_INSERT")["expected_tip"],GENESIS055)
    def test_004_crash_after_commit(self):
        self.crash("AFTER_COMMIT")
        self.assertTrue(self.checked("AFTER_COMMIT")["candidate_committed"])
    def test_005_earlier_ancestry_survives_uncommitted_insert(self):
        self.preexisting()
        self.crash("AFTER_INSERT")
        p=self.checked("AFTER_INSERT")
        self.assertEqual((p["committed_count"],p["expected_tip"]),(1,self.previous))
    def test_006_later_commit_survives_hard_exit(self):
        self.preexisting()
        self.crash("AFTER_COMMIT")
        self.assertEqual(self.checked("AFTER_COMMIT")["committed_count"],2)
    def test_007_replay_absent_before_commit(self):
        self.crash("AFTER_INSERT")
        with Ledger055(self.ledger_file,self.fixture.pub,self.fixture.pubpin) as db:
            db.audit(self.previous)
            self.assertIsNone(db.db.execute("SELECT 1 FROM reconciliations WHERE nonce=?",
                                            (self.fixture.nonce,)).fetchone())
    def test_008_replay_present_after_commit(self):
        self.crash("AFTER_COMMIT")
        self.checked("AFTER_COMMIT")
        with Ledger055(self.ledger_file,self.fixture.pub,self.fixture.pubpin) as db:
            with self.assertRaisesRegex(Exception,"highwater rollback"):
                db.audit(self.previous)
    def test_009_single_retry_after_abort(self):
        self.crash("AFTER_INSERT")
        self.checked("AFTER_INSERT")
        with Ledger055(self.ledger_file,self.fixture.pub,self.fixture.pubpin) as db:
            out=db.consume(self.fixture.check(),self.previous)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_010_no_duplicate_retry_after_commit(self):
        self.crash("AFTER_COMMIT")
        p=self.checked("AFTER_COMMIT")
        with Ledger055(self.ledger_file,self.fixture.pub,self.fixture.pubpin) as db:
            with self.assertRaisesRegex(Exception,"highwater rollback"):
                db.consume(self.fixture.check(),self.previous)
    def test_011_wrong_checkpoint_after_commit(self):
        self.crash("AFTER_COMMIT")
        with self.assertRaisesRegex(Hold,"checkpoint contradicts"):
            self.checked("AFTER_COMMIT",expected=self.previous)
    def test_012_wrong_checkpoint_before_commit(self):
        self.crash("AFTER_INSERT")
        wrong="f"*64
        with self.assertRaisesRegex(Hold,"checkpoint contradicts"):
            self.checked("AFTER_INSERT",expected=wrong)
    def test_013_unrecognized_crash_boundary(self):
        with self.assertRaisesRegex(Hold,"unsupported interruption boundary"):
            self.checked("UNKNOWN")
    def test_014_missing_signed_original(self):
        self.fixture.original.unlink()
        with self.assertRaisesRegex(Hold,"authentic signed predecessor missing"):
            self.checked("BEFORE_BEGIN")
    def test_015_modified_original_byte(self):
        self.fixture.original.write_bytes(self.fixture.original.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"authentic signed predecessor missing"):
            self.checked("AFTER_BEGIN")
    def test_016_competing_published_source(self):
        args=self.args();args["url_b"]=self.fixture.url+"/missing"
        with self.assertRaisesRegex(Hold,"authentic signed predecessor missing"):
            self.checked("BEFORE_BEGIN",original055_args=args)
    def test_017_stale_prior_tip(self):
        with self.assertRaisesRegex(Hold,"signed nonce or predecessor substituted"):
            self.checked("BEFORE_BEGIN",previous_tip="f"*64)
    def test_018_wrong_original_nonce(self):
        with self.assertRaisesRegex(Hold,"signed nonce or predecessor substituted"):
            self.checked("AFTER_INSERT",nonce="changed_057_nonce_000001")
    def test_019_reject_erased_committed_history(self):
        self.preexisting()
        self.crash("AFTER_INSERT")
        with Ledger055(self.ledger_file,self.fixture.pub,self.fixture.pubpin) as db:
            db.db.execute("DELETE FROM reconciliations")
        with self.assertRaisesRegex(Hold,"uncommitted boundary not recovered"):
            self.checked("AFTER_INSERT")
    def test_020_nonpromotion(self):
        self.crash("AFTER_INSERT")
        p=self.checked("AFTER_INSERT")
        self.assertEqual((p["external_finality"],p["independent_custody"],p["deployment"]),
                         ("HOLD","UNVERIFIED","HOLD"))
    def test_021_candidate_never_executed(self):
        self.crash("BEFORE_BEGIN")
        self.assertFalse(self.checked("BEFORE_BEGIN")["candidate_committed"])
    def test_022_two_distinct_file_connections(self):
        self.crash("AFTER_INSERT")
        self.assertEqual(self.checked("AFTER_INSERT")["status"],
                         "PROCESS_BOUNDARY_RECOVERY_VERIFIED")
if __name__=="__main__":unittest.main(verbosity=2)
