"""Append-only 2026-12-10 live-head and product HOLD reconciliation."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "ops" / "active_e2e_handoff_overlay_20261210_0036.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops" / "completion_rush_queue_20261210_0036.json").read_text(encoding="utf-8"))


class LiveHeadHoldReconciliation(unittest.TestCase):
    def test_pr165_exact_head_ci_is_not_product_e2e(self):
        p = DATA["pr165"]
        self.assertEqual(p["head_sha"], "e3538031b37c445b99403c7b6759e0f88276c467")
        self.assertEqual(len(p["runs"]), 3)
        self.assertTrue(all(r["head_sha"] == p["head_sha"] and r["conclusion"] == "success" for r in p["runs"]))
        self.assertEqual([r["artifact_count"] for r in p["runs"]], [0, 0, 0])
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(DATA["e2e_pass"])

    def test_pr161_direct_head_is_pinned(self):
        self.assertEqual(DATA["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(DATA["pr161"]["exact_head_run_id"], 42712757936)
        self.assertEqual(DATA["pr161"]["conclusion"], "success")

    def test_product_identity_and_version_are_not_inferred(self):
        focus = DATA["products"]["focus_session_desk"]
        file_lane = DATA["products"]["file_integrity_ledger"]
        self.assertEqual(focus["current_source_approved_identity"], "ABSENT__HISTORICAL_IDENTITY_REMOVED")
        self.assertEqual(focus["request_scope"], "PRE_IDENTITY_WINDOWS_EXE_QA_ONLY")
        self.assertIsNone(focus["authoritative_four_part_version"])
        self.assertEqual(file_lane["current_source_approved_identity"], "UNVERIFIED__NOT_COLLECTED")
        self.assertIsNone(file_lane["authoritative_four_part_version"])
        self.assertFalse(DATA["authoritative_version_discovery"]["version_inferred"])
        self.assertFalse(DATA["authoritative_version_discovery"]["version_guessed"])

    def test_stale_private_adapter_and_store_gates_stay_closed(self):
        adapter = DATA["transport"]["pr253_private_adapter"]
        self.assertTrue(adapter["stale_base"])
        self.assertFalse(adapter["adapter_in_current_pr165_head"])
        self.assertFalse(adapter["approved_private_destination"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "merge_performed", "force_push_performed"):
            self.assertFalse(DATA["safety"][key])
        self.assertEqual(QUEUE["store_upload_test"]["hold"], 2)
        self.assertEqual(QUEUE["store_upload_test"]["eligible_fresh_unsold_products"], 0)


if __name__ == "__main__":
    unittest.main()
