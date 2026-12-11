"""CONVERGENCE-033 real subprocess and simulated-witness adversarial suite."""
import hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from certificate029 import read_bundle,certify
from checkpoint032 import initialize,recover as local_recover,admit as local_admit
from registry031 import Registry,GENESIS as LOCAL_GENESIS
from witness033 import Witness,GENESIS as WITNESS_GENESIS,Hold as WitnessHold
from coordinator033 import local_request,exact_witness_ack,status,submit,reconcile,Hold

def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def projector(n,discard):
    return [["0" if i==j==discard else "1" if i==j else "0" for j in range(n)] for i in range(n)]

class Witness033Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/"local.sqlite";self.cp=self.root/"local-highwater.json"
        self.wdb=self.root/"witness.sqlite";self.ack=self.root/"ack.json"
        self.src=self.root/"source.json";self.cert=self.root/"cert.json"
        src={"schema":"convergence.original-projections/1",
             "source":{"repository":"synthetic/tests","artifact":"fixture",
                       "commit":"synthetic","original_artifact_sha256":"0"*64},
             "projections":[projector(4,2),projector(4,3)]}
        b=json.dumps(src,sort_keys=True).encode();self.src.write_bytes(b);self.src_sha=hash_bytes(b)
        rows,provenance=read_bundle(self.src,self.src_sha,2,4,3)
        cert=certify(rows);cert.update(source=provenance,bundle_sha256=self.src_sha)
        b=json.dumps(cert,sort_keys=True).encode();self.cert.write_bytes(b);self.cert_sha=hash_bytes(b)
        initialize(self.db,self.cp)
        local_admit(self.db,self.cp,self.src,self.src_sha,self.cert,self.cert_sha,
                    "convergence033-challenge-000001",count=2,dimension=4,individual_rank=3)
        self.assertEqual(local_recover(self.db,self.cp)["count"],1)
        self.script=Path(__file__).with_name("coordinator033.py")
    def proc(self,mode,point=None):
        args=[sys.executable,str(self.script),mode,str(self.db),str(self.cp),
              str(self.wdb),str(self.ack)]
        if point is not None:args.append(point)
        return subprocess.run(args,env=os.environ.copy(),capture_output=True,text=True,timeout=15)
    def test_001_missing_witness_is_explicit_hold(self):
        self.assertEqual(status(self.db,self.cp,self.wdb,self.ack),"HOLD_WITNESS_MISSING")
    def test_002_separate_subprocess_admission_succeeds(self):
        p=self.proc("submit");self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(status(self.db,self.cp,self.wdb,self.ack),"SIMULATED_ACK_MATCHED_CUSTODY_HOLD")
    def test_003_kill_after_witness_before_local_ack(self):
        p=self.proc("submit","after_witness_ack");self.assertEqual(p.returncode,81,p.stderr)
        self.assertEqual(status(self.db,self.cp,self.wdb,self.ack),"HOLD_ACK_NOT_RETAINED")
        self.assertFalse(self.ack.exists())
    def test_004_interrupted_ack_exact_reconciliation(self):
        self.assertEqual(self.proc("submit","after_witness_ack").returncode,81)
        p=self.proc("reconcile");self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(status(self.db,self.cp,self.wdb,self.ack),"SIMULATED_ACK_MATCHED_CUSTODY_HOLD")
    def test_005_kill_after_local_ack_recovers(self):
        p=self.proc("submit","after_local_ack");self.assertEqual(p.returncode,82,p.stderr)
        self.assertEqual(status(self.db,self.cp,self.wdb,self.ack),"SIMULATED_ACK_MATCHED_CUSTODY_HOLD")
    def test_006_duplicate_submission_rejected(self):
        self.assertEqual(self.proc("submit").returncode,0)
        p=self.proc("submit");self.assertEqual(p.returncode,2)
        self.assertIn("replay",p.stderr)
    def test_007_old_witness_tip_rejected(self):
        self.assertEqual(self.proc("submit").returncode,0)
        request=local_request(self.db,self.cp)
        with Witness(self.wdb) as w:
            with self.assertRaisesRegex(WitnessHold,"stale/competing witness checkpoint"):
                w.acknowledge(request,WITNESS_GENESIS,LOCAL_GENESIS)
    def test_008_competing_local_tip_rejected(self):
        request=local_request(self.db,self.cp)
        with Witness(self.wdb) as w:
            with self.assertRaisesRegex(WitnessHold,"predecessor/ordinal conflict"):
                w.acknowledge(request,WITNESS_GENESIS,"a"*64)
    def test_009_retained_witness_ack_mutation_rejected(self):
        self.assertEqual(self.proc("submit").returncode,0)
        with Witness(self.wdb) as w:
            w.db.execute("UPDATE receipts SET ack_sha=? WHERE ordinal=1",("b"*64,))
        with self.assertRaisesRegex(WitnessHold,"tampered"):
            status(self.db,self.cp,self.wdb,self.ack)
    def test_010_local_ack_substitution_rejected(self):
        self.assertEqual(self.proc("submit").returncode,0)
        receipt=json.loads(self.ack.read_bytes());receipt["ack_sha"]="c"*64
        self.ack.write_bytes(json.dumps(receipt,sort_keys=True,separators=(",",":")).encode())
        with self.assertRaisesRegex(Hold,"substituted"):
            status(self.db,self.cp,self.wdb,self.ack)
    def test_011_source_highwater_rollback_rejected(self):
        self.assertEqual(self.proc("submit").returncode,0)
        with Registry(self.db) as r:
            r.db.execute("DELETE FROM accepted")
        with self.assertRaisesRegex(Exception,"divergence"):
            status(self.db,self.cp,self.wdb,self.ack)
    def test_012_reconcile_without_witness_refused(self):
        p=self.proc("reconcile");self.assertEqual(p.returncode,2)
        self.assertIn("witness missing",p.stderr)
    def test_013_reconcile_second_time_denied(self):
        self.assertEqual(self.proc("submit","after_witness_ack").returncode,81)
        self.assertEqual(self.proc("reconcile").returncode,0)
        p=self.proc("reconcile");self.assertEqual(p.returncode,2)
        self.assertIn("already reconciled",p.stderr)
    def test_014_witness_conflicting_source_replay_refused(self):
        self.assertEqual(self.proc("submit").returncode,0)
        request=local_request(self.db,self.cp)
        request["source_sha"]="d"*64
        with Witness(self.wdb) as w:
            with self.assertRaisesRegex(WitnessHold,"checkpoint"):
                w.acknowledge(request,WITNESS_GENESIS,LOCAL_GENESIS)
if __name__=="__main__":unittest.main(verbosity=2)
