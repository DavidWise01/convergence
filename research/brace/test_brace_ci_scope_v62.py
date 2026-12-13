import unittest
from brace_ci_scope_v62 import OWNERS,audit

def fixture():
 result={}
 for version,names in OWNERS.items():
  paths=["research/brace/"+name for name in names]+[
    ".github/workflows/brace-v"+version+".yml"]
  result[version]="name: BRACE v"+version+"\non:\n  push:\n    paths:\n"+   "".join("      - '"+path+"'\n" for path in paths)+   "  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n  static:\n    runs-on: ubuntu-latest\n"
 return result
class ScopeV62(unittest.TestCase):
 def denied(self,items):
  with self.assertRaises(ValueError):audit(items)
 def test_01_narrow_triggers_screened_and_finality_hold(self):
  r=audit(fixture())
  self.assertEqual(r["scopedWorkflows"],4)
  self.assertFalse(r["ciJobsSucceeded"])
  self.assertEqual(r["externalFinality"],"HOLD")
 def test_02_old_broad_wildcard_rejected(self):
  f=fixture();f["61"]=f["61"].replace(
   "      - 'research/brace/brace-ci-diagnostics-v61.mjs'",
   "      - 'research/brace/**'")
  self.denied(f)
 def test_03_missing_source_path_rejected(self):
  f=fixture();f["59"]=f["59"].replace(
   "      - 'research/brace/brace_provenance_v59.py'\n","")
  self.denied(f)
 def test_04_missing_dependency_rejected(self):
  f=fixture();f["59"]=f["59"].replace(
   "      - 'research/brace/brace_evidence_intake_v58.py'\n","")
  self.denied(f)
 def test_05_missing_manual_dispatch_rejected(self):
  f=fixture();f["60"]=f["60"].replace("  workflow_dispatch:\n","")
  self.denied(f)
 def test_06_duplicated_path_rejected(self):
  f=fixture();line="      - 'research/brace/brace-ci-admission-v60.mjs'\n"
  f["60"]=f["60"].replace(line,line+line)
  self.denied(f)
 def test_07_unexpected_path_rejected(self):
  f=fixture();f["61"]=f["61"].replace(
   "  workflow_dispatch:", "      - 'research/brace/unrelated.py'\n  workflow_dispatch:")
  self.denied(f)
 def test_08_recursive_glob_rejected(self):
  f=fixture();f["62"]=f["62"].replace(
   "      - 'research/brace/brace_ci_scope_v62.py'",
   "      - 'research/brace/**'")
  self.denied(f)
 def test_09_missing_workflow_pin_rejected(self):
  f=fixture();f["61"]=f["61"].replace(
   "      - '.github/workflows/brace-v61.yml'\n","")
  self.denied(f)
 def test_10_missing_workflow_inventory_rejected(self):
  f=fixture();del f["59"];self.denied(f)
 def test_11_nonliteral_input_rejected(self):
  f=fixture();f["60"]=f["60"].replace(
   "      - 'research/brace/brace-ci-admission-v60.mjs'",
   "      - research/brace/brace-ci-admission-v60.mjs")
  self.denied(f)
 def test_12_invalid_relative_escape_rejected(self):
  f=fixture();f["59"]=f["59"].replace(
   "research/brace/brace_provenance_v59.py",
   "research/brace/../brace_provenance_v59.py")
  self.denied(f)
if __name__=="__main__":unittest.main()
