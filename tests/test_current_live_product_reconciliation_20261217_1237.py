"""Append-only 2026-12-17 12:37 live-head reconciliation; CI is not product E2E."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
OVERLAY = OPS / "active_e2e_handoff_overlay_20261217_1237.json"
QUEUE = OPS / "completion_rush_queue_20261217_1237.json"
CANONICAL_BLOB = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
OBSERVED_HEAD = "f0bf9c26038a100d7712bb38c3a5dfa16724a775"
RUN_ID = 49933593028


class CurrentLiveProductReconciliation202612171237Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_is_immutable_and_global_e2e_stays_hold(self):
        blob = subprocess.run(["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
                              cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
        self.assertEqual(blob, CANONICAL_BLOB)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], CANONICAL_BLOB)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_exact_pr165_head_ci_and_empty_artifact_readback(self):
        p = self.overlay["windows_all_auto"]["pr165"]
        self.assertEqual(p["observed_code_head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["exact_head_ci"]["run_id"], RUN_ID)
        self.assertEqual(p["exact_head_ci"]["conclusion"], "SUCCESS")
        self.assertTrue(p["exact_head_ci"]["all_job_steps_success"])
        self.assertEqual(p["artifact_readback"]["run_id"], RUN_ID)
        self.assertEqual(p["artifact_readback"]["total_count"], 0)
        self.assertEqual(p["artifact_readback"]["artifacts"], [])

    def test_pr161_and_pr171_are_offline_only(self):
        p161 = self.overlay["windows_all_auto"]["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_run_id"], 42712757936)
        self.assertEqual(p161["exact_head_ci"], "SUCCESS")
        self.assertIn("not physical", p161["scope"])
        p171 = self.overlay["windows_all_auto"]["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_run_id"], 44437197470)
        self.assertEqual(p171["exact_head_ci"], "SUCCESS")
        self.assertIn("no fresh product Store dry-run", p171["scope"])

    def test_focus_current_source_has_no_identity_or_package_version(self):
        f = self.overlay["focus_session_desk"]
        self.assertEqual(f["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(f["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(f["current_source_approved_identity"], "NOT_COLLECTED")
        self.assertEqual(f["manifest_fields"], ["slug", "kind", "entry"])
        self.assertEqual(f["manifest_package_version"], "NOT_PRESENT")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["historical_identity_reusable"])
        self.assertFalse(f["real_msix"])

    def test_file_integrity_waits_for_owner_00_freeze(self):
        f = self.overlay["file_integrity_ledger"]
        self.assertEqual(f["source_lineage"], "PR95_PR115_DIVERGED__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(f["current_source_identity"], "NOT_COLLECTED_OR_VERIFIED")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertEqual(f["assets"]["owner"], "00")
        self.assertFalse(f["asset_bytes_modified_by_36"])

    def test_transport_and_store_gates_remain_closed(self):
        t = self.overlay["transport"]
        for field in ("real_product_msix_received", "private_backlog_receipt", "local_pull_receipt",
                      "checker_receipt", "gui_install_receipt"):
            self.assertFalse(t[field], field)
        s = self.overlay["store_upload_test"]
        self.assertEqual(s["eligible_fresh_unsold_products"], 0)
        self.assertFalse(s["dry_run_started"])
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertFalse(s[field], field)

    def test_queue_preserves_order_and_forbids_new_products(self):
        self.assertFalse(self.queue["source_observation"]["new_product_generation_allowed"])
        self.assertEqual([p["product"] for p in self.queue["priority"]],
                         ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual(self.queue["priority"][0]["source_sha"], OBSERVED_FOCUS_SHA)
        self.assertEqual(self.queue["priority"][0]["hold_class"], "DELIVERY_HOLD")
        self.assertTrue(self.queue["priority"][0]["product_frozen_for_package"])


OBSERVED_FOCUS_SHA = "dd052a8bf91cb468a885f0d3109bdf86c08715b2"


if __name__ == "__main__":
    unittest.main()
