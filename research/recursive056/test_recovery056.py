"""CONVERGENCE-056: pre-commit hard-exit recovery and signed-original controls.

A child process opens SQLite WAL/FULL, inserts within BEGIN IMMEDIATE, then
os._exit(77) BEFORE COMMIT. A new connection checks exact last committed tip.
All cryptographic identities remain synthetic fixture signers.
"""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
import test_reconcile055 as prior
from reconcile055 import Ledger as Ledger055,GENESIS as GENESIS055
from recovery056 import DOMAIN,Hold,audit_inflight
from compare043 import canonical

CHILD=r"""
import json,os,sqlite3,sys
from pathlib import Path
from compare043 import canonical,hashbytes
from reconcile055 import Ledger
path,pending,public,pin,previous,marker=sys.argv[1:]
record=json.loads(Path(pending).read_bytes())
with Ledger(path,public,pin) as db:
    db.audit(previous)
    db.db.execute("BEGIN IMMEDIATE")
    raw=canonical(record)
    commit=hashbytes(raw+previous.encode())
    db.db.execute("INSERT INTO reconciliations VALUES (?,?,?,?,?)",
        (record["ordinal"],record["nonce"],previous,raw,commit))
    Path(marker).write_text("INSERTED_UNCOMMITTED")
    os._exit(77)
"""

