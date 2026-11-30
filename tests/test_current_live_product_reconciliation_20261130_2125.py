"""Current PR165, PR237, APP delivery and GitHub package-ingress reconciliation."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_LEDGER_BLOB = "2c8a9863b927f534694e28601903c6ea87cfb253"
EXPECTED_LEDGER_BYTES = 2592872
PR165_HEAD = "c49f406cc6d837045432d9c8eeeaf9e6ffb92c29"
PR237_OBSERVED_HEAD = "3cbc87f4ad51106dfa14969b0c873d61af031cbe"


class CurrentLiveProductReconciliation2125Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE
        ).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261130_2125.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "ops/completion_rush_queue_20261130_2125.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_preserved_and_historical_hold_remains(self):
        digest = hashlib.sha1(b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw).hexdigest()
        self.assertEqual(len(self.raw), EXPECTED_LEDGER_BYTES)
        self.assertEqual(digest, EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261130_1332")
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        ledger = self.overlay["canonical_ledger_reconciliation"]
        self.assertEqual(ledger["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(ledger["overlay_observation_key"], "latest_execution_reconciliation_20261130_2125")
        self.assertFalse(ledger["canonical_ledger_rewritten"])
        self.assertTrue(ledger["historical_entries_preserved"])

    def test_pr165_exact_head_ci_remains_green_without_product_e2e(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], PR165_HEAD)
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (432, 0))
        self.assertEqual(p["delta_from_latest_canonical_snapshot"], {"ahead_by": 4, "behind_by": 0, "product_source_paths_changed": False})
        self.assertEqual(p["product_code_to_current_head_commits"], 86)
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46356970725, 46356970733, 46356970710])
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_artifact_count"], 0)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for key in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])

    def test_pr237_current_head_exact_ci_and_cloud_receipts(self):
        p = self.overlay["pr237"]
        self.assertEqual(p["observed_head_before_snapshot_commit"], PR237_OBSERVED_HEAD)
        self.assertEqual(p["comparison_to_pr165"], {"status": "ahead", "ahead_by": 54, "behind_by": 0})
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46416652188, 46416652249, 46416652062])
        self.assertTrue(all(x["head_sha"] == PR237_OBSERVED_HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][2]["tests_per_os"], 817)
        self.assertEqual(p["exact_head_ci"][2]["windows_skipped"], 3)
        self.assertEqual(p["exact_head_artifact_count"], 1)
        self.assertEqual(p["product_package_artifact_count"], 0)
        artifact = p["cloud_scheduler_receipt_artifact"]
        self.assertEqual(artifact["artifact_id"], 15378086249)
        self.assertEqual(artifact["digest"], "sha256:a53c02ecfddb7abb5a6941e9defe92fdb8519a293de734930e230be397034c15")
        self.assertTrue(artifact["downloaded_sha256_verified"])
        scheduler = p["cloud_windows_scheduler"]
        self.assertEqual(scheduler["status"], "PASS")
        self.assertTrue(scheduler["task_scheduler_pass"] and scheduler["source_sync_pass"])
        self.assertEqual(scheduler["receipt_count"], 2)
        self.assertTrue(scheduler["replay_idempotent_reuse"])
        self.assertFalse(scheduler["local_code_sync_pass"] or scheduler["product_e2e_pass"])
        self.assertEqual(scheduler["source_sha_count"], 1)
        self.assertEqual(scheduler["product_slug"], "offline-notes-canary")
        self.assertEqual(scheduler["source_sha"], "b83702c8948991cc3bd31745db5df64afaf6010f")
        self.assertFalse(p["product_e2e"])

    def test_focus_and_file_integrity_still_lack_current_approved_identity_and_version(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["approved_identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["approved_identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["approved_identity"]["current_source_reuse_allowed"])
        freq = focus["current_source_request"]
        self.assertEqual(freq["request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(freq["artifact_id"], 15166202971)
        self.assertEqual(freq["artifact_digest"], "sha256:8f1862039297711a68bc33e8e25bea8cfc85f9926b269f0b2136bfa9986b503a")
        self.assertTrue(freq["artifact_sha256_verified"])
        self.assertEqual(freq["status"], "DRY_RUN")
        self.assertEqual(freq["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(freq["package_version"])
        self.assertEqual(freq["package_status"], "NOT_BUILT")
        self.assertEqual(freq["github_return_status"], "NOT_APPLIED")
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(focus["store_assets"]["bytes_modified_by_36"])
        self.assertEqual(focus["store_assets"]["msix_embedding"], "NOT_VERIFIED")

        lane = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(lane["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(lane["approved_identity"]["readback"], "404_NOT_FOUND")
        self.assertFalse(lane["approved_identity"]["current_source_reuse_allowed"])
        req = lane["current_source_request"]
        self.assertEqual(req["request_id"], "app-file-integrity-ledger-33d612be2774")
        self.assertEqual(req["artifact_id"], 14934034365)
        self.assertEqual(req["artifact_digest"], "sha256:697528b3b0769e3962eebfa0efcdcb026618cd378d97fc60c4f234017882527e")
        self.assertTrue(req["artifact_sha256_verified"])
        self.assertEqual(req["status"], "DRY_RUN")
        self.assertEqual(req["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(req["package_version"])
        self.assertEqual(req["package_status"], "NOT_BUILT")
        divergence = lane["pr95_pr115_divergence"]
        self.assertEqual((divergence["pr95_ahead_by"], divergence["pr115_ahead_by"]), (2, 2))
        self.assertEqual(len(divergence["changed_files_from_pr95_head"]), 8)
        self.assertFalse(divergence["integration_performed"])
        self.assertEqual(lane["store_assets"]["owner"], "00")
        self.assertFalse(lane["store_assets"]["bytes_modified_by_36"])

    def test_local_identity_intake_is_local_only_until_github_ingress_is_authorized(self):
        c = self.overlay["local_app_identity_intake_contract"]
        self.assertEqual(c["status"], "READY_TO_RUN_ON_WINDOWS_AFTER_OPERATOR_IDENTITY_FILE")
        self.assertTrue(c["windows_only"] and c["external_identity_file_outside_both_worktrees"])
        self.assertTrue(c["no_github_secret_required"])
        self.assertTrue(c["produces_local_handoff_only"])
        self.assertFalse(c["github_backlog_upload"])
        self.assertTrue(c["requires_separate_approved_artifact_ingress"])
        self.assertFalse(c["public_repo_upload_permitted"])
        self.assertTrue(c["factory_cli_pin"]["verified"])
        self.assertFalse(c["partner_center_write"] or c["identity_write"] or c["version_write"])

    def test_factory_backlog_bridge_is_blocked_by_exact_missing_secret(self):
        f = self.overlay["factory_artifact_intake"]
        self.assertEqual(f["workflow_path"], ".github/workflows/factory-msix-intake.yml")
        self.assertEqual(f["latest_scheduled_run_id"], 46343383445)
        self.assertEqual(f["conclusion"], "success")
        self.assertEqual(f["gate"], "FACTORY_READ_TOKEN")
        self.assertFalse(f["gate_ready"])
        self.assertIn("HOLD: configure secret FACTORY_READ_TOKEN", f["gate_log"])
        self.assertFalse(f["transfer_performed"])
        self.assertEqual(f["artifact_count"], 0)
        self.assertFalse(f["local_msix_upload_supported"])
        self.assertFalse(f["current_product_artifacts_available"])

    def test_public_package_target_is_not_authorized(self):
        p = self.overlay["package_ingress_safety"]
        self.assertEqual(p["connected_owner_repo_count"], 100)
        self.assertEqual(p["private_repo_count"], 0)
        self.assertEqual(p["windows_all_auto_visibility"], "public")
        self.assertEqual(p["ai_app_factory_visibility"], "public")
        self.assertFalse(p["private_package_target_found"])
        self.assertFalse(p["public_package_upload_authorized"])
        self.assertFalse(p["release_write_allowed"])
        self.assertEqual(p["local_msix_to_actions_artifact_channel"], "NOT_IMPLEMENTED")

    def test_local_code_sync_cloud_pass_is_not_user_pc_or_product_e2e(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "CLOUD_WINDOWS_TASK_SCHEDULER_PASS__USER_PC_NOT_VERIFIED")
        self.assertEqual(sync["cloud_windows_scheduler_run_id"], 46416652249)
        self.assertEqual(sync["cloud_scheduler_receipt_artifact_id"], 15378086249)
        self.assertEqual(sync["cloud_scheduler_receipt_count"], 2)
        self.assertTrue(sync["cloud_task_scheduler_pass"] and sync["cloud_source_sync_pass"])
        self.assertEqual(sync["cloud_product_scope"], ["offline-notes-canary"])
        self.assertFalse(sync["local_code_sync_pass"] or sync["cloud_ci_promoted_to_local_pass"])
        self.assertTrue(sync["external_repositories_fetched_or_modified"])
        self.assertEqual(sync["external_repositories_fetched"], ["shihuiarenjinba-png/AI-App-Factory"])
        self.assertEqual(sync["external_repositories_modified"], [])
        self.assertFalse(sync["protected_repositories_12_24_fetched_or_modified"])
        receipt = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(receipt["status"], "CLOUD_WINDOWS_RECEIPTS_VERIFIED__USER_PC_RECEIPT_NOT_OBSERVED")
        self.assertFalse(receipt["local_code_sync_pass"] or receipt["cloud_ci_promoted_to_local_pass"])

    def test_pr161_and_pr171_are_not_mislabeled_as_exact_head_ci(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["comparison_to_pr165"]["behind_by"], 435)
        self.assertFalse(p161["exact_head_checkout_marker_observed"])
        self.assertIn("pull/161/merge", p161["checkout_ref"])
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["comparison_to_pr165"], {"status":"diverged","ahead_by":75,"behind_by":435})
        self.assertFalse(p171["exact_head_checkout_marker_observed"])
        self.assertTrue(p171["store_upload_bridge_present"])
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertFalse(p171["dry_run_started"] or p171["live_started"])

    def test_transport_store_queue_and_safety_remain_fail_closed(self):
        t = self.overlay["transport_contract"]
        self.assertEqual(t["status"], "IMPLEMENTED_FAIL_CLOSED_FIXTURE_TESTED")
        self.assertEqual(t["github_backlog_ingress_status"], "HOLD_MISSING_FACTORY_READ_TOKEN_OR_APPROVED_PRIVATE_UPLOAD_TARGET")
        self.assertFalse(t["real_product_msix_received"])
        for key in ("github_backlog_receipt","physical_local_pull_receipt","product_windows_checker_receipt","local_gui_install_receipt","product_e2e_pass"):
            self.assertFalse(t[key])
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"] or store["live_started"])
        self.assertEqual((store["draft_saved"],store["hold"],store["unknown"],store["error"]),(0,2,0,0))
        self.assertEqual(self.overlay["status"],"HOLD")
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertEqual(self.queue["status"],"HOLD")
        self.assertFalse(self.queue["new_product_allowed"])
        self.assertEqual([x["product"] for x in self.queue["priority"]],["Focus Session Desk","File Integrity Ledger"])
        self.assertEqual(self.queue["source_observation"]["pr237_observed_head_sha"],PR237_OBSERVED_HEAD)
        for key in ("store_submission_allowed","certification_allowed","publish_allowed","merge_allowed","force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
            self.assertFalse(self.queue["safety"][key])
        for key in ("partner_center_write","identity_write","version_write","png_generation_or_modification","product_source_changed","repositories_12_24_touched","main_release_write_allowed","public_package_upload_allowed","private_artifact_target_available","local_msix_to_github_artifact_channel"):
            self.assertFalse(self.overlay["safety"][key])


if __name__ == "__main__":
    unittest.main()
