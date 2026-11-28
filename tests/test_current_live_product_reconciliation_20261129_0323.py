"""Exact-head PR165 E2E transport and ledger reconciliation for 2026-11-29 03:23 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_0323.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_0323.json"
EXPECTED_LEDGER_SHA = "c1f6dfddf96ab1d79c3e9e6c23b4bed452da2dcc"
EXPECTED_LEDGER_BYTES = 2295686
EXPECTED_LEDGER_COMMIT = "c8749330db0723b9e52a0442f0d6f9aa41f3c88e"
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_0323"
EXPECTED_CODE_HEAD = "b930ec2f9563ae144968bfff31403891de56189a"
EXPECTED_PRODUCT_CODE_HEAD = "71f07b71bf13374f78320fb1e5f9882c8f37b63e"
EXPECTED_CI_RUNS = [46173265588,46173265590,46173265592]

class CurrentLiveProductReconciliation0323Tests(unittest.TestCase):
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

    def test_canonical_ledger_git_blob_sha_and_byte_length(self):
        self.assertEqual(len(self.ledger_raw), EXPECTED_LEDGER_BYTES)
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + bytes([0]) + self.ledger_raw
        ).hexdigest()
        self.assertEqual(actual, EXPECTED_LEDGER_SHA)

    def test_overlay_and_queue_pin_the_same_ledger_commit(self):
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

    def test_exact_pr165_ci_pass_is_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha_at_observation"], EXPECTED_CODE_HEAD)
        self.assertEqual(pr["product_code_head_sha"], EXPECTED_PRODUCT_CODE_HEAD)
        self.assertEqual(pr["head_compare"], {"status":"ahead","ahead_by":366,"behind_by":0})
        self.assertEqual(pr["product_code_to_snapshot_compare"]["ahead_by"],20)
        self.assertEqual(pr["product_code_to_snapshot_compare"]["behind_by"],0)
        self.assertFalse(pr["product_code_changed"])
        self.assertEqual(pr["exact_head_ci_status"],"PASS_EXACT_HEAD_CI")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]],EXPECTED_CI_RUNS)
        self.assertTrue(all(x["conclusion"]=="success" and x["head_sha"]==EXPECTED_CODE_HEAD for x in pr["exact_head_ci"]))
        offline=next(x for x in pr["exact_head_ci"] if x["run_id"]==46173265592)
        self.assertEqual({x["name"]:x["conclusion"] for x in offline["jobs"]},
                         {"Offline preflight tests (ubuntu-latest)":"success",
                          "Offline preflight tests (windows-latest)":"success"})
        self.assertEqual(pr["product_e2e_status"],"HOLD")
        for field in ("real_msix","github_backlog_receipt","local_pull_receipt","local_checker_receipt","local_gui_install_receipt"):
            self.assertFalse(pr[field])

    def test_pr161_pr171_and_store_lane_remain_bounded(self):
        self.assertEqual(self.overlay["pr161"]["exact_head_ci"][0]["run_id"],42712757936)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci"][0]["run_id"],44437197470)
        store=self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"],0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])

    def test_focus_file_identity_and_version_gates_remain_hold(self):
        products=self.overlay["products"]
        focus=products["focus_session_desk"]
        filep=products["file_integrity_ledger"]
        self.assertEqual(focus["identity"]["current_source_binding_status"],"STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(focus["identity"]["historical_source_sha"],"8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["package_version_gate"],"HOLD")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(filep["identity"]["current_source_approved_identity_present"])
        self.assertEqual(filep["identity"]["approved_identity_path_readback"],"NOT_FOUND_404")
        self.assertIsNone(filep["package_version"])

    def test_factory_identity_artifact_gap_is_00_owned_and_fail_closed(self):
        gap=self.overlay["factory_handoff_schema_gap"]
        contract=self.overlay["transport_contract"]
        self.assertEqual(gap["owner"],"00")
        self.assertFalse(gap["approved_identity_file_present_in_artifact"])
        self.assertFalse(gap["handoff_approved_identity_file_sha_present"])
        self.assertIn("approved-identity.json artifact member",gap["missing_fields"])
        self.assertIn("handoff.json:approved_identity_file_sha",gap["missing_fields"])
        self.assertTrue(contract["new_contract"]["approved_identity_artifact_member_required"])
        self.assertTrue(contract["new_contract"]["handoff_approved_identity_file_sha_required"])
        self.assertFalse(contract["new_contract"]["source_contents_identity_lookup"])
        self.assertFalse(contract["real_product_msix_received"])

    def test_safety_local_sync_and_historical_pointers(self):
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertEqual(self.overlay["status"],"HOLD")
        for field in ("store_submission_allowed","certification_allowed","publish_allowed","partner_center_write","identity_write","version_write","merge_allowed","force_push_allowed"):
            self.assertFalse(self.overlay["safety"][field])
        self.assertEqual(self.overlay["local_code_sync_receipt_status"]["status"],
                         "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.overlay["local_code_sync_receipt_status"]["cloud_ci_promoted_to_local_pass"])
        self.assertIn("latest_execution_reconciliation_20261129_0248",self.ledger)
        self.assertIn("latest_execution_reconciliation_20261129_0139",self.ledger)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_0323"],EXPECTED_OBSERVATION_KEY)
        self.assertEqual(self.ledger["pr165_current_head_reconciled_as_of_20261129_0323"],EXPECTED_CODE_HEAD)
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.ledger["e2e_status"],"HOLD")

if __name__ == "__main__":
    unittest.main()
