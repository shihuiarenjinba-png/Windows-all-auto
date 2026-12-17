"""Current-head reconciliation for the 2026-12-01 10:32 JST Windows/E2E pass."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBS = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261201_1032.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261201_1032.json").read_text(encoding="utf-8"))
LEDGER = json.loads((ROOT / "ops/active_e2e_handoff.json").read_text(encoding="utf-8"))


class CurrentLiveProductReconciliation1032(unittest.TestCase):
    def test_pr165_current_head_exact_ci_is_green_but_not_product_e2e(self):
        p = OBS["pr165"]
        head = "09dfc43e4376d9d40e7cd0b601b4312ab3ca2f8c"
        self.assertEqual(p["head_sha"], head)
        self.assertEqual(p["parent_sha"], "4deb2fadbf503368cb46d8520bd7b3c467e9e023")
        self.assertEqual(p["head_ahead_by"], 520)
        self.assertEqual(p["head_behind_by"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(
            {x["run_id"] for x in p["exact_head_ci"]},
            {46548200973, 46548201001, 46548200914},
        )
        for run in p["exact_head_ci"]:
            self.assertEqual(run["head_sha"], head)
            self.assertTrue(run["exact_head"])
            self.assertEqual(run["conclusion"], "success")
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt",
                      "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])
        self.assertEqual(p["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertFalse(p["store_submission_allowed"])
        self.assertFalse(p["certification_allowed"])
        self.assertFalse(p["publish_allowed"])

    def test_focus_identity_is_stale_and_current_source_version_is_missing(self):
        p = OBS["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(p["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(p["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(p["identity"]["current_source_official_identity_return_received"])
        self.assertIsNone(p["package_version"])
        self.assertFalse(p["manifest_package_version_present"])
        self.assertEqual(p["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["store_assets"]["owner"], "00")
        self.assertFalse(p["store_assets"]["bytes_modified_by_36"])

    def test_file_integrity_identity_version_and_lineage_remain_held(self):
        p = OBS["products"]["file_integrity_ledger"]
        self.assertEqual(p["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(p["candidate_source"]["head_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(p["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(p["identity"]["candidate_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["package_version"])
        self.assertEqual(p["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(p["pr95_pr115_divergence"]["ahead_by"], 2)
        self.assertEqual(p["pr95_pr115_divergence"]["behind_by"], 2)
        self.assertEqual(p["candidate_source"]["ahead_by"], 8)
        self.assertEqual(p["candidate_source"]["behind_by"], 0)
        self.assertFalse(p["source_preflight"]["product_makeappx_invoked"])
        self.assertFalse(p["source_preflight"]["product_msix_created"])
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["store_assets"]["owner"], "00")
        self.assertFalse(p["store_assets"]["bytes_modified_by_36"])

    def test_transport_is_real_api_contract_but_not_a_real_product_e2e(self):
        p = OBS["transport_contract"]
        self.assertTrue(p["real_api_artifact_run_archive_local_bytes_verification"])
        self.assertTrue(p["downstream_transport_ready_for_real_artifact"])
        self.assertEqual(p["custody_result_scope"], "CUSTODY_VERIFIED_ONLY__E2E_PASS_FALSE__SIGNATURE_CHECKER_GUI_NOT_VERIFIED")
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(p["github_backlog_receipt"])
        self.assertFalse(p["local_pull_receipt"])
        self.assertFalse(p["local_checker_receipt"])
        self.assertFalse(p["local_gui_install_receipt"])
        self.assertFalse(p["signature_verified"])
        self.assertFalse(p["product_e2e_pass"])

    def test_pr161_and_pr171_are_exact_offline_ci_not_product_or_store_e2e(self):
        p161 = OBS["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(p161["scope"], "Identity-state classification / Offline QA only; not product E2E")
        p171 = OBS["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertFalse(p171["dry_run_started"])
        self.assertEqual(p171["windows_automator_pin"]["commit_sha"], "d3b8ed4ae7762a69d3fe2a90b64aa86ee938259b")
        self.assertTrue(p171["windows_automator_pin"]["branch_head_advanced_beyond_pin"])
        self.assertFalse(p171["windows_automator_pin"]["revalidated_this_run"])

    def test_local_code_sync_manifest_is_not_a_receipt_and_is_diverged(self):
        p = OBS["local_code_sync"]
        self.assertEqual(p["status"], "HOLD_LOCAL_WINDOWS_EXECUTION_NOT_AVAILABLE")
        self.assertEqual(p["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        pr = p["pr242"]
        self.assertEqual(pr["compare_to_pr165"]["status"], "diverged")
        self.assertEqual(pr["compare_to_pr165"]["ahead_by"], 5)
        self.assertEqual(pr["compare_to_pr165"]["behind_by"], 59)
        self.assertEqual(pr["manifest_blob_sha"], "86fa68801283251fc26fdea5c65ddb484326319d")
        self.assertFalse(pr["manifest_is_execution_receipt"])
        self.assertEqual(pr["manifest_products"][0]["product"], "Offline Notes Canary")
        self.assertEqual(pr["requested_targets_missing"], [
            "Focus Session Desk", "File Integrity Ledger", "Signal Sprint", "Prism Route 3D"
        ])
        self.assertFalse(pr["merge_or_restack_performed"])

    def test_queue_and_canonical_ledger_keep_current_holds_and_store_guards(self):
        self.assertFalse(QUEUE["new_product_generation_allowed"])
        self.assertEqual(
            [x["product"] for x in QUEUE["priority"]],
            ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"],
        )
        self.assertFalse(QUEUE["store_submission_allowed"])
        self.assertFalse(QUEUE["certification_allowed"])
        self.assertFalse(QUEUE["publish_allowed"])
        self.assertEqual(LEDGER["e2e_status"], "HOLD")
        self.assertFalse(LEDGER["e2e_pass"])
        self.assertEqual(
            LEDGER["latest_execution_reconciliation_key_20261201_1032"],
            "latest_execution_reconciliation_20261201_1032",
        )
        current = json.loads(LEDGER["latest_execution_reconciliation_20261201_1032"])
        self.assertEqual(current["pr165"]["head_sha"], "09dfc43e4376d9d40e7cd0b601b4312ab3ca2f8c")
        self.assertFalse(LEDGER["store_submission_allowed"])
        self.assertFalse(LEDGER["certification_allowed"])
        self.assertFalse(LEDGER["publish_allowed"])
        self.assertFalse(LEDGER["merge_allowed"])
        self.assertFalse(LEDGER["force_push_allowed"])


if __name__ == "__main__":
    unittest.main()
