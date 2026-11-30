import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER_BLOB = "c8a967bc02a471d30cf5ecc9b04e1f6d9ba16934"
LEDGER_BYTES = 2554483
LEDGER_KEY = "latest_execution_reconciliation_20261129_2058"
PR165_HEAD = "1b95502850a8472893b614a4617b893ffa7951e2"
PR230_HEAD = "72b490f5cce22c3cff4001c56ff3b4c91fdf2603"
PR231_HEAD = "bd27da5c604ca58d0000ada71d5db69761cc2348"
PR234_HEAD = "b0eab722ba89f3cca1df08ad376f47ebb935655c"
PR165_RUNS = [46260234013, 46260234017, 46260234018]
PR230_RUNS = [46269562792, 46269562761, 46269562770]
PR231_RUNS = [46279172484, 46279172500, 46279172493]
PR234_RUNS = [46329980439, 46329980425, 46329980325]


class CurrentLiveE2EReconciliation1032Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger_raw = raw
        cls.ledger = json.loads(raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_1032.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_1032.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_byte_identical_and_historical_pointer_is_preserved(self):
        digest = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + b"\0" + self.ledger_raw
        ).hexdigest()
        self.assertEqual(len(self.ledger_raw), LEDGER_BYTES)
        self.assertEqual(digest, LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], LEDGER_KEY)
        self.assertEqual(
            self.ledger[LEDGER_KEY]["pr165"]["head_sha"],
            "4b03d3d432fd10ea84f187a938ff7a6e08c7979f",
        )
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["canonical_ledger"]["blob_sha"], LEDGER_BLOB)
        self.assertFalse(self.overlay["canonical_ledger"]["modified_by_this_overlay"])

    def test_pr165_current_head_and_exact_head_ci_are_reconciled(self):
        p = self.overlay["lineage"]["pr165"]
        self.assertEqual(p["head_sha"], PR165_HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR165_RUNS)
        self.assertTrue(all(
            x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["exact_head_ci"][2]["platforms"], [
            {"platform": "windows-latest", "tests": 744},
            {"platform": "ubuntu-latest", "tests": 744},
        ])
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for key in ("real_product_msix", "github_backlog_receipt", "physical_local_pull_receipt",
                    "windows_checker_product_receipt", "gui_install_receipt"):
            self.assertFalse(p[key])

    def test_pr230_transport_checker_contract_is_exact_head_tested_but_not_product_e2e(self):
        p = self.overlay["lineage"]["pr230"]
        self.assertEqual(p["base_sha"], PR165_HEAD)
        self.assertEqual(p["head_sha"], PR230_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (3, 0))
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR230_RUNS)
        self.assertTrue(all(
            x["head_sha"] == PR230_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["transport_contract"],
                         "IMPLEMENTED__GITHUB_ARCHIVE_CUSTODY_TO_CREATE_ONLY_LOCAL_SHA_RECEIPT_TO_LOCAL_PULL_TO_CHECKER_INPUT_GATE")
        self.assertFalse(p["real_product_msix_created"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr231_local_identity_intake_is_contract_only_until_external_identity_arrives(self):
        p = self.overlay["lineage"]["pr231"]
        self.assertEqual(p["base_sha"], PR230_HEAD)
        self.assertEqual(p["head_sha"], PR231_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (13, 0))
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR231_RUNS)
        self.assertTrue(all(
            x["head_sha"] == PR231_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["local_no_secret_identity_intake"], "IMPLEMENTED__SYNTHETIC_FIXTURES_ONLY")
        self.assertFalse(p["external_current_source_identity_received"])
        self.assertFalse(p["authoritative_four_part_version_received"])
        self.assertFalse(p["makeappx_invoked"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr234_is_the_exact_current_snapshot_parent_and_all_three_ci_runs_pass(self):
        p = self.overlay["lineage"]["pr234"]
        self.assertEqual(p["base_sha"], PR231_HEAD)
        self.assertEqual(p["head_sha"], PR234_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (1, 0))
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR234_RUNS)
        self.assertTrue(all(
            x["head_sha"] == PR234_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["exact_head_ci"][2]["platforms"], [
            {"platform": "ubuntu-latest", "tests": 805},
            {"platform": "windows-latest", "tests": 805, "skipped": 3},
        ])
        self.assertEqual(p["reconciliation_regression_0032"]["custody_tests"], 10)
        self.assertEqual(p["reconciliation_regression_0032"]["transport_tests"], 10)
        self.assertEqual(p["reconciliation_regression_0032"]["offline_qa"], "PASS")
        self.assertTrue(all(x["artifact_count"] == 0 for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr161_and_pr171_are_directly_pinned_but_their_runs_are_not_exact_head_ci(self):
        p161 = self.overlay["lineage"]["pr161"]
        p171 = self.overlay["lineage"]["pr171"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p161["workflow_run_id"], 42712757936)
        self.assertEqual(p171["workflow_run_id"], 44437197470)
        self.assertEqual(p161["workflow_conclusion"], "success")
        self.assertEqual(p171["workflow_conclusion"], "success")
        self.assertFalse(p161["exact_head_checkout_verified"])
        self.assertFalse(p171["exact_head_checkout_verified"])

    def test_focus_identity_is_stale_and_authoritative_version_is_absent(self):
        p = self.overlay["current_source_recheck"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertTrue(p["approved_identity_file_present"])
        self.assertEqual(p["approved_identity_blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(p["approved_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(p["approved_identity_verified_source_sha"], p["approved_identity_source_sha"])
        self.assertEqual(p["approved_identity_expected_head_sha"], p["approved_identity_source_sha"])
        self.assertEqual(p["current_identity_binding"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(p["current_source_official_identity_return_received"])
        self.assertFalse(p["approved_identity_version_field_present"])
        self.assertIsNone(p["authoritative_four_part_package_version"])
        self.assertEqual(p["package_version_gate"], "HOLD")
        self.assertFalse(p["manifest_version_present"])
        self.assertEqual(p["current_source_package_request_readback"], "404_NOT_FOUND")
        self.assertEqual(p["store_assets_owner"], "00")
        self.assertTrue(p["visual_signoff"] == "PASS")
        self.assertFalse(p["asset_generation_or_modification_by_this_run"])

    def test_file_integrity_identity_and_version_are_missing_and_divergence_is_preserved(self):
        p = self.overlay["current_source_recheck"]["file_integrity_ledger"]
        self.assertEqual(p["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(p["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["authoritative_four_part_package_version"])
        self.assertFalse(p["manifest_version_present"])
        self.assertEqual(p["current_source_package_request_readback"], "404_NOT_FOUND")
        self.assertEqual(p["pr95_pr115_divergence"], "DIVERGED_2_AHEAD_2_BEHIND")
        self.assertEqual(p["store_assets_owner"], "00")
        self.assertEqual(p["asset_staging_map_status"], "PASS_MAPPING_ONLY")
        self.assertEqual(p["msix_asset_embedding"], "NOT_VERIFIED")
        self.assertFalse(p["asset_generation_or_modification_by_this_run"])

    def test_prism_identity_is_not_reused_and_signal_remains_functionally_held(self):
        prism = self.overlay["remaining_products"]["prism_route_3d"]
        signal = self.overlay["remaining_products"]["signal_sprint"]
        self.assertEqual(prism["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertEqual(prism["current_source_identity_rebind"], "HOLD")
        self.assertFalse(prism["old_identity_cas_reuse_allowed"])
        self.assertEqual(prism["physical_qa_sessions"], "0/6")
        self.assertTrue(signal["functional_hold"])
        self.assertFalse(signal["real_windows_uia_pass"])
        self.assertFalse(signal["real_msixvc"])

    def test_real_product_pipeline_and_store_authority_remain_fail_closed(self):
        p = self.overlay["pipeline"]
        self.assertTrue(p["synthetic_fixtures_only"])
        for key in ("real_product_msix", "github_backlog_receipt", "physical_local_pull_receipt",
                    "windows_checker_product_receipt", "gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test"]["dry_run_started"])
        self.assertFalse(self.overlay["store_upload_test"]["live_started"])
        self.assertFalse(self.overlay["e2e_pass"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "partner_center_write", "identity_write", "version_write",
                    "merge_allowed", "force_push_allowed", "main_release_write_allowed",
                    "repositories_12_24_touched", "png_generation_or_modification", "product_source_changed"):
            self.assertFalse(self.overlay["safety"][key])

    def test_queue_and_overlay_share_the_same_observation_and_priority(self):
        self.assertEqual(self.queue["generated_at"], self.overlay["observed_at_utc"])
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["pr165_head_sha"], PR165_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr230_head_sha"], PR230_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr231_head_sha"], PR231_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr234_head_sha"], PR234_HEAD)
        self.assertEqual(self.queue["priority"][0]["product"], "Focus Session Desk")
        self.assertEqual(self.queue["priority"][0]["current_identity_binding"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIsNone(self.queue["priority"][0]["authoritative_four_part_package_version"])
        self.assertEqual(self.queue["priority"][1]["product"], "File Integrity Ledger")
        self.assertEqual(self.queue["priority"][1]["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(self.queue["e2e_pass"])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])

    def test_snapshot_lineage_does_not_embed_its_own_commit_sha(self):
        expected_parent = PR234_HEAD
        for record in (self.overlay, self.queue):
            self.assertEqual(record["snapshot_lineage"]["snapshot_parent_sha"], expected_parent)
            self.assertIsNone(record["snapshot_lineage"]["snapshot_commit_sha"])


if __name__ == "__main__":
    unittest.main()
