"""Exact-head PR165 handoff and source-identity reconciliation for 2026-11-29 04:40 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_0440.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_0440.json"
EXPECTED_LEDGER_SHA = "378a81f7381dfff3ff91f5c651edec8fb62627e8"
EXPECTED_LEDGER_BYTES = 2289803
EXPECTED_LEDGER_COMMIT = "4b3c6d954cc724762b69d11365e64bc55cd645da"
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_0440"
EXPECTED_CODE_HEAD = "167b1dce291ebe7b43bab1cae8cc89b2df554f10"
EXPECTED_PRODUCT_CODE_HEAD = "71f07b71bf13374f78320fb1e5f9882c8f37b63e"
EXPECTED_BASE_SHA = "145cd1f44bdec9e584eb0f045dd139ef330c6321"
EXPECTED_CI_RUNS = [46183705515, 46183705403, 46183705405]
EXPECTED_PUSH_CI_RUN = 46183700815
EXPECTED_PR144_HEAD = "e0962580b04d9b91f20c08cde276b89ddfffd8cc"
EXPECTED_PR144_CI_RUNS = [46175543103, 46175547430]
EXPECTED_PR161_HEAD = "71d9c2125b6aed44a86ca1872d48ad19963f3e63"
EXPECTED_PR171_HEAD = "764721021f13be96364529650b44fb439770bac9"
EXPECTED_FOCUS_SOURCE = "b6b69464a9c7450489338bc7542fd22cf190ed42"
EXPECTED_FOCUS_HISTORICAL_SOURCE = "8b00bc4e90828c4282463826873aa8dfd2eb93f4"
EXPECTED_FOCUS_IDENTITY_BLOB = "00c56e85ec7590783284e372ba100a3127614971"
EXPECTED_FILE_SOURCE = "33d612be2774ac155ea3d85289ec5cb7981c81c1"
EXPECTED_FILE_HISTORICAL_SOURCE = "d1108d12f7d1697af30400f97c7db39cba5e6791"


class CurrentLiveProductReconciliation0440Tests(unittest.TestCase):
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

    def test_exact_head_reconciliation_and_product_source_unchanged(self):
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_0440"], EXPECTED_OBSERVATION_KEY)
        self.assertEqual(self.ledger["pr165_current_head_reconciled_as_of_20261129_0440"], EXPECTED_CODE_HEAD)
        self.assertEqual(self.ledger["pr165_product_code_head_sha_20261129_0440"], EXPECTED_PRODUCT_CODE_HEAD)
        self.assertEqual(self.ledger["pr165_current_head_ci_run_ids_20261129_0440"], EXPECTED_CI_RUNS)
        self.assertEqual(self.ledger["pr165_current_head_reconciled_ci_status_20261129_0440"], "PASS_EXACT_HEAD_CUSTODY_TRANSPORT_WINDOWS_UBUNTU")
        self.assertFalse(self.ledger["pr165_current_head_product_code_changed_20261129_0440"])
        self.assertEqual(self.ledger["pr165_current_head_compare_20261129_0440"]["ahead_by"], 371)
        self.assertEqual(self.ledger["pr165_current_head_compare_20261129_0440"]["behind_by"], 0)
        self.assertEqual(self.ledger["pr165_product_code_to_snapshot_delta_20261129_0440"]["ahead_by"], 25)
        self.assertEqual(self.ledger["pr165_product_code_to_snapshot_delta_20261129_0440"]["behind_by"], 0)
        self.assertEqual(self.ledger["pr165_snapshot_branch_state_20261129_0440"]["current_snapshot_head_sha"], EXPECTED_CODE_HEAD)
        self.assertEqual(self.ledger["pr165_snapshot_branch_state_20261129_0440"]["changed_files_since_0323"], [
            "ops/active_e2e_handoff.json",
            "ops/active_e2e_handoff_overlay_20261129_0323.json",
            "ops/completion_rush_queue_20261129_0323.json",
            "tests/test_current_live_product_reconciliation_20261129_0248.py",
            "tests/test_current_live_product_reconciliation_20261129_0323.py",
        ])

    def test_pr165_ci_is_not_product_e2e(self):
        obs = self.ledger["latest_execution_reconciliation_20261129_0440"]
        self.assertEqual(obs["pr165_head"], EXPECTED_CODE_HEAD)
        self.assertEqual(obs["pr165_exact_head_ci_run_ids"], EXPECTED_CI_RUNS)
        self.assertFalse(obs["real_msix"])
        self.assertFalse(obs["github_backlog_receipt"])
        self.assertFalse(obs["local_pull_receipt"])
        self.assertFalse(obs["local_checker_receipt"])
        self.assertFalse(obs["local_gui_install_receipt"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_pr144_three_file_schema_and_focus_tracked_identity_conflict(self):
        gap = self.ledger["factory_handoff_schema_gap_20261129_0440"]
        conflict = self.ledger["pr144_focus_identity_input_path_conflict_20261129_0440"]
        self.assertEqual(gap["implementation_pr"], 144)
        self.assertEqual(gap["implementation_head"], EXPECTED_PR144_HEAD)
        self.assertEqual(gap["status"], "PARTIAL__THREE_FILE_ARTIFACT_SCHEMA_IMPLEMENTED__FOCUS_TRACKED_IDENTITY_PATH_CONFLICT")
        self.assertEqual(gap["artifact_members"], ["handoff.json", "package.msix", "approved-identity.json"])
        self.assertEqual(conflict["tracked_path"], "products/focus-session-desk/store/approved-identity.json")
        self.assertEqual(conflict["tracked_blob_sha"], EXPECTED_FOCUS_IDENTITY_BLOB)
        self.assertEqual(conflict["tracked_file_source_sha"], EXPECTED_FOCUS_HISTORICAL_SOURCE)
        self.assertTrue(conflict["verify_inputs_uses_hardcoded_identity_path"])
        self.assertFalse(conflict["create_handoff_has_external_identity_path_argument"])
        self.assertIn("external approved-identity input path", conflict["required_fix"])
        self.assertFalse(gap["real_product_msix_created"])

    def test_focus_and_file_integrity_remain_delivery_hold(self):
        products = self.ledger["current_priority_products_live_20261129_0440"]
        focus = next(item for item in products if item["product"] == "Focus Session Desk")
        filep = next(item for item in products if item["product"] == "File Integrity Ledger")
        self.assertEqual(focus["source_sha"], EXPECTED_FOCUS_SOURCE)
        self.assertEqual(focus["identity_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertTrue(focus["producer_identity_path_conflict"])
        self.assertFalse(focus["current_source_identity_reuse_allowed"])
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertEqual(filep["source_sha"], EXPECTED_FILE_SOURCE)
        self.assertFalse(filep["current_source_approved_identity_present"])
        self.assertEqual(filep["historical_identity_source_sha"], EXPECTED_FILE_HISTORICAL_SOURCE)
        self.assertIsNone(filep["package_version"])
        self.assertFalse(filep["real_msix"])

    def test_pr165_bridge_receipt_sequence_and_no_identity_contents_lookup(self):
        transport = self.ledger["transport_contract_20261129_0440"]
        self.assertEqual(transport["exact_head_sha"], EXPECTED_CODE_HEAD)
        self.assertEqual(transport["exact_head_ci_run_ids"], EXPECTED_CI_RUNS)
        self.assertEqual(transport["initial_artifact_members"], ["handoff.json", "package.msix", "approved-identity.json"])
        self.assertEqual(transport["bridge_poll_generates"], ["transport_receipt.json", "github-custody.json"])
        self.assertFalse(transport["source_contents_identity_lookup"])
        self.assertFalse(transport["real_product_msix_received"])

    def test_pr144_pr161_pr171_exact_pins_and_store_gate(self):
        gap = self.ledger["factory_handoff_schema_gap_20261129_0440"]
        self.assertEqual(gap["exact_head_ci"], [
            {"run_id": 46175543103, "conclusion": "success"},
            {"run_id": 46175547430, "conclusion": "success"},
        ])
        self.assertEqual(self.ledger["pr161_exact_head_ci_status_20261129_0440"], "PASS_OFFLINE_QA_ONLY")
        self.assertEqual(self.ledger["pr171_exact_head_ci_status_20261129_0440"], "PASS_OFFLINE_QA_ONLY")
        store = self.ledger["store_upload_test_eligibility_live_20261129_0440"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        self.assertEqual(store["draft_saved"], 0)

    def test_overlay_queue_and_canonical_ledger_are_consistent(self):
        self.assertEqual(self.overlay["path"], "ops/active_e2e_handoff_overlay_20261129_0440.json")
        self.assertEqual(self.overlay["pr165"]["head_sha_at_observation"], EXPECTED_CODE_HEAD)
        self.assertEqual(self.overlay["pr165"]["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(self.overlay["pr144"]["head_sha"], EXPECTED_PR144_HEAD)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(self.queue["path"], "ops/completion_rush_queue_20261129_0440.json")
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(self.queue["pr165"]["head_sha"], EXPECTED_CODE_HEAD)
        self.assertEqual(self.queue["pr165"]["exact_head_ci_run_ids"], EXPECTED_CI_RUNS)

    def test_no_user_pc_receipt_and_no_store_write(self):
        sync = self.ledger["local_code_sync_receipt_status_20261129_0440"]
        self.assertEqual(sync["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.ledger["store_submission_allowed"])
        self.assertFalse(self.ledger["certification_allowed"])
        self.assertFalse(self.ledger["publish_allowed"])
        self.assertFalse(self.ledger["live_partner_center_write_allowed"])
        self.assertFalse(self.ledger["merge_allowed"])
        self.assertFalse(self.ledger["force_push_allowed"])


if __name__ == "__main__":
    unittest.main()
