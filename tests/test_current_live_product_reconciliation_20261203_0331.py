"""Current live Windows/E2E ref and delivery reconciliation for 2026-12-03 03:31 JST."""
import json
import subprocess
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261203_0331.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261203_0331.json"
CANONICAL = ROOT / "ops" / "active_e2e_handoff.json"


class CurrentLiveProductReconciliation0331Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_is_immutable_historical_and_still_hold(self):
        blob = subprocess.run(
            ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
        self.assertEqual(blob, "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        ledger = json.loads(CANONICAL.read_text(encoding="utf-8"))
        self.assertEqual(ledger["updated_at_utc"], "2026-12-01T09:48:38.966Z")
        self.assertEqual(ledger["e2e_status"], "HOLD")
        self.assertIs(ledger["e2e_pass"], False)
        self.assertIs(ledger["store_submission_allowed"], False)
        self.assertIs(ledger["certification_allowed"], False)
        self.assertIs(ledger["publish_allowed"], False)
        self.assertTrue(self.overlay["canonical_ledger_reconciliation"]["active_product_is_historical_only"])
        self.assertIs(self.overlay["canonical_ledger_reconciliation"]["mutation_performed"], False)

    def test_pr165_exact_head_ci_is_repository_only_and_zero_artifacts(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])
        self.assertFalse(p["real_product_msix_received"])

    def test_pr161_and_pr171_exact_heads_are_offline_only(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p161["exact_head_ci"]["run_id"], 42712757936)
        self.assertEqual(p161["exact_head_ci"]["conclusion"], "success")
        self.assertEqual(p161["exact_head_ci"]["scope"], "Offline QA only")
        self.assertEqual(p161["exact_head_ci"]["artifact_count"], 0)
        self.assertFalse(p161["product_e2e_pass"])

        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p171["exact_head_ci"]["run_id"], 44437197470)
        self.assertEqual(p171["exact_head_ci"]["conclusion"], "success")
        self.assertEqual(p171["exact_head_ci"]["scope"], "Offline QA only")
        self.assertEqual(p171["exact_head_ci"]["artifact_count"], 0)
        self.assertEqual(p171["store_batch"], {"total": 2, "dry_run_done": 0, "draft_saved": 0, "hold": 2, "unknown": 0, "error": 0})
        self.assertEqual(p171["fresh_unsold_store_test_eligible_products"], 0)
        self.assertFalse(p171["live_started"])

    def test_pr255_current_head_is_not_confused_with_historical_0232_ci(self):
        p = self.overlay["pr255"]
        self.assertEqual(p["head_sha"], "679aca08254227e08f1e063abfc83826d5e519cb")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["compare_to_pr165"], {"status": "ahead", "ahead_by": 9, "behind_by": 0})
        self.assertEqual(p["current_head_ci_status"], "PUSH_OFFLINE_QA_SUCCESS__PR_CUSTODY_AND_TRANSPORT_NOT_OBSERVED")
        self.assertEqual(len(p["current_head_workflow_runs"]), 1)
        self.assertEqual(p["current_head_workflow_runs"][0]["run_id"], 46934112274)
        self.assertEqual(p["current_head_workflow_runs"][0]["event"], "push")
        self.assertEqual(p["current_head_workflow_runs"][0]["conclusion"], "success")
        self.assertEqual(p["current_head_workflow_runs"][0]["artifact_count"], 0)
        self.assertEqual(p["current_head_pull_request_workflow_runs"], [])
        self.assertEqual(p["current_head_combined_status"], [])
        old = p["historical_0232_snapshot"]
        self.assertEqual(old["head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        self.assertEqual(old["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(x["head_sha"] == old["head_sha"] and x["conclusion"] == "success" for x in old["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in old["exact_head_ci"]))
        self.assertFalse(old["product_e2e_pass"])
        self.assertTrue(self.overlay["private_backlog"]["implementation_code_present_on_pr258_base"])
        for path in self.overlay["private_backlog"]["code_paths_present"]:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_factory_intake_did_not_transfer_a_product_package(self):
        p = self.overlay["factory_msix_intake_scheduled_run"]
        self.assertEqual(p["run_id"], 46934290498)
        self.assertEqual(p["head_sha"], "6820408da4e15f2c2b0956734f7ea5d7f5699aa7")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["conclusion"], "success")
        self.assertEqual(p["offline_tests"], 151)
        self.assertFalse(p["cross_repository_access_ready"])
        self.assertEqual(p["required_secret_name"], "FACTORY_READ_TOKEN")
        self.assertFalse(p["required_secret_present"])
        self.assertFalse(p["secret_value_read"])
        self.assertEqual(p["transfer_verified_factory_msix_step"], "SKIPPED")
        self.assertEqual(p["local_windows_republish_step"], "SKIPPED")
        self.assertEqual(p["artifact_id_checkpoint_step"], "SKIPPED")
        self.assertEqual(p["artifact_count"], 0)
        self.assertFalse(p["real_product_msix_transferred"])

    def test_pr258_and_pr259_successor_refs_have_exact_ci_but_no_product_e2e(self):
        for key, sha in (
            ("pr258", "7d41240c96eb6d182ad5ccbee7788eabc1a7cb3a"),
            ("pr259", "07f8303d96dbc51c93cd3110f2524d90bbe80b3a"),
        ):
            p = self.overlay[key]
            self.assertEqual(p["head_sha"], sha)
            self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
            self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
            self.assertEqual(len(p["exact_head_ci"]), 3)
            self.assertTrue(all(x["head_sha"] == sha and x["conclusion"] == "success" for x in p["exact_head_ci"]))
            self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
            self.assertFalse(p["product_e2e_pass"])

    def test_focus_remains_delivery_hold_without_current_identity_or_version(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_pr"], 163)
        self.assertEqual(p["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(p["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["manifest_package_version_field_present"])
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])
        self.assertEqual(p["store_assets"]["status"], "PRESENT_AND_BLOB_VERIFIED")
        self.assertEqual(p["store_assets"]["blobs"]["StoreLogo_png"], "8017427aabf0e30168a88353588dc2ffdc2cba6d")
        self.assertEqual(p["store_assets"]["blobs"]["Square150_png"], "c6060306f202b662831039b95b1352689da023c7")
        self.assertEqual(p["store_assets"]["blobs"]["Square44_png"], "466a795ea01e34a28ac1db9aa7dcf3308464dbd0")
        self.assertEqual(p["market_fit_score"], 47)
        self.assertEqual(p["sale_threshold"], 80)
        self.assertFalse(p["sale_ready"])

    def test_file_integrity_requires_owner_00_freeze_and_exact_identity_version(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["formal_pr"], 115)
        self.assertEqual(p["candidate_pr"], 160)
        self.assertEqual(p["qa_successor_pr"], 164)
        self.assertEqual(p["approved_identity_readbacks"], {"pr115": "404_NOT_FOUND", "pr160": "404_NOT_FOUND", "pr164": "404_NOT_FOUND"})
        self.assertFalse(p["qa_successor_is_source_freeze"])
        self.assertFalse(p["owner_00_source_freeze_confirmed"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["real_msix"])
        freeze = p["source_freeze_decision"]
        self.assertEqual(freeze["source_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertEqual(freeze["request_id"], "app-file-integrity-ledger-c9b0705b44ec")
        self.assertFalse(freeze["owner_attestation_received"])

    def test_partner_center_context_is_unavailable_not_a_login_failure(self):
        p = self.overlay["partner_center_readonly_diagnostic"]
        self.assertEqual(p["execution_status"], "NOT_RUN_NO_LOCAL_WINDOWS_SHELL_OR_CDP_SESSION")
        self.assertEqual(p["connected_browser_probe"], "FAILED_ORIGINATING_BROWSER_CONTEXT_REQUIRED")
        self.assertFalse(p["partner_center_tab_readback_performed"])
        self.assertFalse(p["authoritative_four_part_version_verified"])
        self.assertFalse(p["microsoft_login_page_observed"])
        self.assertFalse(p["login_prompt_issued"])
        self.assertFalse(self.overlay["authoritative_version_discovery"]["version_inferred"])
        self.assertFalse(self.overlay["authoritative_version_discovery"]["version_guessed"])

    def test_transport_is_present_as_contract_only_and_fails_closed(self):
        p = self.overlay["private_backlog"]
        self.assertEqual(self.queue["transport"]["implementation_current_head_ci_status"], "PUSH_OFFLINE_QA_SUCCESS__PR_CUSTODY_AND_TRANSPORT_NOT_OBSERVED")
        self.assertEqual(self.queue["transport"]["current_head_push_qa_run_id"], 46934112274)
        self.assertFalse(p["destination_environment_configured"])
        self.assertFalse(p["approved_private_destination"])
        self.assertFalse(p["verified_self_hosted_runner"])
        self.assertFalse(p["remote_write_performed"])
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(p["private_backlog_receipt"])
        self.assertFalse(p["local_pull_receipt"])
        self.assertFalse(p["local_checker_receipt"])
        self.assertFalse(p["local_gui_install_receipt"])
        self.assertFalse(p["apply_attempted"])
        self.assertFalse(self.overlay["first_unconnected_interval"]["false_pass_prohibited"] is False)
        self.assertFalse(self.overlay["e2e_pass"])

    def test_local_sync_and_store_promotion_remain_held(self):
        local = self.overlay["local_code_sync"]
        self.assertEqual(local["implementation_pr"], 242)
        self.assertEqual(local["manifest_targets"], ["offline-notes-canary"])
        self.assertFalse(local["focus_file_targets_present"])
        self.assertFalse(local["user_pc_receipt"])
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual(store["total"], 2)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertEqual(store["draft_saved"], 0)
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["unknown"], 0)
        self.assertEqual(store["error"], 0)
        self.assertFalse(store["live_started"])

    def test_queue_order_and_all_authority_guards_remain_closed(self):
        self.assertEqual([x["product"] for x in self.queue["priority"]], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual([x["rank"] for x in self.queue["priority"]], [1, 2, 3, 4])
        # Only the two APP lanes are frozen for package delivery; Prism and Signal
        # remain carry-forward/functional-QA holds and intentionally omit this key.
        self.assertTrue(all(x["product_frozen_for_package"] for x in self.queue["priority"][:2]))
        self.assertEqual([x["state"] for x in self.queue["priority"][2:]], ["CARRY_FORWARD_NOT_REVALIDATED", "CARRY_FORWARD_NOT_REVALIDATED"])
        self.assertIs(self.queue["policy"]["new_product_generation_allowed"], False)
        self.assertIs(self.queue["policy"]["store_submission_allowed"], False)
        self.assertIs(self.queue["policy"]["certification_allowed"], False)
        self.assertIs(self.queue["policy"]["publish_allowed"], False)
        self.assertIs(self.queue["policy"]["merge_allowed"], False)
        self.assertIs(self.queue["policy"]["force_push_allowed"], False)
        self.assertIs(self.queue["e2e_pass"], False)
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_performed", "force_push_performed"):
            self.assertIs(self.queue["safety"][key], False)


if __name__ == "__main__":
    unittest.main()
