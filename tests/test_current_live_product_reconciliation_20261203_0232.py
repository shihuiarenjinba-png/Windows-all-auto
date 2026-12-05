"""Current live Windows/E2E reconciliation for 2026-12-03 02:32 JST."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261203_0232.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261203_0232.json"


class CurrentLiveProductReconciliation0232Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_pr165_pr161_pr171_live_heads_and_ci_are_repository_only(self):
        p165 = self.overlay["pr165"]
        self.assertEqual(p165["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p165["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p165["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p165["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p165["head_sha"] and x["conclusion"] == "success" for x in p165["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p165["exact_head_ci"]))
        self.assertFalse(p165["product_e2e_pass"])
        self.assertFalse(p165["real_product_msix_received"])

        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p161["available_commit_workflow_run"]["run_id"], 42712757936)
        self.assertFalse(p161["product_e2e_pass"])

        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p171["fresh_unsold_store_test_eligible_products"], 0)
        self.assertEqual(p171["store_batch"], {"total": 2, "dry_run_done": 0, "draft_saved": 0, "hold": 2, "unknown": 0, "error": 0})
        self.assertFalse(p171["live_started"])

    def test_pr255_is_exact_current_successor_and_ci_has_no_product_artifact(self):
        p = self.overlay["pr255"]
        self.assertEqual(p["head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        self.assertEqual(p["base_sha"], self.overlay["pr165"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["ahead_of_parent"], 4)
        self.assertEqual(p["behind_parent"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertEqual(p["additional_push_qa"]["run_id"], 46894280196)
        self.assertEqual(p["additional_push_qa"]["conclusion"], "success")
        self.assertFalse(p["product_e2e_pass"])
        self.assertTrue(p["draft"])

    def test_focus_current_source_identity_version_and_assets_are_separately_bound(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_pr"], 163)
        self.assertEqual(p["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(p["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["manifest_package_version_field_present"])
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])
        self.assertEqual(p["store_assets"]["status"], "PRESENT_AND_BLOB_VERIFIED")
        self.assertEqual(p["store_assets"]["blobs"]["StoreLogo_png"], "8017427aabf0e30168a88353588dc2ffdc2cba6d")
        self.assertEqual(p["store_assets"]["blobs"]["Square150_png"], "c6060306f202b662831039b95b1352689da023c7")
        self.assertEqual(p["store_assets"]["blobs"]["Square44_png"], "466a795ea01e34a28ac1db9aa7dcf3308464dbd0")
        self.assertEqual(p["preidentity_exe_gui_evidence"]["artifact_id"], 15465671604)
        self.assertEqual(p["preidentity_exe_gui_evidence"]["msix_status"], "NOT_BUILT")

    def test_partner_center_access_failure_is_not_misreported_as_login_or_identity(self):
        d = self.overlay["partner_center_readonly_diagnostic"]
        self.assertEqual(d["requested_local_command"], "partner_center_cdp diagnose")
        self.assertEqual(d["execution_status"], "NOT_RUN_NO_LOCAL_WINDOWS_SHELL_OR_CDP_SESSION")
        self.assertEqual(d["connected_browser_probe"], "FAILED_ORIGINATING_BROWSER_CONTEXT_REQUIRED")
        self.assertFalse(d["partner_center_tab_readback_performed"])
        self.assertFalse(d["official_store_id_verified"])
        self.assertFalse(d["package_identity_name_verified"])
        self.assertFalse(d["publisher_verified"])
        self.assertFalse(d["publisher_display_name_verified"])
        self.assertFalse(d["package_family_name_verified"])
        self.assertFalse(d["authoritative_four_part_version_verified"])
        self.assertFalse(d["microsoft_login_page_observed"])
        self.assertFalse(d["login_prompt_issued"])
        discovery = self.overlay["authoritative_version_discovery"]
        self.assertFalse(discovery["version_inferred"])
        self.assertFalse(discovery["version_guessed"])

    def test_file_integrity_remains_delivery_hold_pending_owner_freeze_identity_and_version(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["formal_pr"], 115)
        self.assertEqual(p["candidate_pr"], 160)
        self.assertEqual(p["qa_successor_pr"], 164)
        self.assertEqual(p["approved_identity_readbacks"], {"pr115": "404_NOT_FOUND", "pr160": "404_NOT_FOUND", "pr164": "404_NOT_FOUND"})
        self.assertFalse(p["qa_successor_is_source_freeze"])
        self.assertFalse(p["owner_00_source_freeze_confirmed"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["store_assets"]["status"], "PRESENT_AND_BLOB_VERIFIED")
        self.assertFalse(p["store_assets"]["modified_by_36"])

    def test_private_backlog_contract_is_not_a_real_transfer(self):
        p = self.overlay["private_backlog"]
        self.assertEqual(p["implementation_pr"], 255)
        self.assertEqual(p["implementation_head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        self.assertEqual(p["ingress_and_pull_contract"], "PRESENT_IN_DRAFT")
        for key in ("destination_environment_configured", "approved_private_destination", "verified_self_hosted_runner",
                    "remote_write_performed", "real_product_msix_received", "private_backlog_receipt",
                    "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_requires_local_windows_operator"])

    def test_local_code_sync_candidate_is_stale_and_not_a_user_pc_receipt(self):
        p = self.overlay["local_code_sync"]
        self.assertEqual(p["implementation_pr"], 242)
        self.assertEqual(p["implementation_head_sha"], "4599ac4d8b47291e342a5e24fa42b3fce43d246e")
        self.assertEqual(p["compare_to_current_pr165"]["status"], "diverged")
        self.assertEqual(p["compare_to_current_pr165"]["ahead_by"], 5)
        self.assertEqual(p["compare_to_current_pr165"]["behind_by"], 142)
        self.assertEqual(p["manifest_targets"], ["offline-notes-canary"])
        self.assertFalse(p["focus_file_targets_present"])
        self.assertFalse(p["user_pc_receipt"])
        self.assertFalse(p["local_workstation_execution_verified"])

    def test_queue_order_and_all_authority_guards_remain_closed(self):
        items = self.queue["priority"]
        self.assertEqual([x["product"] for x in items], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual([x["rank"] for x in items], [1, 2, 3, 4])
        self.assertTrue(all(x["product_frozen_for_package"] for x in items))
        self.assertFalse(self.queue["new_product_allowed"])
        self.assertFalse(self.queue["e2e_pass"])
        self.assertEqual(self.queue["transport_next"]["successor_head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertIs(self.queue["safety"][key], False)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][key], False)
        self.assertFalse(self.overlay["safety"]["partner_center_write_performed"])
        self.assertFalse(self.overlay["safety"]["private_backlog_remote_write_performed"])
        self.assertFalse(self.overlay["safety"]["twelve_repo_touched"])
        self.assertFalse(self.overlay["safety"]["twentyfour_repo_touched"])
        self.assertFalse(self.overlay["safety"]["png_generation_or_modification"])
        canonical = self.overlay["canonical_ledger_parent"]
        self.assertFalse(canonical["mutation_performed"])
        self.assertTrue(canonical["active_product_is_historical_only"])


if __name__ == "__main__":
    unittest.main()
