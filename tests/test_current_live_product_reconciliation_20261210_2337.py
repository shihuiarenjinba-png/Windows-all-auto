"""Append-only reconciliation for the 2026-12-10 exact-head recovery."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "ops" / "active_e2e_handoff.json"
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261210_2337.json"


class CurrentLiveProductReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_bytes = LEDGER.read_bytes()
        cls.ledger = json.loads(cls.ledger_bytes)
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))

    def test_canonical_ledger_remains_immutable_and_historical(self):
        # Compare the committed Git blob, not checkout bytes: Windows may
        # materialize LF as CRLF, which changes a locally recomputed blob SHA.
        blob = subprocess.run(
            ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        self.assertEqual(blob, "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_exact_head_ci_recovery_is_not_product_e2e(self):
        w = self.overlay["windows_all_auto"]
        self.assertEqual(w["pr165"]["head_sha"], "804fec9e02531f69ae0282926e2fee057854a5a0")
        self.assertEqual(w["pr165"]["exact_head_runs"], [48548280187, 48548280277, 48548280196])
        self.assertEqual(w["pr165"]["exact_head_run_conclusions"], ["SUCCESS"] * 3)
        self.assertEqual(w["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(w["pr161"]["exact_head_ci"], "SUCCESS")
        self.assertEqual(w["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(w["pr171"]["exact_head_ci"], "SUCCESS")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_focus_identity_version_and_msix_gates_remain_closed(self):
        f = self.overlay["focus_session_desk"]
        self.assertEqual(f["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(f["candidate_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(f["historical_identity_reusable"])
        self.assertIsNone(f["authoritative_four_part_version"])
        self.assertFalse(f["real_msix"])
        self.assertIn("PRE_IDENTITY_ARTIFACT_IS_EXE_NOT_MSIX", f["blockers"])
        self.assertFalse(f["asset_bytes_modified"])

    def test_private_backlog_and_local_receipts_are_not_claimed(self):
        t = self.overlay["transport"]
        self.assertEqual(t["status"], "FAIL_CLOSED")
        self.assertFalse(t["approved_private_destination"])
        self.assertFalse(t["verified_self_hosted_runner"])
        self.assertFalse(t["github_backlog_receipt"])
        self.assertFalse(t["local_pull_receipt"])
        self.assertFalse(t["local_checker_receipt"])
        self.assertFalse(t["local_gui_install_receipt"])

    def test_store_writes_and_merge_remain_prohibited(self):
        s = self.overlay["store_upload_test"]
        safety = self.overlay["safety"]
        self.assertEqual(s["eligible_fresh_unsold_products"], 0)
        self.assertFalse(s["store_submission_allowed"])
        self.assertFalse(s["certification_allowed"])
        self.assertFalse(s["publish_allowed"])
        self.assertFalse(safety["merge_performed"])
        self.assertFalse(safety["force_push_performed"])
        self.assertFalse(safety["partner_center_write_performed"])


if __name__ == "__main__":
    unittest.main()
