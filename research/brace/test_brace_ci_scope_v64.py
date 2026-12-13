import unittest
from brace_ci_scope_v64 import VERSIONS,verify
def sample():
 known=set()
 w={}
 for v in VERSIONS:
  tests=[f"brace-prev-v{i}.test.mjs" for i in range(1,v)]
  known.update(tests);known.add(f"brace-local-v{v}.mjs")
  lines=[f"research/brace/{t}" for t in tests]+[f"research/brace/brace-local-v{v}.mjs",f".github/workflows/brace-v{v}.yml"]
  w[v]=f"name: v{v}\non:\n  push:\n    paths:\n"+''.join(f"      - '{p}'\n" for p in lines)+f"  workflow_dispatch:\njobs:\n  audit:\n    run: node --test "+' '.join(f"research/brace/{t}" for t in tests)+"\n"
 return w,known
class Tests(unittest.TestCase):
 def deny(self,w,k):
  with self.assertRaises(ValueError):verify(w,k)
 def test_01_good_cumulative_scope_is_nonfinal(self):
  w,k=sample();result=verify(w,k)
  self.assertEqual(result["workflowsScreened"],10)
  self.assertFalse(result["CIExecuted"])
  self.assertEqual(result["externalFinality"],"HOLD")
 def test_02_broad_wildcard_refused(self):
  w,k=sample();w[40]=w[40].replace("'research/brace/brace-local-v40.mjs'","'research/brace/**'")
  self.deny(w,k)
 def test_03_missing_test_trigger_refused(self):
  w,k=sample();w[41]=w[41].replace("      - 'research/brace/brace-prev-v20.test.mjs'\n","")
  self.deny(w,k)
 def test_04_missing_manual_dispatch_refused(self):
  w,k=sample();w[42]=w[42].replace("  workflow_dispatch:\n","")
  self.deny(w,k)
 def test_05_duplicate_file_trigger_refused(self):
  w,k=sample();line="      - 'research/brace/brace-local-v43.mjs'\n"
  w[43]=w[43].replace(line,line+line)
  self.deny(w,k)
 def test_06_untracked_dependency_refused(self):
  w,k=sample();k.remove("brace-local-v44.mjs");self.deny(w,k)
 def test_07_absent_workflow_refused(self):
  w,k=sample();del w[45];self.deny(w,k)
 def test_08_self_trigger_absent_refused(self):
  w,k=sample();w[46]=w[46].replace("      - '.github/workflows/brace-v46.yml'\n","")
  self.deny(w,k)
 def test_09_job_test_removed_refused(self):
  w,k=sample();w[47]=w[47].split("\njobs:",1)[0]+"\njobs:\n  audit:\n    run: echo no tests\n"
  self.deny(w,k)
 def test_10_nonliteral_path_refused(self):
  w,k=sample();w[48]=w[48].replace("'research/brace/brace-local-v48.mjs'","research/brace/brace-local-v48.mjs")
  self.deny(w,k)
if __name__=="__main__":unittest.main()
