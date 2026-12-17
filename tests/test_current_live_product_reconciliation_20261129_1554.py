"""Historical 15:54 and 20:58 snapshots plus current 11:34/13:32 reconciliation."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

EXPECTED_LEDGER_BYTES = 2638435
EXPECTED_LEDGER_BLOB = "54b875876e5d81a0d2d86f57fec174cab904e41d"
KEY = "latest_execution_reconciliation_20261129_1554"
HEAD = "858d82504b4704d4a5bf5532d3352c22afe1ddec"
CI_RUNS = [46226819553, 46226819489, 46226819488]
CURRENT_KEY = "latest_execution_reconciliation_20261129_2058"
CURRENT_HEAD = "4b03d3d432fd10ea84f187a938ff7a6e08c7979f"
CURRENT_RUNS = [46259508013, 46259508025, 46259507997]


def assert_current_ledger_and_historical_2140_snapshot(testcase, raw):
    actual = hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + bytes([0]) + raw
    ).hexdigest()
    current_blob = subprocess.run(
        ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
        check=True, stdout=subprocess.PIPE, text=True
    ).stdout.strip()
    testcase.assertEqual(actual, current_blob)
    historical = json.loads(
        (Path(__file__).parents[1] / "ops/active_e2e_handoff_overlay_20261130_2140.json").read_text(encoding="utf-8")
    )
    testcase.assertEqual(historical["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
    testcase.assertEqual(historical["canonical_ledger_reconciliation"]["canonical_ledger_bytes"], EXPECTED_LEDGER_BYTES)


class CurrentLiveProductReconciliation1554Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        historical_raw = subprocess.run(
            ["git", "cat-file", "-p", "89ed08b797e7834e6e070e811b67573a9bf166b4"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(historical_raw.decode("utf-8"))
        cls.obs = cls.ledger[KEY]
        cls.current = cls.ledger[CURRENT_KEY]
        cls.queue = json.loads((Path(__file__).parents[1] / "ops/completion_rush_queue_20261129_2058.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_blob_and_append_only_pointer(self):
        assert_current_ledger_and_historical_2140_snapshot(self, self.ledger_raw)
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261130_1134"], "latest_execution_reconciliation_20261130_1134")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261130_1332")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1554"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_2038"], "latest_execution_reconciliation_20261129_2038")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_2058"], CURRENT_KEY)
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


    def test_latest_pr165_head_ci_is_current_but_not_product_e2e(self):
        current = self.current
        p = current["pr165"]
        self.assertEqual(p["head_sha"], CURRENT_HEAD)
        self.assertEqual(p["head_ahead_by"], 418)
        self.assertEqual(p["head_behind_by"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], CURRENT_RUNS)
        self.assertTrue(all(x["head_sha"] == CURRENT_HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(current["transport_contract"]["status"], "PASS_FAIL_CLOSED_CONSUMER_CONTRACT__SYNTHETIC_FIXTURES_ONLY")
        self.assertFalse(current["transport_contract"]["product_package_received"])
        self.assertFalse(current["transport_contract"]["signature_verified"])
        self.assertFalse(current["transport_contract"]["product_e2e_pass"])

    def test_current_focus_and_file_gates_are_source_bound_and_fail_closed(self):
        f = self.current["products"]["focus_session_desk"]
        self.assertEqual(f["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(f["identity"]["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(f["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(f["identity"]["current_source_official_return_received"])
        self.assertFalse(f["identity"]["tracked_identity_version_field_present"])
        self.assertIsNone(f["package_version"])
        self.assertEqual(f["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(f["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(f["store_assets"]["owner"], "00")
        self.assertEqual(f["store_assets"]["msix_embedding_status"], "NOT_VERIFIED")
        self.assertEqual(f["market_fit"]["provisional_score"], 47)
        self.assertFalse(f["real_msix"])

        f = self.current["products"]["file_integrity_ledger"]
        self.assertEqual(f["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(f["identity"]["current_source_approved_identity_present"])
        self.assertEqual(f["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(f["package_version"])
        self.assertEqual(f["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(f["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(f["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(f["pr95_pr115_divergence"]["pr95_ahead_by"], 2)
        self.assertEqual(f["pr95_pr115_divergence"]["pr115_ahead_by"], 2)
        self.assertEqual(f["market_fit"]["provisional_score"], 60)
        self.assertFalse(f["real_msix"])

    def test_current_pr161_pr171_pins_and_store_upload_gate(self):
        self.assertEqual(self.current["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.current["pr161"]["exact_head_ci_run_id"], 42712757936)
        self.assertEqual(self.current["pr161"]["conclusion"], "success")
        self.assertEqual(self.current["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.current["pr171"]["exact_head_ci_run_id"], 44437197470)
        self.assertEqual(self.current["pr171"]["conclusion"], "success")
        eligibility = self.current["store_upload_test_eligibility"]
        self.assertEqual(eligibility["eligible_fresh_unsold_products"], 0)
        self.assertFalse(eligibility["dry_run_started"])
        self.assertFalse(eligibility["live_started"])
        self.assertEqual(eligibility["hold"], 2)

    def test_latest_queue_matches_current_ledger_and_preserves_safety(self):
        q = self.queue
        self.assertEqual(q["source_observation"]["canonical_ledger_blob_sha"], self.ledger["latest_execution_reconciliation_20261130_1134"]["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"])
        self.assertEqual(q["source_observation"]["canonical_ledger_bytes"], self.ledger["latest_execution_reconciliation_20261130_1134"]["canonical_ledger_reconciliation"]["previous_ledger_bytes"])
        self.assertEqual(q["source_observation"]["observation_key"], CURRENT_KEY)
        self.assertEqual(q["pr165"]["head_sha"], CURRENT_HEAD)
        self.assertEqual(q["pr165"]["exact_head_ci_run_ids"], CURRENT_RUNS)
        self.assertEqual(q["priority"][0]["product"], "Focus Session Desk")
        self.assertEqual(q["priority"][1]["product"], "File Integrity Ledger")
        self.assertEqual(q["status"], "HOLD")
        self.assertFalse(q["store_submission_allowed"])
        self.assertFalse(q["certification_allowed"])
        self.assertFalse(q["publish_allowed"])

    def test_new_ledger_append_is_historical_preserving_and_not_a_store_write(self):
        rec = self.current["canonical_ledger_reconciliation"]
        self.assertEqual(rec["previous_ledger_commit_sha"], "c8a6aa990a3ac3ff9c4204f41d1cdafc410536a9")
        self.assertEqual(rec["previous_ledger_blob_sha"], "5e5ecc4582be0c4f9af30ee9fcd7f9a342e2442d")
        self.assertEqual(rec["previous_ledger_bytes"], 2527218)
        self.assertTrue(rec["historical_entries_preserved"])
        self.assertFalse(self.current["e2e_pass"])
        self.assertEqual(self.current["status"], "PASS_EXACT_HEAD_ALL_THREE_RUNS__PRODUCT_E2E_HOLD")
        self.assertFalse(self.current["safety"]["partner_center_write"])
        self.assertFalse(self.current["safety"]["identity_write"])
        self.assertFalse(self.current["safety"]["version_write"])
        self.assertFalse(self.current["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.current["safety"]["png_generation_or_modification"])


    def test_pr126_factory_builder_exists_but_product_build_remains_gated(self):
        p = self.current["pr126"]
        self.assertEqual(p["head_sha"], "857769d89fb19fc21d737d59f8cb72bb2ba0ad4b")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46168806328, 46168806279])
        self.assertTrue(all(x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertEqual(p["status"], "FACTORY_BUILDER_IMPLEMENTED_AND_QA_FIXTURE_TESTED__PRODUCT_BUILD_GATED")
        focus = p["focus_preflight"]
        self.assertEqual(focus["status"], "DELIVERY_HOLD")
        self.assertEqual(focus["identity_status"], "STALE_TRACKED")
        self.assertEqual(focus["version_status"], "MISSING")
        self.assertFalse(focus["makeappx_invoked"])
        self.assertFalse(focus["product_msix_created"])
        integrity = p["file_integrity_preflight"]
        self.assertEqual(integrity["status"], "DELIVERY_HOLD")
        self.assertEqual(integrity["identity_status"], "MISSING")
        self.assertEqual(integrity["version_status"], "UNAVAILABLE")
        self.assertFalse(integrity["makeappx_invoked"])
        self.assertFalse(integrity["product_msix_created"])
        fixture = p["makeappx_qa_fixture"]
        self.assertEqual(fixture["artifact_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertTrue(fixture["real_windows_makeappx_invoked"])
        self.assertTrue(fixture["identity_fixture_only"])
        self.assertTrue(fixture["version_fixture_only"])
        self.assertFalse(p["product_msix_created"])
        self.assertEqual(self.current["first_unconnected_interval"]["status"], "BLOCKED_ON_CURRENT_SOURCE_APPROVED_IDENTITY_AND_AUTHORITATIVE_VERSION")


if __name__ == "__main__":
    unittest.main()


class CurrentLiveProductReconciliation1134Tests(unittest.TestCase):
    KEY = "latest_execution_reconciliation_20261130_1134"
    HEAD = "1b95502850a8472893b614a4617b893ffa7951e2"
    CI_RUNS = [46260234013, 46260234017, 46260234018]

    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        historical_raw = subprocess.run(
            ["git", "cat-file", "-p", "89ed08b797e7834e6e070e811b67573a9bf166b4"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(historical_raw.decode("utf-8"))
        cls.obs = cls.ledger[cls.KEY]

    def test_canonical_blob_and_append_only_pointer(self):
        assert_current_ledger_and_historical_2140_snapshot(self, self.ledger_raw)
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261130_1134"], self.KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261130_1332")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_2058"],
                         "latest_execution_reconciliation_20261129_2058")
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_20261129_2058"]["pr165"]["head_sha"],
            "4b03d3d432fd10ea84f187a938ff7a6e08c7979f",
        )
        self.assertEqual(self.obs["pr165"]["head_sha"], self.HEAD)
        self.assertEqual([x["run_id"] for x in self.obs["pr165"]["exact_head_ci"]], self.CI_RUNS)
        self.assertTrue(all(x["head_sha"] == self.HEAD and x["exact_head"] is True
                            and x["conclusion"] == "success"
                            for x in self.obs["pr165"]["exact_head_ci"]))

    def test_transport_ci_is_not_product_e2e(self):
        p = self.obs["pr165"]
        self.assertEqual(self.obs["status"], "PASS_EXACT_HEAD_ALL_THREE_RUNS__PRODUCT_E2E_HOLD")
        self.assertEqual(p["head_ahead_by"], 420)
        self.assertEqual(p["product_code_to_current_head_commits"], 74)
        self.assertIs(p["product_source_paths_changed_since_product_code_head"], False)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertIs(p["real_msix"], False)
        self.assertIs(p["github_backlog_receipt"], False)
        self.assertIs(p["local_pull_receipt"], False)
        self.assertIs(p["local_checker_receipt"], False)
        self.assertIs(p["local_gui_install_receipt"], False)
        self.assertEqual(self.obs["transport_contract"]["status"],
                         "IMPLEMENTED_FAIL_CLOSED__EXACT_HEAD_CI_PASS__NO_REAL_PRODUCT_MSIX")
        self.assertEqual(self.obs["transport_contract"]["synthetic_fixture_scope"],
                         "TRANSPORT_PREFLIGHT_ONLY__E2E_PASS_FALSE")
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)

    def test_focus_and_file_current_source_identity_and_version_gates(self):
        focus = self.obs["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"],
                         "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(focus["identity"]["tracked_identity_source_sha"],
                         "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertIs(focus["identity"]["current_source_reuse_allowed"], False)
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(focus["current_source_request"]["official_identity_status"], "UNVERIFIED")
        self.assertIs(focus["real_msix"], False)

        file_product = self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(file_product["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(file_product["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIs(file_product["identity"]["current_source_reuse_allowed"], False)
        self.assertIsNone(file_product["package_version"])
        self.assertIs(file_product["real_msix"], False)
        self.assertEqual(file_product["pr95_pr115_divergence"], "DIVERGED_2_AHEAD_2_BEHIND")

        self.assertEqual(
            self.obs["first_unconnected_interval"]["status"],
            "BLOCKED_ON_CURRENT_SOURCE_APPROVED_IDENTITY_AND_AUTHORITATIVE_VERSION",
        )
        self.assertIs(self.obs["authoritative_version_discovery"]["version_inferred"], False)
        self.assertEqual(
            self.obs["authoritative_version_discovery"]["decision"],
            "KEEP_CURRENT_SOURCE_IDENTITY_AND_AUTHORITATIVE_VERSION_HOLD__DO_NOT_INFER_OR_WRITE",
        )

    def test_pr161_pr171_pins_and_store_safety_remain_closed(self):
        self.assertEqual(self.obs["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.obs["pr161"]["conclusion"], "success")
        self.assertEqual(self.obs["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.obs["pr171"]["conclusion"], "success")
        self.assertEqual(self.obs["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertIs(self.obs["pr171"]["dry_run_started"], False)
        self.assertIs(self.obs["pr171"]["live_started"], False)
        self.assertEqual(self.obs["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertIs(self.ledger["store_submission_allowed"], False)
        self.assertIs(self.ledger["certification_allowed"], False)
        self.assertIs(self.ledger["publish_allowed"], False)
        self.assertIs(self.obs["safety"]["repositories_12_24_touched"], False)
        self.assertIs(self.obs["safety"]["png_generation_or_modification"], False)

    def test_local_code_sync_is_not_inferred_from_cloud_ci(self):
        sync = self.obs["local_code_sync_receipt_status"]
        self.assertEqual(sync["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertIs(sync["cloud_ci_promoted_to_local_pass"], False)
