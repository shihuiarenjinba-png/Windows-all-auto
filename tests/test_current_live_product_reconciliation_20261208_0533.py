"""Append-only 2026-12-08 exact-head CI and product HOLD evidence regression."""
import json
import unittest
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parents[1] / "ops" / "active_e2e_handoff_overlay_20261208_0533.json").read_text(encoding="utf-8"))


class CurrentLiveHeadHoldReconciliation(unittest.TestCase):
    def test_exact_head_ci_is_not_product_e2e(self):
        p = DATA["pr165"]
        self.assertEqual(p["head_sha"], "362148c51f38907543bfa3aa8053d50a93fa0c5d")
        self.assertEqual(len(p["runs"]), 3)
        self.assertTrue(all(r["head_sha"] == p["head_sha"] and r["conclusion"] == "success" for r in p["runs"]))
        self.assertEqual([r["artifact_count"] for r in p["runs"]], [0, 0, 0])
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(p["product_e2e_pass"])
        self.assertEqual(DATA["status"], "HOLD")
        self.assertFalse(DATA["e2e_pass"])

    def test_identity_and_version_are_never_inferred(self):
        self.assertIsNone(DATA["products"]["focus_session_desk"]["authoritative_four_part_version"])
        self.assertIsNone(DATA["products"]["file_integrity_ledger"]["authoritative_four_part_version"])
        self.assertFalse(DATA["authoritative_version_discovery"]["version_inferred"])
        self.assertFalse(DATA["authoritative_version_discovery"]["version_guessed"])
        self.assertEqual(DATA["authoritative_version_discovery"]["partner_center_readback"], "NOT_PERFORMED")

    def test_transport_and_store_writes_remain_fail_closed(self):
        t = DATA["transport"]
        self.assertFalse(t["approved_private_destination"])
        self.assertFalse(t["github_backlog_receipt"])
        self.assertFalse(t["local_pull_receipt"])
        self.assertFalse(t["local_checker_receipt"])
        self.assertFalse(t["local_gui_install_receipt"])
        s = DATA["safety"]
        self.assertFalse(s["store_submission_allowed"])
        self.assertFalse(s["certification_allowed"])
        self.assertFalse(s["publish_allowed"])
        self.assertFalse(s["merge_performed"])
        self.assertFalse(s["force_push_performed"])
        self.assertFalse(s["prism_repo_touched"])
        self.assertFalse(s["game_gdk_repo_touched"])
        self.assertFalse(s["godot_repo_touched"])


if __name__ == "__main__":
    unittest.main()
