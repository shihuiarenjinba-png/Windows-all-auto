from __future__ import annotations

import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "ops" / "active_e2e_handoff.json"
OVERLAY_PATH = ROOT / "ops" / "active_e2e_handoff_overlay_20261201_0820.json"
QUEUE_PATH = ROOT / "ops" / "completion_rush_queue_20261201_0820.json"

KEY = "latest_execution_reconciliation_20261201_0820"
OBSERVED_HEAD = "fd9fcac838b1b3ab9161d5453544dbf4d02aa32f"
SNAPSHOT_COMMIT = "4b2d5e72a3d9782a7a79e39ece2887ebb9d6f9af"
LEDGER_BLOB_SHA = "a907cf8fa7cd37a9ac3b324e77a30631d8652152"
PREVIOUS_LEDGER_BLOB_SHA = "84bf867bbcb6e2650b1bdba358a0b09b763b8ec1"
PR165_RUN_IDS = [46535771414, 46535771659, 46535772243]


def git_blob_sha(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()


class CurrentLiveProductReconciliation202612010820Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_bytes = LEDGER_PATH.read_bytes()
        cls.ledger = json.loads(cls.ledger_bytes)
        cls.overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        cls.observation = cls.ledger[KEY]
        cls.factory = cls.observation["factory_product_lane_reconciliation_20261201_0820"]
        cls.focus = cls.factory["focus_session_desk"]
        cls.integrity = cls.factory["file_integrity_ledger"]

    def test_current_pointer_and_append_only_ledger_reconciliation(self):
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], KEY)
        self.assertIn(KEY, self.ledger)
        self.assertEqual(self.observation["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertTrue(self.observation["canonical_ledger_reconciliation"]["append_only"])
        self.assertTrue(self.observation["canonical_ledger_reconciliation"]["historical_entries_preserved"])
        self.assertEqual(
            self.observation["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"],
            PREVIOUS_LEDGER_BLOB_SHA,
        )
        self.assertEqual(
            self.observation["canonical_ledger_reconciliation"]["snapshot_commit_parent_sha"],
            OBSERVED_HEAD,
        )

    def test_pr165_exact_head_ci_pass_is_not_product_e2e(self):
        pr165 = self.observation["pr165"]
        self.assertEqual(pr165["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr165["exact_head_ci_run_ids"], PR165_RUN_IDS)
        self.assertEqual(pr165["head_sha"], OBSERVED_HEAD)
        self.assertFalse(pr165["product_source_paths_changed_since_product_code_head"])
        self.assertFalse(pr165["real_msix"])
        self.assertEqual(pr165["product_e2e_status"], "HOLD")
        self.assertEqual(self.observation["status"], "HOLD")
        self.assertFalse(self.observation["e2e_pass"])

    def test_focus_source_pinned_export_is_dormant_and_fail_closed(self):
        export = self.observation["products"]["focus_session_desk"]["source_pinned_export_workflow"]
        self.assertEqual(export["pr"], 161)
        self.assertEqual(export["pinned_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(export["request_marker_status"], "404_NOT_FOUND")
        self.assertTrue(export["builder_rejects_tracked_identity"])
        self.assertIsNone(export["authoritative_version"])
        self.assertFalse(export["product_msix_created"])
        self.assertEqual(export["activation_status"], "DORMANT__MARKER_MISSING__STALE_TRACKED_IDENTITY__VERSION_NULL")
        self.assertEqual(self.focus["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(self.focus["current_source_identity_return_received"])

    def test_file_integrity_candidate_preflight_is_not_product_msix(self):
        candidate = self.observation["products"]["file_integrity_ledger"]["candidate_source"]
        preflight = self.observation["products"]["file_integrity_ledger"]["source_preflight"]
        self.assertEqual(candidate["pr"], 160)
        self.assertEqual(candidate["head_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(candidate["request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertEqual(candidate["status"], "DRY_RUN")
        self.assertEqual(candidate["package_status"], "NOT_BUILT")
        self.assertIsNone(candidate["package_version"])
        self.assertNotIn("products/file-integrity-ledger/main.py", candidate["changed_files"])
        self.assertEqual(preflight["pr"], 162)
        self.assertEqual(preflight["identity_status"], "MISSING")
        self.assertEqual(preflight["version_status"], "UNAVAILABLE")
        self.assertEqual(preflight["package_version_gate"], "HOLD")
        self.assertFalse(preflight["product_makeappx_invoked"])
        self.assertFalse(preflight["product_msix_created"])
        self.assertEqual(preflight["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")

    def test_pr161_pr171_pins_and_store_upload_test_remain_held(self):
        pins = self.ledger["current_pr161_pr171_pins_20261201_0820"]
        self.assertEqual(pins["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pins["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(pins["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pins["pr171"]["exact_head_ci_run_id"], 44437190317)
        eligibility = self.observation["store_upload_test_eligibility"]
        self.assertEqual(eligibility["eligible_fresh_unsold_products"], 0)
        self.assertEqual(eligibility["hold"], 2)
        self.assertFalse(eligibility["dry_run_started"])
        self.assertFalse(eligibility["live_started"])

    def test_overlay_queue_and_ledger_blob_are_identical(self):
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        # Hash the immutable Git object, not the checked-out working-tree file:
        # Windows core.autocrlf may convert JSON line endings after checkout.
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", SNAPSHOT_COMMIT, "HEAD"],
            cwd=ROOT, check=True, capture_output=True,
        )
        snapshot_blob_sha = subprocess.run(
            ["git", "rev-parse", f"{SNAPSHOT_COMMIT}:ops/active_e2e_handoff.json"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
        self.assertEqual(snapshot_blob_sha, LEDGER_BLOB_SHA)
        snapshot_ledger_bytes = subprocess.run(
            ["git", "cat-file", "-p", snapshot_blob_sha],
            cwd=ROOT, check=True, capture_output=True,
        ).stdout
        self.assertEqual(git_blob_sha(snapshot_ledger_bytes), LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_bytes"], len(snapshot_ledger_bytes))
        self.assertEqual(self.queue["canonical_ledger_bytes"], len(snapshot_ledger_bytes))
        self.assertEqual(self.overlay["snapshot_commit_sha"], SNAPSHOT_COMMIT)
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"], OBSERVED_HEAD)
        self.assertEqual(self.overlay["post_append_commit_ci"]["status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_completion_queue_keeps_existing_products_frozen_and_ranked(self):
        priority = self.queue["priority"]
        self.assertEqual(priority[0]["product"], "Focus Session Desk")
        self.assertEqual(priority[0]["rank"], 1)
        self.assertTrue(priority[0]["product_frozen_for_package"])
        self.assertEqual(priority[1]["product"], "File Integrity Ledger")
        self.assertEqual(priority[1]["rank"], 2)
        self.assertTrue(priority[1]["product_frozen_for_package"])
        self.assertFalse(self.queue["new_product_generation_allowed"])

    def test_no_store_write_or_protected_repo_changes(self):
        for source in (self.observation, self.overlay, self.queue):
            safety = source["safety"]
            self.assertFalse(safety["store_submission_allowed"])
            self.assertFalse(safety["certification_allowed"])
            self.assertFalse(safety["publish_allowed"])
            self.assertFalse(safety["merge_allowed"])
            self.assertFalse(safety["force_push_allowed"])
            self.assertFalse(safety["repositories_12_24_touched"])
            self.assertFalse(safety["png_generation_or_modification"])
        self.assertFalse(self.observation["browser_context_readback"]["partner_center_write_performed"])
        self.assertFalse(self.observation["browser_context_readback"]["partner_center_readback_performed"])


if __name__ == "__main__":
    unittest.main()
