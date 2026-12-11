import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_1934"
KEY = f"latest_execution_reconciliation_{STAMP}"
HEAD = "dea6f5b5610c6988f68cd6bb2fedfdafe58cdad4"
PARENT = "c6f2248b1188ba1025f376f2e29afdd45ef94da8"
RUN_IDS = [46621065796, 46621065941, 46621065829]


class CurrentLiveProductReconciliation1934Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1844.json").read_text(encoding="utf-8"))

    def test_append_only_latest_pointer_and_historical_1844_snapshot(self):
        # The canonical ledger is deliberately preserved. The latest 19:34
        # observation is carried by its timestamped overlay and queue.
        raw = (OPS / "active_e2e_handoff.json").read_bytes()
        # Windows checkout may expand LF to CRLF; normalize before Git blob hashing.
        normalized = raw.replace(b"\r\n", b"\n")
        git_blob_sha = hashlib.sha1(b"blob " + str(len(normalized)).encode("ascii") + b"\0" + normalized).hexdigest()
        self.assertEqual(git_blob_sha, "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261201_1844"], self.previous)
        self.assertEqual(self.ledger["current_execution_reconciliation_20261201_1844"], self.previous)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], git_blob_sha)
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)

    def test_1844_historical_test_is_forward_compatible(self):
        source = (ROOT / "tests" / "test_current_live_product_reconciliation_20261201_1844.py").read_text(encoding="utf-8")
        self.assertNotIn('self.assertEqual(self.ledger["latest_execution_reconciliation_key"], KEY)', source)
        self.assertIn('latest_key = self.ledger["latest_execution_reconciliation_key"]', source)
        self.assertIn('self.assertEqual(self.ledger["current_execution_reconciliation_key"], latest_key)', source)

    def test_pr165_exact_head_ci_is_green_but_product_e2e_is_hold(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 558)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertTrue(run["exact_head_checkout"])
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["artifact_count"], 0)
        offline = pr["exact_head_ci"][2]
        self.assertEqual(offline["jobs"][0]["test_count"], 916)
        self.assertEqual(offline["jobs"][1]["test_count"], 916)
        self.assertEqual(offline["jobs"][0]["skipped"], 3)
        self.assertEqual(offline["jobs"][1]["skipped"], 0)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_pull_receipt"], False)
        self.assertIs(pr["local_checker_receipt"], False)
        self.assertIs(pr["local_gui_install_receipt"], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_pr246_is_superseded_and_no_unique_hunk_is_ported(self):
        pr = self.overlay["pr246_superseded"]
        self.assertEqual(pr["head_sha"], "70e6c69292ee9c13ae25703e6748d501f438fb67")
        self.assertEqual(pr["compare_to_current_pr165"]["ahead_by"], 6)
        self.assertEqual(pr["compare_to_current_pr165"]["behind_by"], 10)
        self.assertFalse(pr["unique_behavior_to_port"])
        self.assertIn("NO_PORT", pr["decision"])
        self.assertEqual([x["conclusion"] for x in pr["exact_head_ci"]], ["success", "success", "success"])
        self.assertTrue(all(x["head_sha"] == pr["head_sha"] for x in pr["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in pr["exact_head_ci"]))
        custody = (ROOT / ".github" / "workflows" / "e2e-artifact-custody.yml").read_text(encoding="utf-8")
        self.assertIn("active_e2e_handoff_overlay_20261201_1934.json", custody)
        self.assertNotIn("active_e2e_handoff_overlay_20261201_1758.json", custody)

    def test_focus_identity_is_not_reused_and_pr163_is_preidentity_only(self):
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
        self.assertEqual(candidate["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(candidate["export_marker_status"], "404_NOT_FOUND")
        self.assertEqual(candidate["official_identity_status"], "NOT_COLLECTED")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["msix_status"], "NOT_BUILT")
        self.assertEqual(candidate["artifact"]["artifact_id"], 15465671604)
        self.assertIs(candidate["artifact"]["msix_present"], False)
        self.assertEqual(focus["hold_class"], "DELIVERY_HOLD")
        self.assertIs(focus["product_frozen_for_package"], True)
        self.assertIs(focus["real_msix"], False)

    def test_file_integrity_pr164_is_qa_only_and_source_freeze_stays_with_00(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        qa = product["qa_successor_exact_head_ci"]
        self.assertEqual(product["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(product["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(product["qa_successor_head_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertEqual(product["qa_successor_request_id"], "app-file-integrity-ledger-c9b0705b44ec")
        self.assertEqual(product["qa_successor_compare_to_pr160"], {"status":"ahead","ahead_by":3,"behind_by":0})
        self.assertEqual(len(qa), 4)
        self.assertTrue(all(x["head_sha"] == product["qa_successor_head_sha"] and x["conclusion"] == "success" for x in qa))
        self.assertEqual(product["qa_successor_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(product["qa_successor_package_version"])
        self.assertIs(product["qa_successor_product_msix_created"], False)
        self.assertIs(product["qa_successor_product_runtime_changed"], False)
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_product_msix"], False)

    def test_no_authoritative_version_is_inferred_or_guessed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_FOUR_PART_VERSION_FOUND_IN_REVIEWED_GITHUB_EVIDENCE")
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertEqual(version["file_qa_successor_source_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__CONNECTED_BROWSER_CONTEXT_UNAVAILABLE")
        self.assertEqual(version["decision"], "KEEP_FOCUS_AND_FILE_DELIVERY_HOLD")

    def test_transport_contract_fails_closed_at_private_ingress(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["no_secret_identity_intake_implemented"], True)
        self.assertIs(transport["no_secret_identity_intake_executed"], False)
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertIs(transport["github_artifact_archive_digest_verification_implemented"], True)
        self.assertIs(transport["local_pull_creates_create_only_artifact_custody_receipt"], True)
        self.assertIs(transport["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["product_e2e_pass"], False)

    def test_local_code_sync_receipt_is_absent_and_branch_drift_is_recorded(self):
        local = self.overlay["local_code_sync"]
        self.assertEqual(local["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertEqual(local["pr242_head_sha"], "4599ac4d8b47291e342a5e24fa42b3fce43d246e")
        self.assertEqual((local["ahead_by"], local["behind_by"]), (5, 97))
        self.assertEqual(local["manifest_only_product"], "offline-notes-canary")
        self.assertIs(local["manifest_is_execution_receipt"], False)
        self.assertIs(local["focus_file_targets_in_manifest"], False)
        self.assertIs(local["user_pc_receipt"], False)
        self.assertEqual(local["pr245_compare_to_current_pr165"], "DIVERGED__18_AHEAD_36_BEHIND")
        self.assertTrue(local["pr245_five_reviewed_code_blobs_match_current_pr165"])
        self.assertTrue(local["pr246_superseded"])

    def test_pr161_pr171_exact_heads_and_store_upload_gate(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_status"], "SUCCESS_EXACT_COMMIT_SHA")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_status"], "SUCCESS_EXACT_BRANCH_SHA")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["unknown"], 0)
        self.assertEqual(store["error"], 0)
        self.assertIs(store["live_attempt_started"], False)

    def test_post_append_commit_exact_head_ci_resolution_is_green(self):
        resolution = self.overlay["post_append_commit_ci_resolution"]
        self.assertEqual(resolution["head_sha"], "ac5201476ca769046f2ae1bed140f9f473458169")
        self.assertEqual(resolution["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(resolution["run_ids"], [46630209097, 46630208754, 46630208738])
        self.assertEqual(len(resolution["runs"]), 3)
        for run in resolution["runs"]:
            self.assertEqual(run["head_sha"], resolution["head_sha"])
            self.assertIs(run["exact_head_checkout"], True)
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["artifact_count"], 0)
        offline = resolution["runs"][2]
        self.assertEqual(offline["jobs"][0]["test_count"], 927)
        self.assertEqual(offline["jobs"][1]["test_count"], 927)
        self.assertEqual(offline["jobs"][0]["skipped"], 3)
        self.assertEqual(offline["jobs"][1]["skipped"], 0)
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["source_observation"]["post_append_commit_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)

    def test_completion_queue_and_safety_flags_remain_fail_closed(self):
        products = [x["product"] for x in self.queue["priority"]]
        self.assertEqual(products, ["Focus Session Desk","File Integrity Ledger","Prism Route 3D","Signal Sprint"])
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_run_ids"], RUN_IDS)
        for field in ("store_submission_allowed","certification_allowed","publish_allowed"):
            self.assertIs(self.queue[field], False)
            self.assertIs(self.overlay["safety"][field], False)
        self.assertIs(self.overlay["safety"]["partner_center_write_performed"], False)
        self.assertIs(self.overlay["safety"]["store_write_performed"], False)
        self.assertIs(self.overlay["safety"]["merge_performed"], False)
        self.assertIs(self.overlay["safety"]["force_push_performed"], False)
        self.assertIs(self.overlay["safety"]["godot_repo_touched"], False)
        self.assertIs(self.overlay["safety"]["gdk_repo_touched"], False)


if __name__ == "__main__":
    unittest.main()