class Recovery056Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):prior.Reconcile055Tests.setUpClass()
    @classmethod
    def tearDownClass(cls):prior.Reconcile055Tests.tearDownClass()
    def setUp(self):
        self.f=prior.Reconcile055Tests("test_001_full_history_and_signed_reconciliation")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.db=self.root/"055.sqlite"
        self.previous=GENESIS055
    def input(self):
        f=self.f;p=f.parent
        return dict(inputs054=f.upstream(),archive054_path=f.archive054,
            trusted_054_tip=f.trusted054,original054_path=p.restart_file,
            original054_sha=p.restart_sha,reconciliation_path=f.original,
            reconciliation_sha=f.origsha,witness_id="fixture_reconciler_055",
            witness_public=f.pub,witness_pin=f.pubpin,
            ordinal=f.ordinal,nonce=f.nonce,expected_previous055=f.previous,
            url_a=f.url+"/one",host_a="127.0.0.1",
            url_b=f.url+"/two",host_b="127.0.0.1")
    def audit(self,**kwargs):
        args=dict(ledger_path=self.db,trusted_previous=self.previous,
                  original055_args=self.input(),rejected_nonce=self.f.nonce,
                  loopback_test=True)
        args.update(kwargs)
        return audit_inflight(**args)
    def commit_first(self):
        with Ledger055(self.db,self.f.pub,self.f.pubpin) as db:
            result=db.consume(self.f.check(),GENESIS055)
        self.previous=result["tip"]
        self.f.previous=self.previous
        self.f.ordinal=2
        self.f.nonce="reconcile_055_nonce_000002"
        self.f.sign()
    def crash_uncommitted(self):
        f=self.root/"pending.json";f.write_bytes(canonical(self.f.check()))
        marker=self.root/"child.marker"
        run=subprocess.run([sys.executable,"-c",CHILD,str(self.db),str(f),
            self.f.pub,self.f.pubpin,self.previous,str(marker)],
            env=dict(os.environ),capture_output=True,text=True,timeout=35)
        self.assertEqual(run.returncode,77,run.stderr)
        self.assertEqual(marker.read_text(),"INSERTED_UNCOMMITTED")
    def test_001_signed_original_precommit_review(self):
        self.assertEqual(self.audit()["status"],"UNCOMMITTED_INTERRUPTION_RECOVERED")
    def test_002_zero_committed_history(self):
        p=self.audit()
        self.assertEqual((p["committed_count"],p["committed_tip"]),(0,GENESIS055))
    def test_003_never_autocommits_candidate(self):
        self.assertFalse(self.audit()["candidate_committed"])
    def test_004_exact_signed_original_digest(self):
        self.assertEqual(self.audit()["original055_sha"],self.f.origsha)
    def test_005_reopen_twice(self):
        self.assertEqual(self.audit()["readback_connections"],2)
    def test_006_no_external_finality(self):
        p=self.audit()
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_007_hard_exit_before_first_commit(self):
        self.crash_uncommitted()
        self.assertEqual(self.audit()["committed_count"],0)
    def test_008_retry_once_after_crash(self):
        self.crash_uncommitted()
        self.audit()
        with Ledger055(self.db,self.f.pub,self.f.pubpin) as db:
            result=db.consume(self.f.check(),self.previous)
            self.assertEqual(db.audit(result["tip"])["count"],1)
        with self.assertRaisesRegex(Hold,"original nonce or predecessor mismatch"):
            self.audit(trusted_previous=result["tip"])
    def test_009_hard_exit_after_predecessor_commit(self):
        self.commit_first()
        self.crash_uncommitted()
        p=self.audit()
        self.assertEqual((p["committed_count"],p["committed_tip"]),(1,self.previous))
    def test_010_preserve_valid_ancestral_row(self):
        self.commit_first();self.crash_uncommitted()
        with Ledger055(self.db,self.f.pub,self.f.pubpin) as db:
            self.assertEqual(db.audit(self.previous)["count"],1)
    def test_011_reject_stale_trusted_highwater(self):
        self.commit_first()
        with self.assertRaisesRegex(Hold,"original nonce or predecessor mismatch"):
            self.audit(trusted_previous=GENESIS055)
    def test_012_reject_missing_original_054(self):
        self.f.parent.restart_file.unlink()
        with self.assertRaisesRegex(Hold,"original 055 historical verification failed"):
            self.audit()
    def test_013_reject_missing_signed_055_original(self):
        self.f.original.unlink()
        with self.assertRaisesRegex(Hold,"original 055 historical verification failed"):
            self.audit()
    def test_014_reject_modified_signed_original(self):
        self.f.original.write_bytes(self.f.original.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original 055 historical verification failed"):
            self.audit()
    def test_015_reject_wrong_original_hash(self):
        args=self.input();args["reconciliation_sha"]="f"*64
        with self.assertRaisesRegex(Hold,"original 055 historical verification failed"):
            self.audit(original055_args=args)
    def test_016_reject_wrong_predecessor(self):
        with self.assertRaisesRegex(Hold,"original nonce or predecessor mismatch"):
            self.audit(trusted_previous="f"*64)
    def test_017_reject_changed_pending_nonce(self):
        with self.assertRaisesRegex(Hold,"original nonce or predecessor mismatch"):
            self.audit(rejected_nonce="reconcile_055_nonce_000009")
    def test_018_reject_pending_nonce_already_committed(self):
        self.commit_first()
        # Old original remains in committed history, but ordinal must be new.
        original=self.input();original["ordinal"]=1
        with self.assertRaisesRegex(Hold,"original 055 historical verification failed"):
            self.audit(original055_args=original)
    def test_019_reject_deleted_committed_history(self):
        self.commit_first()
        with Ledger055(self.db,self.f.pub,self.f.pubpin) as db:
            db.db.execute("DELETE FROM reconciliations")
        with self.assertRaisesRegex(Hold,"recovered archive mismatches trusted"):
            self.audit()
    def test_020_reject_competing_remote_publication(self):
        args=self.input();args["url_b"]=self.f.url+"/missing"
        with self.assertRaisesRegex(Hold,"original 055 historical verification failed"):
            self.audit(original055_args=args)
    def test_021_reject_corrupt_retained_signature(self):
        self.commit_first()
        with Ledger055(self.db,self.f.pub,self.f.pubpin) as db:
            rec=json.loads(db.db.execute("SELECT original FROM reconciliations").fetchone()[0])
            rec["signature_hex"]="0"*128
            db.db.execute("UPDATE reconciliations SET original=? WHERE ordinal=1",
                          (canonical(rec),))
        with self.assertRaisesRegex(Hold,"recovered archive mismatches trusted"):
            self.audit()
    def test_022_recover_correctly_after_first_commit(self):
        self.commit_first()
        p=self.audit()
        self.assertEqual(p["pending_ordinal"],2)
    def test_023_second_successor_after_uncommitted_crash(self):
        self.commit_first()
        self.crash_uncommitted()
        self.audit()
        with Ledger055(self.db,self.f.pub,self.f.pubpin) as db:
            next_tip=db.consume(self.f.check(),self.previous)["tip"]
            self.assertEqual(db.audit(next_tip)["count"],2)
    def test_024_no_power_loss_claim(self):
        result=self.audit()
        self.assertNotIn("power_loss_verified",result)
if __name__=="__main__":unittest.main(verbosity=2)
