"""Current live Windows/E2E reconciliation for 2026-12-02 21:38 JST."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CurrentLiveProductReconciliation2138Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261202_2138.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "ops/completion_rush_queue_20261202_2138.json").read_text(encoding="utf-8"))

    def test_pr165_current_head_and_exact_ci_remain_repository_only(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])
        self.assertFalse(p["real_product_msix_received"])

    def test_pr161_and_pr171_heads_are_exact_and_not_product_e2e(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p161["available_commit_workflow_run"]["run_id"], 42712757936)
        self.assertFalse(p161["product_e2e_pass"])
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p171["available_commit_workflow_run"]["run_id"], 44437197470)
        self.assertEqual(p171["fresh_unsold_store_test_eligible_products"], 0)
        self.assertFalse(p171["live_started"])

    def test_pr255_is_current_two_commit_successor_of_exact_pr165_head(self):
        p = self.overlay["pr255"]
        self.assertEqual(p["head_sha"], "08bb0407108d23ed165a66da4e68d5995440e397")
        self.assertEqual(p["base_sha"], self.overlay["pr165"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["ahead_of_parent"], 2)
        self.assertEqual(p["behind_parent"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])

    def test_focus_current_identity_and_version_are_missing_but_assets_are_verified(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(p["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])
        self.assertEqual(p["store_assets"]["status"], "PRESENT_AND_BLOB_VERIFIED")
        self.assertEqual(p["store_assets"]["blobs"]["StoreLogo_png"], "8017427aabf0e30168a88353588dc2ffdc2cba6d")
        self.assertEqual(p["store_assets"]["blobs"]["Square150_png"], "c6060306f202b662831039b95b1352689da023c7")
        self.assertEqual(p["store_assets"]["blobs"]["Square44_png"], "466a795ea01e34a28ac1db9aa7dcf3308464dbd0")
        self.assertFalse(p["store_assets"]["modified_by_36"])

    def test_file_identity_and_version_are_missing_owner_freeze_is_pending_assets_verified(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["formal_pr"], 115)
        self.assertEqual(p["candidate_pr"], 160)
        self.assertEqual(p["qa_successor_pr"], 164)
        self.assertEqual(p["approved_identity_readbacks"], {"pr115": "404_NOT_FOUND", "pr160": "404_NOT_FOUND", "pr164": "404_NOT_FOUND"})
        self.assertFalse(p["qa_successor_is_source_freeze"])
        self.assertFalse(p["owner_00_source_freeze_confirmed"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertEqual(p["store_assets"]["status"], "PRESENT_AND_BLOB_VERIFIED")
        self.assertEqual(p["store_assets"]["blobs"]["StoreLogo_png"], "e3c9a9426a1971f21175b9b045d4d5fef83f97d5")
        self.assertEqual(p["store_assets"]["blobs"]["Square150_png"], "df892bd2fcf7b56f9facd94054b2b1385313b030")
        self.assertEqual(p["store_assets"]["blobs"]["Square44_png"], "d57e7a25d2a9eaa2b54d00c610f3a1ad7d4a4d49")
        self.assertFalse(p["store_assets"]["modified_by_36"])

    def test_factory_preflight_proves_request_and_assets_not_identity_or_version(self):
        p = self.overlay["factory_preflight"]
        self.assertEqual(p["run_id"], 46878210243)
        self.assertEqual(p["conclusion"], "success")
        self.assertEqual(p["focus_and_file_png_validation"], "PASS")
        self.assertEqual(p["focus_and_file_request_binding"], "PASS")
        self.assertEqual(p["focus_and_file_approved_identity"], "MISSING")
        self.assertEqual(p["focus_and_file_version"], "UNAVAILABLE")
        self.assertEqual(p["msix_in_artifact"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertFalse(p["real_product_msix"])

    def test_pr249_is_diverged_and_not_a_safe_merge_source(self):
        p = self.overlay["pr249"]
        self.assertEqual(p["compare_to_current_pr165"]["status"], "diverged")
        self.assertEqual(p["compare_to_current_pr165"]["ahead_by"], 22)
        self.assertEqual(p["compare_to_current_pr165"]["behind_by"], 16)
        self.assertFalse(p["blind_merge_allowed"])

    def test_private_backlog_code_exists_but_missing_package_and_destination_keep_receipts_false(self):
        p = self.overlay["private_backlog"]
        self.assertEqual(p["implementation_pr"], 255)
        self.assertEqual(p["implementation_head_sha"], "08bb0407108d23ed165a66da4e68d5995440e397")
        self.assertEqual(p["ingress_and_pull_contract"], "PRESENT_IN_DRAFT")
        for key in ("destination_environment_configured", "approved_private_destination", "verified_self_hosted_runner",
                    "remote_write_performed", "real_product_msix_received", "private_backlog_receipt",
                    "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_requires_local_windows_operator"])

    def test_completion_queue_preserves_existing_product_order_and_no_new_product(self):
        items = self.queue["priority"]
        self.assertEqual([x["product"] for x in items], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual([x["rank"] for x in items], [1, 2, 3, 4])
        self.assertTrue(all(x["product_frozen_for_package"] for x in items))
        self.assertFalse(self.queue["new_product_allowed"])
        self.assertFalse(self.queue["e2e_pass"])

    def test_canonical_ledger_historical_signal_pointer_is_preserved(self):
        c = self.overlay["canonical_ledger_parent"]
        self.assertEqual(c["blob_sha"], "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertFalse(c["mutation_performed"])
        self.assertTrue(c["active_product_is_historical_only"])
        self.assertEqual(c["historical_active_product"]["source_sha"], "c058cbf7fe38e02d929c67d047d717ff74bd522e")
        self.assertEqual(c["current_signal_sprint_projection"]["source_sha"], "1a349faa41663c417c40710140a4d50c79b62b78")

    def test_store_and_protected_repository_authority_stays_false(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][key], False)
            self.assertIs(self.queue["safety"][key], False)
        self.assertFalse(self.overlay["safety"]["twelve_repo_touched"])
        self.assertFalse(self.overlay["safety"]["twentyfour_repo_touched"])
        self.assertFalse(self.overlay["safety"]["png_generation_or_modification"])
        self.assertFalse(self.overlay["safety"]["private_backlog_remote_write_performed"])


if __name__ == "__main__":
    unittest.main()
