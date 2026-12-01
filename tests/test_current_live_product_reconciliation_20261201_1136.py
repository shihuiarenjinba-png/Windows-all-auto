import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = "latest_execution_reconciliation_20261201_1136"
LATEST_KEY = "latest_execution_reconciliation_20261201_1248"
PR165_HEAD = "9efb377407103dc3083d5d7e3f0bc2cf44d1e6eb"
PR165_RUNS = [46555439234, 46555439097, 46555439249]
PARENT_LEDGER_BLOB = "15a0120f1597c3c28ed4c1fa026faeab7a4b449f"
CURRENT_LEDGER_BLOB = "946a924ef2166e64dd881337ed5af26e73b0cc4e"
PARENT_LEDGER_BYTES = 3041540


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


class CurrentLiveProductReconciliation1136Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = read_json("ops/active_e2e_handoff_overlay_20261201_1136.json")
        cls.queue = read_json("ops/completion_rush_queue_20261201_1136.json")
        cls.ledger = read_json("ops/active_e2e_handoff.json")
        cls.latest_overlay = read_json("ops/active_e2e_handoff_overlay_20261201_1248.json")
        cls.latest_queue = read_json("ops/completion_rush_queue_20261201_1248.json")

    def test_pr165_exact_head_ci_is_green_but_product_e2e_stays_hold(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], PR165_HEAD)
        self.assertEqual(pr["head_ahead_by"], 522)
        self.assertEqual(pr["head_behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], PR165_RUNS)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], PR165_HEAD)
            self.assertIs(run["exact_head"], True)
            self.assertEqual(run["conclusion"], "success")
        offline = next(x for x in pr["exact_head_ci"] if x["workflow"] == "Windows-all-auto Offline QA")
        self.assertEqual({x["tests_run"] for x in offline["jobs"]}, {843})
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        for field in (
            "real_msix", "github_backlog_receipt", "local_pull_receipt",
            "local_checker_receipt", "local_gui_install_receipt",
        ):
            self.assertIs(pr[field], False)
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_focus_and_file_identity_version_gates_are_not_guessed(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIs(focus["identity"]["current_source_reuse_allowed"], False)
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["store_assets"]["owner"], "00")
        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(integrity["candidate_source"]["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertEqual(integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertIs(integrity["real_msix"], False)
        self.assertEqual(self.overlay["authoritative_version_discovery"]["status"],
                         "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertIs(self.overlay["authoritative_version_discovery"]["version_inferred"], False)
        self.assertEqual(
            self.overlay["authoritative_version_discovery"]["partner_center_readback"],
            "NOT_PERFORMED__ORIGINATING_AUTHENTICATED_BROWSER_CONTEXT_UNAVAILABLE",
        )

    def test_pr161_and_pr171_are_exact_offline_ci_not_product_or_store_e2e(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(p161["conclusion"], "success")
        self.assertEqual({x["tests_run"] for x in p161["jobs"]}, {493})
        self.assertIn("not product E2E", p161["scope"])
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(p171["conclusion"], "success")
        self.assertEqual({x["tests_run"] for x in p171["jobs"]}, {626})
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertIs(p171["dry_run_started"], False)
        self.assertIs(p171["live_started"], False)
        self.assertIs(p171["windows_automator_pin"]["revalidated_this_run"], False)
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)

    def test_pr242_is_not_merged_and_selected_contract_is_restacked_on_current_head(self):
        old = self.overlay["restack_assessment"]
        self.assertEqual(old["source_head_sha"], "4599ac4d8b47291e342a5e24fa42b3fce43d246e")
        self.assertEqual(old["compare_to_current_pr165_head"]["status"], "DIVERGED")
        self.assertEqual(old["compare_to_current_pr165_head"]["ahead_by"], 5)
        self.assertEqual(old["compare_to_current_pr165_head"]["behind_by"], 61)
        self.assertEqual(old["restacked_branch_base_sha"], PR165_HEAD)
        self.assertIs(old["stale_canonical_ledger_and_0708_snapshots_excluded"], True)
        self.assertIs(old["current_pr165_history_preserved"], True)
        self.assertEqual(old["exact_head_ci_status"], "PENDING_ON_RESTACKED_PR")
        self.assertEqual(self.overlay["transport_contract"]["status"],
                         "RESTACKED_FAIL_CLOSED_LOCAL_CUSTODY_AND_CHECKER_RECEIPT_GATE__EXACT_HEAD_CI_PENDING")
        self.assertIs(self.overlay["transport_contract"]["local_custody_receipt_required_before_checker"], True)
        self.assertIs(self.overlay["transport_contract"]["no_secret_identity_intake"], True)
        self.assertIs(self.overlay["transport_contract"]["cross_origin_redirect_credentials_stripped"], True)
        self.assertIs(self.overlay["transport_contract"]["real_product_msix_received"], False)
        self.assertIs(self.overlay["transport_contract"]["product_e2e_pass"], False)

    def test_append_only_canonical_ledger_pointer_and_historical_blobs(self):
        current_key = self.ledger["current_execution_reconciliation_key"]
        self.assertEqual(current_key, self.ledger["latest_execution_reconciliation_key"])
        self.assertIn(KEY, self.ledger)
        self.assertIn(current_key, self.ledger)
        if LATEST_KEY in self.ledger:
            self.assertEqual(current_key, LATEST_KEY)
        else:
            self.assertEqual(current_key, KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], current_key)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_1136"], KEY)
        self.assertEqual(self.ledger[KEY], self.overlay)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["bytes"], 3041424)
        byte_reconciliation = self.queue["source_observation"]["parent_ledger_byte_count_reconciliation"]
        self.assertEqual(byte_reconciliation["historical_overlay_recorded_bytes"], 3041424)
        self.assertEqual(byte_reconciliation["git_object_revalidated_bytes"], PARENT_LEDGER_BYTES)
        self.assertEqual(byte_reconciliation["delta_bytes"], 116)
        self.assertIs(byte_reconciliation["historical_overlay_modified"], False)
        self.assertIn("latest_execution_reconciliation_20261201_1032", self.ledger)
        self.assertIn("latest_execution_reconciliation_20261201_0835", self.ledger)
        self.assertEqual(self.ledger["updated_at_utc"], self.ledger[current_key]["observed_at_utc"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertIs(self.ledger["e2e_pass"], False)
        self.assertIs(self.ledger["store_submission_allowed"], False)
        self.assertIs(self.ledger["certification_allowed"], False)
        self.assertIs(self.ledger["publish_allowed"], False)
        self.assertEqual(git("rev-parse", "9efb377407103dc3083d5d7e3f0bc2cf44d1e6eb:ops/active_e2e_handoff.json"),
                         PARENT_LEDGER_BLOB)
        self.assertEqual(git("cat-file", "-s", PARENT_LEDGER_BLOB), str(PARENT_LEDGER_BYTES))
        self.assertEqual(git("rev-parse", "HEAD:ops/active_e2e_handoff.json"), CURRENT_LEDGER_BLOB)
        self.assertNotEqual(CURRENT_LEDGER_BLOB, PARENT_LEDGER_BLOB)
        self.assertEqual(git("cat-file", "-t", PARENT_LEDGER_BLOB), "blob")

    def test_queue_keeps_existing_products_and_delivery_holds_only(self):
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(
            [x["product"] for x in self.queue["priority"]],
            ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"],
        )
        for item in self.queue["priority"][:2]:
            self.assertEqual(item["hold_class"], "DELIVERY_HOLD")
            self.assertIs(item["functional_hold"], False)
            self.assertIs(item["product_frozen_for_package"], True)
            self.assertIsNone(item["package_version"])
            self.assertIs(item["real_msix"], False)
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], PR165_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr242_behind_by"], 61)
        self.assertEqual(self.queue["local_code_sync"]["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertIs(self.queue["local_code_sync"]["cloud_ci_promoted_to_local_pass"], False)
        self.assertIs(self.queue["transport_contract"]["real_product_msix_received"], False)
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)

    def test_restacked_files_and_workflows_include_fail_closed_regressions(self):
        required = [
            "all_auto/local_app_identity_intake.py",
            "scripts/local_handoff_pull.py",
            "scripts/local_checker_queue.py",
            "scripts/github_artifact_custody.py",
            "scripts/local_code_sync.py",
            "scripts/run_local_code_sync_task.ps1",
            "tests/test_local_app_identity_intake.py",
            "tests/test_github_artifact_redirect_security.py",
            "tests/test_local_handoff_pull.py",
            "tests/test_local_checker_queue.py",
            "tests/test_local_code_sync.py",
            "tests/test_local_code_sync_task_contract.py",
        ]
        for relative in required:
            self.assertTrue((ROOT / relative).is_file(), relative)
        for relative in (
            ".github/workflows/e2e-artifact-custody.yml",
            ".github/workflows/windows-e2e-transport-regression.yml",
        ):
            content = (ROOT / relative).read_text(encoding="utf-8")
            for phrase in (
                "Local APP Identity handoff regression",
                "Cross-origin artifact redirect security regression",
                "Local artifact pull regression",
                "Local code sync source receipt regression",
                "Local code sync task contract regression",
                "Current live product reconciliation 1136",
            ):
                self.assertIn(phrase, content, relative)

    def test_local_sync_and_store_safety_remain_closed(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD_LOCAL_WINDOWS_EXECUTION_NOT_AVAILABLE")
        self.assertEqual(sync["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertEqual(sync["manifest_product_count"], 1)
        self.assertEqual(sync["manifest_products"][0]["product"], "Offline Notes Canary")
        self.assertIs(sync["manifest_is_execution_receipt"], False)
        self.assertEqual(sync["requested_targets_missing"],
                         ["Focus Session Desk", "File Integrity Ledger", "Signal Sprint", "Prism Route 3D"])
        for field in (
            "store_submission_allowed", "certification_allowed", "publish_allowed",
            "merge_allowed", "force_push_allowed", "main_release_write_allowed",
            "partner_center_write_performed", "identity_write_performed", "version_write_performed",
            "png_bytes_modified_by_36", "product_source_paths_changed", "repositories_12_24_touched",
            "prism_historical_identity_reused", "prism_cas_applied",
        ):
            self.assertIs(self.overlay["safety"][field], False)

    def test_latest_1248_snapshot_reconciles_exact_head_ci_without_product_promotion(self):
        if LATEST_KEY not in self.ledger:
            self.skipTest("append-only 12:48 snapshot not yet added to canonical ledger")
        latest = self.ledger[LATEST_KEY]
        self.assertEqual(latest, self.latest_overlay)
        self.assertEqual(latest["pr243"]["head_sha"], "da9afcbdd50e44c238d1487320348f1cec41f7c0")
        self.assertEqual(latest["pr243"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in latest["pr243"]["exact_head_ci"]], [46571051309, 46571051318, 46571051331])
        self.assertEqual(latest["pr165"]["head_sha"], "9efb377407103dc3083d5d7e3f0bc2cf44d1e6eb")
        self.assertEqual(latest["pr165"]["product_e2e_status"], "HOLD")
        self.assertIs(latest["pr165"]["real_msix"], False)
        self.assertEqual(latest["transport_contract"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertIs(latest["transport_contract"]["real_product_msix_received"], False)
        self.assertEqual(latest["local_code_sync"]["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertEqual(latest["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(latest["store_upload_test"]["dry_run_started"])
        self.assertFalse(latest["store_upload_test"]["live_started"])
        self.assertFalse(latest["safety"]["store_submission_allowed"])
        self.assertFalse(latest["safety"]["certification_allowed"])
        self.assertFalse(latest["safety"]["publish_allowed"])
        self.assertEqual(self.latest_queue["source_observation"]["restack_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.latest_queue["source_observation"]["restack_ci_head_sha"], latest["pr243"]["head_sha"])
        self.assertEqual(self.latest_queue["source_observation"]["restack_ci_run_ids"], [46571051309, 46571051318, 46571051331])
        self.assertEqual(self.latest_queue["status"], "HOLD")


if __name__ == "__main__":
    unittest.main()
