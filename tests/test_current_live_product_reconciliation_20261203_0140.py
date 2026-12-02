import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY_PATH = ROOT / "ops/active_e2e_handoff_overlay_20261203_0140.json"
QUEUE_PATH = ROOT / "ops/completion_rush_queue_20261203_0140.json"
OVERLAY = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
QUEUE = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))


class CurrentLiveProductReconciliation0140Tests(unittest.TestCase):
    def test_snapshot_is_append_only_and_canonical_ledger_is_unchanged(self):
        self.assertEqual(
            OVERLAY["current_execution_reconciliation_key"],
            "latest_execution_reconciliation_20261203_0140",
        )
        self.assertEqual(
            OVERLAY["previous_overlay"]["path"],
            "ops/active_e2e_handoff_overlay_20261203_0032.json",
        )
        self.assertEqual(
            OVERLAY["previous_overlay"]["head_sha"],
            "7d41240c96eb6d182ad5ccbee7788eabc1a7cb3a",
        )
        expected = OVERLAY["reconciles_against"]["canonical_ledger_blob_sha"]
        actual = subprocess.check_output(
            ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
            cwd=ROOT,
            text=True,
        ).strip()
        self.assertEqual(actual, expected)
        self.assertFalse(OVERLAY["reconciles_against"]["mutation_performed"])

    def test_pr258_exact_head_ci_is_all_green_but_not_product_e2e(self):
        pr = OVERLAY["pr258"]
        self.assertEqual(pr["head_sha"], "7d41240c96eb6d182ad5ccbee7788eabc1a7cb3a")
        self.assertEqual(pr["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(pr["live_compare"], {"ahead_by": 8, "behind_by": 0, "total_commits": 8})
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(pr["exact_head_checkout_verified"])
        self.assertEqual(
            {r["run_id"] for r in pr["exact_head_ci"]},
            {46919931349, 46919931430, 46919931295},
        )
        self.assertTrue(all(r["head_sha"] == pr["head_sha"] and r["conclusion"] == "success" for r in pr["exact_head_ci"]))
        self.assertTrue(all(r["artifact_count"] == 0 for r in pr["exact_head_ci"]))
        offline = next(r for r in pr["exact_head_ci"] if r["run_id"] == 46919931295)
        self.assertEqual({j["tests"] for j in offline["jobs"]}, {1127})
        self.assertFalse(pr["product_e2e_pass"])

    def test_pr161_pr165_pr171_pins_are_preserved(self):
        self.assertEqual(OVERLAY["pr165"]["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(OVERLAY["pr165"]["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(OVERLAY["pr165"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertFalse(OVERLAY["pr165"]["product_e2e_pass"])
        self.assertEqual(OVERLAY["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(OVERLAY["pr161"]["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(OVERLAY["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(OVERLAY["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(OVERLAY["pr171"]["dry_run_started"])
        self.assertFalse(OVERLAY["pr171"]["live_started"])

    def test_focus_external_identity_contract_does_not_claim_identity_received(self):
        focus = OVERLAY["products"]["focus_session_desk"]
        intake = focus["external_identity_intake"]
        self.assertEqual(focus["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["approved_identity_file_readback"], "404_NOT_FOUND")
        self.assertFalse(focus["package_version_field_present"])
        self.assertFalse(focus["historical_identity"]["reusable_for_current_source"])
        self.assertEqual(intake["producer_consumer_pr"], 167)
        self.assertTrue(intake["required_operator_verified"])
        self.assertTrue(intake["external_file_must_remain_outside_worktree"])
        self.assertFalse(intake["github_secret_storage_allowed"])
        self.assertFalse(intake["real_identity_supplied"])
        self.assertFalse(intake["local_operator_execution_performed"])

    def test_file_integrity_pr164_candidate_is_not_frozen_without_owner_attestation(self):
        product = OVERLAY["products"]["file_integrity_ledger"]
        decision = product["source_freeze_decision"]
        self.assertEqual(decision["candidate_pr"], 164)
        self.assertEqual(decision["source_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertEqual(decision["request_id"], "app-file-integrity-ledger-c9b0705b44ec")
        self.assertEqual(decision["partner_center_registration_type_candidate"], "MSIX_OR_PWA_APP")
        self.assertFalse(decision["owner_attestation_received"])
        self.assertFalse(decision["source_freeze_confirmed"])
        self.assertEqual(decision["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(decision["authoritative_four_part_package_version"])
        self.assertEqual(product["approved_identity_readbacks"]["PR164"], "404_NOT_FOUND")
        self.assertIsNone(product["authoritative_package_version"])

    def test_pr169_preflight_is_successful_but_fixture_only(self):
        preflight = OVERLAY["factory_preflight"]
        self.assertEqual(preflight["pr"], 169)
        self.assertEqual(preflight["head_sha"], "ee148084ade70fdd69d4ca005b3f976ad46b48ee")
        self.assertEqual(preflight["preflight_conclusion"], "success")
        self.assertEqual(preflight["core_conclusion"], "success")
        self.assertEqual(preflight["focus_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(preflight["file_source_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertEqual(preflight["approved_identity"], "MISSING")
        self.assertEqual(preflight["package_version"], "UNAVAILABLE")
        self.assertFalse(preflight["product_msix_created"])
        self.assertFalse(preflight["qa_fixture"]["usable_as_product_package"])

    def test_real_msix_transport_and_local_receipts_remain_held(self):
        self.assertFalse(OVERLAY["private_backlog"]["destination_configured"])
        self.assertFalse(OVERLAY["private_backlog"]["approved_private_destination"])
        self.assertFalse(OVERLAY["private_backlog"]["verified_self_hosted_runner"])
        self.assertFalse(OVERLAY["private_backlog"]["real_product_msix_received"])
        self.assertFalse(OVERLAY["private_backlog"]["private_backlog_receipt"])
        self.assertFalse(OVERLAY["private_backlog"]["local_pull_receipt"])
        self.assertFalse(OVERLAY["private_backlog"]["local_checker_receipt"])
        self.assertFalse(OVERLAY["private_backlog"]["local_gui_install_receipt"])
        self.assertFalse(OVERLAY["local_code_sync"]["focus_file_targets_present"])
        self.assertFalse(OVERLAY["local_code_sync"]["user_pc_receipt"])

    def test_store_batch_remains_held_per_product(self):
        batch = OVERLAY["store_upload_test"]["batch"]
        self.assertEqual(OVERLAY["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(OVERLAY["store_upload_test"]["dry_run_started"])
        self.assertFalse(OVERLAY["store_upload_test"]["live_started"])
        self.assertEqual(batch, {"total": 2, "dry_run_done": 0, "draft_saved": 0, "hold": 2, "unknown": 0, "error": 0})

    def test_all_store_and_release_safety_flags_remain_false(self):
        self.assertEqual(OVERLAY["status"], "HOLD")
        self.assertFalse(OVERLAY["e2e_pass"])
        self.assertFalse(QUEUE["e2e_pass"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(OVERLAY[key], False)
            self.assertIs(QUEUE["safety"][key], False)
        for key in (
            "partner_center_write_performed",
            "identity_write_performed",
            "version_inference_performed",
            "store_write_performed",
            "merge_performed",
            "main_write_performed",
            "release_write_performed",
            "force_push_performed",
            "product_code_changed",
            "png_generation_or_modification",
            "private_backlog_remote_write_performed",
            "local_windows_command_executed",
            "secrets_read",
            "protected_repositories_12_24_touched",
        ):
            self.assertIs(OVERLAY["safety"][key], False)


if __name__ == "__main__":
    unittest.main()
