import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from brace_v8_modules_v73 import SUITES,compare,validate,sha,canonical

COMMIT="b"*40
def fixture():
 temp=tempfile.TemporaryDirectory()
 root=Path(temp.name)
 suites={}
 for suite,entry in SUITES.items():
  main=entry.replace(".test.mjs",".mjs")
  for file in (entry,main):
   target=root/file;target.parent.mkdir(parents=True,exist_ok=True)
   target.write_text(f"original {file}\n",encoding="utf-8")
  modules={p:sha((root/p).read_bytes()) for p in (entry,main)}
  suites[suite]={"command":["node","--test",entry],"exitCode":0,
    "stdoutSha256":sha(b"stdout"),"stderrSha256":sha(b"stderr"),
    "observedModules":modules}
 def receipt(role):
  value={"schema":"BRACE-v73-v8-coverage-observation-v1",
    "commit":COMMIT,"githubRunId":"12345","attempt":"1","role":role,
    "suites":copy.deepcopy(suites),
    "observationMethod":"NODE_V8_COVERAGE file URLs",
    "notIndependentWitness":True,"fullLoadedModuleAttestation":False,
    "physicalRecoveryProven":False,"externalFinality":"HOLD"}
  value["receiptSha256"]=sha(canonical(value))
  return value
 return temp,root,receipt("a"),receipt("b")
def resign(x):
 x["receiptSha256"]=sha(canonical({k:v for k,v in x.items() if k!="receiptSha256"}))
class V73Tests(unittest.TestCase):
 def test_01_two_job_reconciliation_is_nonfinal(self):
  t,r,a,b=fixture()
  try:
   result=compare(a,b,r)
   self.assertEqual(len(result["suites"]),4)
   self.assertTrue(result["sameAdministrativeDomain"])
   self.assertEqual(result["externalFinality"],"HOLD")
  finally:t.cleanup()
 def denied(self,mutation,resign_after=True):
  t,r,a,b=fixture()
  try:
   mutation(a,b,r)
   if resign_after:
    resign(a);resign(b)
   with self.assertRaises(ValueError):compare(a,b,r)
  finally:t.cleanup()
 def test_02_same_job_role_rejected(self):
  self.denied(lambda a,b,r:b.update(role="a"))
 def test_03_commit_substitution_rejected(self):
  self.denied(lambda a,b,r:b.update(commit="c"*40))
 def test_04_attempt_substitution_rejected(self):
  self.denied(lambda a,b,r:b.update(attempt="2"))
 def test_05_missing_suite_rejected(self):
  self.denied(lambda a,b,r:b["suites"].pop("v54"))
 def test_06_nonzero_exit_rejected(self):
  self.denied(lambda a,b,r:a["suites"]["v52"].update(exitCode=1))
 def test_07_module_hash_disagreement_rejected(self):
  self.denied(lambda a,b,r:b["suites"]["v60"]["observedModules"].update(
   {"research/brace/brace-ci-admission-v60.mjs":"0"*64}))
 def test_08_modified_original_rejected(self):
  self.denied(lambda a,b,r:(r/SUITES["v52"]).write_text("tampered"))
 def test_09_false_independent_custody_rejected(self):
  self.denied(lambda a,b,r:a.update(notIndependentWitness=False))
 def test_10_false_external_finality_rejected(self):
  self.denied(lambda a,b,r:a.update(externalFinality="PASS"))
 def test_11_false_loaded_module_attestation_rejected(self):
  self.denied(lambda a,b,r:b.update(fullLoadedModuleAttestation=True))
 def test_12_receipt_digest_substitution_rejected(self):
  self.denied(lambda a,b,r:a.update(receiptSha256="0"*64),False)
 def test_13_untrusted_added_path_rejected(self):
  self.denied(lambda a,b,r:b["suites"]["v61"]["observedModules"].update(
    {"../../etc/passwd":"0"*64}))
 def test_14_process_command_substitution_rejected(self):
  self.denied(lambda a,b,r:a["suites"]["v52"].update(command=["echo","pass"]))
 def test_15_physical_recovery_promotion_rejected(self):
  self.denied(lambda a,b,r:a.update(physicalRecoveryProven=True))
if __name__=="__main__":unittest.main()
