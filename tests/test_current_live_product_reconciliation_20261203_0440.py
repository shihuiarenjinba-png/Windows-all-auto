"""Current live Windows/E2E reconciliation for 2026-12-03 04:40 JST."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261203_0440.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261203_0440.json"


class CurrentLiveProductReconciliation0440Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_pr165_pr161_pr171_exact_heads_are_infrastructure_only(self):
        p165 = self.overlay["pr165"]
        self.assertEqual(p165["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p165["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p165["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p165["exact_head_ci"]], [46866388108, 46866388409, 46866388146])
        self.assertTrue(all(x["head_sha"] == p165["head_sha"] and x["conclusion"] == "success" for x in p165["exact_head_ci"]))
        self.assertFalse(p165["product_e2e_pass"])
        self.assertFalse(p165["real_product_msix_received"])

        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p161["exact_head_ci_run_id"], 42712757936)
        self.assertEqual(p161["exact_head_ci_conclusion"], "success")
        self.assertFalse(p161["product_e2e_pass"])

        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p171["exact_head_ci_run_ids"], [44437190317, 44437197470])
        self.assertEqual(p171["exact_head_ci_conclusions"], ["success", "success"])
        self.assertEqual(p171["artifact_count"], 0)
        self.assertEqual(p171["fresh_unsold_store_test_eligible_products"], 0)
        self.assertFalse(p171["live_started"])

    def test_pr255_current_head_and_three_exact_head_workflows(self):
        p = self.overlay["pr255"]
        self.assertEqual(p["head_sha"], "49427d2f231d8d671cf864a345adb69fa9be223c")
        self.assertEqual(p["base_sha"], self.overlay["pr165"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["compare_to_base"], {"status": "ahead", "ahead_by": 11, "behind_by": 0, "total_commits": 11})
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46949842673, 46949842478, 46949842607])
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])
        self.assertTrue(p["draft"])
        self.assertFalse(p["merged"])

    def test_focus_current_source_identity_and_version_are_still_missing(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_pr"], 163)
        self.assertEqual(p["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(p["approved_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(p["source_pr_removed_historical_identity"] is False)
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["manifest_package_version_field_present"])
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["preidentity_exe_gui_evidence"]["artifact_id"], 15465671604)
        self.assertEqual(p["preidentity_exe_gui_evidence"]["msix_status"], "NOT_BUILT")
        self.assertEqual(p["store_assets"]["status"], "PRESENT_AND_BLOB_VERIFIED")
        self.assertEqual(p["store_assets"]["owner"], "00")

    def test_file_integrity_owner_freeze_is_confirmed_but_identity_and_version_hold(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["current_frozen_source_pr"], 160)
        self.assertEqual(p["current_frozen_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(p["current_frozen_request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertTrue(p["owner_00_source_freeze_confirmed"])
        self.assertEqual(p["owner_00_source_freeze_comment_id"], 7315501240)
        self.assertFalse(p["qa_successor_is_source_freeze"])
        self.assertEqual(p["approved_identity_readbacks"], {"pr115": "404_NOT_FOUND", "pr160": "404_NOT_FOUND", "pr164": "404_NOT_FOUND"})
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["manifest_package_version_field_present"])
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["source_request_artifact"]["package_status"], "NOT_BUILT")
        self.assertEqual(p["source_request_artifact"]["github_return_status"], "NOT_APPLIED")
        self.assertEqual(p["store_assets"]["owner"], "00")

    def test_private_backlog_code_is_ready_for_future_intake_but_no_transfer_exists(self):
        p = self.overlay["private_backlog"]
        self.assertEqual(p["implementation_pr"], 255)
        self.assertEqual(p["observed_head_sha"], "49427d2f231d8d671cf864a345adb69fa9be223c")
        self.assertEqual(p["ingress_and_pull_contract"], "PRESENT_IN_DRAFT")
        self.assertEqual(p["exact_head_ci_run_ids"], [46949842673, 46949842478, 46949842607])
        for key in ("destination_environment_configured", "approved_private_destination", "verified_self_hosted_runner",
                    "real_product_msix_received", "remote_write_performed", "private_backlog_receipt",
                    "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_requires_local_windows_operator"])
        self.assertFalse(p["product_e2e_pass"])

    def test_partner_center_browser_unavailable_is_not_misreported_as_login_or_identity(self):
        p = self.overlay["partner_center_readonly_diagnostic"]
        self.assertEqual(p["connected_browser_probe"], "FAILED_ORIGINATING_BROWSER_CONTEXT_REQUIRED")
        self.assertFalse(p["partner_center_tab_readback_performed"])
        self.assertFalse(p["microsoft_login_page_observed"])
        self.assertFalse(p["login_prompt_issued"])
        self.assertFalse(p["credentials_requested"])
        self.assertFalse(self.overlay["authoritative_version_discovery"]["version_guessed"])
        self.assertFalse(self.overlay["authoritative_version_discovery"]["version_inferred"])

    def test_local_code_sync_is_not_a_focus_file_user_pc_receipt(self):
        p = self.overlay["local_code_sync"]
        self.assertEqual(p["implementation_pr"], 242)
        self.assertEqual(p["compare_to_current_pr165"]["status"], "diverged")
        self.assertEqual(p["manifest_targets"], ["offline-notes-canary"])
        self.assertFalse(p["focus_file_targets_present"])
        self.assertFalse(p["user_pc_receipt"])
        self.assertFalse(p["local_workstation_execution_verified"])

    def test_queue_order_and_all_authority_flags_remain_closed(self):
        items = self.queue["priority"]
        self.assertEqual([x["product"] for x in items], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual([x["rank"] for x in items], [1, 2, 3, 4])
        self.assertTrue(all(x["product_frozen_for_package"] for x in items))
        self.assertEqual(self.queue["transport_next"]["successor_head_sha"], "49427d2f231d8d671cf864a345adb69fa9be223c")
        self.assertEqual(self.queue["transport_next"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed",
                    "partner_center_write_allowed", "identity_write_allowed", "version_inference_allowed",
                    "private_backlog_remote_write_allowed", "protected_repo_12_24_write_allowed"):
            self.assertIs(self.queue["safety"][key], False)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_performed",
                    "main_write_performed", "release_write_performed", "force_push_performed",
                    "partner_center_write_performed", "identity_write_performed", "version_inference_allowed",
                    "private_backlog_remote_write_performed", "png_generation_or_modification_by_36",
                    "product_code_changed", "twelve_repo_touched", "twentyfour_repo_touched"):
            self.assertIs(self.overlay["safety"][key], False)
        self.assertFalse(self.overlay["canonical_ledger_parent"]["mutation_performed"])


if __name__ == "__main__":
    unittest.main()
