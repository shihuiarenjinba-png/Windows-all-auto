import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
KEY = "latest_execution_reconciliation_20261201_1605"
OVERLAY_PATH = OPS / "active_e2e_handoff_overlay_20261201_1605.json"
QUEUE_PATH = OPS / "completion_rush_queue_20261201_1605.json"
CURRENT_HEAD = "cc90f673819e15130f81e01e2f2c95baf8e9cf55"
CODE_HEAD = "6370973646f49519e162af1fdbcb02313fdd3f54"


class CurrentLiveProductReconciliation1605Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))

    def test_append_only_ledger_pointer_and_global_hold(self):
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], self.ledger["current_execution_reconciliation_key"])
        self.assertIn(self.ledger["current_execution_reconciliation_key"], self.ledger)
        self.assertEqual(self.ledger["current_execution_reconciliation_key_20261201_1605"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1605"], KEY)
        stored = self.ledger[KEY]
        if isinstance(stored, str):
            stored = json.loads(stored)
        self.assertEqual(stored, self.overlay)
        self.assertEqual(self.ledger["current_execution_reconciliation_20261201_1605"], self.overlay)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)
        self.assertEqual(self.overlay["current_e2e_status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.ledger["post_append_commit_ci_status_20261201_1605"],
                         "PENDING_AFTER_APPEND_COMMIT")

    def test_pr165_live_branch_and_exact_head_ci_are_verified(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], CURRENT_HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"],
                         "3d01b6d222a02fa21f5ba5e70e30181e23b0aa6d")
        self.assertEqual(pr["code_integration_head_sha"], CODE_HEAD)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 541)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["delta_from_previous_snapshot"]["previous_head_sha"], CODE_HEAD)
        self.assertEqual(pr["delta_from_previous_snapshot"]["ahead_by"], 8)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual({x["run_id"] for x in pr["exact_head_ci"]},
                         {46595099860, 46595099776, 46595099686})
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["head_sha"], CURRENT_HEAD)
            if "jobs" in run:
                self.assertTrue(all(job["exact_head_checkout"] is True for job in run["jobs"]))
            else:
                self.assertIs(run["exact_head_checkout"], True)
        self.assertIs(pr["product_source_paths_changed"], False)
        self.assertIs(pr["product_code_paths_changed"], False)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_focus_remains_frozen_on_stale_historical_identity(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["current_identity_binding"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIs(focus["current_source_official_identity_return_received"], False)
        self.assertTrue(focus["current_source_successor_status"].startswith("NOT_FOUND"))
        self.assertIsNone(focus["package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["store_assets_owner"], "00")
        self.assertIs(focus["store_asset_bytes_modified_by_36"], False)

    def test_file_integrity_remains_identity_version_and_lineage_hold(self):
        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(integrity["source_lineage_review_status"],
                         "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(integrity["current_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertEqual(integrity["candidate_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertEqual(integrity["source_preflight"]["identity_status"], "MISSING")
        self.assertEqual(integrity["source_preflight"]["version_status"], "UNAVAILABLE")
        self.assertEqual(integrity["source_preflight"]["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertIs(integrity["real_product_msix"], False)
        self.assertEqual(integrity["store_assets_owner"], "00")
        self.assertIs(integrity["store_asset_bytes_modified_by_36"], False)

    def test_transport_is_ready_for_verified_pull_but_not_local_upload_or_product_e2e(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["no_secret_identity_intake_implemented"], True)
        self.assertIs(transport["no_secret_identity_intake_executed"], False)
        self.assertIs(transport["local_identity_intake_reads_github_secrets"], False)
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertIs(transport["github_artifact_archive_digest_verification_implemented"], True)
        self.assertIs(transport["local_pull_creates_create_only_artifact_custody_receipt"], True)
        self.assertIs(transport["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        self.assertIs(transport["product_e2e_pass"], False)

    def test_pr161_pr171_exact_heads_and_store_write_guards(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"],
                         "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_status"], "SUCCESS")
        self.assertEqual(self.overlay["pr171"]["head_sha"],
                         "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437197470)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_status"], "SUCCESS")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertIs(store["live_attempt_started"], False)
        self.assertIs(store["store_submission_allowed"], False)
        self.assertIs(store["certification_allowed"], False)
        self.assertIs(store["publish_allowed"], False)

    def test_local_code_sync_receipt_and_no_merge_guards(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(sync["user_pc_receipt"], False)
        self.assertEqual(sync["manifest_only_product"], "offline-notes-canary")
        self.assertIs(sync["manifest_is_execution_receipt"], False)
        self.assertEqual(sync["compare_to_current_pr165"], "DIVERGED")
        self.assertEqual(sync["ahead_by"], 5)
        self.assertEqual(sync["behind_by"], 72)
        safety = self.overlay["safety"]
        self.assertIs(safety["store_submission_allowed"], False)
        self.assertIs(safety["certification_allowed"], False)
        self.assertIs(safety["publish_allowed"], False)
        self.assertIs(safety["merge_performed"], False)
        self.assertIs(safety["force_push_performed"], False)
        self.assertIs(safety["store_png_bytes_modified_by_36"], False)

    def test_completion_queue_keeps_existing_product_order_and_delivery_holds(self):
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual([x["product"] for x in self.queue["priority"]], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], CURRENT_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"],
                         "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["transport"]["code_integration_head_sha"], CODE_HEAD)
        self.assertIs(self.queue["transport"]["local_to_github_artifact_upload_implemented"], False)
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)


if __name__ == "__main__":
    unittest.main()
