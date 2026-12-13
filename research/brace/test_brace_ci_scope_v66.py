import unittest
from brace_ci_scope_v66 import VERSIONS,audit
def fixtures():
 result={};files=set()
 for v in VERSIONS:
  tests=[f"historical-v{i}.test.mjs" for i in range(v)]
  files.update(tests)
  files.update(n.replace(".test.mjs",".mjs") for n in tests)
  paths=["research/brace/"+n for n in tests]
  paths+=["research/brace/"+n.replace(".test.mjs",".mjs") for n in tests]
  paths+=[f".github/workflows/brace-v{v}.yml"]
  result[v]=f"name: BRACE v{v}\non:\n  push:\n    paths:\n"+\
    "".join(f"      - '{p}'\n" for p in paths)+\
    "  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n  tests:\n    run: node --test "+\
    " ".join("research/brace/"+n for n in tests)+"\n"
 return result,files
class ScopeV66(unittest.TestCase):
 def denied(self,w,files):
  with self.assertRaises(ValueError):audit(w,files)
 def test_01_complete_scope_only(self):
  w,f=fixtures();r=audit(w,f)
  self.assertEqual(r["workflowCount"],10)
  self.assertFalse(r["ciExecuted"]);self.assertEqual(r["externalFinality"],"HOLD")
 def test_02_broad_wildcard(self):
  w,f=fixtures();w[19]=w[19].replace("'research/brace/historical-v0.mjs'","'research/brace/**'");self.denied(w,f)
 def test_03_missing_test_trigger(self):
  w,f=fixtures();w[20]=w[20].replace("      - 'research/brace/historical-v10.test.mjs'\n","");self.denied(w,f)
 def test_04_missing_module_trigger(self):
  w,f=fixtures();w[21]=w[21].replace("      - 'research/brace/historical-v11.mjs'\n","");self.denied(w,f)
 def test_05_missing_self_trigger(self):
  w,f=fixtures();w[22]=w[22].replace("      - '.github/workflows/brace-v22.yml'\n","");self.denied(w,f)
 def test_06_duplicate_trigger(self):
  w,f=fixtures();line="      - 'research/brace/historical-v2.mjs'\n"
  w[23]=w[23].replace(line,line+line);self.denied(w,f)
 def test_07_manual_dispatch_missing(self):
  w,f=fixtures();w[24]=w[24].replace("  workflow_dispatch:\n","");self.denied(w,f)
 def test_08_test_command_missing_predecessor(self):
  w,f=fixtures();w[25]=w[25].replace("research/brace/historical-v24.test.mjs","")
  self.denied(w,f)
 def test_09_extra_directory(self):
  w,f=fixtures();w[26]=w[26].replace("'research/brace/historical-v2.mjs'","'other/path'");self.denied(w,f)
 def test_10_missing_source_on_disk(self):
  w,f=fixtures();f.remove("historical-v4.mjs");self.denied(w,f)
 def test_11_incomplete_inventory(self):
  w,f=fixtures();del w[27];self.denied(w,f)
 def test_12_path_escape(self):
  w,f=fixtures();w[28]=w[28].replace("'research/brace/historical-v5.mjs'","'research/brace/../historical-v5.mjs'")
  self.denied(w,f)
if __name__=="__main__":unittest.main()
