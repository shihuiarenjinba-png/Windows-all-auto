"""Current-head reconciliation including local Windows receipt status."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBS = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261201_0945.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261201_0945.json").read_text(encoding="utf-8"))


class CurrentLiveProductReconciliation0945(unittest.TestCase):
    def test_pr165_exact_head_ci_is_not_product_e2e(self):
        p = OBS["pr165"]
        head = "4deb2fadbf503368cb46d8520bd7b3c467e9e023"
        self.assertEqual(p["head_sha"], head)
        self.assertEqual(p["current_branch_head_sha_at_observation"], head)
        self.assertEqual(p["head_ahead_by"], 519)
        self.assertEqual(p["head_behind_by"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(
            {x["run_id"] for x in p["exact_head_ci"]},
            {46547703938, 46547703980, 46547704039},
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

    def test_current_focus_and_file_gates_remain_delivery_holds(self):
        focus = OBS["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(focus["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(focus["store_assets"]["bytes_modified_by_36"])

        integrity = OBS["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(integrity["candidate_source"]["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertFalse(integrity["real_msix"])
        self.assertFalse(integrity["source_preflight"]["product_makeappx_invoked"])
        self.assertFalse(integrity["source_preflight"]["product_msix_created"])
        self.assertEqual(integrity["store_assets"]["owner"], "00")
        self.assertFalse(integrity["store_assets"]["bytes_modified_by_36"])

    def test_local_code_sync_manifest_is_not_a_user_pc_receipt(self):
        sync = OBS["local_code_sync"]
        self.assertEqual(sync["overall_status"], "HOLD_LOCAL_WINDOWS_EXECUTION_NOT_AVAILABLE")
        self.assertEqual(sync["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertFalse(sync["cloud_ci_promoted_to_local_pass"])
        self.assertFalse(sync["current_pr165_tree_search"]["manifest_or_execution_receipt_file_found"])
        pr = sync["pr242"]
        self.assertEqual(pr["head_sha"], "4599ac4d8b47291e342a5e24fa42b3fce43d246e")
        self.assertEqual(pr["compare_to_current_pr165_head"]["status"], "diverged")
        self.assertEqual(pr["compare_to_current_pr165_head"]["ahead_by"], 5)
        self.assertEqual(pr["compare_to_current_pr165_head"]["behind_by"], 58)
        self.assertEqual(pr["manifest_blob_sha"], "86fa68801283251fc26fdea5c65ddb484326319d")
        self.assertEqual(pr["manifest_product_count"], 1)
        self.assertEqual(pr["manifest_products"][0]["product"], "Offline Notes Canary")
        self.assertFalse(pr["manifest_is_execution_receipt"])
        self.assertEqual(pr["requested_targets_missing"], [
            "Focus Session Desk", "File Integrity Ledger", "Signal Sprint", "Prism Route 3D"
        ])
        self.assertEqual(pr["main_receipt_status"], "NOT_OBSERVED")
        self.assertEqual(pr["per_run_receipt_status"], "NOT_OBSERVED")
        self.assertEqual(pr["task_scheduler_receipt_status"], "NOT_OBSERVED")
        self.assertEqual(pr["idempotent_reuse_receipt_status"], "NOT_OBSERVED")
        self.assertFalse(pr["merge_or_restack_performed"])

    def test_existing_product_queue_and_store_guards_remain_closed(self):
        self.assertFalse(QUEUE["new_product_generation_allowed"])
        self.assertEqual(
            [x["product"] for x in QUEUE["priority"]],
            ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"],
        )
        self.assertEqual([x["rank"] for x in QUEUE["priority"]], [1, 2, 3, 4])
        self.assertEqual(QUEUE["local_code_sync"]["status"], "HOLD_LOCAL_WINDOWS_EXECUTION_NOT_AVAILABLE")
        self.assertFalse(QUEUE["local_code_sync"]["manifest_is_receipt"])
        self.assertFalse(QUEUE["store_submission_allowed"])
        self.assertFalse(QUEUE["certification_allowed"])
        self.assertFalse(QUEUE["publish_allowed"])
        self.assertFalse(OBS["safety"]["store_submission_allowed"])
        self.assertFalse(OBS["safety"]["certification_allowed"])
        self.assertFalse(OBS["safety"]["publish_allowed"])
        self.assertFalse(OBS["safety"]["merge_allowed"])
        self.assertFalse(OBS["safety"]["force_push_allowed"])


if __name__ == "__main__":
    unittest.main()
