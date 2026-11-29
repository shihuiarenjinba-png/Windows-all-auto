"""Current-head Windows E2E and APP request-artifact reconciliation for 2026-11-29 13:49 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY_PATH = ROOT / "ops/active_e2e_handoff_overlay_20261129_1349.json"
QUEUE_PATH = ROOT / "ops/completion_rush_queue_20261129_1349.json"
KEY = "latest_execution_reconciliation_20261129_1349"
EXPECTED_OBSERVED_HEAD = "b594fcfc768e26452c58c5adced955fc62c247d6"
EXPECTED_LEDGER_COMMIT = "148432a3184c1a09868ae3bbddafc869a892e749"
EXPECTED_LEDGER_BLOB = "e9e1d5a9ecc2679a23e7c777010f555752e4a6fa"
EXPECTED_LEDGER_BYTES = 2487061
EXPECTED_CI_RUNS = [46226352954, 46226352964, 46226352985, 46226349906]
EXPECTED_FOCUS_SOURCE = "b6b69464a9c7450489338bc7542fd22cf190ed42"
EXPECTED_FILE_SOURCE = "33d612be2774ac155ea3d85289ec5cb7981c81c1"


class CurrentLiveProductReconciliation1349Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        cls.obs = cls.ledger[KEY]

    def test_canonical_ledger_blob_sha_and_append_only_observation(self):
        historical_raw = subprocess.run(
            ["git", "show", "858d82504b4704d4a5bf5532d3352c22afe1ddec:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        historical_actual = hashlib.sha1(
            b"blob " + str(len(historical_raw)).encode("ascii") + bytes([0]) + historical_raw
        ).hexdigest()
        historical_1554 = self.ledger["latest_execution_reconciliation_20261129_1554"]
        current_key = "latest_execution_reconciliation_20261129_1950"
        current = self.ledger[current_key]
        self.assertEqual(len(historical_raw), 2503287)
        self.assertEqual(historical_actual, "8356db3183a3b649821e1e0ec088d11b7514efa6")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], current_key)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1349"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1554"], "latest_execution_reconciliation_20261129_1554")
        self.assertEqual(historical_1554["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(historical_1554["canonical_ledger_reconciliation"]["previous_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        self.assertTrue(historical_1554["canonical_ledger_reconciliation"]["historical_entries_preserved"])
        self.assertEqual(historical_1554["pr165"]["head_sha"], "858d82504b4704d4a5bf5532d3352c22afe1ddec")
        self.assertEqual(historical_1554["pr165"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in historical_1554["pr165"]["exact_head_ci"]], [46226819553, 46226819489, 46226819488])
        self.assertEqual(current["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], "8356db3183a3b649821e1e0ec088d11b7514efa6")
        self.assertEqual(current["canonical_ledger_reconciliation"]["previous_ledger_bytes"], 2503287)
        self.assertEqual(current["canonical_ledger_reconciliation"]["previous_ledger_commit_sha"], "858d82504b4704d4a5bf5532d3352c22afe1ddec")
        self.assertEqual(current["pr165"]["head_sha"], "e98928b9e4fcbb2caea9d22d6a0eac669636259a")
        self.assertEqual(current["pr165"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in current["pr165"]["exact_head_ci"]], [46236562485, 46236562500, 46236562487])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertFalse(self.ledger["store_submission_allowed"])
        self.assertFalse(self.ledger["certification_allowed"])
        self.assertFalse(self.ledger["publish_allowed"])

    def test_pr165_current_head_exact_ci_pass_does_not_promote_product_e2e(self):
        self.assertEqual(self.obs["pr165_head"], EXPECTED_OBSERVED_HEAD)
        self.assertEqual(self.obs["pr165_head_compare"]["ahead_by"], 409)
        self.assertEqual(self.obs["pr165_product_code_to_snapshot_compare"]["ahead_by"], 63)
        self.assertFalse(self.obs["pr165_product_code_changed"])
        self.assertEqual(self.obs["pr165_exact_head_ci_status"], "PASS_ALL_FOUR_RUNS")
        self.assertEqual([x["run_id"] for x in self.obs["pr165_exact_head_ci"]], EXPECTED_CI_RUNS)
        self.assertTrue(all(x["conclusion"] == "success" and x["head_sha"] == EXPECTED_OBSERVED_HEAD for x in self.obs["pr165_exact_head_ci"]))
        self.assertEqual(self.obs["product_e2e_status"], "HOLD")
        self.assertFalse(self.obs["real_msix"])
        self.assertFalse(self.obs["github_backlog_receipt"])
        self.assertFalse(self.obs["local_pull_receipt"])
        self.assertFalse(self.obs["local_checker_receipt"])
        self.assertFalse(self.obs["local_gui_install_receipt"])

    def test_focus_request_artifact_source_matches_current_pr94_but_no_package_or_identity(self):
        item = self.obs["request_artifact_evidence"]["focus_session_desk"]
        self.assertEqual(item["request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(item["source_sha"], EXPECTED_FOCUS_SOURCE)
        self.assertEqual(item["remote_branch_sha"], EXPECTED_FOCUS_SOURCE)
        self.assertEqual(item["source_head_verification"], "VERIFIED")
        self.assertEqual(item["status"], "DRY_RUN")
        self.assertEqual(item["package_status"], "NOT_BUILT")
        self.assertIsNone(item["package_sha256"])
        self.assertEqual(item["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(item["authoritative_version"])
        self.assertEqual(item["github_return_status"], "NOT_APPLIED")
        self.assertEqual(item["next_stage"], "LOCAL_WINDOWS_BUILD_NOT_IMPLEMENTED")
        self.assertEqual(item["artifact_id"], 15166202971)
        self.assertEqual(item["workflow_run_head_sha"], "26cf8aa81e1c4ed0775eaae087d7911832b5c90f")
        self.assertNotEqual(item["workflow_run_head_sha"], item["source_sha"])

    def test_file_request_artifact_source_matches_current_pr115_but_no_package_or_identity(self):
        item = self.obs["request_artifact_evidence"]["file_integrity_ledger"]
        self.assertEqual(item["request_id"], "app-file-integrity-ledger-33d612be2774")
        self.assertEqual(item["source_sha"], EXPECTED_FILE_SOURCE)
        self.assertEqual(item["remote_branch_sha"], EXPECTED_FILE_SOURCE)
        self.assertEqual(item["source_head_verification"], "VERIFIED")
        self.assertEqual(item["status"], "DRY_RUN")
        self.assertEqual(item["package_status"], "NOT_BUILT")
        self.assertIsNone(item["package_sha256"])
        self.assertEqual(item["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(item["authoritative_version"])
        self.assertEqual(item["github_return_status"], "NOT_APPLIED")
        self.assertEqual(item["next_stage"], "LOCAL_WINDOWS_BUILD_NOT_IMPLEMENTED")
        self.assertEqual(item["artifact_id"], 14934034365)

    def test_current_approved_identity_and_version_gates_remain_fail_closed(self):
        focus = self.obs["products"]["focus_session_desk"]
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(focus["identity"]["historical_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(focus["identity"]["current_source_reuse_allowed"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertEqual(focus["store_assets"]["visual_signoff_status"], "PASS")
        self.assertEqual(focus["store_assets"]["msix_embedding_status"], "NOT_VERIFIED")
        file_item = self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(file_item["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(file_item["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(file_item["package_version"])
        self.assertEqual(file_item["store_assets"]["owner"], "00")

    def test_file_pr95_pr115_divergence_and_sale_gates(self):
        divergence = self.obs["file_integrity_pr95_pr115_divergence_20261129_1349"]
        self.assertEqual(divergence["status"], "DIVERGED")
        self.assertEqual(divergence["ahead_by"], 2)
        self.assertEqual(divergence["behind_by"], 2)
        self.assertFalse(divergence["integration_performed"])
        self.assertEqual(self.obs["products"]["focus_session_desk"]["market_fit"]["provisional_score"], 47)
        self.assertEqual(self.obs["products"]["file_integrity_ledger"]["market_fit"]["provisional_score"], 60)
        self.assertEqual(self.obs["products"]["focus_session_desk"]["market_fit"]["sale_threshold"], 80)
        self.assertEqual(self.obs["products"]["file_integrity_ledger"]["market_fit"]["sale_threshold"], 80)

    def test_pr144_pr161_pr171_and_local_receipts(self):
        factory = self.obs["factory_handoff_schema_gap_20261129_1132"]
        self.assertEqual(factory["implementation_head"], "bbbfcf35fac714916b470178647c9e04ed3dc6ec")
        self.assertFalse(factory["current_source_identity_supplied"])
        self.assertFalse(factory["authoritative_version_supplied"])
        self.assertEqual(self.obs["pr161"]["conclusion"], "success")
        self.assertIn("not product E2E", self.obs["pr161"]["scope"])
        self.assertEqual(self.obs["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.obs["pr171"]["dry_run_started"])
        self.assertFalse(self.obs["pr171"]["live_started"])
        self.assertEqual(self.obs["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")

    def test_overlay_queue_ledger_and_safety_are_consistent(self):
        rec = self.overlay["canonical_ledger_reconciliation"]
        self.assertEqual(self.overlay["path"], "ops/active_e2e_handoff_overlay_20261129_1349.json")
        self.assertEqual(self.overlay["pr165"]["head_sha_at_observation"], EXPECTED_OBSERVED_HEAD)
        self.assertEqual(self.overlay["pr165"]["exact_head_ci_status"], "PASS_ALL_FOUR_RUNS")
        self.assertEqual(rec["observation_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(rec["observation_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(rec["observation_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        self.assertEqual(rec["latest_observation_key"], KEY)
        source = self.queue["source_observation"]
        self.assertEqual(source["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(source["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(source["canonical_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        self.assertEqual(self.queue["pr165"]["head_sha"], EXPECTED_OBSERVED_HEAD)
        self.assertEqual(self.queue["pr165"]["exact_head_ci_run_ids"], EXPECTED_CI_RUNS)
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.overlay["safety"]["png_generation_or_modification"])
        self.assertFalse(self.overlay["safety"]["product_source_changed"])
        self.assertFalse(self.ledger["merge_allowed"])
        self.assertFalse(self.ledger["force_push_allowed"])


if __name__ == "__main__":
    unittest.main()
