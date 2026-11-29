"""Current-head Windows E2E and APP delivery reconciliation for 2026-11-29 11:32 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_1132.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_1132.json"
EXPECTED_LEDGER_COMMIT = "6387d105b9e172e9f2cca5f1971b00856ff7257a"
EXPECTED_LEDGER_BLOB = "29d1df2d0bf3b145270e239b5baec200fafc55a0"
EXPECTED_LEDGER_BYTES = 2428916
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_1132"
EXPECTED_OBSERVED_HEAD = "ddb02401477192c9c90c276230f3845f9436f6e8"
EXPECTED_PRODUCT_CODE_HEAD = "71f07b71bf13374f78320fb1e5f9882c8f37b63e"
EXPECTED_CI_RUNS = [46212723489, 46212723521, 46212723536]
EXPECTED_PR144_HEAD = "bbbfcf35fac714916b470178647c9e04ed3dc6ec"
EXPECTED_PR144_RUNS = [46214682562, 46214687027]
EXPECTED_FOCUS_SOURCE = "b6b69464a9c7450489338bc7542fd22cf190ed42"
EXPECTED_FOCUS_HISTORICAL_SOURCE = "8b00bc4e90828c4282463826873aa8dfd2eb93f4"
EXPECTED_FILE_SOURCE = "33d612be2774ac155ea3d85289ec5cb7981c81c1"
EXPECTED_FILE_HISTORICAL_SOURCE = "d1108d12f7d1697af30400f97c7db39cba5e6791"


class CurrentLiveProductReconciliation1132Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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

    def test_canonical_ledger_blob_sha_and_byte_length(self):
        self.assertEqual(len(self.ledger_raw), EXPECTED_LEDGER_BYTES)
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + bytes([0]) + self.ledger_raw
        ).hexdigest()
        self.assertEqual(actual, EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1132"], EXPECTED_OBSERVATION_KEY)

    def test_pr165_exact_head_and_ci_are_pinned_to_observed_head(self):
        obs = self.ledger[EXPECTED_OBSERVATION_KEY]
        self.assertEqual(obs["pr165_head"], EXPECTED_OBSERVED_HEAD)
        self.assertEqual(obs["pr165_product_code_head"], EXPECTED_PRODUCT_CODE_HEAD)
        self.assertEqual(obs["pr165_exact_head_ci_status"], "PASS_EXACT_HEAD_CUSTODY_TRANSPORT_WINDOWS_UBUNTU")
        self.assertEqual([item["run_id"] for item in obs["pr165_exact_head_ci"]], EXPECTED_CI_RUNS)
        self.assertTrue(all(item["conclusion"] == "success" and item["head_sha"] == EXPECTED_OBSERVED_HEAD for item in obs["pr165_exact_head_ci"]))
        self.assertFalse(obs["pr165_product_code_changed"])
        self.assertEqual(obs["pr165_head_compare"]["ahead_by"], 394)
        self.assertEqual(obs["pr165_product_code_to_snapshot_compare"]["ahead_by"], 48)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_pr144_external_identity_input_path_is_implemented_but_not_a_product_msix(self):
        factory = self.ledger["factory_handoff_schema_gap_20261129_1132"]
        self.assertEqual(factory["implementation_head"], EXPECTED_PR144_HEAD)
        self.assertEqual(factory["external_identity_input_path"], "IMPLEMENTED")
        self.assertEqual(factory["exact_head_ci_run_ids"], EXPECTED_PR144_RUNS)
        self.assertFalse(factory["real_product_msix_created"])
        pr144 = self.ledger[EXPECTED_OBSERVATION_KEY]["pr144"]
        self.assertFalse(pr144["official_current_source_identity_received"])
        self.assertFalse(pr144["authoritative_package_version_received"])

    def test_focus_is_delivery_hold_with_stale_identity_and_no_version(self):
        focus = self.ledger["latest_execution_reconciliation_20261129_1132"]["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], EXPECTED_FOCUS_SOURCE)
        self.assertEqual(focus["identity"]["historical_source_sha"], EXPECTED_FOCUS_HISTORICAL_SOURCE)
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_reuse_allowed"])
        self.assertTrue(focus["identity"]["external_identity_input_path_supported_by_pr144"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["store_assets"]["visual_signoff_status"], "PASS")
        self.assertEqual(focus["store_assets"]["msix_embedding_status"], "NOT_VERIFIED")
        self.assertFalse(focus["real_msix"])

    def test_file_integrity_is_delivery_hold_without_current_source_identity_or_version(self):
        product = self.ledger["latest_execution_reconciliation_20261129_1132"]["products"]["file_integrity_ledger"]
        self.assertEqual(product["current_source_sha"], EXPECTED_FILE_SOURCE)
        self.assertEqual(product["identity"]["historical_identity_source_sha"], EXPECTED_FILE_HISTORICAL_SOURCE)
        self.assertFalse(product["identity"]["current_source_approved_identity_present"])
        self.assertEqual(product["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertFalse(product["real_msix"])

    def test_file_pr95_and_pr115_remain_diverged(self):
        divergence = self.ledger["file_integrity_pr95_pr115_divergence_20261129_1132"]
        self.assertEqual(divergence["status"], "DIVERGED")
        self.assertEqual(divergence["pr95_ahead_by"], 2)
        self.assertEqual(divergence["pr115_ahead_by"], 2)
        self.assertFalse(divergence["integration_performed"])

    def test_market_fit_is_separate_from_technical_delivery(self):
        obs = self.ledger[EXPECTED_OBSERVATION_KEY]
        focus = obs["focus_market_fit_20261129_1132"]
        filep = obs["file_integrity_market_fit_20261129_1132"]
        self.assertEqual(focus["provisional_score"], 47)
        self.assertEqual(filep["provisional_score"], 60)
        self.assertEqual(focus["sale_threshold"], 80)
        self.assertEqual(filep["sale_threshold"], 80)
        self.assertEqual(focus["status"], "MARKET_FIT_HOLD")
        self.assertEqual(filep["status"], "MARKET_FIT_HOLD")

    def test_pr161_pr171_and_store_upload_bridge_are_not_product_e2e(self):
        obs = self.ledger["latest_execution_reconciliation_20261129_1132"]
        self.assertEqual(obs["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(obs["pr161"]["conclusion"], "success")
        self.assertEqual(obs["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(obs["pr171"]["conclusion"], "success")
        self.assertEqual(obs["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(obs["pr171"]["dry_run_started"])
        self.assertFalse(obs["pr171"]["live_started"])

    def test_overlay_queue_and_ledger_are_consistent(self):
        self.assertEqual(self.overlay["path"], "ops/active_e2e_handoff_overlay_20261129_1132.json")
        self.assertEqual(self.overlay["pr165"]["head_sha_at_observation"], EXPECTED_OBSERVED_HEAD)
        self.assertEqual(self.overlay["pr165"]["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(self.overlay["pr144"]["head_sha"], EXPECTED_PR144_HEAD)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["observation_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["observation_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(self.queue["path"], "ops/completion_rush_queue_20261129_1132.json")
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(self.queue["pr165"]["head_sha"], EXPECTED_OBSERVED_HEAD)
        self.assertEqual(self.queue["pr165"]["exact_head_ci_run_ids"], EXPECTED_CI_RUNS)
        self.assertEqual(self.queue["priority"][0]["market_fit_score"], 47)
        self.assertEqual(self.queue["priority"][0]["visual_signoff"], "PASS")

    def test_no_local_receipt_and_all_remote_writes_remain_closed(self):
        obs = self.ledger["latest_execution_reconciliation_20261129_1132"]
        self.assertEqual(obs["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(obs["store_upload_test_eligibility_live"]["dry_run_started"])
        self.assertFalse(obs["store_upload_test_eligibility_live"]["live_started"])
        self.assertFalse(self.ledger["store_submission_allowed"])
        self.assertFalse(self.ledger["certification_allowed"])
        self.assertFalse(self.ledger["publish_allowed"])
        self.assertFalse(self.ledger["merge_allowed"])
        self.assertFalse(self.ledger["force_push_allowed"])
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.overlay["safety"]["png_generation_or_modification"])


if __name__ == "__main__":
    unittest.main()
