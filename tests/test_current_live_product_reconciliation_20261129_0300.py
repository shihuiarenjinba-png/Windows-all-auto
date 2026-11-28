"""Exact PR165 current-head and APP identity-artifact reconciliation for 2026-11-29 03:00 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261129_0300.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261129_0300.json"

EXPECTED_LEDGER_SHA = "9bbe2a089500eed421c2578633275d6da700c7b3"
EXPECTED_LEDGER_BYTES = 2287236
EXPECTED_LEDGER_COMMIT = "b35014be70c747c32e1cb2eec512a0cc8afcfa56"
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_0300"
EXPECTED_CODE_HEAD = "b930ec2f9563ae144968bfff31403891de56189a"
EXPECTED_PRODUCT_CODE_HEAD = "71f07b71bf13374f78320fb1e5f9882c8f37b63e"
EXPECTED_CI_RUNS = [46173265588, 46173265590, 46173265592]


class CurrentLiveProductReconciliation0300Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_blob_sha_and_byte_length(self):
        self.assertEqual(len(self.ledger_raw), EXPECTED_LEDGER_BYTES)
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + b"\\0" + self.ledger_raw
        ).hexdigest()
        self.assertEqual(actual, EXPECTED_LEDGER_SHA)

    def test_overlay_and_queue_pin_the_same_canonical_ledger_commit(self):
        pointer = self.overlay["canonical_ledger_reconciliation"]
        source = self.queue["source_observation"]
        self.assertEqual(pointer["blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(pointer["bytes"], EXPECTED_LEDGER_BYTES)
        self.assertEqual(pointer["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(pointer["latest_canonical_observation_key"], EXPECTED_OBSERVATION_KEY)
        self.assertTrue(pointer["legacy_snapshot_pointers_preserved"])
        self.assertEqual(source["canonical_ledger_blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(source["canonical_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        self.assertEqual(source["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(source["observation_key"], EXPECTED_OBSERVATION_KEY)

    def test_append_only_observation_preserves_0248_and_points_to_current_head(self):
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_key_20261129_0300"],
            EXPECTED_OBSERVATION_KEY,
        )
        self.assertIn("latest_execution_reconciliation_20261129_0248", self.ledger)
        self.assertEqual(
            self.ledger["pr165_current_head_reconciled_as_of_20261129_0300"],
            EXPECTED_CODE_HEAD,
        )
        self.assertEqual(
            self.ledger["pr165_product_code_head_sha_20261129_0300"],
            EXPECTED_PRODUCT_CODE_HEAD,
        )
        self.assertFalse(self.ledger["pr165_current_head_product_code_changed_20261129_0300"])

    def test_exact_head_ci_is_not_product_e2e(self):
        recon = self.ledger[EXPECTED_OBSERVATION_KEY]
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha_at_observation"], EXPECTED_CODE_HEAD)
        self.assertEqual(pr["product_code_head_sha"], EXPECTED_PRODUCT_CODE_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], EXPECTED_CI_RUNS)
        self.assertTrue(all(x["conclusion"] == "success" and x["head_sha"] == EXPECTED_CODE_HEAD for x in pr["exact_head_ci"]))
        self.assertEqual(pr["product_code_to_snapshot_compare"]["ahead_by"], 20)
        self.assertEqual(pr["head_compare"]["ahead_by"], 366)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertFalse(pr["real_msix"])
        self.assertFalse(recon["e2e_pass"])
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertFalse(self.queue["e2e_pass"])

    def test_factory_producer_payload_gap_remains_00_owned_and_fail_closed(self):
        gap = self.overlay["factory_handoff_schema_gap"]
        contract = self.overlay["transport_contract"]
        self.assertEqual(gap["owner"], "00")
        self.assertFalse(gap["approved_identity_file_present_in_artifact"])
        self.assertFalse(gap["handoff_approved_identity_file_sha_present"])
        self.assertFalse(gap["producer_operator_verified_check_present"])
        self.assertTrue(gap["consumer_operator_verified_check_present"])
        self.assertIn("approved-identity.json artifact member", gap["missing_fields"])
        self.assertIn("handoff.json:approved_identity_file_sha", gap["missing_fields"])
        self.assertTrue(contract["new_contract"]["approved_identity_artifact_member_required"])
        self.assertTrue(contract["new_contract"]["handoff_approved_identity_file_sha_required"])
        self.assertFalse(contract["new_contract"]["source_contents_identity_lookup"])
        self.assertFalse(contract["real_product_msix_received"])

    def test_focus_and_file_remain_delivery_holds(self):
        products = self.overlay["products"]
        focus = products["focus_session_desk"]
        filep = products["file_integrity_ledger"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertEqual(filep["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(filep["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(filep["package_version"])
        self.assertFalse(filep["real_msix"])

    def test_pr161_pr171_ci_and_store_eligibility_remain_bounded(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["pr171"]["dry_run_started"])
        self.assertFalse(self.overlay["pr171"]["live_started"])

    def test_local_sync_and_store_authority_are_not_promoted(self):
        sync = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(sync["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(sync["cloud_ci_promoted_to_local_pass"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
