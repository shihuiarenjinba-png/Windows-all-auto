import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261207_1936"
KEY = "latest_execution_reconciliation_20261207_1936"
PR165_HEAD = "362148c51f38907543bfa3aa8053d50a93fa0c5d"


class CurrentLiveProductReconciliation1936Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_append_only_and_hold_are_pinned(self):
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_pr165_exact_head_ci_is_green_but_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], PR165_HEAD)
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], [47717719231, 47717719216, 47717719192])
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in pr["exact_head_ci"]))
        for key in ("real_product_msix_received", "github_backlog_receipt", "local_pull_receipt",
                    "local_checker_receipt", "local_gui_install_receipt", "local_windows_execution_receipt",
                    "signature_verified"):
            self.assertIs(pr[key], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_pr161_and_pr171_are_contract_only(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_run_id"], 42712757936)
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertIs(self.overlay["pr171"]["store_upload_dry_run_started"], False)

    def test_pr255_is_diverged_and_not_safe_to_port_wholesale(self):
        p = self.overlay["pr255_transport_candidate"]
        self.assertEqual(p["compare_to_current_pr165"]["status"], "diverged")
        self.assertEqual((p["compare_to_current_pr165"]["ahead_by"], p["compare_to_current_pr165"]["behind_by"]), (17, 11))
        self.assertEqual(p["compare_to_current_pr165"]["merge_base"], "d8623bbf6264036857e949c24adb547331419398")

    def test_product_blockers_are_not_promoted_or_reassigned(self):
        focus = self.overlay["products"]["focus_session_desk"]
        file = self.overlay["products"]["file_integrity_ledger"]
        self.assertIsNone(focus["authoritative_four_part_version"])
        self.assertEqual(focus["current_source_approved_identity"], "NOT_COLLECTED__APPROVED_IDENTITY_FILE_ABSENT")
        self.assertEqual(focus["assets_owner"], "00")
        self.assertEqual(file["source_request_freeze_owner"], "00")
        self.assertIsNone(file["authoritative_four_part_version"])
        self.assertEqual(file["assets_owner"], "00")
        self.assertEqual(focus["evidence_freshness"], "CARRIED_FORWARD_FROM_20261207_0840_NOT_REVALIDATED_THIS_RUN")
        self.assertEqual(file["evidence_freshness"], "CARRIED_FORWARD_FROM_20261207_0840_NOT_REVALIDATED_THIS_RUN")

    def test_transport_and_store_fail_closed(self):
        t = self.overlay["transport"]
        self.assertEqual(t["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertFalse(t["approved_private_destination"])
        self.assertFalse(t["verified_self_hosted_runner"])
        s = self.overlay["store_upload_test"]
        self.assertEqual((s["total"], s["dry_run_done"], s["draft_saved"], s["hold"], s["unknown"], s["error"]), (2, 0, 0, 2, 0, 0))
        self.assertFalse(s["store_submission_allowed"])
        self.assertFalse(s["certification_allowed"])
        self.assertFalse(s["publish_allowed"])
        self.assertFalse(self.overlay["safety"]["merge_performed"])
        self.assertFalse(self.overlay["safety"]["force_push_performed"])


if __name__ == "__main__":
    unittest.main()
