import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261204_0332.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261204_0332.json"


class CurrentLiveProductReconciliation202612040332(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_exact_heads_and_ci_are_recorded_without_e2e_promotion(self):
        self.assertEqual(self.overlay["pr165"]["head_sha"], "d8623bbf6264036857e949c24adb547331419398")
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr255"]["head_sha"], "b7b4acc232b875fa70a616be08809ad2a4e72837")
        self.assertEqual(len(self.overlay["pr255"]["runs"]), 3)
        self.assertTrue(all(r["conclusion"] == "success" and r["artifact_count"] == 0 for r in self.overlay["pr255"]["runs"]))
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertFalse(self.overlay["pr255"]["product_e2e_pass"])

    def test_package_gates_remain_fail_closed(self):
        for key in ("focus_session_desk", "file_integrity_ledger"):
            product = self.overlay[key]
            self.assertIsNone(product["authoritative_four_part_version"])
            self.assertFalse(product["real_msix"])
        self.assertFalse(self.overlay["pr255"]["approved_private_destination"])
        self.assertFalse(self.overlay["pr255"]["real_product_msix_received"])
        self.assertFalse(self.overlay["pr255"]["local_checker_receipt"])

    def test_store_and_write_safety_remain_false(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertFalse(self.overlay["store_upload_test"][key])
        for key in ("merge", "main_release_write", "force_push", "partner_center_write", "store_write"):
            self.assertFalse(self.overlay["safety"][key])

    def test_queue_keeps_existing_products_and_priority(self):
        self.assertEqual([p["product"] for p in self.queue["priority"]], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertFalse(self.queue["new_product_allowed"])
        self.assertFalse(self.queue["e2e_pass"])


if __name__ == "__main__":
    unittest.main()
