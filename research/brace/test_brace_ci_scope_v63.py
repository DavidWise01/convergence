import unittest
from brace_ci_scope_v63 import EXPECTED,verify

def fixtures():
 result={}
 for version,names in EXPECTED.items():
  paths=["research/brace/"+name for name in names]+[
   f".github/workflows/brace-v{version}.yml"]
  result[version]=f"name: BRACE v{version}\non:\n  push:\n    paths:\n"+\
   "".join(f"      - '{p}'\n" for p in paths)+\
   "  workflow_dispatch:\npermissions:\n  contents: read\n"
 return result
class ScopedHistory(unittest.TestCase):
 def denied(self,items):
  with self.assertRaises(ValueError):verify(items)
 def test_01_exact_ten_scoped(self):
  result=verify(fixtures())
  self.assertEqual(result["workflowsChecked"],10)
  self.assertFalse(result["CIQualified"])
  self.assertEqual(result["externalFinality"],"HOLD")
 def test_02_wildcard_rejected(self):
  f=fixtures();f[49]=f[49].replace("'research/brace/brace-ledger.mjs'","'research/brace/**'")
  self.denied(f)
 def test_03_unlisted_source_rejected(self):
  f=fixtures();f[50]=f[50].replace("'research/brace/brace-succession-v50.mjs'","'research/brace/unrelated.mjs'")
  self.denied(f)
 def test_04_missing_parent_dependency(self):
  f=fixtures();f[52]=f[52].replace("      - 'research/brace/sqlite_durable_v51.py'\n","")
  self.denied(f)
 def test_05_missing_ledger_dependency(self):
  f=fixtures();f[54]=f[54].replace("      - 'research/brace/brace-ledger.mjs'\n","")
  self.denied(f)
 def test_06_missing_workflow_self_trigger(self):
  f=fixtures();f[55]=f[55].replace("      - '.github/workflows/brace-v55.yml'\n","")
  self.denied(f)
 def test_07_duplicate_trigger(self):
  f=fixtures()
  line="      - 'research/brace/brace-enrollment-v57.mjs'\n"
  f[57]=f[57].replace(line,line+line)
  self.denied(f)
 def test_08_manual_dispatch_required(self):
  f=fixtures();f[58]=f[58].replace("  workflow_dispatch:\n","")
  self.denied(f)
 def test_09_missing_workflow_refused(self):
  f=fixtures();del f[49];self.denied(f)
 def test_10_extra_workflow_refused(self):
  f=fixtures();f[63]=f[58];self.denied(f)
 def test_11_path_escape_refused(self):
  f=fixtures();f[56]=f[56].replace("research/brace/brace-offline-recovery-v56.mjs",
    "research/brace/../brace-offline-recovery-v56.mjs")
  self.denied(f)
 def test_12_nonliteral_YAML_path_refused(self):
  f=fixtures();f[53]=f[53].replace("'research/brace/brace-custodian-independence-v53.mjs'",
   "research/brace/brace-custodian-independence-v53.mjs")
  self.denied(f)
if __name__=="__main__":unittest.main()
