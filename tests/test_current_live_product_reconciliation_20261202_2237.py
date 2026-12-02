import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OVERLAY = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261202_2237.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261202_2237.json").read_text(encoding="utf-8"))


class CurrentLiveProductReconciliation2237Tests(unittest.TestCase):
    def test_current_pr165_head_and_exact_ci_remain_infrastructure_only(self):
        p = OVERLAY["pr165"]
        self.assertEqual(p["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(x["conclusion"] == "success" and x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(p["local_checker_receipt"])

    def test_pr255_current_successor_is_exactly_stacked_and_zero_artifact(self):
        p = OVERLAY["pr255"]
        self.assertEqual(p["head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        self.assertEqual(p["base_sha"], OVERLAY["pr165"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["ahead_of_parent"], 4)
        self.assertEqual(p["behind_parent"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual({x["run_id"] for x in p["exact_head_ci"]}, {46884513757, 46884513770, 46884514130})
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" and x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])

    def test_pr161_and_pr171_pins_are_unchanged(self):
        self.assertEqual(OVERLAY["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(OVERLAY["pr161"]["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(OVERLAY["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(OVERLAY["pr171"]["branch_ref_compare"], "IDENTICAL")

    def test_focus_current_source_identity_and_version_are_missing(self):
        p = OVERLAY["products"]["focus_session_desk"]
        r = p["current_source_readback"]
        self.assertEqual(r["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(r["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(r["approved_identity_file_readback"], "404_NOT_FOUND")
        self.assertFalse(r["manifest_package_version_field_present"])
        self.assertFalse(r["historical_identity_reusable_for_current_source"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["real_msix"])

    def test_file_integrity_identity_version_and_owner_freeze_remain_holds(self):
        p = OVERLAY["products"]["file_integrity_ledger"]
        r = p["current_source_readback"]
        self.assertEqual(r["formal_pr"], 115)
        self.assertEqual(r["candidate_pr"], 160)
        self.assertEqual(r["qa_successor_pr"], 164)
        self.assertFalse(r["qa_successor_is_source_freeze"])
        self.assertEqual(r["approved_identity_readbacks"], {"pr115": "404_NOT_FOUND", "pr160": "404_NOT_FOUND", "pr164": "404_NOT_FOUND"})
        self.assertFalse(r["manifest_package_version_field_present"])
        self.assertFalse(r["owner_00_source_freeze_confirmed"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["real_msix"])

    def test_factory_preflight_is_request_and_png_only_not_product_msix(self):
        p = OVERLAY["factory_preflight"]
        self.assertEqual(p["run_id"], 46878210243)
        self.assertEqual(p["focus_and_file_request_binding"], "PASS")
        self.assertEqual(p["focus_and_file_png_validation"], "PASS")
        self.assertEqual(p["focus_and_file_approved_identity"], "MISSING")
        self.assertEqual(p["focus_and_file_version"], "UNAVAILABLE")
        self.assertEqual(p["msix_in_artifact"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertFalse(p["real_product_msix"])

    def test_partner_center_diagnosis_is_not_misreported_as_run(self):
        p = OVERLAY["local_operator_diagnostic"]
        self.assertEqual(p["requested_read_only_command"], "partner_center_cdp diagnose")
        self.assertEqual(p["execution_status"], "NOT_RUN")
        self.assertEqual(p["browser_context_probe"], "FAILED_ORIGINATING_BROWSER_CONTEXT_REQUIRED")
        self.assertFalse(p["partner_center_readback_performed"])
        self.assertEqual(p["login_page_observed"], "NOT_OBSERVED")
        self.assertEqual(OVERLAY["authoritative_version_discovery"]["version_guessed"], False)

    def test_private_backlog_contract_exists_but_real_delivery_inputs_do_not(self):
        p = OVERLAY["private_backlog"]
        self.assertEqual(p["implementation_pr"], 255)
        self.assertEqual(p["implementation_head_sha"], OVERLAY["pr255"]["head_sha"])
        self.assertEqual(p["ingress_and_pull_contract"], "PRESENT_IN_DRAFT")
        for key in ("destination_environment_configured", "approved_private_destination", "verified_self_hosted_runner",
                    "remote_write_performed", "real_product_msix_received", "private_backlog_receipt",
                    "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_requires_local_windows_operator"])

    def test_completion_queue_preserves_existing_product_order_and_no_new_product(self):
        self.assertEqual([x["product"] for x in QUEUE["priority"]], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertFalse(QUEUE["new_product_allowed"])
        self.assertFalse(QUEUE["e2e_pass"])
        self.assertEqual(QUEUE["transport_next"]["successor_head_sha"], OVERLAY["pr255"]["head_sha"])
        self.assertEqual(QUEUE["transport_next"]["ahead_of_parent"], 4)

    def test_local_code_sync_does_not_claim_focus_or_file_receipts(self):
        p = OVERLAY["local_code_sync"]
        self.assertEqual(p["manifest_targets"], ["offline-notes-canary"])
        self.assertFalse(p["focus_file_targets_present"])
        self.assertFalse(p["user_pc_receipt"])

    def test_all_store_and_protected_repository_gates_remain_false(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(OVERLAY["safety"][key], False)
            self.assertIs(QUEUE["safety"][key], False)
        self.assertFalse(OVERLAY["safety"]["partner_center_write_performed"])
        self.assertFalse(OVERLAY["safety"]["twelve_repo_touched"])
        self.assertFalse(OVERLAY["safety"]["twentyfour_repo_touched"])
        self.assertFalse(OVERLAY["safety"]["png_generation_or_modification"])
        self.assertFalse(OVERLAY["safety"]["private_backlog_remote_write_performed"])
        self.assertFalse(QUEUE["safety"]["merge_allowed"])
        self.assertFalse(QUEUE["safety"]["force_push_allowed"])


if __name__ == "__main__":
    unittest.main()
