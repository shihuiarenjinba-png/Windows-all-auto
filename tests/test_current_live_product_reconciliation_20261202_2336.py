import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OVERLAY = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261202_2336.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261202_2336.json").read_text(encoding="utf-8"))


class CurrentLiveProductReconciliation2336Tests(unittest.TestCase):
    def test_pr165_exact_head_ci_and_canonical_ledger_hold(self):
        p = OVERLAY["pr165"]
        self.assertEqual(p["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(x["conclusion"] == "success" and x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])
        self.assertFalse(p["real_product_msix_received"])
        c = OVERLAY["reconciles_against"]
        self.assertEqual(c["canonical_ledger_blob_sha"], "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(c["canonical_ledger_e2e_status"], "HOLD")
        self.assertFalse(c["canonical_ledger_e2e_pass"])

    def test_pr161_and_pr171_exact_branch_pins_are_unchanged(self):
        self.assertEqual(OVERLAY["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(OVERLAY["pr161"]["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(OVERLAY["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(OVERLAY["pr171"]["branch_ref_compare"], "IDENTICAL")
        self.assertFalse(OVERLAY["pr171"]["live_started"])

    def test_pr255_real_backlog_contract_is_stacked_and_exact_head_green(self):
        p = OVERLAY["pr255"]
        self.assertEqual(p["head_sha"], "8753a5e5406c23c9bcf0ef3ff7d6784e4c571b60")
        self.assertEqual(p["base_sha"], OVERLAY["pr165"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["live_compare"], {"ahead_by": 4, "behind_by": 0, "total_commits": 4})
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" and x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])

    def test_pr256_current_reconciliation_is_exact_and_green_but_not_product_e2e(self):
        p = OVERLAY["pr256"]
        self.assertEqual(p["head_sha"], "f62c52019fc0e44e7a954822ca3703e3ad656d58")
        self.assertEqual(p["base_sha"], OVERLAY["pr255"]["head_sha"])
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["live_compare"], {"ahead_by": 1, "behind_by": 0, "total_commits": 1})
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" and x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])

    def test_focus_exact_source_identity_and_version_are_still_missing(self):
        p = OVERLAY["products"]["focus_session_desk"]
        self.assertEqual(p["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        r = p["current_source_readback"]
        self.assertEqual(r["approved_identity_file_readback"], "404_NOT_FOUND")
        self.assertFalse(r["package_version_field_present"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])
        self.assertFalse(p["real_msix"])

    def test_file_integrity_qa_successor_is_not_a_source_freeze(self):
        p = OVERLAY["products"]["file_integrity_ledger"]
        self.assertEqual(p["qa_successor_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertFalse(p["qa_successor_is_source_freeze"])
        self.assertFalse(p["owner_00_source_freeze_confirmed"])
        self.assertEqual(set(p["current_source_readbacks"]["approved_identity_readbacks"].values()), {"404_NOT_FOUND"})
        self.assertFalse(p["current_source_readbacks"]["package_version_field_present"])
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["real_msix"])

    def test_factory_preflight_pass_is_not_identity_version_or_product_package_pass(self):
        p = OVERLAY["factory_preflight"]
        self.assertEqual(p["run_id"], 46878210243)
        self.assertEqual(p["focus_and_file_request_binding"], "PASS")
        self.assertEqual(p["focus_and_file_png_validation"], "PASS")
        self.assertEqual(p["focus_and_file_approved_identity"], "MISSING")
        self.assertEqual(p["focus_and_file_version"], "UNAVAILABLE")
        self.assertEqual(p["hold_class"], "DELIVERY_HOLD")
        self.assertFalse(p["product_msix_created"])
        q = p["qa_fixture"]
        self.assertEqual(q["artifact_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertTrue(q["identity_fixture_only"])
        self.assertTrue(q["version_fixture_only"])
        self.assertFalse(q["usable_as_product_package"])

    def test_private_backlog_requires_real_package_private_target_and_local_operator(self):
        p = OVERLAY["private_backlog"]
        self.assertEqual(p["implementation_pr"], 255)
        self.assertEqual(p["ingress_and_pull_contract"], "PRESENT_IN_DRAFT")
        for key in ("approved_private_destination", "verified_self_hosted_runner", "real_product_msix_received",
                    "remote_write_performed", "private_backlog_receipt", "local_pull_receipt",
                    "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_requires_local_windows_operator"])

    def test_factory_intake_empty_token_is_historical_observation_not_current_secret_claim(self):
        p = OVERLAY["factory_intake"]
        self.assertEqual(p["latest_observed_run_id"], 46570735438)
        self.assertEqual(p["factory_read_token_observation"], "EMPTY")
        self.assertEqual(p["transfer_step"], "SKIPPED")
        self.assertIn("does not establish that no later scheduled run exists", p["note"])

    def test_local_code_sync_manifest_has_no_focus_or_file_workstation_receipt(self):
        p = OVERLAY["local_code_sync"]
        self.assertEqual(p["manifest_targets"], ["offline-notes-canary"])
        self.assertFalse(p["focus_file_targets_present"])
        self.assertFalse(p["user_pc_receipt"])

    def test_queue_keeps_existing_product_order_and_all_store_gates_false(self):
        self.assertEqual([x["product"] for x in QUEUE["priority"]],
                         ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertFalse(QUEUE["new_product_allowed"])
        self.assertFalse(QUEUE["e2e_pass"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "merge_allowed", "force_push_allowed", "protected_repositories_12_24_touched"):
            self.assertIs(QUEUE["safety"][key], False)


    def test_0032_successor_is_append_only_and_keeps_all_delivery_gates_held(self):
        overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261203_0032.json").read_text(encoding="utf-8"))
        queue = json.loads((ROOT / "ops/completion_rush_queue_20261203_0032.json").read_text(encoding="utf-8"))
        self.assertEqual(overlay["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261203_0032")
        self.assertEqual(overlay["previous_overlay"]["head_sha"], "e34591a2ac31a995fa70ff37ec46276cb1fddffa")
        self.assertEqual(overlay["pr257"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(overlay["status"], "HOLD")
        self.assertFalse(overlay["e2e_pass"])
        self.assertFalse(queue["e2e_pass"])
        self.assertFalse(queue["safety"]["store_submission_allowed"])
        self.assertFalse(queue["safety"]["certification_allowed"])
        self.assertFalse(queue["safety"]["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
