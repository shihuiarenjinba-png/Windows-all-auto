import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_2036"
KEY = f"latest_execution_reconciliation_{STAMP}"
HEAD = "d0c03d18f1ec716ebc541a2b5fccc09a86f2aa08"
PARENT = "d618056b8c1d41bbeb7ee2d55970efff5f48ebaa"
RUN_IDS = [46635392941, 46635393136, 46635393482]


class CurrentLiveProductReconciliation2036Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_2002.json").read_text(encoding="utf-8"))
        cls.canonical_previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1844.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_preserved_and_supplemental_pointer_advances(self):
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
        self.assertEqual(self.previous["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_2002")
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261201_2002")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)

    def test_pr165_live_branch_head_and_exact_head_ci_are_directly_pinned(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual((pr["ahead_by"], pr["behind_by"]), (566, 0))
        self.assertEqual(pr["changed_files_count"], 168)
        self.assertIs(pr["product_source_paths_changed"], False)
        self.assertIs(pr["product_code_paths_changed"], False)
        self.assertEqual(pr["delta_from_previous_snapshot"]["previous_head_sha"], "b56af58e6c4114e1b069a3736beff1f252deb304")
        self.assertEqual((pr["delta_from_previous_snapshot"]["ahead_by"], pr["delta_from_previous_snapshot"]["behind_by"]), (3, 0))
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertTrue(run["exact_head_checkout"])
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["artifact_count"], 0)
        offline = pr["exact_head_ci"][2]
        self.assertEqual(offline["jobs"][0]["test_count"], 940)
        self.assertEqual(offline["jobs"][1]["test_count"], 940)
        self.assertEqual(offline["jobs"][0]["skipped"], 3)
        self.assertEqual(offline["jobs"][1]["skipped"], 0)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_pull_receipt"], False)
        self.assertIs(pr["local_checker_receipt"], False)
        self.assertIs(pr["local_gui_install_receipt"], False)
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertEqual(pr["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_real_msix_transport_regression_pass_is_not_product_e2e(self):
        transport = self.overlay["transport_contract"]
        proof = transport["fail_closed_transport_regression"]
        self.assertEqual(proof["run_id"], 46635393136)
        self.assertEqual(proof["job_id"], 142600431855)
        self.assertEqual(proof["head_sha"], HEAD)
        self.assertEqual(proof["test_file"], "tests/test_real_msix_transport_failclosed.py")
        self.assertEqual(proof["test_count"], 13)
        self.assertTrue(proof["exact_head_checkout"])
        self.assertEqual(proof["conclusion"], "success")
        self.assertIn("mock_only_preflight_never_e2e", proof["cases"])
        self.assertIn("no_backlog", proof["cases"])
        self.assertIn("no_local_receipt", proof["cases"])
        self.assertIn("no_version", proof["cases"])
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertIs(transport["product_e2e_pass"], False)

    def test_focus_pr163_is_only_pre_identity_exe_gui_evidence(self):
        focus = self.overlay["products"]["focus_session_desk"]
        identity = focus["identity"]
        candidate = focus["source_successor_candidate"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["current_request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(identity["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(identity["tracked_request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertEqual(identity["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(identity["current_source_reuse_allowed"])
        self.assertEqual(candidate["head_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(candidate["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(candidate["scope"], "PRE_IDENTITY_WINDOWS_EXE_QA_ONLY")
        self.assertEqual(candidate["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(candidate["official_identity_status"], "NOT_COLLECTED")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["msix_status"], "NOT_BUILT")
        self.assertEqual(candidate["artifact"]["artifact_id"], 15465671604)
        self.assertEqual(candidate["artifact"]["sha256"], "dadafceabd06ae4d5b551e2e9a398f4da0428f8d6a26498c2b84870a37cccee7")
        self.assertEqual(candidate["exe_sha256"], "fb489e572b246d98848c9f5be2a3fd79ba8d0a24041799c1420ccd7f0114806c")
        self.assertEqual(candidate["native_gui_status"], "PASS")
        self.assertIs(candidate["product_e2e_pass"], False)
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["market_fit"]["provisional_score"], 47)

    def test_file_integrity_source_lineage_and_qa_only_gate_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(product["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(product["qa_successor_pr"], 164)
        self.assertEqual(product["qa_successor_head_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertEqual(product["qa_successor_request_id"], "app-file-integrity-ledger-c9b0705b44ec")
        self.assertEqual(len(product["qa_successor_exact_head_ci"]), 4)
        self.assertTrue(all(x["head_sha"] == product["qa_successor_head_sha"] and x["conclusion"] == "success" for x in product["qa_successor_exact_head_ci"]))
        self.assertEqual(product["qa_successor_request_artifact_id"], 15467897845)
        self.assertEqual(product["qa_successor_gui_artifact_id"], 15468922965)
        self.assertEqual(product["qa_successor_exe_sha256"], "1e2eb707d3363f238aba3ea2d921bd924fc5f025d9320d72122f77fe5426c271")
        self.assertEqual(product["qa_successor_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(product["qa_successor_package_version"])
        self.assertIs(product["qa_successor_product_msix_created"], False)
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(product["qa_fixture_makeappx_status"], "PASS")
        self.assertIs(product["qa_fixture_only_not_product"], True)
        self.assertIs(product["product_makeappx_invoked"], False)
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_product_msix"], False)
        self.assertEqual(product["store_assets"]["owner"], "00")
        self.assertIs(product["store_assets"]["bytes_modified_by_36"], False)
        self.assertEqual(product["market_fit"]["provisional_score"], 60)

    def test_authoritative_version_and_current_source_identity_are_not_inferred(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_FOUR_PART_VERSION_FOUND_IN_REVIEWED_GITHUB_EVIDENCE")
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_BROWSER_CONTEXT_UNAVAILABLE")
        self.assertIs(version["browser_context_available"], False)
        self.assertEqual(version["decision"], "KEEP_FOCUS_AND_FILE_DELIVERY_HOLD")

    def test_private_ingress_is_the_first_unconnected_transport_segment(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["no_secret_identity_intake_implemented"], True)
        self.assertIs(transport["no_secret_identity_intake_executed"], False)
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertEqual(transport["first_unconnected_segment"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(transport["github_artifact_archive_digest_verification_implemented"], True)
        self.assertIs(transport["local_extracted_bytes_compared_to_archive"], True)
        self.assertIs(transport["local_pull_creates_create_only_artifact_custody_receipt"], True)
        self.assertIs(transport["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        self.assertIs(transport["signature_verified"], False)
        self.assertIs(transport["product_e2e_pass"], False)

    def test_local_code_sync_receipt_is_absent_and_stacked_branches_are_not_merged(self):
        local = self.overlay["local_code_sync"]
        self.assertEqual(local["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertEqual(local["pr242_head_sha"], "4599ac4d8b47291e342a5e24fa42b3fce43d246e")
        self.assertEqual((local["ahead_by"], local["behind_by"]), (5, 105))
        self.assertEqual(local["manifest_only_product"], "offline-notes-canary")
        self.assertIs(local["manifest_is_execution_receipt"], False)
        self.assertIs(local["focus_file_targets_in_manifest"], False)
        self.assertIs(local["user_pc_receipt"], False)
        self.assertIs(local["scheduler_receipt"], False)
        self.assertIs(local["idempotent_reuse_receipt"], False)
        self.assertEqual(local["pr245_compare_to_current_pr165"], "DIVERGED__18_AHEAD_44_BEHIND")
        self.assertEqual((local["pr245_ahead_by"], local["pr245_behind_by"]), (18, 44))
        self.assertTrue(local["pr245_five_reviewed_code_blobs_match_current_pr165"])
        self.assertEqual(local["pr246_compare_to_current_pr165"], "DIVERGED__6_AHEAD_18_BEHIND")
        self.assertTrue(local["pr246_superseded"])

    def test_pr161_and_pr171_exact_heads_are_separate_from_product_and_store_e2e(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["branch_compare_status"], "identical")
        self.assertEqual(pr161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(pr161["test_count_per_os"], 493)
        self.assertIs(pr161["product_e2e_pass"], False)
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["branch_compare_status"], "identical")
        self.assertEqual(pr171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(pr171["test_count_per_os"], 626)
        self.assertEqual(pr171["eligible_fresh_unsold_products"], 0)
        self.assertIs(pr171["product_e2e_pass"], False)

    def test_store_upload_batch_and_all_write_authorities_remain_held(self):
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["unknown"], 0)
        self.assertEqual(store["error"], 0)
        self.assertIs(store["live_attempt_started"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][field], False)
            self.assertIs(self.queue[field], False)
        self.assertIs(self.overlay["safety"]["partner_center_write_performed"], False)
        self.assertIs(self.overlay["safety"]["store_write_performed"], False)
        self.assertIs(self.overlay["safety"]["merge_performed"], False)
        self.assertIs(self.overlay["safety"]["force_push_performed"], False)

    def test_completion_queue_preserves_existing_priority_and_append_pending(self):
        products = [x["product"] for x in self.queue["priority"]]
        self.assertEqual(products, ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_run_ids"], RUN_IDS)
        self.assertEqual(self.queue["source_observation"]["pr165_ahead_by"], 566)
        self.assertEqual(self.queue["source_observation"]["pr165_behind_by"], 0)
        self.assertEqual(self.queue["transport"]["current_pr_head_sha"], HEAD)
        self.assertEqual(self.queue["transport"]["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_run_ids"], [])
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)


if __name__ == "__main__":
    unittest.main()
