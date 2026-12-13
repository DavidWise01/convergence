import tempfile, unittest
from pathlib import Path
from brace_import_closure_v70 import audit,VERSIONS

def fixture():
 temp=tempfile.TemporaryDirectory()
 root=Path(temp.name)
 source=root/"research/brace"
 workflows=root/".github/workflows"
 source.mkdir(parents=True);workflows.mkdir(parents=True)
 (source/"core.mjs").write_text("export const x=1;")
 (source/"dep.mjs").write_text('import {x} from "./core.mjs"; export const y=x;')
 for v in VERSIONS:
  (source/f"entry-v{v}.mjs").write_text('import {y} from "./dep.mjs"; export const z=y;')
  (workflows/f"brace-v{v}.yml").write_text(
   f"name: v{v}\non:\n  push:\n    paths:\n"
   + "".join(f"      - 'research/brace/{p}'\n" for p in
             [f"entry-v{v}.mjs","dep.mjs","core.mjs"])
   + f"      - '.github/workflows/brace-v{v}.yml'\n"
   + "  workflow_dispatch:\njobs:\n  test:\n    runs-on: ubuntu-latest\n")
 return temp,root,source,workflows

class ClosureTests(unittest.TestCase):
 def denied(self,mutate):
  tmp,root,src,wf=fixture()
  try:
   mutate(root,src,wf)
   with self.assertRaises(ValueError):audit(root)
  finally:tmp.cleanup()
 def test_01_complete_static_closure_is_only_software_scope(self):
  tmp,root,_,_=fixture()
  try:
   r=audit(root)
   self.assertEqual(r["qualifiedWorkflows"],4)
   self.assertEqual(r["externalFinality"],"HOLD")
   self.assertFalse(r["dynamicImportsProven"])
  finally:tmp.cleanup()
 def test_02_omit_direct_dependency(self):
  def mutate(root,src,wf):
   p=wf/"brace-v52.yml";p.write_text(p.read_text().replace("      - 'research/brace/dep.mjs'\n",""))
  self.denied(mutate)
 def test_03_omit_transitive_dependency(self):
  def mutate(root,src,wf):
   p=wf/"brace-v54.yml";p.write_text(p.read_text().replace("      - 'research/brace/core.mjs'\n",""))
  self.denied(mutate)
 def test_04_missing_referenced_module_file(self):
  self.denied(lambda r,s,w:(s/"core.mjs").unlink())
 def test_05_path_escape_rejected(self):
  def mutate(root,src,wf):
   (src/"dep.mjs").write_text('import "../outside.mjs";')
  self.denied(mutate)
 def test_06_wildcard_rejected(self):
  def mutate(root,src,wf):
   p=wf/"brace-v60.yml";p.write_text(p.read_text().replace("'research/brace/core.mjs'","'research/brace/**'"))
  self.denied(mutate)
 def test_07_duplicate_trigger_rejected(self):
  def mutate(root,src,wf):
   p=wf/"brace-v61.yml";p.write_text(p.read_text().replace(
    "      - 'research/brace/core.mjs'\n",
    "      - 'research/brace/core.mjs'\n      - 'research/brace/core.mjs'\n"))
  self.denied(mutate)
 def test_08_no_manual_dispatch_rejected(self):
  def mutate(root,src,wf):
   p=wf/"brace-v52.yml";p.write_text(p.read_text().replace("  workflow_dispatch:\n",""))
  self.denied(mutate)
 def test_09_missing_self_trigger_rejected(self):
  def mutate(root,src,wf):
   p=wf/"brace-v54.yml";p.write_text(p.read_text().replace("      - '.github/workflows/brace-v54.yml'\n",""))
  self.denied(mutate)
 def test_10_nonliteral_path_rejected(self):
  def mutate(root,src,wf):
   p=wf/"brace-v60.yml";p.write_text(p.read_text().replace("'research/brace/dep.mjs'","research/brace/dep.mjs"))
  self.denied(mutate)
if __name__=="__main__": unittest.main()
