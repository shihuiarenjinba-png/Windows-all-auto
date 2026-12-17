import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
KEY = "latest_execution_reconciliation_20261201_1640"
OLD_KEY = "latest_execution_reconciliation_20261201_1605"
HEAD = "d80f13df97311476fa711581799f52a9802c32cc"
PARENT = "a8be60528415861de0085bb10b0abc940ef70a3c"
POST_APPEND_HEAD = "bf3a69b1105ea9583af162b6dd758ee9ac582ffc"
RUN_IDS = {46599808690, 46599808915, 46599808658}


class CurrentLiveProductReconciliation1640Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((OPS / "active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1640.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / "completion_rush_queue_20261201_1640.json").read_text(encoding="utf-8"))
        cls.old_overlay = json.loads((OPS / "active_e2e_handoff_overlay_20261201_1605.json").read_text(encoding="utf-8"))

    def test_append_only_current_pointer_and_historical_snapshot(self):
        # This is a historical 16:40 snapshot test. Later append-only snapshots
        # may legitimately become the global current pointer; do not pin that
        # pointer to this historical key.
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

        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1640"], KEY)
        self.assertEqual(self.ledger["current_execution_reconciliation_key_20261201_1640"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1605"], OLD_KEY)
        self.assertEqual(self.ledger["current_execution_reconciliation_key_20261201_1605"], OLD_KEY)
        old = self.ledger[OLD_KEY]
        if isinstance(old, str):
            old = json.loads(old)
        self.assertEqual(old, self.old_overlay)
        current = self.ledger[KEY]
        if isinstance(current, str):
            current = json.loads(current)
        self.assertEqual(current, self.overlay)
        self.assertEqual(self.ledger["current_execution_reconciliation_20261201_1640"], self.overlay)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)
        self.assertEqual(self.overlay["current_e2e_status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.ledger["post_append_commit_ci_status_20261201_1640"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.ledger["post_append_commit_ci_run_ids_20261201_1640"], [46601457129, 46601457169, 46601457216])
        self.assertEqual(self.ledger["post_append_commit_ci_head_sha_20261201_1640"], POST_APPEND_HEAD)
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_run_ids"], [])
        detail = self.ledger["post_append_commit_ci_detail_20261201_1640"]
        self.assertEqual(detail["head_sha"], POST_APPEND_HEAD)
        self.assertEqual(detail["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(detail["run_ids"], [46601457129, 46601457169, 46601457216])
        self.assertTrue(all(run["conclusion"] == "success" and run["head_sha"] == POST_APPEND_HEAD for run in detail["runs"]))
        self.assertEqual(detail["runs"][2]["test_count"], 897)
        self.assertEqual(detail["runs"][2]["skipped"], 3)
        self.assertEqual(detail["supplemental_push_run"]["conclusion"], "success")
        self.assertIs(detail["product_e2e_pass"], False)
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"], HEAD)

    def test_pr165_exact_head_ci_passes_without_promoting_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual(pr["ahead_by"], 545)
        self.assertEqual(pr["behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual({x["run_id"] for x in pr["exact_head_ci"]}, RUN_IDS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertEqual(run["conclusion"], "success")
            if "jobs" in run:
                self.assertTrue(all(job["exact_head_checkout"] is True for job in run["jobs"]))
            else:
                self.assertIs(run["exact_head_checkout"], True)
        self.assertEqual(pr["supplemental_push_ci"]["head_sha"], HEAD)
        self.assertEqual(pr["supplemental_push_ci"]["conclusion"], "success")
        self.assertEqual(pr["supplemental_push_ci"]["test_count"], 889)
        self.assertEqual(pr["supplemental_push_ci"]["skipped"], 3)
        self.assertIs(pr["product_source_paths_changed"], False)
        self.assertIs(pr["product_code_paths_changed"], False)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_pull_receipt"], False)
        self.assertIs(pr["local_checker_receipt"], False)
        self.assertIs(pr["local_gui_install_receipt"], False)

    def test_focus_current_source_identity_and_version_remain_held(self):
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

    def test_file_integrity_source_lineage_identity_and_version_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["formal_source_pr"], 115)
        self.assertEqual(product["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(product["candidate_source_pr"], 160)
        self.assertEqual(product["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["source_lineage_review_status"], "PR95_PR115_DIVERGED__2_AHEAD_2_BEHIND__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(product["current_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertEqual(product["candidate_source_identity_readback_status"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_product_msix"], False)
        self.assertEqual(product["source_preflight"]["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertIs(product["source_preflight"]["product_msix_created"], False)
        self.assertEqual(product["store_assets_owner"], "00")
        self.assertIs(product["store_asset_bytes_modified_by_36"], False)

    def test_transport_gates_are_implemented_but_local_upload_is_not(self):
        transport = self.overlay["transport_contract"]
        self.assertIs(transport["no_secret_identity_intake_implemented"], True)
        self.assertIs(transport["no_secret_identity_intake_executed"], False)
        self.assertIs(transport["local_identity_intake_uploads_to_github"], False)
        self.assertIs(transport["github_artifact_archive_digest_verification_implemented"], True)
        self.assertIs(transport["local_pull_creates_create_only_artifact_custody_receipt"], True)
        self.assertIs(transport["local_checker_requires_matching_custody_receipt"], True)
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        ingress = self.overlay["local_artifact_ingress_assessment"]
        self.assertIs(ingress["approved_private_artifact_ingress_destination_identified"], False)
        self.assertEqual(ingress["decision"], "HOLD_UNTIL_APPROVED_PRIVATE_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")

    def test_pr161_and_pr171_exact_heads_do_not_promote_store_e2e(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(pr161["exact_head_ci_status"], "SUCCESS")
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["exact_head_ci_run_id"], 44437197470)
        self.assertEqual(pr171["exact_head_ci_status"], "SUCCESS")
        self.assertEqual(pr171["eligible_fresh_unsold_products"], 0)
        self.assertIs(pr171["dry_run_done"], 0)
        self.assertIs(pr171["draft_saved"], 0)
        self.assertIs(pr171["live_attempt_started"], False)
        self.assertEqual(pr171["windows_automator_pin_sha"], "d3b8ed4ae7762a69d3fe2a90b64aa86ee938259b")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["unknown"], 0)
        self.assertEqual(store["error"], 0)
        self.assertIs(store["live_attempt_started"], False)
        self.assertIs(store["store_submission_allowed"], False)
        self.assertIs(store["certification_allowed"], False)
        self.assertIs(store["publish_allowed"], False)

    def test_local_code_sync_and_protected_repository_guards_remain_closed(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(sync["user_pc_receipt"], False)
        safety = self.overlay["safety"]
        for field in (
            "store_submission_allowed", "certification_allowed", "publish_allowed",
            "partner_center_write_performed", "store_write_performed", "merge_performed",
            "main_write_performed", "release_write_performed", "force_push_performed",
            "app_product_code_changed", "game_product_code_changed", "godot_repo_touched",
            "gdk_repo_touched", "store_png_bytes_modified_by_36", "secrets_read"
        ):
            self.assertIs(safety[field], False)

    def test_completion_queue_preserves_existing_product_order_and_delivery_holds(self):
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual([x["product"] for x in self.queue["priority"]], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        for item in self.queue["priority"][:2]:
            self.assertEqual(item["hold_class"], "DELIVERY_HOLD")
            self.assertIs(item["functional_hold"], False)
            self.assertIs(item["product_frozen_for_package"], True)
            self.assertIs(item["real_msix"], False)
            self.assertIsNone(item["package_version"])
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)


if __name__ == "__main__":
    unittest.main()
