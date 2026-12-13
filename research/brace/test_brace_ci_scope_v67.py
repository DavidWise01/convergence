import unittest
from brace_ci_scope_v67 import VERSIONS,audit
def fixture():
 w={};files=set()
 for v in VERSIONS:
  tests=[f"historical-v{i}.test.mjs" for i in range(v)]
  files.update(tests);files.update(x.replace(".test.mjs",".mjs") for x in tests)
  paths=["research/brace/"+x for x in tests]
  paths+=["research/brace/"+x.replace(".test.mjs",".mjs") for x in tests]
  paths+=[f".github/workflows/brace-v{v}.yml"]
  w[v]=f"name: BRACE v{v}\non:\n  push:\n    paths:\n"+\
       "".join(f"      - '{p}'\n" for p in paths)+\
       "  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n  tests:\n    run: node --test "+\
       " ".join("research/brace/"+x for x in tests)+"\n"
 return w,files
class Tests(unittest.TestCase):
 def fails(self,w,f):
  with self.assertRaises(ValueError):audit(w,f)
 def test_01_ten_scoped_workflows_are_nonfinal(self):
  w,f=fixture();r=audit(w,f)
  self.assertEqual(r["workflowCount"],10)
  self.assertFalse(r["CIExecuted"])
  self.assertEqual(r["externalFinality"],"HOLD")
 def test_02_wildcard_refused(self):
  w,f=fixture();w[9]=w[9].replace("'research/brace/historical-v0.mjs'","'research/brace/**'");self.fails(w,f)
 def test_03_missing_cumulative_test(self):
  w,f=fixture();w[10]=w[10].replace("      - 'research/brace/historical-v1.test.mjs'\n","");self.fails(w,f)
 def test_04_missing_cumulative_module(self):
  w,f=fixture();w[11]=w[11].replace("      - 'research/brace/historical-v1.mjs'\n","");self.fails(w,f)
 def test_05_missing_workflow_self_trigger(self):
  w,f=fixture();w[12]=w[12].replace("      - '.github/workflows/brace-v12.yml'\n","");self.fails(w,f)
 def test_06_duplicate_trigger(self):
  w,f=fixture();line="      - 'research/brace/historical-v2.mjs'\n"
  w[13]=w[13].replace(line,line+line);self.fails(w,f)
 def test_07_manual_dispatch_absent(self):
  w,f=fixture();w[14]=w[14].replace("  workflow_dispatch:\n","");self.fails(w,f)
 def test_08_command_loses_test(self):
  w,f=fixture();w[15]=w[15].replace("research/brace/historical-v14.test.mjs","");self.fails(w,f)
 def test_09_other_directory(self):
  w,f=fixture();w[16]=w[16].replace("'research/brace/historical-v3.mjs'","'other/file.mjs'");self.fails(w,f)
 def test_10_unavailable_source(self):
  w,f=fixture();f.remove("historical-v4.mjs");self.fails(w,f)
 def test_11_incomplete_inventory(self):
  w,f=fixture();del w[17];self.fails(w,f)
 def test_12_escaping_path(self):
  w,f=fixture();w[18]=w[18].replace("'research/brace/historical-v3.mjs'","'research/brace/../historical-v3.mjs'");self.fails(w,f)
if __name__=="__main__":unittest.main()
