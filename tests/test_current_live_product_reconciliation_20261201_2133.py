import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_2133"
KEY = f"latest_execution_reconciliation_{STAMP}"
HEAD = "8cd17cb97401995ff5471cf94b9edff98042abd2"
PARENT = "e1d41caceb99f4b399ec7aada142b01088823c15"
RUN_IDS = [46641031756, 46641031628, 46641031866]
FOCUS_ASSETS = {
    "StoreLogo_png": "8017427aabf0e30168a88353588dc2ffdc2cba6d",
    "Square150_png": "c6060306f202b662831039b95b1352689da023c7",
    "Square44_png": "466a795ea01e34a28ac1db9aa7dcf3308464dbd0",
}
FILE_ASSETS = {
    "StoreLogo_png": "e3c9a9426a1971f21175b9b045d4d5fef83f97d5",
    "Square150_png": "df892bd2fcf7b56f9facd94054b2b1385313b030",
    "Square44_png": "d57e7a25d2a9eaa2b54d00c610f3a1ad7d4a4d49",
}
DIMENSIONS = {
    "StoreLogo_png": [300, 300],
    "Square150_png": [150, 150],
    "Square44_png": [44, 44],
}


class CurrentLiveProductReconciliation2133Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_2050.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_immutable_and_supplemental_snapshot_advances(self):
        raw = (OPS / "active_e2e_handoff.json").read_bytes()
        normalized = raw.replace(bytes((13, 10)), bytes((10,)))
        blob_sha = hashlib.sha1(b"blob " + str(len(normalized)).encode("ascii") + bytes((0,)) + normalized).hexdigest()
        self.assertEqual(blob_sha, "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], blob_sha)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["commit_sha"], "dea6f5b5610c6988f68cd6bb2fedfdafe58cdad4")
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertEqual(self.previous["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_2050")
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261201_2050")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_2050_post_append_ci_is_resolved_on_exact_8cd_head(self):
        proof = self.overlay["pr165_prior_snapshot_post_append_ci_resolution"]
        self.assertEqual(proof["snapshot_key"], "latest_execution_reconciliation_20261201_2050")
        self.assertEqual(proof["post_append_head_sha"], HEAD)
        self.assertEqual(proof["post_append_parent_sha"], PARENT)
        self.assertEqual(proof["branch_compare_status"], "identical")
        self.assertEqual(proof["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(proof["run_ids"], RUN_IDS)
        self.assertEqual(proof["offline_tests_per_os"], 963)
        self.assertEqual(proof["windows_skipped"], 3)
        self.assertEqual(proof["ubuntu_skipped"], 0)
        self.assertEqual(proof["reconciliation_test_2050"], {"tests": 12, "passed": 12, "failed": 0})
        self.assertEqual(proof["artifact_count"], 0)

    def test_current_pr165_head_and_exact_head_ci_are_pinned(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual((pr["ahead_by"], pr["behind_by"]), (576, 0))
        self.assertEqual(pr["changed_files_count"], 174)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertTrue(run["exact_head_checkout"])
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["artifact_count"], 0)
        offline = pr["exact_head_ci"][2]
        self.assertEqual(offline["test_count"], 963)
        self.assertEqual(offline["jobs"][0]["test_count"], 963)
        self.assertEqual(offline["jobs"][1]["test_count"], 963)
        self.assertEqual(offline["jobs"][0]["skipped"], 3)
        self.assertEqual(offline["jobs"][1]["skipped"], 0)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_new_snapshot_marks_its_own_post_append_ci_pending(self):
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"], HEAD)
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_run_ids"], [])
        self.assertIsNone(self.overlay["post_append_commit_ci_head_sha"])
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["transport_contract"]["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_focus_current_source_identity_and_version_remain_held(self):
        focus = self.overlay["products"]["focus_session_desk"]
        candidate = focus["source_successor_candidate"]
        self.assertEqual(candidate["pr_number"], 163)
        self.assertEqual(candidate["head_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(candidate["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(candidate["official_identity_status"], "NOT_COLLECTED")
        self.assertEqual(candidate["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["msix_status"], "NOT_BUILT")
        self.assertIs(focus["identity"]["current_source_reuse_allowed"], False)
        builder = focus["source_pinned_export_workflow"]
        self.assertEqual(builder["pinned_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(builder["candidate_source_sha"], candidate["head_sha"])
        self.assertIs(builder["source_pin_matches_candidate"], False)
        self.assertEqual(builder["external_identity_secret_name"], "APPROVED_IDENTITY_JSON_B64")
        self.assertIs(builder["secret_read"], False)
        self.assertEqual(builder["request_marker_status"], "404_NOT_FOUND")
        self.assertIs(builder["product_msix_created"], False)

    def test_file_integrity_source_freeze_identity_and_version_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(product["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(product["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(product["candidate_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_msix"], False)
        self.assertEqual(product["qa_successor_scope"], "TEST_WORKFLOW_ONLY__NATIVE_MISSING_BUTTON_EVIDENCE")
        self.assertIs(product["qa_successor_product_msix_created"], False)

    def test_verified_source_asset_dimensions_match_transport_fixture_contract(self):
        contract = self.overlay["store_asset_dimension_contract"]
        self.assertEqual(contract["source_dimensions"], DIMENSIONS)
        self.assertEqual(contract["focus_asset_blob_shas"], FOCUS_ASSETS)
        self.assertEqual(contract["file_integrity_asset_blob_shas"], FILE_ASSETS)
        self.assertEqual(contract["previous_fixture_store_logo_dimensions"], [50, 50])
        self.assertEqual(contract["corrected_fixture_store_logo_dimensions"], [300, 300])
        self.assertTrue(contract["negative_50px_case_rejected"])
        self.assertIs(contract["png_bytes_modified_by_36"], False)
        self.assertIs(contract["msix_embedding_verified"], False)
        self.assertEqual(self.overlay["products"]["focus_session_desk"]["store_assets"]["source_asset_dimensions"], DIMENSIONS)
        self.assertEqual(self.overlay["products"]["file_integrity_ledger"]["store_assets"]["source_asset_dimensions"], DIMENSIONS)

    def test_real_msix_to_private_backlog_and_downstream_receipts_remain_hold(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertEqual(transport["first_unconnected_segment"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        self.assertIs(transport["product_e2e_pass"], False)
        self.assertEqual(self.overlay["first_unconnected_interval"]["status"], "BLOCKED_BEFORE_REAL_MSIX_BUILD__CURRENT_SOURCE_IDENTITY_AND_AUTHORITATIVE_VERSION_REQUIRED")

    def test_local_code_sync_is_not_a_user_pc_receipt(self):
        local = self.overlay["local_code_sync"]
        self.assertEqual(local["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertEqual(local["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertIs(local["user_pc_receipt"], False)
        self.assertEqual(local["manifest_current_pr165_head_readback"], "404_NOT_FOUND")
        self.assertIs(local["manifest_current_pr165_head_verified"], False)

    def test_pr161_pr171_store_lane_and_safety_remain_separate_from_product_e2e(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["branch_compare_status"], "identical")
        self.assertEqual(pr161["exact_head_ci_run_id"], 43403424936)
        self.assertIs(pr161["product_e2e_pass"], False)
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["branch_compare_status"], "identical")
        self.assertEqual(pr171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(pr171["eligible_fresh_unsold_products"], 0)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["unknown"], 0)
        self.assertEqual(store["error"], 0)
        self.assertIs(store["live_attempt_started"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][field], False)
            self.assertIs(self.queue[field], False)


if __name__ == "__main__":
    unittest.main()
