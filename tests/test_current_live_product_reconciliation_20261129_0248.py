"""Current PR165 APP identity-artifact intake reconciliation for 2026-11-29 02:48 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "ops" / "active_e2e_handoff.json"
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261129_0248.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261129_0248.json"

EXPECTED_LEDGER_SHA = "6599fd00e2024f2811ffbdbba85ea371d13591a3"
EXPECTED_LEDGER_BYTES = 2250020
EXPECTED_LEDGER_COMMIT = "e9d42a64225951a038517003e6fc42a093b39a1e"
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_0248"
EXPECTED_CODE_HEAD = "851327c578eb6568179cabfc843fc1ffdd91b727"
EXPECTED_PRODUCT_CODE_HEAD = "71f07b71bf13374f78320fb1e5f9882c8f37b63e"
EXPECTED_CI_RUNS = [46172448240, 46172448198, 46172448178]


class CurrentLiveProductReconciliation0248Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(
            ["git", "fetch", "--no-tags", "--depth=10", "origin", "codex/e2e-artifact-custody-20261114"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        subprocess.run(
            ["git", "fetch", "--no-tags", "--depth=1", "origin", EXPECTED_LEDGER_COMMIT],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        cls.ledger_raw = subprocess.run(
            ["git", "show", f"{EXPECTED_LEDGER_COMMIT}:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_current_canonical_ledger_git_blob_sha_and_byte_length(self):
        self.assertEqual(len(self.ledger_raw), EXPECTED_LEDGER_BYTES)
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + b"\0" + self.ledger_raw
        ).hexdigest()
        self.assertEqual(actual, EXPECTED_LEDGER_SHA)

    def test_overlay_and_queue_pin_the_same_canonical_ledger_commit(self):
        pointer = self.overlay["canonical_ledger_reconciliation"]
        source = self.queue["source_observation"]
        for item in (pointer,):
            self.assertEqual(item["blob_sha"], EXPECTED_LEDGER_SHA)
            self.assertEqual(item["bytes"], EXPECTED_LEDGER_BYTES)
            self.assertEqual(item["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
            self.assertEqual(item["latest_canonical_observation_key"], EXPECTED_OBSERVATION_KEY)
            self.assertTrue(item["legacy_snapshot_pointers_preserved"])
        self.assertEqual(source["canonical_ledger_blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(source["canonical_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        self.assertEqual(source["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(source["observation_key"], EXPECTED_OBSERVATION_KEY)

    def test_append_only_observation_preserves_0139_and_points_to_current_code_head(self):
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_key_20261129_0248"],
            EXPECTED_OBSERVATION_KEY,
        )
        self.assertIn("latest_execution_reconciliation_20261129_0139", self.ledger)
        self.assertEqual(
            self.ledger["pr165_current_head_reconciled_as_of_20261129_0248"],
            EXPECTED_CODE_HEAD,
        )
        self.assertEqual(
            self.ledger["pr165_product_code_head_sha_20261129_0248"],
            EXPECTED_PRODUCT_CODE_HEAD,
        )
        self.assertFalse(self.ledger["pr165_current_head_product_code_changed_20261129_0248"])

    def test_exact_head_ci_pass_is_not_misreported_as_product_e2e(self):
        recon = self.ledger["latest_execution_reconciliation_20261129_0248"]
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha_at_observation"], EXPECTED_CODE_HEAD)
        self.assertEqual(pr["product_code_head_sha"], EXPECTED_PRODUCT_CODE_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], EXPECTED_CI_RUNS)
        self.assertTrue(all(x["conclusion"] == "success" and x["head_sha"] == EXPECTED_CODE_HEAD for x in pr["exact_head_ci"]))
        self.assertEqual(pr["product_code_to_snapshot_compare"]["ahead_by"], 17)
        self.assertEqual(pr["head_compare"]["ahead_by"], 363)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertFalse(pr["real_msix"])
        self.assertFalse(recon["e2e_pass"])
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertFalse(self.queue["e2e_pass"])

    def test_factory_identity_artifact_gap_remains_fail_closed_and_00_owned(self):
        gap = self.overlay["factory_handoff_schema_gap"]
        contract = self.overlay["transport_contract"]
        self.assertEqual(gap["owner"], "00")
        self.assertFalse(gap["approved_identity_file_present_in_artifact"])
        self.assertFalse(gap["handoff_approved_identity_file_sha_present"])
        self.assertIn("approved-identity.json artifact member", gap["missing_fields"])
        self.assertIn("handoff.json:approved_identity_file_sha", gap["missing_fields"])
        self.assertTrue(contract["new_contract"]["approved_identity_artifact_member_required"])
        self.assertTrue(contract["new_contract"]["handoff_approved_identity_file_sha_required"])
        self.assertFalse(contract["new_contract"]["source_contents_identity_lookup"])
        self.assertFalse(contract["real_product_msix_received"])
        self.assertEqual(self.overlay["first_unconnected_interval"]["status"], "BLOCKED_BEFORE_REAL_MSIX_BUILD")

    def test_focus_and_file_remain_delivery_holds_without_authoritative_version(self):
        products = self.overlay["products"]
        focus = products["focus_session_desk"]
        filep = products["file_integrity_ledger"]
        self.assertEqual(focus["hold_class"], "DELIVERY_HOLD")
        self.assertTrue(focus["product_frozen_for_package"])
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertEqual(filep["hold_class"], "DELIVERY_HOLD")
        self.assertTrue(filep["product_frozen_for_package"])
        self.assertFalse(filep["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(filep["package_version"])
        self.assertFalse(filep["real_msix"])

    def test_store_and_repository_mutations_remain_disabled(self):
        safety = self.overlay["safety"]
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(safety[key])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])
        self.assertFalse(self.overlay["pr165"]["merge_allowed"])
        self.assertFalse(self.overlay["pr165"]["force_push_allowed"])
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)

    def test_local_code_sync_and_store_upload_test_are_not_promoted(self):
        sync = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(sync["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(sync["cloud_ci_promoted_to_local_pass"])
        self.assertFalse(self.overlay["pr171"]["dry_run_started"])
        self.assertFalse(self.overlay["pr171"]["live_started"])


if __name__ == "__main__":
    unittest.main()
