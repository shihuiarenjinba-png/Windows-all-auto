"""Append-only 2026-12-16 Focus/E2E reconciliation; canonical ledger remains immutable."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
OVERLAY = OPS / "active_e2e_handoff_overlay_20261216_1242.json"
QUEUE = OPS / "completion_rush_queue_20261216_1242.json"
CANONICAL_BLOB = "3234405170082cf88d0d5700c8d6cecb2c46cb48"


class CurrentLiveProductReconciliation20261216Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_is_unchanged_and_e2e_stays_hold(self):
        blob = subprocess.run(
            ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
        self.assertEqual(blob, CANONICAL_BLOB)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], CANONICAL_BLOB)
        self.assertIn("canonical historical ledger preserved", self.overlay["canonical_ledger_parent"]["mutation_policy"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_focus_builder_contract_ci_pass_is_not_focus_product_e2e(self):
        focus = self.overlay["focus_pr217"]
        self.assertEqual(focus["head_sha"], "c63f25766b40aebd9cc4de51a7a3b46963e3c3d7")
        self.assertEqual(focus["exact_head_ci"]["push_run"]["run_id"], 49711886614)
        self.assertEqual(focus["exact_head_ci"]["push_run"]["conclusion"], "SUCCESS")
        self.assertEqual(focus["exact_head_ci"]["pull_request_run"]["conclusion"], "SUCCESS")
        self.assertEqual(focus["exact_head_ci"]["factory_core_run"]["conclusion"], "SUCCESS")
        artifact = focus["qa_only_artifact"]
        self.assertEqual(artifact["artifact_id"], 16960356226)
        self.assertEqual(artifact["zip_sha256"], "6a786182fdd44c15c3f2b91d4bca81fdf76f1d0f063f850df9438c5b601a0324")
        self.assertEqual(artifact["receipt_slug"], "qa-smoke-tool")
        self.assertIsNone(artifact["receipt_request_id"])
        self.assertEqual(artifact["classification"], "GENERIC_QA_SMOKE_TOOL_NOT_FOCUS_PRODUCT_EVIDENCE")
        self.assertEqual(artifact["official_identity_status"], "NOT_COLLECTED")
        self.assertEqual(artifact["msix_status"], "NOT_BUILT")
        self.assertEqual(focus["real_focus_identity"], "NOT_COLLECTED_FOR_CURRENT_CANDIDATE")
        self.assertEqual(focus["authoritative_package_version"], "NOT_CONFIRMED")
        self.assertEqual(focus["real_focus_msix"], "NOT_BUILT")

    def test_focus_and_file_remain_delivery_hold_without_guessed_version(self):
        focus = self.overlay["focus_session_desk"]
        self.assertEqual(focus["state"], "DELIVERY_HOLD")
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(focus["historical_identity_reusable"])
        self.assertIsNone(focus["authoritative_four_part_version"])
        self.assertFalse(focus["real_msix"])
        file = self.overlay["file_integrity_ledger"]
        self.assertEqual(file["state"], "DELIVERY_HOLD")
        self.assertEqual(file["source_lineage"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertIsNone(file["authoritative_four_part_version"])
        self.assertFalse(file["real_msix"])
        self.assertFalse(self.overlay["version_discovery"]["version_inferred"])
        self.assertFalse(self.overlay["version_discovery"]["version_guessed"])

    def test_pr161_and_pr165_ci_are_not_physical_e2e(self):
        windows = self.overlay["windows_all_auto"]
        self.assertEqual(windows["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(windows["pr161"]["exact_head_ci"], "SUCCESS")
        self.assertIn("not physical Windows E2E", windows["pr161"]["scope"])
        self.assertEqual(windows["pr165"]["observed_head_before_overlay_append"], "7da9763250f8ca923209436e8c7992dcd36f999e")
        self.assertEqual(windows["pr165"]["product_e2e"], "HOLD")
        self.assertEqual(windows["pr165"]["exact_head_runs"]["e2e_transport"]["status"], "SUCCESS")

    def test_completion_queue_preserves_existing_product_order_and_safety(self):
        self.assertFalse(self.queue["source_observation"]["new_product_generation_allowed"])
        products = self.queue["priority"]
        self.assertEqual([x["product"] for x in products], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertEqual(products[0]["hold_class"], "DELIVERY_HOLD")
        self.assertTrue(products[0]["product_frozen_for_package"])
        self.assertEqual(products[1]["hold_class"], "DELIVERY_HOLD")
        self.assertEqual(products[3]["hold_class"], "FUNCTIONAL_HOLD")
        store = self.queue["batch_store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["store_submission_allowed"])
        self.assertFalse(store["certification_allowed"])
        self.assertFalse(store["publish_allowed"])

    def test_prism_source_identity_and_store_write_gates_remain_closed(self):
        prism = self.overlay["prism_route_3d"]
        self.assertFalse(prism["old_source_identity_reuse_allowed"])
        self.assertTrue(prism["current_source_identity_rebind_required"])
        self.assertEqual(prism["state"], "HOLD_NOT_REVALIDATED_THIS_RUN")
        signal = self.overlay["signal_sprint"]
        self.assertEqual(signal["state"], "FUNCTIONAL_HOLD")
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test"]["store_submission_allowed"])
        self.assertFalse(self.overlay["store_upload_test"]["certification_allowed"])
        self.assertFalse(self.overlay["store_upload_test"]["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
