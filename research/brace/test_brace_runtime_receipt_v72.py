import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from brace_runtime_receipt_v72 import SOURCE,TESTS,execute,validate,receipt_digest

COMMIT="a"*40
class FakeResult:
    returncode=0
    stdout=b"ok 4\n"
    stderr=b""
def runner(command,**kwargs):
    return FakeResult()
def setup():
    tmp=tempfile.TemporaryDirectory()
    root=Path(tmp.name)
    for p in SOURCE:
        target=root/p
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(("authentic fixture file: "+p).encode())
    return tmp,root
class ReceiptTests(unittest.TestCase):
    def run_fixture(self):
        t,root=setup()
        return t,root,execute(root,COMMIT,12345,1,runner=runner)
    def denied(self,mutator):
        t,root,r=self.run_fixture()
        try:
            mutator(r,root)
            r["receiptSha256"]=receipt_digest(r)
            with self.assertRaises(ValueError):validate(r,root)
        finally:t.cleanup()
    def test_01_exact_complete_receipt_remains_nonfinal(self):
        t,root,r=self.run_fixture()
        try:
            self.assertTrue(validate(r,root))
            self.assertEqual(len(r["executions"]),4)
            self.assertEqual(r["externalFinality"],"HOLD")
            self.assertFalse(r["signedByIndependentCustodian"])
        finally:t.cleanup()
    def test_02_missing_suite_rejected(self):
        self.denied(lambda r,root:r["executions"].pop())
    def test_03_duplicate_suite_rejected(self):
        self.denied(lambda r,root:r["executions"][1].update(suite="v52"))
    def test_04_failed_process_rejected(self):
        self.denied(lambda r,root:r["executions"][0].update(exitCode=1))
    def test_05_substituted_command_rejected(self):
        self.denied(lambda r,root:r["executions"][0].update(command=["echo","pass"]))
    def test_06_modified_original_rejected(self):
        self.denied(lambda r,root:(root/SOURCE[0]).write_bytes(b"tampered"))
    def test_07_unsigned_custody_claim_rejected(self):
        self.denied(lambda r,root:r.update(signedByIndependentCustodian=True))
    def test_08_finality_promotion_rejected(self):
        self.denied(lambda r,root:r.update(externalFinality="PASS"))
    def test_09_recovery_promotion_rejected(self):
        self.denied(lambda r,root:r.update(physicalRecoveryProven=True))
    def test_10_invalid_stream_hash_rejected(self):
        self.denied(lambda r,root:r["executions"][0].update(stdoutSha256="none"))
    def test_11_bad_commit_rejected(self):
        self.denied(lambda r,root:r.update(gitCommit="main"))
    def test_12_digest_tampering_rejected(self):
        t,root,r=self.run_fixture()
        try:
            r["githubRunAttempt"]="99"
            with self.assertRaises(ValueError):validate(r,root)
        finally:t.cleanup()
    def test_13_nonzero_actual_runner_denied(self):
        t,root=setup()
        class Failed: returncode=7;stdout=b"";stderr=b"test failed"
        try:
            with self.assertRaises(ValueError):execute(root,COMMIT,123,1,runner=lambda *a,**kw:Failed())
        finally:t.cleanup()
    def test_14_timeout_denied(self):
        t,root=setup()
        def timed(*a,**kw):raise subprocess.TimeoutExpired(cmd="node",timeout=120)
        try:
            with self.assertRaises(ValueError):execute(root,COMMIT,123,1,runner=timed)
        finally:t.cleanup()
    def test_15_no_fake_execution_identity(self):
        t,root=setup()
        try:
            with self.assertRaises(ValueError):execute(root,COMMIT,0,1,runner=runner)
        finally:t.cleanup()
if __name__=="__main__":unittest.main()
