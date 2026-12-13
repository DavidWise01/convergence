import tempfile
import unittest
from pathlib import Path
from brace_workflow_inventory_v69 import audit, classify

def fixture():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    wf = root / ".github" / "workflows"
    source = root / "research" / "brace"
    wf.mkdir(parents=True)
    source.mkdir(parents=True)
    (source/"brace-ledger.mjs").write_text("export const x=1;")
    (source/"brace-ledger.test.mjs").write_text('import {x} from "./brace-ledger.mjs";')
    (wf/"brace-receipts.yml").write_text(
        "name: BRACE base\non:\n  push:\n    paths:\n"
        "      - 'research/brace/brace-ledger.mjs'\n"
        "      - 'research/brace/brace-ledger.test.mjs'\n"
        "      - '.github/workflows/brace-receipts.yml'\n"
        "  workflow_dispatch:\njobs:\n  test:\n"
        "    run: node --test research/brace/brace-ledger.test.mjs\n")
    (wf/"other.yml").write_text(
        "name: Other\non:\n  push:\n    paths:\n"
        "      - 'research/other/**'\n  workflow_dispatch:\njobs:\n  noop:\n")
    return tmp,root,wf,source

class InventoryTests(unittest.TestCase):
    def test_01_base_scoped_other_broad_only_observed(self):
        t,r,w,s=fixture()
        try:
            data=audit(r)
            self.assertEqual(data["braceWorkflows"],1)
            self.assertEqual(data["nonBraceBroadWorkflowNames"],["other.yml"])
            self.assertEqual(data["externalFinality"],"HOLD")
            self.assertFalse(data["transitiveDependencyClosureProven"])
        finally:t.cleanup()
    def test_02_missing_brace_test_trigger_stops(self):
        t,r,w,s=fixture()
        try:
            p=w/"brace-receipts.yml"
            p.write_text(p.read_text().replace(
                "      - 'research/brace/brace-ledger.test.mjs'\n",""))
            self.assertEqual(audit(r)["status"],"STOP_BRACE_TRIGGER_ERROR")
        finally:t.cleanup()
    def test_03_broad_brace_trigger_stops(self):
        t,r,w,s=fixture()
        try:
            p=w/"brace-receipts.yml"
            p.write_text(p.read_text().replace(
                "'research/brace/brace-ledger.mjs'","'research/brace/**'"))
            self.assertEqual(audit(r)["status"],"STOP_BRACE_TRIGGER_ERROR")
        finally:t.cleanup()
    def test_04_missing_manual_dispatch_stops(self):
        t,r,w,s=fixture()
        try:
            p=w/"brace-receipts.yml"
            p.write_text(p.read_text().replace("  workflow_dispatch:\n",""))
            self.assertEqual(audit(r)["status"],"STOP_BRACE_TRIGGER_ERROR")
        finally:t.cleanup()
    def test_05_missing_path_hold(self):
        t,r,w,s=fixture()
        try:
            (s/"brace-ledger.mjs").unlink()
            self.assertEqual(audit(r)["status"],"HOLD_DEPENDENCY_REVIEW")
        finally:t.cleanup()
    def test_06_relative_import_not_in_triggers_hold(self):
        t,r,w,s=fixture()
        try:
            (s/"brace-ledger.mjs").write_text('import "./unlisted.mjs";')
            (s/"unlisted.mjs").write_text("export const x=1;")
            self.assertEqual(audit(r)["status"],"HOLD_DEPENDENCY_REVIEW")
        finally:t.cleanup()
    def test_07_no_source_tree_refused(self):
        t,r,w,s=fixture()
        try:
            s.rename(r/"orphan")
            with self.assertRaises(ValueError):audit(r)
        finally:t.cleanup()
    def test_08_unquoted_path_refused(self):
        with self.assertRaises(ValueError):
            classify("    paths:\n      - unquoted-path\n")
    def test_09_duplicate_matching_filename_detected(self):
        t,r,w,s=fixture()
        try:
            (w/"brace-v2.yml").write_text((w/"brace-receipts.yml").read_text().replace("name: BRACE base","name: BRACE v2"))
            self.assertEqual(audit(r)["braceWorkflows"],2)
        finally:t.cleanup()
    def test_11_nonbrace_nonliteral_path_remains_review_only(self):
        t,r,w,s=fixture()
        try:
            (w/"other.yml").write_text(
                "name: Other\\non:\\n  push:\\n    paths:\\n"
                "      - research/other/**\\n  workflow_dispatch:\\njobs:\\n  noop:\\n")
            result=audit(r)
            self.assertEqual(result["braceTriggerFaults"],[])
            self.assertEqual(result["externalFinality"],"HOLD")
        finally:t.cleanup()
    def test_10_no_promotion_from_read_only_scan(self):
        t,r,w,s=fixture()
        try:
            x=audit(r)
            self.assertFalse(x["CIExecuted"])
            self.assertFalse(x["pagesDeploymentVerified"])
        finally:t.cleanup()

if __name__=="__main__":
    unittest.main()
