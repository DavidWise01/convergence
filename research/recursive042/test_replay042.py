"""CONVERGENCE-042 cross-process replay and immutable rejection cases."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from controller040 import Controller,CYCLE
from evaluation041 import canonical,sha
from replay042 import snapshot,from_snapshot,replay_worker,process,reproduce,Archive,GENESIS,Hold,digest

TIME={"calendar":{"year":2026,"month":12,"day":11},
      "clock":{"hour":8,"minute":10,"second":0},
      "angle":{"degree":0,"arcminute":0,"arcsecond":0}}
CYCLEMAP={k:k for k in CYCLE}
REFLECTION={"receive":"read external","mirror":"form comparison",
            "reflect":"evaluate difference"}
GATES={"define_self":True,"fine_self":True,"others_not_self":True}

def lookup(**data):return {"schema":"convergence.lookup-function/041","outputs":data}
def suite():
    return {"schema":"convergence.test-cases/041","cases":[
        {"name":"critical_control","input":"a","expected":1,"critical":True},
        {"name":"noncritical_gain","input":"b","expected":2,"critical":False}]}

class CrossProcess042Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.baseline=root/"base.json";self.candidate=root/"candidate.json"
        self.tests=root/"tests.json";self.snapshot=root/"frozen-plan.json"
        self.archive=root/"archive.sqlite"
        self.baseline.write_bytes(canonical(lookup(a=1,b=0)))
        self.candidate.write_bytes(canonical(lookup(a=1,b=2)))
        self.tests.write_bytes(canonical(suite()))
        self.baseline_sha=sha(self.baseline.read_bytes())
        self.candidate_sha=sha(self.candidate.read_bytes())
        self.tests_sha=sha(self.tests.read_bytes())
        self.controller=Controller(self.baseline_sha)
        self.controller.observe("self_agent","other_alpha","a"*64,{"test":"a"})
        self.controller.observe("self_agent","other_beta","b"*64,{"test":"b"})
        self.controller.propose("proposal_042",self.baseline_sha,
            {"description":"exact lookup fixture","candidate_sha":self.candidate_sha},
            [1,2],TIME,CYCLEMAP,REFLECTION)
        self.controller.evaluate("proposal_042",GATES,self.baseline_sha)
        self.snapshot.write_bytes(canonical(snapshot(self.controller,"proposal_042")))
        self.snapshot_sha=sha(self.snapshot.read_bytes())
    def args(self):
        return (self.snapshot,self.snapshot_sha,self.baseline,
                self.candidate,self.tests,self.tests_sha)
    def test_001_two_fresh_processes_match(self):
        r=reproduce(*self.args())
        self.assertTrue(r["matching"])
        self.assertTrue(r["qualified"])
    def test_002_report_is_nonexecuting(self):
        r=reproduce(*self.args())
        self.assertEqual(r["execution"],"NOT_EXECUTED")
        self.assertEqual(r["deployment"],"HOLD")
        self.assertFalse(self.controller.status()["self_modified"])
    def test_003_worker_result_matches_parent(self):
        baseline=replay_worker(*self.args(),1)
        child=process(*self.args())
        self.assertTrue(child["ok"])
        self.assertEqual(child["report"],baseline)
    def test_004_two_distinct_process_invocations(self):
        a=process(*self.args());b=process(*self.args())
        self.assertTrue(a["ok"] and b["ok"])
        self.assertEqual(a["report"],b["report"])
    def test_005_changed_baseline_pin_rejected(self):
        self.baseline.write_bytes(self.baseline.read_bytes()+b" ")
        self.assertFalse(process(*self.args())["ok"])
    def test_006_changed_candidate_pin_rejected(self):
        self.candidate.write_bytes(self.candidate.read_bytes()+b" ")
        self.assertFalse(process(*self.args())["ok"])
    def test_007_changed_suite_pin_rejected(self):
        self.tests.write_bytes(self.tests.read_bytes()+b" ")
        self.assertFalse(process(*self.args())["ok"])
    def test_008_changed_snapshot_pin_rejected(self):
        self.snapshot.write_bytes(self.snapshot.read_bytes()+b" ")
        self.assertFalse(process(*self.args())["ok"])
    def test_009_snapshot_receipt_substitution_denied(self):
        doc=json.loads(self.snapshot.read_bytes())
        doc["receipt"]["candidate_sha"]="f"*64
        self.snapshot.write_bytes(canonical(doc))
        self.snapshot_sha=sha(self.snapshot.read_bytes())
        with self.assertRaisesRegex(Hold,"receipt changed"):
            replay_worker(*self.args(),1)
    def test_010_competing_proposal_digest_denied(self):
        doc=json.loads(self.snapshot.read_bytes())
        doc["proposal"]["candidate_sha"]="f"*64
        self.snapshot.write_bytes(canonical(doc))
        self.snapshot_sha=sha(self.snapshot.read_bytes())
        with self.assertRaisesRegex(Hold,"binding altered"):
            replay_worker(*self.args(),1)
    def test_011_critical_regression_blocks_qualification(self):
        self.candidate.write_bytes(canonical(lookup(a=0,b=2)))
        self.candidate_sha=sha(self.candidate.read_bytes())
        c=Controller(self.baseline_sha)
        c.observe("self_agent","other_alpha","a"*64,{"test":"a"})
        c.observe("self_agent","other_beta","b"*64,{"test":"b"})
        c.propose("proposal_042",self.baseline_sha,
                  {"description":"regressive","candidate_sha":self.candidate_sha},
                  [1,2],TIME,CYCLEMAP,REFLECTION)
        c.evaluate("proposal_042",GATES,self.baseline_sha)
        self.snapshot.write_bytes(canonical(snapshot(c,"proposal_042")))
        self.snapshot_sha=sha(self.snapshot.read_bytes())
        r=reproduce(*self.args())
        self.assertTrue(r["matching"])
        self.assertFalse(r["qualified"])
    def test_012_failure_of_child_process_is_recordable(self):
        with patch("replay042.process",side_effect=[
            {"ok":False,"reason":"WORKER_REJECTED_OR_FAILED"},
            {"ok":False,"reason":"WORKER_REJECTED_OR_FAILED"}]):
            r=reproduce(*self.args())
        self.assertFalse(r["matching"])
        self.assertFalse(r["qualified"])
        with Archive(self.archive) as a:
            result=a.retain("challenge_042_000001",r,GENESIS)
            self.assertFalse(result["qualified"])
    def test_013_mismatched_child_report_refused(self):
        base=replay_worker(*self.args(),1)
        altered=dict(base);altered["qualified"]=False
        with patch("replay042.process",side_effect=[
            {"ok":True,"report":base},{"ok":True,"report":altered}]):
            r=reproduce(*self.args())
        self.assertFalse(r["matching"])
        self.assertFalse(r["qualified"])
    def test_014_successful_evidence_retention(self):
        r=reproduce(*self.args())
        with Archive(self.archive) as a:
            entry=a.retain("challenge_042_000001",r,GENESIS)
            self.assertEqual(a.audit(entry["tip"])["count"],1)
    def test_015_failed_evidence_retention(self):
        with patch("replay042.process",return_value={
            "ok":False,"reason":"WORKER_REJECTED_OR_FAILED"}):
            r=reproduce(*self.args())
        with Archive(self.archive) as a:
            entry=a.retain("challenge_042_000001",r,GENESIS)
            self.assertFalse(entry["qualified"])
    def test_016_replay_nonce_denied_after_restart(self):
        r=reproduce(*self.args())
        with Archive(self.archive) as a:entry=a.retain("challenge_042_000001",r,GENESIS)
        with Archive(self.archive) as a:
            with self.assertRaisesRegex(Hold,"consumed challenge replay"):
                a.retain("challenge_042_000001",r,entry["tip"])
    def test_017_stale_tip_denied(self):
        r=reproduce(*self.args())
        with Archive(self.archive) as a:
            a.retain("challenge_042_000001",r,GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                a.retain("challenge_042_000002",r,GENESIS)
    def test_018_deleted_history_detected(self):
        r=reproduce(*self.args())
        with Archive(self.archive) as a:
            entry=a.retain("challenge_042_000001",r,GENESIS)
            a.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                a.audit(entry["tip"])
    def test_019_tampered_retained_commitment_denied(self):
        r=reproduce(*self.args())
        with Archive(self.archive) as a:
            entry=a.retain("challenge_042_000001",r,GENESIS)
            a.db.execute("UPDATE receipts SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"receipt corrupted"):
                a.audit(entry["tip"])
    def test_020_changed_rejection_evidence_denied(self):
        r=reproduce(*self.args())
        r["matching"]=False
        with Archive(self.archive) as a:
            with self.assertRaisesRegex(Hold,"evidence not exact"):
                a.retain("challenge_042_000001",r,GENESIS)
    def test_021_invalid_timeout_rejected(self):
        with self.assertRaisesRegex(Hold,"process timeout"):
            process(*self.args(),timeout=0)
    def test_022_invalid_threshold_rejected(self):
        with self.assertRaisesRegex(Hold,"gain threshold"):
            process(*self.args(),threshold=65)
    def test_023_subprocess_output_missing_rejected(self):
        with patch("replay042.subprocess.run",side_effect=OSError("missing")):
            self.assertFalse(process(*self.args())["ok"])
    def test_024_noncanonical_snapshot_denied(self):
        doc=json.loads(self.snapshot.read_bytes())
        self.snapshot.write_text(json.dumps(doc,indent=2))
        self.snapshot_sha=sha(self.snapshot.read_bytes())
        with self.assertRaisesRegex(Hold,"noncanonical fixture"):
            replay_worker(*self.args(),1)
if __name__=="__main__":unittest.main(verbosity=2)
