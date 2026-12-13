import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import brace_runtime_screen_v71 as mod

def fixture():
 tmp=tempfile.TemporaryDirectory()
 root=Path(tmp.name)
 (root/".github/workflows").mkdir(parents=True)
 src=root/"research/brace";src.mkdir(parents=True)
 (src/"ledger.mjs").write_text("export const value=1;")
 (src/"script.py").write_text("import hashlib\nprint('ok')\n")
 for version in mod.FOCUS:
  (src/f"module-v{version}.mjs").write_text("export const state=1;")
  (root/f".github/workflows/brace-v{version}.yml").write_text(
   f"name: BRACE v{version}\non:\n  push:\n    paths:\n"+
   f"      - 'research/brace/module-v{version}.mjs'\n"+
   "      - 'research/brace/ledger.mjs'\n"+
   "      - 'research/brace/script.py'\n"+
   f"      - '.github/workflows/brace-v{version}.yml'\n"+
   "  workflow_dispatch:\njobs:\n  read:\n")
 return tmp,root,src
def screen(root):
 with patch.object(mod,"static_closure",return_value={"qualifiedWorkflows":4}),\
      patch.object(mod,"workflow_inventory",return_value={
       "braceTriggerFaults":[],"workflowCount":130,"braceWorkflows":70,
       "nonBraceBroadWorkflowNames":["unrelated.yml"]}):
  return mod.audit(root)

class ScreenTests(unittest.TestCase):
 def test_01_exact_scope_software_only(self):
  t,root,src=fixture()
  try:
   result=screen(root)
   self.assertEqual(result["repositoryWorkflows"],130)
   self.assertEqual(result["externalFinality"],"HOLD")
   self.assertFalse(result["dynamicResolutionProven"])
  finally:t.cleanup()
 def test_02_dynamic_nonliteral_import_holds(self):
  t,root,src=fixture()
  try:
   (src/"module-v52.mjs").write_text("const load = import(name);")
   self.assertEqual(screen(root)["status"],"HOLD_DYNAMIC_DEPENDENCY_REVIEW")
  finally:t.cleanup()
 def test_03_literal_dynamic_import_not_promoted(self):
  t,root,src=fixture()
  try:
   (src/"module-v52.mjs").write_text('const load = import("./ledger.mjs");')
   self.assertFalse(screen(root)["dynamicResolutionProven"])
  finally:t.cleanup()
 def test_04_missing_python_subprocess_trigger(self):
  t,root,src=fixture()
  try:
   (src/"module-v52.mjs").write_text(
    'const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"script.py");')
   p=root/".github/workflows/brace-v52.yml"
   p.write_text(p.read_text().replace("      - 'research/brace/script.py'\n",""))
   with self.assertRaises(ValueError):screen(root)
  finally:t.cleanup()
 def test_05_present_python_subprocess_script_screened(self):
  t,root,src=fixture()
  try:
   (src/"module-v52.mjs").write_text(
    'const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"script.py");')
   self.assertEqual(len(screen(root)["focus"][0]["pythonSubprocessReferences"]),1)
  finally:t.cleanup()
 def test_06_missing_script_on_disk(self):
  t,root,src=fixture()
  try:
   (src/"module-v52.mjs").write_text(
    'const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"script.py");')
   (src/"script.py").unlink()
   with self.assertRaises(ValueError):screen(root)
  finally:t.cleanup()
 def test_07_bad_python_syntax(self):
  t,root,src=fixture()
  try:
   (src/"module-v52.mjs").write_text(
    'const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"script.py");')
   (src/"script.py").write_text("def invalid(:\n")
   with self.assertRaises(SyntaxError):screen(root)
  finally:t.cleanup()
 def test_08_repository_brace_trigger_fault(self):
  t,root,src=fixture()
  try:
   with patch.object(mod,"static_closure",return_value={"qualifiedWorkflows":4}),\
        patch.object(mod,"workflow_inventory",return_value={
         "braceTriggerFaults":["brace-v52.yml"],"workflowCount":130,
         "braceWorkflows":70,"nonBraceBroadWorkflowNames":[]}):
    with self.assertRaises(ValueError):mod.audit(root)
  finally:t.cleanup()
if __name__=="__main__":unittest.main()
