import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
KEY = "latest_execution_reconciliation_20261201_1731"
SUPPLEMENTAL = "supplemental_current_head_20261201_1758"
HEAD = "a31ab2f35c686309cd242875e8fac966cbc8e336"
PARENT = "87addd20aab44364f9ed34b7711d656b4fcb7ebb"
PR245_HEAD = "bdca3fbe28dfe8468cd0d5f00920b1545094849b"
RUN_IDS = {46611367633, 46611367638, 46611367639}


class CurrentLiveHeadSupplementalReconciliation1758Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1731.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1758.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / "completion_rush_queue_20261201_1758.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_preserved_and_supplemental_overlay_is_explicit(self):
        latest_key = self.ledger["latest_execution_reconciliation_key"]
        current_key = self.ledger["current_execution_reconciliation_key"]
        self.assertEqual(latest_key, current_key)
        self.assertIn(latest_key, self.ledger)
        current = self.ledger[KEY]
        if isinstance(current, str):
            current = json.loads(current)
        self.assertEqual(current, self.previous)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1731"], KEY)
        self.assertEqual(self.ledger["current_execution_reconciliation_key_20261201_1731"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261201_1731"], self.previous)
        self.assertEqual(self.ledger["current_execution_reconciliation_20261201_1731"], self.previous)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], "5f518e3b1af3497d7455e111b552bb7474f6825b")
        self.assertEqual(self.overlay["canonical_ledger_parent"]["commit_sha"], HEAD)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["bytes"], 3398275)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["update_mode"], "SUPPLEMENTAL_OVERLAY_ONLY__CANONICAL_LEDGER_UNCHANGED")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["supplemental_observation_key"], SUPPLEMENTAL)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)

    def test_pr165_live_head_and_all_three_exact_head_ci_failures_are_recorded_truthfully(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 548)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "FAIL_HISTORICAL_SNAPSHOT_POINTER_ASSERTION")
        self.assertEqual({x["run_id"] for x in pr["exact_head_ci"]}, RUN_IDS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
        self.assertTrue(all(x["exact_head_checkout"] for x in pr["exact_head_ci"][:2]))
        self.assertEqual(pr["exact_head_ci"][0]["failed_test"], "test_append_only_current_pointer_and_historical_snapshot")
        self.assertEqual(pr["exact_head_ci"][0]["failure_line"], 24)
        self.assertEqual(pr["exact_head_ci"][2]["test_count"], 904)
        self.assertEqual(pr["exact_head_ci"][2]["skipped"], 3)
        self.assertTrue(all(x["conclusion"] == "failure" for x in pr["exact_head_ci"][2]["jobs"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in pr["exact_head_ci"]))
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_pull_receipt"], False)
        self.assertIs(pr["local_checker_receipt"], False)
        self.assertIs(pr["local_gui_install_receipt"], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_historical_1640_snapshot_assertion_is_forward_compatible(self):
        historical = self.ledger["latest_execution_reconciliation_key_20261201_1640"]
        self.assertEqual(historical, "latest_execution_reconciliation_20261201_1640")
        source = (ROOT / "tests" / "test_current_live_product_reconciliation_20261201_1640.py").read_text(encoding="utf-8")
        self.assertNotIn('self.assertEqual(self.ledger["latest_execution_reconciliation_key"], KEY)', source)
        self.assertIn('self.assertEqual(latest_key, current_key)', source)
        self.assertIn('self.assertIn(latest_key, self.ledger)', source)

    def test_pr245_drift_is_current_and_five_reviewed_code_blobs_already_match(self):
        restack = self.overlay["pr245_restacks"]
        self.assertEqual(restack["head_sha"], PR245_HEAD)
        self.assertEqual(restack["status"], "DIVERGED_FROM_CURRENT_PR165")
        self.assertEqual(restack["ahead_by"], 18)
        self.assertEqual(restack["behind_by"], 26)
        self.assertEqual(restack["merge_base_sha"], "9efb377407103dc3083d5d7e3f0bc2cf44d1e6eb")
        expected = {
            "all_auto/local_app_identity_intake.py": "3afcfe94314f3ab91220c12af727692b213d842b",
            "all_auto/bridge_poll.py": "08d8f3111208537ee1468ea80c2f855389f31e26",
            "scripts/github_artifact_custody.py": "e3db15b90a1833ec828855f7acb13caa71a33b00",
            "scripts/local_checker_queue.py": "0d983a315098c2d71d1d9547ab84126f7818c60e",
            "scripts/local_handoff_pull.py": "6b260fc12c3afc55954f79018262e3a52dcbfbb2",
        }
        actual = {item["path"]: item["sha"] for item in restack["identical_reviewed_code_blobs"]}
        self.assertEqual(actual, expected)
        self.assertIn("NO_BLIND_MERGE_OR_RESTACK", restack["decision"])

    def test_focus_pr163_is_preidentity_exe_gui_qa_only(self):
        focus = self.overlay["products"]["focus_session_desk"]
        candidate = focus["source_successor_candidate"]
        self.assertEqual(candidate["pr_number"], 163)
        self.assertEqual(candidate["head_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(candidate["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(candidate["request_scope"], "PRE_IDENTITY_WINDOWS_EXE_QA_ONLY")
        self.assertEqual(candidate["official_identity_status"], "NOT_COLLECTED")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["msix_status"], "NOT_BUILT")
        self.assertEqual(candidate["artifact"]["artifact_id"], 15465671604)
        self.assertEqual(candidate["artifact"]["artifact_sha256"], "dadafceabd06ae4d5b551e2e9a398f4da0428f8d6a26498c2b84870a37cccee7")
        self.assertEqual(candidate["artifact"]["native_gui_result"], "PASS")
        self.assertIs(candidate["artifact"]["msix_present"], False)
        self.assertIs(focus["real_msix"], False)
        self.assertIs(focus["product_e2e_pass"], False)
        self.assertEqual(focus["store_assets_owner"], "00")
        self.assertIs(focus["store_asset_bytes_modified_by_36"], False)

    def test_file_integrity_source_lineage_identity_and_version_remain_held(self):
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

    def test_pr161_and_pr171_exact_branch_sha_runs_are_not_store_e2e(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(pr161["exact_head_ci_head_sha"], pr161["head_sha"])
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(pr171["exact_head_ci_head_sha"], pr171["head_sha"])
        self.assertEqual(pr171["merge_ref_run_id"], 44437197470)
        self.assertIs(pr171["merge_ref_exact_head"], False)
        self.assertEqual(pr171["eligible_fresh_unsold_products"], 0)
        self.assertIs(pr171["live_attempt_started"], False)

    def test_transport_local_sync_and_store_gates_remain_fail_closed(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["no_secret_identity_intake_implemented"], True)
        self.assertIs(transport["no_secret_identity_intake_executed"], False)
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertIs(transport["local_pull_creates_create_only_artifact_custody_receipt"], True)
        self.assertIs(transport["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        self.assertEqual(self.overlay["local_code_sync"]["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(self.overlay["local_code_sync"]["user_pc_receipt"], False)
        self.assertEqual(self.overlay["local_artifact_ingress_assessment"]["decision"], "HOLD_UNTIL_APPROVED_PRIVATE_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["unknown"], 0)
        self.assertEqual(store["error"], 0)
        self.assertIs(store["live_attempt_started"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(store[field], False)
            self.assertIs(self.overlay["safety"][field], False)

    def test_completion_queue_preserves_existing_product_order_and_holds(self):
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual([x["product"] for x in self.queue["priority"]], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"], "FAIL_HISTORICAL_SNAPSHOT_POINTER_ASSERTION")
        self.assertEqual(self.queue["source_observation"]["pr245_behind_by"], 26)
        for item in self.queue["priority"][:2]:
            self.assertEqual(item["hold_class"], "DELIVERY_HOLD")
            self.assertIs(item["functional_hold"], False)
            self.assertIs(item["product_frozen_for_package"], True)
            self.assertIsNone(item["package_version"])
            self.assertIs(item["real_msix"], False)
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)


if __name__ == "__main__":
    unittest.main()
