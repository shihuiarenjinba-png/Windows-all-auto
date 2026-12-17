"""Append-only 2026-12-17 17:31 exact-head reconciliation; CI is not product E2E."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261217_1731.json"


class CurrentLiveProductReconciliation202612171731Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(OVERLAY.read_text(encoding="utf-8"))

    def test_global_state_and_canonical_parent_remain_held_and_immutable(self):
        d = self.data
        self.assertEqual(d["status"], "HOLD")
        self.assertFalse(d["e2e_pass"])
        self.assertEqual(d["canonical_ledger_parent"]["blob_sha"],
                         "3234405170082cf88d0d5700c8d6cecb2c46cb48")

    def test_pr165_exact_current_head_has_three_successful_runs_but_zero_artifacts(self):
        p = self.data["windows_all_auto"]["pr165"]
        self.assertEqual(p["head_sha"], "1b6ab4392f939744402a3264223804074fff44e3")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]],
                         [49976773244, 49976773259, 49976773291])
        self.assertTrue(all(x["conclusion"] == "SUCCESS" for x in p["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))

    def test_pr161_and_pr171_are_not_product_e2e(self):
        d = self.data["windows_all_auto"]
        self.assertEqual(d["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(d["pr161"]["exact_head_run_id"], 42712757936)
        self.assertEqual(d["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(d["pr171"]["exact_head_run_id"], 44437197470)
        self.assertIn("not physical", d["pr161"]["scope"])
        self.assertIn("no fresh product", d["pr171"]["scope"])

    def test_focus_requires_current_source_identity_and_authoritative_version(self):
        f = self.data["focus_session_desk"]
        self.assertEqual(f["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(f["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(f["current_source_approved_identity"], "NOT_COLLECTED")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["historical_identity_reusable"])
        self.assertFalse(f["real_msix"])

    def test_file_integrity_waits_for_final_source_freeze_and_identity(self):
        f = self.data["file_integrity_ledger"]
        self.assertEqual(f["source_lineage"], "PR95_PR115_DIVERGED__NO_FINAL_SOURCE_FREEZE")
        self.assertEqual(f["current_source_identity"], "NOT_COLLECTED_OR_VERIFIED")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertEqual(f["asset_owner"], "00")
        self.assertFalse(f["asset_bytes_modified_by_36"])

    def test_transport_and_store_gates_remain_closed(self):
        t = self.data["transport"]
        for field in ("real_product_msix_received", "private_backlog_receipt",
                      "local_pull_receipt", "checker_receipt", "gui_install_receipt"):
            self.assertFalse(t[field], field)
        s = self.data["store_upload_test"]
        self.assertEqual(s["eligible_fresh_unsold_products"], 0)
        self.assertFalse(s["dry_run_started"])
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertFalse(s[field], field)

    def test_no_protected_or_live_side_effects(self):
        s = self.data["safety"]
        for field in ("partner_center_write_performed", "store_write_performed",
                      "merge_performed", "force_push_performed", "product_code_modified",
                      "png_bytes_modified_by_36", "protected_12_24_repositories_modified",
                      "version_inferred", "version_guessed"):
            self.assertFalse(s[field], field)


if __name__ == "__main__":
    unittest.main()
