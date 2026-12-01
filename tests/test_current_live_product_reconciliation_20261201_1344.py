"""Current live PR165 / product-lane reconciliation at 2026-12-01 13:44 JST."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBS = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261201_1344.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261201_1344.json").read_text(encoding="utf-8"))
LEDGER_TEXT = (ROOT / "ops/active_e2e_handoff.json").read_text(encoding="utf-8")
LEDGER = json.loads(LEDGER_TEXT)
KEY = "latest_execution_reconciliation_20261201_1344"
HEAD = "9efb377407103dc3083d5d7e3f0bc2cf44d1e6eb"
LEDGER_APPEND_COMMIT = "117fe514ce67b124dd2010e889410f24d83976dc"
PREVIOUS_LEDGER_BLOB = "15a0120f1597c3c28ed4c1fa026faeab7a4b449f"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


class CurrentLiveProductReconciliation1344(unittest.TestCase):
    def test_pr165_live_head_ci_is_exact_and_not_product_e2e(self):
        p = OBS["pr165"]
        self.assertEqual(p["head_sha"], HEAD)
        self.assertEqual(p["parent_sha"], "ffa7667397f4fe71e840a8d17c7ffa025a15ea06")
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (522, 0))
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual({x["run_id"] for x in p["exact_head_ci"]}, {46555439097, 46555439234, 46555439249})
        for run in p["exact_head_ci"]:
            self.assertEqual(run["head_sha"], HEAD)
            self.assertTrue(run["exact_head"])
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["artifact_count"], 0)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])
        self.assertFalse(p["store_submission_allowed"])
        self.assertFalse(p["certification_allowed"])
        self.assertFalse(p["publish_allowed"])

    def test_canonical_ledger_is_append_only_and_historical_pointers_survive(self):
        canonical = OBS["canonical_ledger_reconciliation"]
        self.assertEqual(canonical["previous_ledger_blob_sha"], PREVIOUS_LEDGER_BLOB)
        self.assertEqual(git("rev-parse", f"{LEDGER_APPEND_COMMIT}:ops/active_e2e_handoff.json"), canonical["canonical_ledger_blob_sha"])
        self.assertEqual(git("rev-parse", "HEAD:ops/active_e2e_handoff.json"), canonical["canonical_ledger_blob_sha"])
        self.assertEqual(len(LEDGER_TEXT.encode("utf-8")), canonical["canonical_ledger_bytes"])
        self.assertEqual(LEDGER["latest_execution_reconciliation_key_20261201_1344"], KEY)
        self.assertEqual(json.loads(LEDGER[KEY])["pr165"]["head_sha"], HEAD)
        self.assertEqual(LEDGER["latest_execution_reconciliation_key_20261201_1032"], "latest_execution_reconciliation_20261201_1032")
        self.assertEqual(LEDGER["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_0835")
        self.assertEqual(LEDGER["e2e_status"], "HOLD")
        self.assertIs(LEDGER["e2e_pass"], False)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertIs(LEDGER[key], False)

    def test_pr161_direct_branch_and_exact_head_ci_are_verified(self):
        p = OBS["pr161"]
        self.assertEqual(p["branch_head_sha"], p["head_sha"])
        self.assertEqual(p["branch_ref_compare_status"], "IDENTICAL")
        self.assertEqual(p["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(p["conclusion"], "success")
        self.assertEqual([x["tests_run"] for x in p["jobs"]], [493, 493])
        self.assertEqual(p["scope"], "Identity-state classification / Offline QA only; not product E2E")

    def test_pr171_store_bridge_has_no_eligible_fresh_unsold_product(self):
        p = OBS["pr171"]
        self.assertEqual(p["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p["conclusion"], "success")
        self.assertEqual(p["eligible_fresh_unsold_products"], 0)
        self.assertFalse(p["dry_run_started"])
        self.assertFalse(p["live_started"])
        self.assertTrue(p["windows_automator_pin"]["branch_head_advanced_beyond_pin"])
        self.assertFalse(p["windows_automator_pin"]["revalidated_this_run"])

    def test_focus_remains_delivery_hold_with_stale_identity_and_no_version(self):
        p = OBS["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(p["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(p["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(p["current_source_official_identity_return_received"])
        self.assertIsNone(p["package_version"])
        self.assertEqual(p["export_marker_status"], "404_NOT_FOUND")
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["store_assets_owner"], "00")
        self.assertFalse(p["png_bytes_modified_by_36"])

    def test_file_integrity_remains_preidentity_and_qa_fixture_is_not_product_msix(self):
        p = OBS["products"]["file_integrity_ledger"]
        self.assertEqual(p["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(p["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(p["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(p["candidate_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["package_version"])
        self.assertEqual((p["pr95_pr115_divergence"]["ahead_by"], p["pr95_pr115_divergence"]["behind_by"]), (2, 2))
        self.assertEqual(p["preflight_status"], "PASS_QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertEqual(p["qa_fixture_makeappx"], "PASS")
        self.assertTrue(p["qa_fixture_only_not_product"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertEqual(p["store_assets_owner"], "00")
        self.assertFalse(p["png_bytes_modified_by_36"])

    def test_pr242_is_not_mergeable_and_cloud_sync_is_not_local_receipt(self):
        p = OBS["pr242"]
        self.assertFalse(p["mergeable"])
        self.assertEqual((p["compare_to_pr165"]["ahead_by"], p["compare_to_pr165"]["behind_by"]), (5, 61))
        self.assertEqual(len(p["unique_commits"]), 5)
        self.assertEqual(p["changed_file_count"], 26)
        self.assertFalse(p["review"]["restack_performed"])
        sync = OBS["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD_LOCAL_WINDOWS_EXECUTION_NOT_AVAILABLE")
        self.assertEqual(sync["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertFalse(sync["manifest_is_execution_receipt"])
        self.assertFalse(sync["cloud_task_scheduler_execution_is_local_receipt"])

    def test_real_transport_contract_and_first_unconnected_interval_are_distinct(self):
        p = OBS["transport_contract"]
        self.assertTrue(p["real_api_artifact_run_archive_local_bytes_verification"])
        self.assertFalse(p["real_product_msix_received"])
        self.assertFalse(p["github_backlog_receipt"])
        self.assertFalse(p["local_pull_receipt"])
        self.assertFalse(p["local_checker_receipt"])
        self.assertEqual(OBS["first_unconnected_interval"]["status"], "UPSTREAM_IDENTITY_AND_VERSION_TO_REAL_PRODUCT_MSIX")
        self.assertIn("create-only local archive custody receipt", p["pr165_local_pull_gap"])
        self.assertIn("require independent local archive custody receipt", p["pr165_checker_gap"])

    def test_priority_queue_keeps_existing_products_only_and_store_guards_closed(self):
        self.assertFalse(QUEUE["new_product_generation_allowed"])
        self.assertEqual([x["product"] for x in QUEUE["priority"]],
                         ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(QUEUE[key], False)
        self.assertFalse(OBS["safety"]["repositories_12_24_touched"])
        self.assertFalse(OBS["safety"]["product_source_paths_changed"])
        self.assertFalse(OBS["safety"]["png_bytes_modified_by_36"])


if __name__ == "__main__":
    unittest.main()
