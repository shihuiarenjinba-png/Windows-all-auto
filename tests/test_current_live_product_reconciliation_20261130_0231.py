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


class CurrentLiveProductReconciliation0231Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_0231.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_0231.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_unchanged_and_historical_pointer_is_preserved(self):
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + bytes([0]) + self.ledger_raw
        ).hexdigest()
        self.assertEqual(len(self.ledger_raw), LEDGER_BYTES)
        self.assertEqual(actual, LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], LEDGER_KEY)
        self.assertEqual(self.ledger[LEDGER_KEY]["pr165"]["head_sha"], "4b03d3d432fd10ea84f187a938ff7a6e08c7979f")
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertFalse(self.overlay["canonical_ledger"]["modified_by_this_overlay"])

    def test_pr165_current_tip_and_exact_head_ci_are_reconciled(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["current_branch_tip_sha"], PR165_HEAD)
        self.assertEqual(p["canonical_snapshot_head_sha"], "4b03d3d432fd10ea84f187a938ff7a6e08c7979f")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46260234013, 46260234017, 46260234018])
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for key in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])

    def test_pr230_is_directly_stacked_and_exact_head_ci_passes(self):
        p = self.overlay["pr230"]
        self.assertEqual(p["head_sha"], PR230_HEAD)
        self.assertEqual(p["base_sha"], PR165_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (3, 0))
        self.assertTrue(p["draft"])
        self.assertFalse(p["merged"])
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46269562792, 46269562761, 46269562770])
        self.assertTrue(all(x["head_sha"] == PR230_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertFalse(p["product_source_paths_changed"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr231_current_tip_not_older_implementation_commit_is_pinned(self):
        p = self.overlay["pr231"]
        self.assertEqual(p["head_sha"], PR231_HEAD)
        self.assertEqual(p["base_sha"], PR230_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (13, 0))
        self.assertTrue(p["draft"])
        self.assertFalse(p["merged"])
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46279172484, 46279172500, 46279172493])
        self.assertTrue(all(x["head_sha"] == PR231_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][2]["platforms"], [
            {"platform": "ubuntu-latest", "tests": 795},
            {"platform": "windows-latest", "tests": 795, "skipped": 3},
        ])
        self.assertEqual(len(p["changed_files"]), 8)
        self.assertFalse(p["product_source_paths_changed"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr161_and_pr171_runs_are_not_mislabeled_as_exact_head_ci(self):
        for key, head, checkout in (
            ("pr161", "71d9c2125b6aed44a86ca1872d48ad19963f3e63", "3e1eed118ef387e32de9d33834e44a5cad3255e4"),
            ("pr171", "764721021f13be96364529650b44fb439770bac9", "9e9389387731b9d532ebe843181bfe92ba0dbeea"),
        ):
            item = self.overlay[key]
            self.assertEqual(item["current_head_sha"], head)
            self.assertTrue(item["current_head_confirmed_from_pr_metadata"])
            self.assertEqual(item["workflow_run"]["conclusion"], "success")
            self.assertEqual(item["workflow_run"]["checked_out_sha"], checkout)
            self.assertEqual(item["workflow_run"]["checked_out_ref_kind"], "PULL_REQUEST_MERGE_REF")
            self.assertFalse(item["workflow_run"]["exact_head_checkout"])

    def test_local_no_secret_intake_is_pinned_but_not_executed_for_a_product(self):
        intake = self.overlay["local_identity_intake"]
        producer = self.overlay["factory_producer"]
        self.assertEqual(intake["implementation_head"], PR231_HEAD)
        self.assertEqual(intake["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(intake["synthetic_fixtures_only"])
        self.assertTrue(intake["external_identity_file_required"])
        self.assertTrue(intake["no_github_secret_or_token_required"])
        self.assertTrue(intake["authoritative_four_part_version_required"])
        self.assertFalse(intake["actual_external_identity_received"])
        self.assertFalse(intake["real_product_msix_created"])
        self.assertEqual(producer["pr144"]["head_sha"], "bbbfcf35fac714916b470178647c9e04ed3dc6ec")
        self.assertTrue(producer["pr144"]["pr231_pinned_cli_blob_match"])

    def test_focus_and_file_integrity_remain_delivery_held(self):
        focus = self.overlay["products"]["focus_session_desk"]
        file_item = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(focus["identity"]["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(focus["identity"]["current_source_official_identity_return_received"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["market_fit"]["score"], 47)
        self.assertFalse(focus["market_fit"]["sale_ready"])
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(focus["store_assets"]["modified_by_36"])
        self.assertEqual(file_item["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(file_item["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_item["package_version"])
        self.assertEqual(file_item["market_fit"]["score"], 60)
        self.assertEqual(file_item["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual((file_item["pr95_pr115_divergence"]["pr95_ahead_by"], file_item["pr95_pr115_divergence"]["pr115_ahead_by"]), (2, 2))
        self.assertFalse(file_item["real_msix"])

    def test_prism_and_signal_sprint_remain_held(self):
        prism = self.overlay["products"]["prism_route_3d"]
        signal = self.overlay["products"]["signal_sprint"]
        self.assertEqual(prism["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertEqual(prism["current_source_identity_rebind"], "HOLD")
        self.assertFalse(prism["old_identity_cas_reuse_allowed"])
        self.assertEqual(prism["physical_qa_sessions"], "0/6")
        self.assertTrue(signal["functional_hold"])
        self.assertFalse(signal["real_windows_uia_pass"])
        self.assertFalse(signal["real_msixvc"])

    def test_pipeline_store_permissions_and_local_receipts_remain_fail_closed(self):
        pipeline = self.overlay["pipeline"]
        for key in ("real_product_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_product_receipt", "local_gui_install_receipt", "e2e_pass"):
            self.assertFalse(pipeline[key])
        self.assertEqual(pipeline["product_e2e_status"], "HOLD")
        local = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(local["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "partner_center_write", "identity_write", "version_write", "merge_allowed", "force_push_allowed", "main_release_write_allowed", "repositories_12_24_touched", "png_generation_or_modification", "product_source_changed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertFalse(self.queue["e2e_pass"])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])

    def test_queue_and_overlay_share_exact_current_heads_and_canonical_pointer(self):
        source = self.queue["source_observation"]
        self.assertEqual(source["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(source["canonical_ledger_latest_key"], LEDGER_KEY)
        self.assertEqual(source["pr165_head_sha"], PR165_HEAD)
        self.assertEqual(source["pr230_head_sha"], PR230_HEAD)
        self.assertEqual(source["pr231_head_sha"], PR231_HEAD)
        self.assertEqual(self.queue["status"], "HOLD_PRODUCT_E2E__PR165_PR230_PR231_EXACT_HEAD_CONTRACT_CI_PASS")
        self.assertEqual(self.queue["priority"][0]["product"], "Focus Session Desk")
        self.assertEqual(self.queue["priority"][1]["product"], "File Integrity Ledger")


if __name__ == "__main__":
    unittest.main()
