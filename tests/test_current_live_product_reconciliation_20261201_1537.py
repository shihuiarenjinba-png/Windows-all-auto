import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
KEY = "latest_execution_reconciliation_20261201_1537"
OVERLAY_PATH = OPS / "active_e2e_handoff_overlay_20261201_1537.json"
QUEUE_PATH = OPS / "completion_rush_queue_20261201_1537.json"


class CurrentLiveProductReconciliation1537Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))

    def test_supplemental_ledger_pointer_matches_overlay(self):
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1537"], KEY)
        self.assertIn(KEY, self.ledger)
        self.assertEqual(json.loads(self.ledger[KEY]), self.overlay)
        self.assertEqual(self.overlay["current_e2e_status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)

    def test_pr165_code_integration_head_and_exact_head_ci_are_verified(self):
        pr = self.overlay["pr165"]
        head = "6370973646f49519e162af1fdbcb02313fdd3f54"
        self.assertEqual(pr["head_sha"], head)
        self.assertEqual(pr["current_branch_head_parent_sha"], "061e63fbba6abe419dacf4a6026ae608b8f3ad4b")
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 533)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual({x["run_id"] for x in pr["exact_head_ci"]}, {46593564466, 46593564486, 46593564395})
        self.assertTrue(all(x.get("conclusion") == "success" for x in pr["exact_head_ci"]))
        for run in pr["exact_head_ci"]:
            if "jobs" in run:
                self.assertTrue(all(job.get("exact_head_checkout") is True for job in run["jobs"]))
            else:
                self.assertIs(run.get("exact_head_checkout"), True)
        self.assertIs(pr["product_source_paths_changed"], False)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)

    def test_no_secret_intake_and_local_custody_are_not_misreported_as_e2e(self):
        t = self.overlay["transport_contract"]
        self.assertIs(t["no_secret_identity_intake_implemented"], True)
        self.assertIs(t["local_identity_intake_reads_github_secrets"], False)
        self.assertIs(t["local_identity_intake_uploads_to_github"], False)
        self.assertEqual(t["local_identity_intake_result_contract"], "LOCAL_APP_HANDOFF_READY_PENDING_GITHUB_CUSTODY")
        self.assertIs(t["local_to_github_artifact_upload_implemented"], False)
        self.assertIs(t["github_artifact_archive_digest_verification_implemented"], True)
        self.assertIs(t["local_pull_creates_create_only_artifact_custody_receipt"], True)
        self.assertIs(t["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(t["real_product_msix_received"], False)
        self.assertIs(t["github_backlog_receipt"], False)
        self.assertIs(t["local_pull_receipt_observed"], False)
        self.assertIs(t["local_checker_receipt_observed"], False)
        self.assertIs(t["product_e2e_pass"], False)

    def test_focus_and_file_integrity_remain_delivery_hold(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertNotEqual(focus["tracked_identity_source_sha"], focus["current_source_sha"])
        self.assertIs(focus["current_source_official_identity_return_received"], False)
        self.assertIsNone(focus["package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["store_assets_owner"], "00")
        self.assertIs(focus["store_asset_bytes_modified_by_36"], False)

        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(integrity["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(integrity["current_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertEqual(integrity["candidate_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertIs(integrity["real_product_msix"], False)
        self.assertEqual(integrity["store_assets_owner"], "00")
        self.assertIs(integrity["store_asset_bytes_modified_by_36"], False)

    def test_pr161_pr171_and_store_write_guards_remain_unchanged(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_status"], "SUCCESS")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_status"], "SUCCESS")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertIs(store["live_attempt_started"], False)
        safety = self.overlay["safety"]
        self.assertIs(safety["store_submission_allowed"], False)
        self.assertIs(safety["certification_allowed"], False)
        self.assertIs(safety["publish_allowed"], False)
        self.assertIs(safety["merge_performed"], False)
        self.assertIs(safety["force_push_performed"], False)

    def test_local_code_sync_receipt_is_not_fabricated(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(sync["user_pc_receipt"], False)
        self.assertEqual(sync["manifest_product_count"], 1)
        self.assertEqual(sync["manifest_only_product"], "offline-notes-canary")
        self.assertIs(sync["manifest_is_execution_receipt"], False)
        self.assertEqual(sync["compare_to_current_pr165"], "DIVERGED")
        self.assertEqual(sync["ahead_by"], 5)
        self.assertEqual(sync["behind_by"], 72)
        self.assertIs(sync["pr242_merged"], False)
        self.assertIs(sync["pr242_rebased"], False)

    def test_completion_queue_preserves_existing_product_order_and_holds(self):
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual([x["product"] for x in self.queue["priority"]], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"],
                         "6370973646f49519e162af1fdbcb02313fdd3f54")
        self.assertEqual(self.queue["transport"]["status"],
                         "FAIL_CLOSED_NO_SECRET_LOCAL_INTAKE_AND_LOCAL_CUSTODY_GATES_IMPLEMENTED__NO_REAL_PRODUCT_MSIX_OR_UPLOAD")
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)


if __name__ == "__main__":
    unittest.main()
