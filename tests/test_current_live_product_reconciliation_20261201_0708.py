import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "ops" / "active_e2e_handoff.json"
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261201_0708.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261201_0708.json"
KEY = "latest_execution_reconciliation_20261201_0708"
OBSERVED_HEAD = "b993aa574db061f88fb8da83ba48f2a22b727ab9"
PARENT_HEAD = "7b1db69e43059c2f5e0934b6a246161da497befb"
PR241_HEAD = "1df44a6bad077d2adcf6a12bb52c5b579e71623c"



def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()

class CurrentLiveProductReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_pointer_and_append_only_record_match_current_pr165(self):
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], KEY)
        self.assertIn(KEY, self.ledger)
        self.assertEqual(self.ledger[KEY]["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.ledger[KEY]["pr165"]["current_branch_head_parent_sha"], PARENT_HEAD)
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T22:08:53Z")
        canonical_sha = self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"]
        self.assertEqual(git("rev-parse", "HEAD:ops/active_e2e_handoff.json"), canonical_sha)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], canonical_sha)
        self.assertEqual(self.ledger["pr165_current_branch_head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.ledger["pr165_current_branch_head_parent_sha"], PARENT_HEAD)
        self.assertEqual(self.ledger["pr165_current_branch_head_ci_status"], "PARTIAL_FAIL_OFFLINE_QA")
        self.assertEqual(self.ledger["pr165_current_branch_head_ci_run_ids"], [46523326367, 46523326136, 46523326118])
        self.assertEqual(self.ledger["pr165_current_branch_head_snapshot_commit_ci_status"], "PARTIAL_FAIL_OFFLINE_QA")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_0708"], KEY)
        self.assertIs(self.ledger["e2e_pass"], False)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")

    def test_pr165_exact_head_ci_is_reconciled_without_product_e2e_promotion(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["current_branch_head_parent_sha"], PARENT_HEAD)
        self.assertEqual(p["delta_from_previous_snapshot"]["ahead_by"], 4)
        self.assertEqual(p["delta_from_previous_snapshot"]["behind_by"], 0)
        runs = {x["workflow"]: x for x in p["exact_head_ci"]}
        self.assertTrue(all(x["exact_head"] and x["head_sha"] == OBSERVED_HEAD for x in runs.values()))
        self.assertEqual(runs["Windows E2E transport fail-closed regression"]["conclusion"], "success")
        self.assertEqual(runs["GitHub artifact custody fail-closed regression"]["conclusion"], "success")
        offline = runs["Windows-all-auto Offline QA"]
        self.assertEqual(offline["conclusion"], "failure")
        self.assertEqual(offline["failed_test"]["name"], "test_pr165_exact_head_ci_is_not_product_e2e")
        self.assertEqual(offline["failed_test"]["classification"], "HISTORICAL_TEST_ASSERTED_MUTABLE_CURRENT_POINTER")
        self.assertIs(offline["failed_test"]["not_product_failure"], True)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertIs(p["real_msix"], False)

    def test_pr241_is_selectively_restacked_not_blindly_merged(self):
        p = self.overlay["pr241_restack_assessment"]
        self.assertEqual(p["head_sha"], PR241_HEAD)
        self.assertEqual(p["compare_to_current_pr165"]["status"], "DIVERGED")
        self.assertEqual(p["compare_to_current_pr165"]["ahead_by"], 3)
        self.assertEqual(p["compare_to_current_pr165"]["behind_by"], 4)
        self.assertEqual(p["compare_to_current_pr165"]["merge_base_sha"], "2afb9793e344cfe02e8121e96210a0108b1e9ca8")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p["successor_base_sha"], OBSERVED_HEAD)
        self.assertEqual(p["successor_exact_head_ci_status"], "PENDING")
        self.assertEqual(p["successor_branch"], "codex/36-pr165-restack-no-secret-identity-intake-20261201-0708")

    def test_no_secret_identity_intake_is_local_and_fail_closed(self):
        intake = self.overlay["no_secret_identity_intake"]
        self.assertEqual(intake["source_pr"], 241)
        self.assertIs(intake["external_approved_identity_file_required"], True)
        self.assertIs(intake["github_secret_required"], False)
        self.assertIs(intake["github_secret_created"], False)
        self.assertIs(intake["product_build_invoked"], False)
        self.assertIs(intake["current_source_identity_received"], False)
        self.assertIs(intake["authoritative_four_part_version_received"], False)
        self.assertIs(intake["local_windows_execution_required"], True)
        self.assertIs(self.overlay["builder_policy"]["ai_app_factory_pr161_secret_workflow_allowed"], False)

    def test_focus_and_file_integrity_remain_delivery_hold(self):
        products = self.overlay["products"]
        focus = products["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIsNone(focus["package_version"])
        self.assertIs(focus["real_msix"], False)
        file_row = products["file_integrity_ledger"]
        self.assertEqual(file_row["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(file_row["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_row["package_version"])
        self.assertIs(file_row["real_msix"], False)
        self.assertEqual(file_row["pr95_pr115_divergence"]["pr95_ahead_by"], 2)
        self.assertEqual(file_row["pr95_pr115_divergence"]["pr115_ahead_by"], 2)
        self.assertIs(self.overlay["asset_dimension_contract"]["png_bytes_modified_by_36"], False)

    def test_hosted_code_sync_is_not_local_workstation_receipt(self):
        sync = self.overlay["local_code_sync_receipt_status"]["hosted_task_scheduler_canary"]
        self.assertEqual(sync["execution_environment"], "GITHUB_ACTIONS")
        self.assertIs(sync["local_code_sync_pass"], False)
        self.assertIs(sync["product_e2e_pass"], False)
        self.assertIs(sync["user_pc_receipt_observed"], False)
        self.assertEqual(sync["run_id"], 46520584580)
        self.assertEqual(self.queue["local_code_sync_receipt_status"], "HOSTED_TASK_SCHEDULER_CANARY_ONLY__NO_USER_PC_RECEIPT")

    def test_completion_queue_and_store_guardrails(self):
        self.assertEqual(self.queue["priority"][0]["product"], "Focus Session Desk")
        self.assertEqual(self.queue["priority"][0]["hold_class"], "DELIVERY_HOLD")
        self.assertEqual(self.queue["priority"][1]["product"], "File Integrity Ledger")
        self.assertEqual(self.queue["priority"][1]["hold_class"], "DELIVERY_HOLD")
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.overlay["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertIs(self.overlay["store_upload_test_eligibility"]["dry_run_started"], False)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertIs(self.overlay["safety"][key], False)
        self.assertIs(self.overlay["safety"]["repositories_12_24_touched"], False)


if __name__ == "__main__":
    unittest.main()
