import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OVERLAY = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261203_0032.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261203_0032.json").read_text(encoding="utf-8"))
CANONICAL_RAW = (ROOT / "ops/active_e2e_handoff.json").read_bytes()
CANONICAL = json.loads(CANONICAL_RAW.decode("utf-8"))


class CurrentLiveProductReconciliation0032Tests(unittest.TestCase):
    def test_canonical_ledger_is_read_only_historical_and_still_hold(self):
        c = OVERLAY["reconciles_against"]
        self.assertEqual(c["canonical_ledger_blob_sha"], "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(CANONICAL["updated_at_utc"], c["canonical_ledger_updated_at_utc"])
        self.assertEqual(CANONICAL["e2e_status"], "HOLD")
        self.assertFalse(CANONICAL["e2e_pass"])
        self.assertEqual(c["canonical_ledger_e2e_status"], "HOLD")
        self.assertFalse(c["mutation_performed"])
        self.assertTrue(c["active_product_is_historical"])
        self.assertIsNone(c["current_active_product"])

    def test_pr165_direct_current_head_and_all_three_exact_ci_runs(self):
        p = OVERLAY["pr165"]
        self.assertEqual(p["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(
            x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" and x["artifact_count"] == 0
            for x in p["exact_head_ci"]
        ))
        self.assertFalse(p["product_e2e_pass"])
        self.assertFalse(p["real_product_msix_received"])

    def test_pr161_and_pr171_exact_branch_pins_remain_unchanged(self):
        p161 = OVERLAY["pr161"]
        p171 = OVERLAY["pr171"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p161["exact_head_ci_run_id"], 42712757936)
        self.assertEqual(p161["exact_head_ci_conclusion"], "success")
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p171["exact_head_ci_run_id"], 44437197470)
        self.assertEqual(p171["exact_head_ci_conclusion"], "success")
        self.assertFalse(p171["live_started"])

    def test_pr255_private_backlog_implementation_is_stacked_and_exact_head_green(self):
        p = OVERLAY["pr255"]
        self.assertEqual(p["head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        self.assertEqual(p["base_sha"], OVERLAY["pr165"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["live_compare"], {"ahead_by": 4, "behind_by": 0, "total_commits": 4})
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(
            x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" and x["artifact_count"] == 0
            for x in p["exact_head_ci"]
        ))
        self.assertIn("scripts/private_msix_backlog_ingress.py", p["implementation_scope"])
        self.assertIn("scripts/private_msix_backlog_pull.py", p["implementation_scope"])
        self.assertFalse(p["product_e2e_pass"])

    def test_pr256_and_pr257_are_exact_green_successors_not_product_e2e(self):
        p256 = OVERLAY["pr256"]
        p257 = OVERLAY["pr257"]
        self.assertEqual(p256["base_sha"], OVERLAY["pr255"]["head_sha"])
        self.assertEqual(p256["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p256["live_compare"], {"ahead_by": 1, "behind_by": 0, "total_commits": 1})
        self.assertEqual(p257["base_sha"], p256["head_sha"])
        self.assertEqual(p257["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p257["live_compare"], {"ahead_by": 7, "behind_by": 0, "total_commits": 7})
        for p in (p256, p257):
            self.assertTrue(all(
                x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" and x["artifact_count"] == 0
                for x in p["exact_head_ci"]
            ))
            self.assertFalse(p["product_e2e_pass"])
        self.assertEqual(p257["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p257["exact_head_ci"][-1]["tests_per_os"], 1113)

    def test_focus_identity_is_historical_only_and_current_version_is_absent(self):
        p = OVERLAY["products"]["focus_session_desk"]
        self.assertEqual(p["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(p["approved_identity_file_readback"], "404_NOT_FOUND")
        self.assertFalse(p["package_version_field_present"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])
        self.assertEqual(p["historical_identity"]["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["preidentity_exe_gui_evidence"]["msix_present"])

    def test_file_integrity_identity_and_version_are_missing_and_source_freeze_is_owned_by_00(self):
        p = OVERLAY["products"]["file_integrity_ledger"]
        self.assertEqual(p["source_lineage"]["pr95_pr115_status"], "DIVERGED")
        self.assertEqual(p["source_lineage"]["pr95_ahead_by"], 2)
        self.assertEqual(p["source_lineage"]["pr95_behind_by"], 2)
        self.assertEqual(set(p["approved_identity_readbacks"].values()), {"404_NOT_FOUND"})
        self.assertFalse(p["package_version_field_present"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertEqual(p["source_freeze_owner"], "00")
        self.assertFalse(p["source_freeze_confirmed"])
        self.assertTrue(p["pr160_pr164_main_py_blob_identical"])
        self.assertTrue(p["pr160_pr164_manifest_blob_identical"])
        self.assertFalse(p["real_msix"])

    def test_factory_preflight_pass_is_only_request_png_and_synthetic_qa_fixture(self):
        p = OVERLAY["factory_preflight"]
        self.assertEqual(p["head_sha"], "ee148084ade70fdd69d4ca005b3f976ad46b48ee")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["preflight_run_id"], 46878210243)
        self.assertEqual(p["preflight_conclusion"], "success")
        self.assertEqual(p["core_run_id"], 46878210322)
        self.assertEqual(p["request_binding"], "PASS")
        self.assertEqual(p["png_validation"], "PASS")
        self.assertEqual(p["approved_identity"], "MISSING")
        self.assertEqual(p["package_version"], "UNAVAILABLE")
        self.assertFalse(p["product_msix_created"])
        self.assertEqual(p["qa_fixture"]["artifact_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertEqual(p["qa_fixture"]["synthetic_version"], "1.0.0.0")
        self.assertFalse(p["qa_fixture"]["usable_as_product_package"])

    def test_private_backlog_code_is_fail_closed_but_no_destination_or_package_exists(self):
        p = OVERLAY["private_backlog"]
        self.assertEqual(p["implementation_pr"], 255)
        self.assertEqual(p["implementation_status"], "PRESENT_IN_DRAFT_FAIL_CLOSED_CONTRACT")
        self.assertEqual(p["destination_environment"], "WINDOWS_E2E_PRIVATE_BACKLOG_REPOSITORY")
        for key in (
            "destination_configured", "approved_private_destination", "verified_self_hosted_runner",
            "real_product_msix_received", "remote_write_performed", "private_backlog_receipt",
            "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt",
            "local_apply_attempted", "local_gh_cli_token_invoked", "github_actions_secret_read",
        ):
            self.assertFalse(p[key])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_requires_local_windows_operator"])
        self.assertFalse(p["product_e2e_pass"])

    def test_local_sync_and_originating_browser_context_are_unavailable(self):
        p = OVERLAY["local_code_sync"]
        self.assertEqual(p["manifest_targets"], ["offline-notes-canary"])
        self.assertFalse(p["focus_file_targets_present"])
        self.assertFalse(p["user_pc_receipt"])
        d = OVERLAY["local_operator_diagnostic"]
        self.assertEqual(d["originating_browser_context_status"], "UNAVAILABLE")
        self.assertFalse(d["partner_center_readback_performed"])
        self.assertFalse(d["local_windows_command_executor_available"])

    def test_store_upload_batch_remains_two_holds_and_no_live_write(self):
        p = OVERLAY["store_upload_test"]
        self.assertEqual(p["eligible_fresh_unsold_products"], 0)
        self.assertEqual(p["batch"], {
            "total": 2, "dry_run_done": 0, "draft_saved": 0, "hold": 2, "unknown": 0, "error": 0
        })
        self.assertFalse(p["dry_run_started"])
        self.assertFalse(p["live_started"])

    def test_prism_and_signal_sprint_are_carry_forward_only(self):
        prism = OVERLAY["products"]["prism_route_3d"]
        signal = OVERLAY["products"]["signal_sprint"]
        self.assertEqual(prism["physical_qa_sessions"], "0/6")
        self.assertFalse(prism["old_source_identity_reuse_allowed"])
        self.assertFalse(prism["repository_touched_this_run"])
        self.assertFalse(signal["real_windows_uia_pass"])
        self.assertFalse(signal["repository_touched_this_run"])

    def test_all_global_safety_and_hold_flags_remain_false_or_hold(self):
        self.assertEqual(OVERLAY["status"], "HOLD")
        self.assertFalse(OVERLAY["e2e_pass"])
        self.assertFalse(QUEUE["e2e_pass"])
        self.assertFalse(QUEUE["new_product_allowed"])
        for key in (
            "store_submission_allowed", "certification_allowed", "publish_allowed",
            "partner_center_write_performed", "identity_write_performed",
            "version_inference_performed", "store_write_performed", "merge_performed",
            "main_write_performed", "release_write_performed", "force_push_performed",
            "product_code_changed", "png_generation_or_modification",
            "private_backlog_remote_write_performed", "local_windows_command_executed",
            "secrets_read", "prism_repo_touched", "game_gdk_repo_touched",
            "godot_repo_touched", "protected_repositories_12_24_touched",
        ):
            self.assertIs(OVERLAY["safety"][key], False)
        for key in (
            "store_submission_allowed", "certification_allowed", "publish_allowed",
            "merge_allowed", "force_push_allowed", "main_release_write_allowed",
            "partner_center_write_performed", "identity_write_performed",
            "version_inference_performed", "product_code_changed",
            "png_generation_or_modification", "private_backlog_remote_write_performed",
            "local_windows_command_executed", "secrets_read",
            "prism_repo_touched", "game_gdk_repo_touched", "godot_repo_touched",
            "protected_repositories_12_24_touched",
        ):
            self.assertIs(QUEUE["safety"][key], False)
        self.assertEqual(QUEUE["current_execution_reconciliation_key"], OVERLAY["current_execution_reconciliation_key"])

    def test_0140_successor_snapshot_regressions_are_exercised_by_existing_path_filter(self):
        from test_current_live_product_reconciliation_20261203_0140 import (
            CurrentLiveProductReconciliation0140Tests,
        )
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(
            CurrentLiveProductReconciliation0140Tests
        )
        result = unittest.TestResult()
        suite.run(result)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.failures, [])
        self.assertEqual(result.testsRun, 9)


if __name__ == "__main__":
    unittest.main()
