"""Append-only current APP lane and exact-head evidence reconciliation (2026-12-12)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261212_0436.json"


class CurrentLiveProductReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))

    def test_exact_head_ci_is_not_product_e2e(self):
        w = self.overlay["windows_all_auto"]
        self.assertEqual(w["pr165"]["head_sha"], "fb598afcfc1d44b55886a6790746ba37772f5ec4")
        self.assertEqual(w["pr165"]["exact_head_runs"], [48583210030, 48583209888, 48583209725])
        self.assertEqual(w["pr165"]["exact_head_run_conclusions"], ["SUCCESS"] * 3)
        self.assertEqual(w["pr165"]["artifact_custody_run_artifacts"], [])
        self.assertFalse(w["pr165"]["product_msix_observed"])
        self.assertEqual(w["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(w["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_focus_current_source_identity_and_version_hold(self):
        f = self.overlay["focus_session_desk"]
        self.assertEqual(f["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(f["candidate_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(f["historical_identity_reusable"])
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["real_msix"])
        self.assertEqual(f["preidentity_artifact_kind"], "EXE_QA_NOT_MSIX")
        self.assertFalse(f["asset_bytes_modified"])

    def test_file_integrity_source_and_identity_are_not_conflated(self):
        f = self.overlay["file_integrity_ledger"]
        self.assertEqual(f["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(f["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(f["candidate_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(f["formal_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["real_msix"])
        self.assertFalse(f["asset_bytes_modified"])

    def test_transport_and_store_gates_fail_closed(self):
        t = self.overlay["transport"]
        self.assertFalse(t["approved_private_destination"])
        self.assertFalse(t["verified_self_hosted_runner"])
        self.assertFalse(t["github_backlog_receipt"])
        self.assertFalse(t["local_pull_receipt"])
        self.assertFalse(t["local_checker_receipt"])
        self.assertFalse(t["local_gui_install_receipt"])
        s = self.overlay["store_upload_test"]
        self.assertEqual(s["eligible_fresh_unsold_products"], 0)
        self.assertFalse(s["store_submission_allowed"])
        self.assertFalse(s["certification_allowed"])
        self.assertFalse(s["publish_allowed"])
        self.assertFalse(self.overlay["safety"]["merge_performed"])
        self.assertFalse(self.overlay["safety"]["force_push_performed"])


if __name__ == "__main__":
    unittest.main()
