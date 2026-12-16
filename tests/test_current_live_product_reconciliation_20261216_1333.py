"""Append-only 2026-12-16 13:33 reconciliation; never promote CI to product E2E."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
OVERLAY = OPS / "active_e2e_handoff_overlay_20261216_1333.json"
QUEUE = OPS / "completion_rush_queue_20261216_1333.json"
CANONICAL_BLOB = "3234405170082cf88d0d5700c8d6cecb2c46cb48"


class CurrentLiveProductReconciliation20261216_1333Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_remains_immutable_and_hold(self):
        blob = subprocess.run(["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
        self.assertEqual(blob, CANONICAL_BLOB)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], CANONICAL_BLOB)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_pr165_exact_head_ci_is_four_successes_but_not_product_e2e(self):
        p = self.overlay["windows_all_auto"]["pr165"]
        self.assertEqual(p["head_sha"], "37c2ce5d5e663e8a8c5b4987a4b9f5075efa3273")
        self.assertEqual(p["exact_head_ci"]["pull_request"]["run_id"], 49712350879)
        self.assertEqual(p["exact_head_ci"]["custody"]["run_id"], 49712350883)
        self.assertEqual(p["exact_head_ci"]["offline_qa"]["run_id"], 49712350904)
        self.assertEqual(p["exact_head_ci"]["push_offline_qa"]["run_id"], 49712345643)
        ci = p["exact_head_ci"]
        for key in ("pull_request", "custody", "offline_qa", "push_offline_qa"):
            self.assertEqual(ci[key]["conclusion"], "SUCCESS", key)
        self.assertIn("no product package", ci["interpretation"])

    def test_pr161_exact_head_is_directly_reconciled(self):
        p = self.overlay["windows_all_auto"]["pr161"]
        self.assertEqual(p["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p["exact_head_run_id"], 42712757936)
        self.assertEqual(p["exact_head_ci"], "SUCCESS")
        self.assertIn("not physical", p["scope"])

    def test_focus_synthetic_identity_fixture_is_not_production_identity(self):
        f = self.overlay["focus_session_desk"]
        self.assertEqual(f["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(f["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(f["candidate_current_source_approved_identity"], "NOT_COLLECTED")
        self.assertFalse(f["historical_identity_reusable"])
        self.assertEqual(f["tooling_pr217"]["ci"], "SUCCESS")
        self.assertEqual(f["qa_artifact"]["classification"], "GENERIC_QA_SMOKE_TOOL_NOT_FOCUS_PRODUCT_EVIDENCE")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["real_msix"])

    def test_file_integrity_requires_owner_freeze_identity_and_version(self):
        f = self.overlay["file_integrity_ledger"]
        self.assertEqual(f["state"], "DELIVERY_HOLD")
        self.assertEqual(f["source_lineage"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(f["current_source_identity"], "NOT_COLLECTED_OR_VERIFIED")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["real_msix"])
        self.assertEqual(f["assets"]["owner"], "00")

    def test_prism_signal_and_store_gates_stay_closed(self):
        self.assertFalse(self.overlay["prism_route_3d"]["old_source_identity_reuse_allowed"])
        self.assertTrue(self.overlay["prism_route_3d"]["current_source_identity_rebind_required"])
        self.assertEqual(self.overlay["signal_sprint"]["state"], "FUNCTIONAL_HOLD")
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test"]["store_submission_allowed"])
        self.assertFalse(self.overlay["store_upload_test"]["certification_allowed"])
        self.assertFalse(self.overlay["store_upload_test"]["publish_allowed"])

    def test_queue_preserves_existing_product_order_and_no_new_products(self):
        self.assertFalse(self.queue["source_observation"]["new_product_generation_allowed"])
        self.assertEqual([p["product"] for p in self.queue["priority"]], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual(self.queue["priority"][0]["hold_class"], "DELIVERY_HOLD")
        self.assertTrue(self.queue["priority"][0]["product_frozen_for_package"])
        self.assertEqual(self.queue["batch_store_upload_test"]["eligible_fresh_unsold_products"], 0)


if __name__ == "__main__":
    unittest.main()
