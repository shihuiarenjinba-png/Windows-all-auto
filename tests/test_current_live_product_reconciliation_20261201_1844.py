import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_1844"
KEY = f"latest_execution_reconciliation_{STAMP}"
HEAD = "2e2e0c54062f66939c142c5f0878502c6e89c8eb"
RUN_IDS = [46619210991, 46619211093, 46619210992]


class CurrentLiveProductReconciliation1844Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1731.json").read_text(encoding="utf-8"))

    def test_append_only_current_pointer_and_historical_snapshot(self):
        # 18:44 is historical; later append-only observations may advance the
        # global current pointer without changing this timestamped snapshot.
        latest_key = self.ledger["latest_execution_reconciliation_key"]
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], latest_key)
        self.assertTrue(latest_key.startswith("latest_execution_reconciliation_"))
        latest_suffix = latest_key.removeprefix("latest_execution_reconciliation_")
        latest_snapshot = self.ledger["latest_execution_reconciliation_" + latest_suffix]
        current_snapshot = self.ledger["current_execution_reconciliation_" + latest_suffix]
        if isinstance(latest_snapshot, str):
            latest_snapshot = json.loads(latest_snapshot)
        if isinstance(current_snapshot, str):
            current_snapshot = json.loads(current_snapshot)
        self.assertEqual(latest_snapshot, current_snapshot)
        self.assertEqual(self.ledger[f"latest_execution_reconciliation_key_{STAMP}"], KEY)
        self.assertEqual(self.ledger[f"current_execution_reconciliation_key_{STAMP}"], KEY)
        self.assertEqual(self.ledger[f"latest_execution_reconciliation_{STAMP}"], self.overlay)
        self.assertEqual(self.ledger[f"current_execution_reconciliation_{STAMP}"], self.overlay)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1731"], "latest_execution_reconciliation_20261201_1731")
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261201_1731"], self.previous)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.ledger["post_append_commit_ci_status_20261201_1844"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.ledger["post_append_commit_ci_head_sha_20261201_1844"], "26a7ba05b3ec051b7d71335b6c4a24b68083a526")
        self.assertEqual(self.ledger["post_append_commit_ci_run_ids_20261201_1844"], [46620575155, 46620575144, 46620575365])
        resolution = self.ledger["post_append_commit_ci_resolution_20261201_1851"]
        self.assertEqual(resolution["head_sha"], "26a7ba05b3ec051b7d71335b6c4a24b68083a526")
        self.assertEqual(resolution["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(resolution["runs"][2]["test_count"], 916)

    def test_pr165_exact_head_ci_is_green_but_product_e2e_is_hold(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 550)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertEqual(len(pr["exact_head_ci"]), 3)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertTrue(run["exact_head_checkout"])
            self.assertEqual(run["conclusion"], "success")
        offline = pr["exact_head_ci"][2]
        self.assertEqual(offline["test_count"], 904)
        self.assertEqual(offline["jobs"][0]["test_count"], 904)
        self.assertEqual(offline["jobs"][1]["test_count"], 904)
        self.assertEqual(offline["jobs"][0]["skipped"], 3)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertFalse(pr["real_msix"])
        self.assertFalse(pr["github_backlog_receipt"])
        self.assertFalse(pr["local_pull_receipt"])
        self.assertFalse(pr["local_checker_receipt"])
        self.assertFalse(pr["local_gui_install_receipt"])
        self.assertFalse(pr["product_e2e_pass"])

    def test_intermediate_pointer_only_failure_was_corrected(self):
        correction = self.overlay["pr165_intermediate_test_failure_correction"]
        self.assertEqual(correction["failed_head_sha"], "a31ab2f35c686309cd242875e8fac966cbc8e336")
        self.assertEqual(correction["failed_run_ids"], [46611367633, 46611367638, 46611367639])
        self.assertIn("global latest key", correction["failure_reason"])
        self.assertEqual(correction["resolved_head_sha"], HEAD)
        self.assertEqual(correction["resolved_run_ids"], RUN_IDS)
        self.assertEqual(correction["resolved_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(correction["correction_commits"]), 2)

    def test_focus_historical_identity_is_not_reused_for_current_source(self):
        focus = self.overlay["products"]["focus_session_desk"]
        identity = focus["identity"]
        self.assertEqual(focus["hold_class"], "DELIVERY_HOLD")
        self.assertTrue(focus["product_frozen_for_package"])
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["current_request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(identity["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(identity["tracked_request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertEqual(identity["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(identity["current_source_reuse_allowed"])
        self.assertFalse(identity["current_source_official_identity_return_received"])
        self.assertEqual(focus["candidate_source_successor_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(focus["candidate_source_official_identity_return_received"])
        self.assertTrue(focus["preidentity_exe_gui_qa_pass"])
        self.assertFalse(focus["preidentity_exe_artifact"]["msix_present"])
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertEqual(focus["store_assets_owner"], "00")
        self.assertFalse(focus["store_asset_bytes_modified_by_36"])

    def test_file_integrity_identity_version_and_lineage_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["hold_class"], "DELIVERY_HOLD")
        self.assertEqual(product["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(product["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["current_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertEqual(product["candidate_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertEqual(product["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertIsNone(product["package_version"])
        self.assertFalse(product["real_msix"])
        self.assertFalse(product["github_backlog_receipt"])
        self.assertEqual(product["store_assets_owner"], "00")
        self.assertFalse(product["store_asset_bytes_modified_by_36"])

    def test_no_authoritative_version_is_inferred_or_guessed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_FOUR_PART_VERSION_FOUND_IN_GITHUB_EVIDENCE")
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertFalse(version["version_inferred"])
        self.assertFalse(version["version_guessed"])
        self.assertEqual(version["focus_identity_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__CONNECTED_BROWSER_CONTEXT_UNAVAILABLE")
        self.assertEqual(version["decision"], "KEEP_FOCUS_AND_FILE_DELIVERY_HOLD")

    def test_first_unconnected_transport_interval_is_explicit_and_fail_closed(self):
        gap = self.overlay["first_unconnected_interval"]
        transport = self.overlay["transport_contract"]
        self.assertTrue(gap["false_pass_prohibited"])
        self.assertIn("No product MSIX can be built", gap["primary_gap"])
        self.assertIn("private ingress", gap["secondary_gap"])
        self.assertTrue(transport["no_secret_identity_intake_implemented"])
        self.assertFalse(transport["no_secret_identity_intake_executed"])
        self.assertFalse(transport["local_to_github_artifact_upload_implemented"])
        self.assertTrue(transport["github_artifact_archive_digest_verification_implemented"])
        self.assertTrue(transport["local_pull_creates_create_only_artifact_custody_receipt"])
        self.assertTrue(transport["local_checker_requires_matching_custody_receipt"])
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertFalse(transport["real_product_msix_received"])
        self.assertFalse(transport["github_backlog_receipt"])
        self.assertFalse(transport["local_checker_receipt_observed"])
        self.assertFalse(transport["product_e2e_pass"])

    def test_local_code_sync_is_not_a_windows_execution_receipt(self):
        local = self.overlay["local_code_sync"]
        self.assertEqual(local["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertEqual(local["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertEqual(local["compare_to_current_pr165"], "DIVERGED")
        self.assertEqual(local["ahead_by"], 5)
        self.assertEqual(local["behind_by"], 89)
        self.assertEqual(local["manifest_only_product"], "offline-notes-canary")
        self.assertFalse(local["manifest_is_execution_receipt"])
        self.assertFalse(local["focus_file_targets_in_manifest"])
        self.assertFalse(local["user_pc_receipt"])
        self.assertFalse(local["pr242_merged"])
        self.assertFalse(local["pr242_rebased"])

    def test_pr245_reviewed_code_blobs_match_without_blind_restack(self):
        restack = self.overlay["pr245_restacks"]
        self.assertEqual(restack["status"], "DIVERGED_FROM_CURRENT_PR165")
        self.assertEqual(restack["ahead_by"], 18)
        self.assertEqual(restack["behind_by"], 28)
        self.assertEqual(len(restack["identical_reviewed_code_blobs"]), 5)
        self.assertTrue(all(item["sha"] for item in restack["identical_reviewed_code_blobs"]))
        self.assertEqual(restack["decision"], "NO_BLIND_MERGE_OR_RESTACK__FIVE_REVIEWED_CODE_BLOBS_ALREADY_MATCH_CURRENT_PR165")

    def test_pr161_and_pr171_exact_heads_are_separate_from_product_e2e(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_status"], "SUCCESS_EXACT_COMMIT_SHA")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_status"], "SUCCESS_EXACT_BRANCH_SHA")
        self.assertTrue(self.overlay["pr171"]["pr171_merge_ref_excluded"] if "pr171_merge_ref_excluded" in self.overlay["pr171"] else self.overlay["store_upload_test"]["pr171_merge_ref_excluded"])

    def test_store_upload_test_and_all_write_gates_remain_closed(self):
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertFalse(store["live_attempt_started"])
        self.assertFalse(store["store_submission_allowed"])
        self.assertFalse(store["certification_allowed"])
        self.assertFalse(store["publish_allowed"])
        safety = self.overlay["safety"]
        self.assertFalse(safety["partner_center_write_performed"])
        self.assertFalse(safety["store_write_performed"])
        self.assertFalse(safety["merge_performed"])
        self.assertFalse(safety["main_write_performed"])
        self.assertFalse(safety["release_write_performed"])
        self.assertFalse(safety["force_push_performed"])
        self.assertFalse(safety["godot_repo_touched"])
        self.assertFalse(safety["gdk_repo_touched"])

    def test_completion_queue_keeps_existing_product_order_and_no_new_products(self):
        products = [item["product"] for item in self.queue["priority"]]
        self.assertEqual(products, ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertFalse(self.queue["new_product_generation_allowed"])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])
        self.assertEqual(self.queue["priority"][0]["hold_class"], "DELIVERY_HOLD")
        self.assertEqual(self.queue["priority"][1]["hold_class"], "DELIVERY_HOLD")
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_run_ids"], RUN_IDS)


if __name__ == "__main__":
    unittest.main()
