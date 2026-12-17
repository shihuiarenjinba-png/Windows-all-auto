"""Latest PR165 exact-head and Focus/File delivery-hold reconciliation."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBSERVED_HEAD = "234354c095894648e6c3e1cc96c94115e8ee2baa"
EXPECTED_RUNS = [46513207537, 46513207963, 46513207497]


class CurrentLiveProductReconciliation0602Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0602.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261201_0602.json").read_text(encoding="utf-8")
        )

    def test_exact_head_ci_is_current_and_distinct_from_product_e2e(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["current_branch_head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p["exact_head_ci_run_ids"], EXPECTED_RUNS)
        self.assertTrue(all(x["head_sha"] == OBSERVED_HEAD and x["exact_head"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for key in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])

    def test_focus_and_file_identity_version_blockers_are_preserved(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_official_return_received"])
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])

        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertFalse(integrity["real_msix"])

    def test_ledger_is_append_only_and_pr161_pr171_scopes_stay_separate(self):
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], "89ed08b797e7834e6e070e811b67573a9bf166b4")
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], "89ed08b797e7834e6e070e811b67573a9bf166b4")
        self.assertEqual(self.queue["source_observation"]["pr165_current_snapshot_head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.overlay["pr171"]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)

    def test_safety_and_png_ownership_remain_closed(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertEqual(self.overlay["products"]["focus_session_desk"]["store_assets"]["owner"], "00")
        self.assertEqual(self.overlay["products"]["file_integrity_ledger"]["store_assets"]["owner"], "00")
        self.assertFalse(self.overlay["asset_dimension_contract"]["png_bytes_modified_by_36"])
        self.assertEqual(self.overlay["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)


if __name__ == "__main__":
    unittest.main()
