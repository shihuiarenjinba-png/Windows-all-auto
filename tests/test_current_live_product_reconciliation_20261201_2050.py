import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_2050"
KEY = f"latest_execution_reconciliation_{STAMP}"
HEAD = "50ffbf0b8f263c102368d4f195c7f9cc5cfe9c61"
PARENT = "6252e452b3b829796d0d126bddca0678dad0b102"
RUN_IDS = [46639957169, 46639957180, 46639957151]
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


class CurrentLiveProductReconciliation2050Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_2036.json").read_text(encoding="utf-8"))
        cls.canonical_previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1844.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_remains_immutable_and_supplemental_pointer_advances(self):
        raw = (OPS / "active_e2e_handoff.json").read_bytes()
        normalized = raw.replace(b"\r\n", b"\n")
        git_blob_sha = hashlib.sha1(b"blob " + str(len(normalized)).encode("ascii") + b"\0" + normalized).hexdigest()
        self.assertEqual(git_blob_sha, "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], git_blob_sha)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["commit_sha"], "dea6f5b5610c6988f68cd6bb2fedfdafe58cdad4")
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261201_1844"], self.canonical_previous)
        self.assertEqual(self.previous["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_2036")
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261201_2036")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)

    def test_2036_snapshot_postappend_ci_is_resolved_on_exact_50ff_head(self):
        proof = self.overlay["pr165_prior_snapshot_post_append_ci_resolution"]
        self.assertEqual(proof["snapshot_head_sha"], "d0c03d18f1ec716ebc541a2b5fccc09a86f2aa08")
        self.assertEqual(proof["post_append_head_sha"], HEAD)
        self.assertEqual(proof["post_append_parent_sha"], PARENT)
        self.assertEqual(proof["branch_compare_status"], "identical")
        self.assertEqual(proof["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(proof["run_ids"], RUN_IDS)
        self.assertEqual(proof["offline_tests_per_os"], 951)
        self.assertEqual(proof["windows_skipped"], 3)
        self.assertEqual(proof["ubuntu_skipped"], 0)
        self.assertEqual(proof["reconciliation_test_2036"]["tests"], 11)
        self.assertEqual(proof["reconciliation_test_2036"]["passed"], 11)
        self.assertEqual(proof["artifact_count"], 0)

    def test_current_pr165_head_and_exact_head_ci_are_pinned(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual((pr["ahead_by"], pr["behind_by"]), (571, 0))
        self.assertEqual(pr["changed_files_count"], 171)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertTrue(run["exact_head_checkout"])
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["artifact_count"], 0)
        offline = pr["exact_head_ci"][2]
        self.assertEqual(offline["jobs"][0]["test_count"], 951)
        self.assertEqual(offline["jobs"][1]["test_count"], 951)
        self.assertEqual(offline["jobs"][0]["skipped"], 3)
        self.assertEqual(offline["jobs"][1]["skipped"], 0)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertEqual(pr["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_focus_store_png_blobs_exist_and_match_pr94_to_pr163(self):
        focus = self.overlay["products"]["focus_session_desk"]
        assets = focus["store_assets"]
        self.assertIs(assets["current_source_assets_present"], True)
        self.assertEqual(assets["source_asset_blob_shas"], FOCUS_ASSETS)
        self.assertTrue(assets["blob_sha_equal_across_sources"])
        self.assertEqual([x["label"] for x in assets["verified_in_sources"]], [
            "AI-App-Factory PR94 current source",
            "AI-App-Factory PR163 pre-Identity successor",
        ])
        self.assertEqual(focus["source_successor_candidate"]["branch"], "codex/app-preidentity-focus-source-successor-20261201")
        self.assertIs(focus["source_successor_candidate"]["store_assets_present"], True)
        self.assertTrue(focus["source_successor_candidate"]["store_asset_blobs_match_pr94"])
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertEqual(assets["msix_embedding_status"], "NOT_VERIFIED")
        self.assertIs(focus["real_msix"], False)

    def test_file_store_png_blobs_exist_and_match_pr95_pr115_pr160_pr164(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        assets = product["store_assets"]
        self.assertIs(assets["current_source_assets_present"], True)
        self.assertEqual(assets["source_asset_blob_shas"], FILE_ASSETS)
        self.assertTrue(assets["blob_sha_equal_across_lineage"])
        self.assertEqual([x["label"] for x in assets["verified_in_sources"]], [
            "AI-App-Factory PR95",
            "AI-App-Factory PR115",
            "AI-App-Factory PR160",
            "AI-App-Factory PR164 QA successor",
        ])
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertEqual(assets["msix_embedding_status"], "NOT_VERIFIED")
        self.assertIs(product["real_product_msix"], False)

    def test_png_presence_resolves_old_missing_asset_blocker_but_not_msix_embedding(self):
        proof = self.overlay["asset_bytes_verification"]
        self.assertIs(proof["all_three_asset_blobs_present"], True)
        self.assertIs(proof["asset_bytes_modified_by_36"], False)
        self.assertIs(proof["msix_embedding_verified"], False)
        self.assertEqual(proof["prior_missing_png_blocker"], "RESOLVED_IN_SOURCE_BLOBS__EMBEDDING_STILL_UNVERIFIED")
        self.assertTrue(proof["focus"]["blob_sha_equal"])
        self.assertTrue(proof["file_integrity"]["blob_sha_equal"])

    def test_identity_and_authoritative_version_gates_remain_open(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_FOUR_PART_VERSION_FOUND_IN_REVIEWED_GITHUB_EVIDENCE")
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_BROWSER_CONTEXT_UNAVAILABLE")
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["source_successor_candidate"]["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(focus["source_successor_candidate"]["official_identity_status"], "NOT_COLLECTED")
        self.assertIsNone(focus["source_successor_candidate"]["package_version"])
        file = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(file["qa_successor_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(file["package_version"])

    def test_file_lineage_and_pr164_qa_only_scope_remain_held(self):
        file = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(file["source_freeze_owner"], "00")
        self.assertEqual(file["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(file["qa_successor_scope"], "TEST_WORKFLOW_ONLY__NATIVE_MISSING_BUTTON_EVIDENCE")
        self.assertIs(file["qa_successor_product_msix_created"], False)
        self.assertIs(file["qa_fixture_only_not_product"], True)
        self.assertEqual(file["qa_fixture_makeappx_status"], "PASS")

    def test_private_ingress_and_local_execution_receipts_remain_missing(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        self.assertIs(transport["product_e2e_pass"], False)
        self.assertEqual(self.overlay["local_code_sync"]["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")

    def test_local_code_sync_and_stacked_branch_drift_are_current(self):
        local = self.overlay["local_code_sync"]
        self.assertEqual((local["ahead_by"], local["behind_by"]), (5, 110))
        self.assertEqual((local["pr245_ahead_by"], local["pr245_behind_by"]), (18, 49))
        self.assertEqual((local["pr246_ahead_by"], local["pr246_behind_by"]), (6, 23))
        self.assertEqual(local["manifest_only_product"], "offline-notes-canary")
        self.assertIs(local["manifest_is_execution_receipt"], False)
        self.assertTrue(local["pr245_five_reviewed_code_blobs_match_current_pr165"])
        self.assertTrue(local["pr246_superseded"])

    def test_pr161_pr171_and_store_upload_guards_remain_separate_from_product_e2e(self):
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

    def test_completion_queue_preserves_priority_and_asset_owner(self):
        products = [x["product"] for x in self.queue["priority"]]
        self.assertEqual(products, ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_run_ids"], RUN_IDS)
        self.assertEqual(self.queue["source_observation"]["pr165_ahead_by"], 571)
        self.assertEqual(self.queue["source_observation"]["pr165_behind_by"], 0)
        self.assertTrue(self.queue["asset_bytes_verification"]["focus"]["blob_sha_equal"])
        self.assertTrue(self.queue["asset_bytes_verification"]["file_integrity"]["blob_sha_equal"])
        self.assertEqual(self.queue["transport"]["current_pr_head_sha"], HEAD)
        self.assertEqual(self.queue["transport"]["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_run_ids"], [])
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)


if __name__ == "__main__":
    unittest.main()
