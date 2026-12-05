"""Current live Windows/E2E reconciliation for 2026-12-02 20:42 JST."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CurrentLiveProductReconciliation2042Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261202_2042.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "ops/completion_rush_queue_20261202_2042.json").read_text(encoding="utf-8"))

    def test_pr165_exact_head_and_ci_are_current_but_not_product_e2e(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(p["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p["head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])
        self.assertFalse(p["real_product_msix_received"])

    def test_pr255_exact_parent_and_exact_head_ci(self):
        p = self.overlay["pr255"]
        self.assertEqual(p["base_sha"], self.overlay["pr165"]["head_sha"])
        self.assertEqual(p["initial_head_sha"], "34beb8081683feb1341e571ca1854b38205ba905")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(len(p["exact_head_ci"]), 3)
        self.assertTrue(all(x["head_sha"] == p["initial_head_sha"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertFalse(p["product_e2e_pass"])

    def test_focus_identity_and_version_are_still_missing(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(p["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(p["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["authoritative_package_version"])
        self.assertFalse(p["historical_identity"]["reusable_for_current_source"])

    def test_file_integrity_identity_version_and_owner_freeze_are_still_missing(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["formal_pr"], 115)
        self.assertEqual(p["candidate_pr"], 160)
        self.assertEqual(p["qa_successor_pr"], 164)
        self.assertEqual(p["approved_identity_readbacks"], {"pr115": "404_NOT_FOUND", "pr160": "404_NOT_FOUND", "pr164": "404_NOT_FOUND"})
        self.assertFalse(p["owner_00_source_freeze_confirmed"])
        self.assertIsNone(p["authoritative_package_version"])

    def test_pr249_divergence_prevents_blind_merge(self):
        p = self.overlay["private_backlog"]
        self.assertEqual(p["compare_to_current_pr165"]["status"], "diverged")
        self.assertEqual(p["compare_to_current_pr165"]["ahead_by"], 22)
        self.assertEqual(p["compare_to_current_pr165"]["behind_by"], 16)
        self.assertFalse(p["pr249_blind_merge_allowed"])

    def test_no_private_destination_or_real_msix_means_no_remote_or_local_receipts(self):
        p = self.overlay["private_backlog"]
        for key in ("approved_private_destination", "remote_write_performed", "real_product_msix_received",
                    "private_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertFalse(self.overlay["safety"]["private_backlog_remote_write_performed"])

    def test_queue_keeps_only_existing_products_in_required_order(self):
        items = self.queue["priority"]
        self.assertEqual([x["product"] for x in items], ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        self.assertEqual([x["rank"] for x in items], [1, 2, 3, 4])
        self.assertTrue(all(x["product_frozen_for_package"] for x in items))
        self.assertFalse(self.queue["new_product_allowed"])
        self.assertFalse(self.queue["e2e_pass"])

    def test_canonical_ledger_historical_signal_pointer_is_preserved(self):
        c = self.overlay["canonical_ledger_parent"]
        self.assertFalse(c["mutation_performed"])
        self.assertTrue(c["active_product_is_historical_only"])
        self.assertEqual(c["historical_active_product"]["source_sha"], "c058cbf7fe38e02d929c67d047d717ff74bd522e")
        self.assertEqual(c["current_signal_sprint_projection"]["source_sha"], "1a349faa41663c417c40710140a4d50c79b62b78")

    def test_all_store_and_protected_repo_authority_stays_false(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][key], False)
            self.assertIs(self.queue["safety"][key], False)
        self.assertFalse(self.overlay["safety"]["twelve_repo_touched"])
        self.assertFalse(self.overlay["safety"]["twentyfour_repo_touched"])


if __name__ == "__main__":
    unittest.main()
