import json
import unittest
from pathlib import Path


class GovernanceReconciliation202612171840Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "ops" / "governance_reconciliation_20261217_1840.json"
        cls.record = json.loads(path.read_text(encoding="utf-8"))

    def test_current_pr165_exact_head_is_pinned_but_not_product_e2e(self):
        pr = self.record["pr165"]
        self.assertEqual(pr["observed_head"], "7f6cd9c447bcaf5570aada63a3e7147b29bfd73a")
        self.assertEqual(len(pr["exact_head_ci"]), 3)
        self.assertTrue(all(run["conclusion"] == "SUCCESS" for run in pr["exact_head_ci"]))
        self.assertTrue(all(run["artifact_count"] == 0 for run in pr["exact_head_ci"]))
        self.assertIn("No product MSIX", pr["interpretation"])

    def test_active_app_priority_is_separate_from_historical_game_lane(self):
        priority = self.record["active_priority"]
        self.assertEqual([item["product"] for item in priority], ["Focus Session Desk", "File Integrity Ledger"])
        self.assertEqual([item["rank"] for item in priority], [1, 2])
        self.assertTrue(all(item["lane"] == "APP" for item in priority))
        self.assertEqual(self.record["canonical_ledger"]["observed_active_product"], "Signal Sprint / GAME")
        self.assertEqual(self.record["canonical_ledger"]["mutation"], "NOT_MODIFIED")
        self.assertTrue(self.record["separate_lanes"]["signal_sprint"]["history_preserved"])

    def test_identity_and_version_gates_remain_fail_closed(self):
        focus, integrity = self.record["active_priority"]
        self.assertEqual(focus["identity"], "NOT_COLLECTED_FOR_CURRENT_SOURCE")
        self.assertIsNone(focus["authoritative_four_part_package_version"])
        self.assertFalse(focus["historical_identity_reusable"])
        self.assertEqual(integrity["current_source_identity"], "NOT_COLLECTED_OR_VERIFIED")
        self.assertIsNone(integrity["authoritative_four_part_package_version"])
        self.assertTrue(all(not item["real_msix"] for item in (focus, integrity)))

    def test_no_downstream_or_store_success_is_inferred(self):
        transport = self.record["transport"]
        self.assertTrue(all(value is False for value in transport.values()))
        store = self.record["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["store_submission_allowed"])
        self.assertFalse(store["certification_allowed"])
        self.assertFalse(store["publish_allowed"])

    def test_protected_actions_remain_disabled(self):
        safety = self.record["safety"]
        self.assertTrue(all(value is False for value in safety.values()))


if __name__ == "__main__":
    unittest.main()
