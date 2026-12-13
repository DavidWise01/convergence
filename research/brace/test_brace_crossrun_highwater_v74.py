import copy,json, tempfile,unittest
from pathlib import Path
from brace_crossrun_highwater_v74 import (
 ARTIFACTS,SUITES,canonical,check_comparison,check_receipt,checkpoint,digest,
 reconcile,validate_manifest
)
C1="b"*40
C2="c"*40
def fixture():
 records=[]
 for rid,commit in ((100,C1),(200,C2)):
  observed={}
  for suite in SUITES:
   modules={"research/brace/"+suite+".mjs":digest(suite.encode())}
   observed[suite]={"observedModules":modules,"exitCode":0}
  roles={}
  for role in ("a","b"):
   receipt={"schema":"BRACE-v73-v8-coverage-observation-v1",
    "role":role,"commit":commit,"githubRunId":str(rid),
    "suites":copy.deepcopy(observed),"externalFinality":"HOLD",
    "notIndependentWitness":True,"fullLoadedModuleAttestation":False}
   receipt["receiptSha256"]=digest(canonical(receipt))
   roles[role]=receipt
  cmp={"status":"TWO_CI_JOB_MODULE_RECEIPTS_MATCH_FINALITY_HOLD",
   "commit":commit,"githubRunId":str(rid),"sameAdministrativeDomain":True,
   "independentWitness":False,"externalFinality":"HOLD",
   "suites":{s:{"manifestSha256":digest(canonical(observed[s]["observedModules"])),"modulesMatched":1} for s in SUITES}}
  artifacts={name:{"id":(rid*10+i),"digest":digest((name+str(rid)).encode())}
      for i,name in enumerate(ARTIFACTS)}
  records.append({"runId":rid,"commit":commit,"artifacts":artifacts,
    "receipts":roles,"comparison":cmp})
 return records
class V74(unittest.TestCase):
 def deny(self,modify):
  r=fixture();modify(r)
  with self.assertRaises(ValueError):checkpoint(r)
 def test_01_two_runs_provisional_only(self):
  p=checkpoint(fixture())
  self.assertEqual(p["highwaterRunId"],200)
  self.assertEqual(p["externalFinality"],"HOLD")
  self.assertFalse(p["offhostRetainedCheckpointReadback"])
  self.assertIsNone(p["independentWitnessSignature"])
 def test_02_reversed_run_order(self):self.deny(lambda x:x.reverse())
 def test_03_duplicate_run(self):self.deny(lambda x:x[1].update(runId=100))
 def test_04_changed_module_digest(self):
  self.deny(lambda x:x[1]["receipts"]["a"]["suites"]["v52"]["observedModules"].update({"research/brace/v52.mjs":"0"*64}))
 def test_05_missing_comparison_suite(self):
  self.deny(lambda x:x[0]["comparison"]["suites"].pop("v61"))
 def test_06_false_independent_witness(self):
  self.deny(lambda x:x[1]["comparison"].update(independentWitness=True))
 def test_07_false_finality(self):
  self.deny(lambda x:x[0]["receipts"]["a"].update(externalFinality="PASS"))
 def test_08_wrong_role(self):
  self.deny(lambda x:x[1]["receipts"]["b"].update(role="a"))
 def test_09_wrong_commit(self):
  self.deny(lambda x:x[0]["comparison"].update(commit="d"*40))
 def test_10_mismatched_artifact_comparison(self):
  self.deny(lambda x:x[1]["comparison"]["suites"]["v54"].update(modulesMatched=2))
 def test_11_bad_receipt_hash(self):
  self.deny(lambda x:x[0]["receipts"]["b"].update(receiptSha256="f"*64))
 def test_12_incomplete_run_inputs(self):
  self.deny(lambda x:x.pop())
 def test_13_manifest_missing_artifact(self):
  pins={"schema":"BRACE-v74-pinned-inputs-v1","runs":[
    {"runId":100,"commit":C1,"artifacts":{}},
    {"runId":200,"commit":C2,"artifacts":{}}]}
  with self.assertRaises(ValueError):validate_manifest(pins)
 def test_14_manifest_valid_fixed_pins(self):
  f=fixture()
  pins={"schema":"BRACE-v74-pinned-inputs-v1",
    "runs":[{"runId":x["runId"],"commit":x["commit"],"artifacts":x["artifacts"]} for x in f]}
  self.assertEqual(len(validate_manifest(pins)),2)
 def test_15_no_challenge_consumed(self):
  x=checkpoint(fixture())
  self.assertFalse(x["oneUseExternalChallengeConsumed"])
  self.assertEqual(x["retainedOrigin"],"GITHUB_ONLY")
if __name__=="__main__":unittest.main()
