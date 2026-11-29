"""Current exact-head Windows E2E reconciliation for 2026-11-29 15:54 JST."""
import hashlib
import json
import subprocess
import unittest

EXPECTED_LEDGER_BYTES = 2503287
EXPECTED_LEDGER_BLOB = "8356db3183a3b649821e1e0ec088d11b7514efa6"
KEY = "latest_execution_reconciliation_20261129_1554"
HEAD = "858d82504b4704d4a5bf5532d3352c22afe1ddec"
CI_RUNS = [46226819553, 46226819489, 46226819488]


class CurrentLiveProductReconciliation1554Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.obs = cls.ledger[KEY]

    def test_canonical_ledger_blob_and_append_only_pointer(self):
        historical_raw = subprocess.run(
            ["git", "show", "858d82504b4704d4a5bf5532d3352c22afe1ddec:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        actual = hashlib.sha1(
            b"blob " + str(len(historical_raw)).encode("ascii") + bytes([0]) + historical_raw
        ).hexdigest()
        self.assertEqual(len(historical_raw), EXPECTED_LEDGER_BYTES)
        self.assertEqual(actual, EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-29T10:55:07Z")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261129_1950")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1554"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1950"], "latest_execution_reconciliation_20261129_1950")
        latest = self.ledger["latest_execution_reconciliation_20261129_1950"]
        self.assertEqual(latest["pr165"]["head_sha"], "e98928b9e4fcbb2caea9d22d6a0eac669636259a")
        self.assertEqual(latest["pr227"]["verified_code_head_sha"], "ebda8b0bb9e23b69d3723d798955896e859d346c")
        rec = self.obs["canonical_ledger_reconciliation"]
        self.assertEqual(rec["previous_ledger_commit_sha"], "148432a3184c1a09868ae3bbddafc869a892e749")
        self.assertEqual(rec["previous_ledger_blob_sha"], "e9e1d5a9ecc2679a23e7c777010f555752e4a6fa")
        self.assertEqual(rec["previous_ledger_bytes"], 2487061)
        self.assertTrue(rec["historical_entries_preserved"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_pr165_exact_head_ci_does_not_promote_product_e2e(self):
        p = self.obs["pr165"]
        self.assertEqual(p["head_sha"], HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], CI_RUNS)
        self.assertTrue(all(x["head_sha"] == HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        transport = self.obs["transport_contract"]
        self.assertEqual(transport["status"], "PASS_FAIL_CLOSED_CONSUMER_CONTRACT__SYNTHETIC_FIXTURES_ONLY")
        self.assertFalse(transport["product_package_received"])
        self.assertFalse(transport["signature_verified"])
        self.assertFalse(transport["product_e2e_pass"])

    def test_pr161_pr171_exact_pins_and_store_upload_gate(self):
        self.assertEqual(self.obs["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.obs["pr161"]["exact_head_ci_run_id"], 42712757936)
        self.assertEqual(self.obs["pr161"]["conclusion"], "success")
        self.assertIn("not product E2E", self.obs["pr161"]["scope"])
        self.assertEqual(self.obs["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.obs["pr171"]["exact_head_ci_run_id"], 44437197470)
        self.assertEqual(self.obs["pr171"]["conclusion"], "success")
        self.assertEqual(self.obs["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.obs["pr171"]["dry_run_started"])
        self.assertFalse(self.obs["pr171"]["live_started"])
        eligibility = self.obs["store_upload_test_eligibility"]
        self.assertEqual(eligibility["status"], "NOT_RUN_NO_PRODUCT_MEETS_ALL_GATES")
        self.assertEqual(eligibility["hold"], 2)
        self.assertEqual(eligibility["draft_saved"], 0)

    def test_focus_identity_version_assets_and_market_fit_remain_blocked(self):
        f = self.obs["products"]["focus_session_desk"]
        self.assertEqual(f["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(f["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(f["current_source_identity_binding"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(f["current_source_official_identity_return_received"])
        self.assertIsNone(f["authoritative_four_part_package_version"])
        self.assertEqual(f["current_source_request_status"], "DRY_RUN")
        self.assertEqual(f["package_status"], "NOT_BUILT")
        self.assertEqual(f["store_assets_owner"], "00")
        self.assertEqual(f["visual_signoff"], "PASS")
        self.assertEqual(f["msix_asset_embedding"], "NOT_VERIFIED")
        self.assertEqual(f["market_fit_score"], 47)
        self.assertEqual(f["sale_threshold"], 80)
        self.assertFalse(f["sale_ready"])

    def test_file_identity_version_and_divergence_remain_blocked(self):
        f = self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(f["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(f["current_source_approved_identity_present"])
        self.assertEqual(f["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(f["authoritative_four_part_package_version"])
        self.assertEqual(f["current_source_request_status"], "DRY_RUN")
        self.assertEqual(f["package_status"], "NOT_BUILT")
        self.assertEqual(f["pr95_pr115_compare"], "DIVERGED_2_AHEAD_2_BEHIND")
        self.assertFalse(f["merge_or_blind_integration_performed"])
        self.assertEqual(f["market_fit_score"], 60)
        self.assertEqual(f["sale_threshold"], 80)
        self.assertFalse(f["sale_ready"])

    def test_prism_historical_identity_is_not_reused(self):
        p = self.obs["products"]["prism_route_3d_last_verified"]
        self.assertEqual(p["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertEqual(p["current_source_sha"], "b03ce7b16c3f75c04fe20fdda224c45849eeba0d")
        self.assertFalse(p["old_identity_cas_reuse_allowed"])
        self.assertEqual(p["current_source_identity_rebind"], "HOLD")
        self.assertIsNone(p["authoritative_four_part_package_version"])
        self.assertFalse(p["real_msix"])

    def test_all_write_and_local_receipt_boundaries_remain_closed(self):
        self.assertFalse(self.ledger["store_submission_allowed"])
        self.assertFalse(self.ledger["certification_allowed"])
        self.assertFalse(self.ledger["publish_allowed"])
        self.assertFalse(self.ledger["merge_allowed"])
        self.assertFalse(self.ledger["force_push_allowed"])
        self.assertFalse(self.obs["safety"]["partner_center_write"])
        self.assertFalse(self.obs["safety"]["identity_write"])
        self.assertFalse(self.obs["safety"]["version_write"])
        self.assertFalse(self.obs["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.obs["safety"]["png_generation_or_modification"])
        self.assertFalse(self.obs["safety"]["product_source_changed"])
        self.assertEqual(self.obs["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.obs["local_code_sync_receipt_status"]["cloud_ci_promoted_to_local_pass"])


if __name__ == "__main__":
    unittest.main()
