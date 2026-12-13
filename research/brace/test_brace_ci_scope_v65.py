import unittest
from brace_ci_scope_v65 import VERSIONS,audit
def fixture():
 result={}
 for v in VERSIONS:
  tests=[f"brace-example-v{i}.test.mjs" for i in range(v)]
  paths=["research/brace/"+n for n in tests]
  paths+=["research/brace/"+n.replace(".test.mjs",".mjs") for n in tests]
  paths+=[".github/workflows/brace-v%d.yml"%v]
  result[v]=f"name: BRACE v{v}\non:\n  push:\n    paths:\n"+\
   "".join(f"      - '{p}'\n" for p in paths)+\
   "  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n  tests:\n    run: node --test "+\
   " ".join("research/brace/"+n for n in tests)+"\n"
 return result
class ScopeV65Tests(unittest.TestCase):
 def deny(self,x):
  with self.assertRaises(ValueError):audit(x)
 def test_01_cumulative_tests_preserved_no_finality(self):
  x=audit(fixture())
  self.assertEqual(x["workflowsScreened"],10)
  self.assertFalse(x["testsExecuted"]);self.assertEqual(x["externalFinality"],"HOLD")
 def test_02_wildcard_rejected(self):
  x=fixture();x[29]=x[29].replace("'research/brace/brace-example-v0.mjs'","'research/brace/**'");self.deny(x)
 def test_03_missing_cumulative_test_trigger(self):
  x=fixture();x[30]=x[30].replace("      - 'research/brace/brace-example-v10.test.mjs'\n","");self.deny(x)
 def test_04_missing_module_trigger(self):
  x=fixture();x[31]=x[31].replace("      - 'research/brace/brace-example-v12.mjs'\n","");self.deny(x)
 def test_05_missing_workflow_trigger(self):
  x=fixture();x[32]=x[32].replace("      - '.github/workflows/brace-v32.yml'\n","");self.deny(x)
 def test_06_duplicate_path_trigger(self):
  x=fixture();line="      - 'research/brace/brace-example-v2.mjs'\n"
  x[33]=x[33].replace(line,line+line);self.deny(x)
 def test_07_missing_manual_dispatch(self):
  x=fixture();x[34]=x[34].replace("  workflow_dispatch:\n","");self.deny(x)
 def test_08_test_command_truncated(self):
  x=fixture();x[35]=x[35].replace("research/brace/brace-example-v34.test.mjs","")
  self.deny(x)
 def test_09_unknown_path_domain(self):
  x=fixture();x[36]=x[36].replace("      - '.github/workflows/brace-v36.yml'",
   "      - 'somewhere/else.yml'");self.deny(x)
 def test_10_incomplete_inventory(self):
  x=fixture();del x[37];self.deny(x)
 def test_11_path_escape(self):
  x=fixture();x[38]=x[38].replace("'research/brace/brace-example-v22.mjs'",
   "'research/brace/../brace-example-v22.mjs'");self.deny(x)
 def test_12_false_noncanonical_path(self):
  x=fixture();x[29]=x[29].replace("'research/brace/brace-example-v6.mjs'",
   "research/brace/brace-example-v6.mjs");self.deny(x)
if __name__=="__main__":unittest.main()
