import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
KEY = "latest_execution_reconciliation_20261201_1731"
OLD_KEY = "latest_execution_reconciliation_20261201_1640"
HEAD = "87addd20aab44364f9ed34b7711d656b4fcb7ebb"
PARENT = "bf3a69b1105ea9583af162b6dd758ee9ac582ffc"
PR165_RUNS = {46601899176, 46601898946, 46601898966}


class CurrentLiveProductReconciliation1731Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1731.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / "completion_rush_queue_20261201_1731.json").read_text(encoding="utf-8"))
        cls.old = cls.ledger[OLD_KEY]
        if isinstance(cls.old, str):
            cls.old = json.loads(cls.old)

    def test_append_only_pointer_preserves_prior_snapshot_and_holds_e2e(self):
        # Historical 17:31 snapshot must remain addressable after later
        # append-only observations advance the global current pointer.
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
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1731"], KEY)
        self.assertEqual(self.ledger["current_execution_reconciliation_key_20261201_1731"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261201_1731"], self.overlay)
        self.assertEqual(self.ledger["current_execution_reconciliation_20261201_1731"], self.overlay)
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261201_1640"], self.old)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"], HEAD)
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_pr165_exact_head_ci_is_directly_pinned_and_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 547)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual({x["run_id"] for x in pr["exact_head_ci"]}, PR165_RUNS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertEqual(run["conclusion"], "success")
            if "jobs" in run:
                self.assertTrue(all(j["exact_head_checkout"] is True for j in run["jobs"]))
            else:
                self.assertIs(run["exact_head_checkout"], True)
        self.assertEqual(pr["exact_head_ci"][2]["test_count"], 897)
        self.assertEqual(pr["exact_head_ci"][2]["skipped"], 3)
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_pull_receipt"], False)
        self.assertIs(pr["local_checker_receipt"], False)
        self.assertIs(pr["local_gui_install_receipt"], False)

    def test_focus_pr163_is_preidentity_exe_gui_qa_not_msix_or_identity(self):
        focus = self.overlay["products"]["focus_session_desk"]
        successor = focus["source_successor_candidate"]
        self.assertEqual(successor["pr_number"], 163)
        self.assertEqual(successor["head_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(successor["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(successor["request_scope"], "PRE_IDENTITY_WINDOWS_EXE_QA_ONLY")
        self.assertTrue(successor["draft"])
        self.assertIs(successor["merged"], False)
        self.assertIs(successor["stale_tracked_identity_removed_from_candidate"], True)
        self.assertEqual(successor["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(successor["official_identity_status"], "NOT_COLLECTED")
        self.assertIsNone(successor["package_version"])
        self.assertEqual(successor["msix_status"], "NOT_BUILT")
        self.assertEqual(successor["artifact"]["artifact_id"], 15465671604)
        self.assertEqual(successor["artifact"]["artifact_sha256"], "dadafceabd06ae4d5b551e2e9a398f4da0428f8d6a26498c2b84870a37cccee7")
        self.assertIs(successor["artifact"]["artifact_sha256_independently_verified"], True)
        self.assertEqual(successor["artifact"]["executable_sha256"], "fb489e572b246d98848c9f5be2a3fd79ba8d0a24041799c1420ccd7f0114806c")
        self.assertIs(successor["artifact"]["executable_sha256_independently_verified"], True)
        self.assertEqual(successor["artifact"]["native_gui_result"], "PASS")
        self.assertEqual(successor["artifact"]["screenshot_count"], 7)
        self.assertIs(successor["artifact"]["msix_present"], False)
        self.assertIs(focus["real_msix"], False)
        self.assertIs(focus["product_e2e_pass"], False)
        self.assertEqual(focus["store_assets_owner"], "00")
        self.assertIs(focus["store_asset_bytes_modified_by_36"], False)

    def test_file_integrity_identity_version_and_source_lineage_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(product["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(product["current_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertEqual(product["candidate_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_product_msix"], False)
        self.assertEqual(product["store_assets_owner"], "00")
        self.assertIs(product["store_asset_bytes_modified_by_36"], False)

    def test_pr161_pr171_exact_sha_evidence_excludes_merge_ref(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(pr161["exact_head_ci_head_sha"], pr161["head_sha"])
        self.assertEqual(pr161["test_count_per_os"], 493)
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(pr171["exact_head_ci_head_sha"], pr171["head_sha"])
        self.assertEqual(pr171["test_count_per_os"], 626)
        self.assertEqual(pr171["merge_ref_run_id"], 44437197470)
        self.assertEqual(pr171["merge_ref_checkout_sha"], "9e9389387731b9d532ebe843181bfe92ba0dbeea")
        self.assertIs(pr171["merge_ref_exact_head"], False)
        self.assertIs(pr171["merge_ref_excluded_from_exact_head_evidence"], True)
        self.assertEqual(pr171["eligible_fresh_unsold_products"], 0)
        self.assertEqual(pr171["dry_run_done"], 0)
        self.assertIs(pr171["live_attempt_started"], False)

    def test_pr245_is_diverged_but_its_reviewed_code_blobs_already_match(self):
        restack = self.overlay["pr245_restacks"]
        self.assertEqual(restack["status"], "DIVERGED_FROM_CURRENT_PR165")
        self.assertEqual(restack["ahead_by"], 18)
        self.assertEqual(restack["behind_by"], 25)
        self.assertEqual(len(restack["identical_reviewed_code_blobs"]), 5)
        self.assertTrue(all(x["sha"] for x in restack["identical_reviewed_code_blobs"]))
        self.assertEqual(restack["decision"], "NO_BLIND_MERGE_OR_RESTACK__REVIEWED_CODE_BLOBS_ALREADY_MATCH_CURRENT_PR165")

    def test_transport_local_sync_and_store_guards_remain_closed(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["no_secret_identity_intake_implemented"], True)
        self.assertIs(transport["no_secret_identity_intake_executed"], False)
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertIs(transport["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(transport["product_e2e_pass"], False)
        self.assertEqual(self.overlay["local_code_sync"]["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(self.overlay["local_code_sync"]["user_pc_receipt"], False)
        for field in ("store_submission_allowed","certification_allowed","publish_allowed","partner_center_write_performed","store_write_performed","merge_performed","main_write_performed","release_write_performed","force_push_performed","app_product_code_changed","game_product_code_changed","godot_repo_touched","gdk_repo_touched","store_png_bytes_modified_by_36","secrets_read"):
            self.assertIs(self.overlay["safety"][field], False)
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)


if __name__ == "__main__":
    unittest.main()
