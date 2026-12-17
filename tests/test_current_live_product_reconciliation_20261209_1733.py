"""Append-only 2026-12-09 exact-head CI and product HOLD reconciliation."""
import json
import unittest
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parents[1] / "ops" / "active_e2e_handoff_overlay_20261209_1733.json").read_text(encoding="utf-8"))


class CurrentLiveHeadHoldReconciliation(unittest.TestCase):
    def test_exact_head_ci_is_not_product_e2e(self):
        p = DATA["pr165"]
        self.assertEqual(p["head_sha"], "bab70ab11e5a29a6538940dbbd2f0b328fd2218d")
        self.assertEqual(len(p["runs"]), 3)
        self.assertTrue(all(r["head_sha"] == p["head_sha"] and r["conclusion"] == "success" for r in p["runs"]))
        self.assertEqual([r["artifact_count"] for r in p["runs"]], [0, 0, 0])
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(p["product_e2e_pass"])
        self.assertEqual(DATA["status"], "HOLD")
        self.assertFalse(DATA["e2e_pass"])

    def test_identity_and_version_are_never_inferred(self):
        for slug in ("focus_session_desk", "file_integrity_ledger"):
            self.assertIsNone(DATA["products"][slug]["authoritative_four_part_version"])
        self.assertFalse(DATA["authoritative_version_discovery"]["version_inferred"])
        self.assertFalse(DATA["authoritative_version_discovery"]["version_guessed"])
        self.assertEqual(DATA["authoritative_version_discovery"]["partner_center_readback"], "NOT_PERFORMED")

    def test_transport_and_store_writes_remain_fail_closed(self):
        t = DATA["transport"]
        for key in ("approved_private_destination", "github_backlog_receipt", "local_pull_receipt",
                    "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(t[key])
        s = DATA["safety"]
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "merge_performed", "force_push_performed", "prism_repo_touched",
                    "game_gdk_repo_touched", "godot_repo_touched"):
            self.assertFalse(s[key])


if __name__ == "__main__":
    unittest.main()
