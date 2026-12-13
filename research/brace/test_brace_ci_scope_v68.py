import unittest
from brace_ci_scope_v68 import VERSIONS,audit,workflow_name

def fixture():
 w={};files=set()
 for v in VERSIONS:
  tests=[f"early-v{i}.test.mjs" for i in range(v)]
  files.update(tests);files.update(x.replace(".test.mjs",".mjs") for x in tests)
  paths=["research/brace/"+x for x in tests]
  paths+=["research/brace/"+x.replace(".test.mjs",".mjs") for x in tests]
  paths+=[".github/workflows/"+workflow_name(v)]
  w[v]=f"name: BRACE early v{v}\non:\n  push:\n    paths:\n"+\
       "".join(f"      - '{p}'\n" for p in paths)+\
       "  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n  tests:\n    run: node --test "+\
       " ".join("research/brace/"+x for x in tests)+"\n"
 return w,files
class EarlyScopeTests(unittest.TestCase):
 def deny(self,w,files):
  with self.assertRaises(ValueError):audit(w,files)
 def test_01_complete_scoped_inventory_still_hold(self):
  w,f=fixture();r=audit(w,f)
  self.assertEqual(r["workflowsScreened"],8)
  self.assertFalse(r["CIExecuted"])
  self.assertEqual(r["externalFinality"],"HOLD")
 def test_02_base_receipt_wildcard_refused(self):
  w,f=fixture();w[1]=w[1].replace("'research/brace/early-v0.mjs'","'research/brace/**'");self.deny(w,f)
 def test_03_missing_test_trigger(self):
  w,f=fixture();w[2]=w[2].replace("      - 'research/brace/early-v1.test.mjs'\n","");self.deny(w,f)
 def test_04_missing_source_trigger(self):
  w,f=fixture();w[3]=w[3].replace("      - 'research/brace/early-v1.mjs'\n","");self.deny(w,f)
 def test_05_missing_workflow_self_trigger(self):
  w,f=fixture();w[4]=w[4].replace("      - '.github/workflows/brace-v4.yml'\n","");self.deny(w,f)
 def test_06_duplicate_path(self):
  w,f=fixture();line="      - 'research/brace/early-v1.mjs'\n"
  w[5]=w[5].replace(line,line+line);self.deny(w,f)
 def test_07_missing_manual_dispatch(self):
  w,f=fixture();w[6]=w[6].replace("  workflow_dispatch:\n","");self.deny(w,f)
 def test_08_original_test_removed(self):
  w,f=fixture();w[7]=w[7].replace("research/brace/early-v6.test.mjs","");self.deny(w,f)
 def test_09_unlisted_source_file(self):
  w,f=fixture();f.remove("early-v3.mjs");self.deny(w,f)
 def test_10_unexpected_directory(self):
  w,f=fixture();w[8]=w[8].replace("'research/brace/early-v2.mjs'","'outside/file.mjs'");self.deny(w,f)
 def test_11_missing_workflow(self):
  w,f=fixture();del w[8];self.deny(w,f)
 def test_12_path_escape(self):
  w,f=fixture();w[7]=w[7].replace("'research/brace/early-v3.mjs'","'research/brace/../early-v3.mjs'");self.deny(w,f)
if __name__=="__main__": unittest.main()
