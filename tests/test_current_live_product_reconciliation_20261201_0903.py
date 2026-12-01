import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = "latest_execution_reconciliation_20261201_0835"
SUPPLEMENTAL_KEY = "supplemental_current_head_20261201_0903"
OBSERVED_HEAD = "6ec95fe90f02373b6135885462c468c69d0b2825"
PREVIOUS_HEAD = "1f89d9dbeba6d40609980eea7ae472c9306b2012"
LEDGER_BLOB_SHA = "4e48a56268f0598e9fda36faddb23e59c55b03ee"
LEDGER_BYTES = 2992871
EXPECTED_RUN_IDS = [46541203357, 46541203389, 46541203331]
FOCUS_SOURCE_SHA = "b6b69464a9c7450489338bc7542fd22cf190ed42"
FILE_FORMAL_SOURCE_SHA = "33d612be2774ac155ea3d85289ec5cb7981c81c1"
FILE_CANDIDATE_SOURCE_SHA = "632d68e490cdc7ef4eaff90791c4411015c9d47d"


def read_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_text(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


class CurrentLiveProductReconciliation202612010903Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = read_json("ops/active_e2e_handoff.json")
        cls.overlay = read_json("ops/active_e2e_handoff_overlay_20261201_0903.json")
        cls.queue = read_json("ops/completion_rush_queue_20261201_0903.json")
        cls.focus = cls.overlay["products"]["focus_session_desk"]
        cls.integrity = cls.overlay["products"]["file_integrity_ledger"]

    def test_canonical_pointer_is_preserved_and_overlay_is_supplemental(self):
        CURRENT_KEY = "latest_execution_reconciliation_20261201_1136"
        current_key = self.ledger["current_execution_reconciliation_key"]
        self.assertEqual(current_key, self.ledger["latest_execution_reconciliation_key"])
        self.assertIn(CURRENT_KEY, self.ledger)
        self.assertIn(current_key, self.ledger)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_0835"], KEY)
        self.assertIn(KEY, self.ledger)
        self.assertEqual(self.ledger[KEY]["pr165"]["head_sha"], PREVIOUS_HEAD)
        self.assertEqual(self.overlay["record_type"], "SUPPLEMENTAL_CURRENT_HEAD_RECONCILIATION")
        self.assertEqual(self.overlay["reconciles_against"], KEY)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["supplemental_observation_key"], SUPPLEMENTAL_KEY)
        reconciliation = self.overlay["canonical_ledger_reconciliation"]
        self.assertEqual(reconciliation["status"], "UNCHANGED__SUPPLEMENTAL_OVERLAY_ONLY")
        self.assertIs(reconciliation["canonical_ledger_mutated_this_run"], False)
        self.assertIs(reconciliation["pointer_advanced"], False)
        self.assertIs(reconciliation["historical_entries_preserved"], True)
        self.assertEqual(self.overlay["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_bytes"], LEDGER_BYTES)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["supplemental_observation_key"], SUPPLEMENTAL_KEY)

    def test_canonical_ledger_git_object_is_exact_and_parent_head_is_retained(self):
        # The 09:03 supplemental observation deliberately points to the
        # immutable 08:35 ledger blob. The current HEAD has a later append-only
        # reconciliation, so verify the historical blob at its snapshot commit.
        current_blob = git_text("rev-parse", "HEAD:ops/active_e2e_handoff.json")
        snapshot_commit = self.overlay["canonical_ledger_commit_sha"]
        self.assertEqual(
            git_text("rev-parse", f"{snapshot_commit}:ops/active_e2e_handoff.json"),
            LEDGER_BLOB_SHA,
        )
        self.assertNotEqual(current_blob, LEDGER_BLOB_SHA)
        self.assertEqual(git_text("cat-file", "-t", LEDGER_BLOB_SHA), "blob")
        self.assertEqual(int(git_text("cat-file", "-s", LEDGER_BLOB_SHA)), LEDGER_BYTES)
        self.assertEqual(self.overlay["canonical_ledger_commit_sha"],
                         "c74b00d426632121770a18f5a7a9d3b61861e303")
        # Retain the immutable snapshot commit object without treating an
        # API-reported historical comparison as a local ancestry receipt.
        subprocess.run(
            ["git", "fetch", "--no-tags", "origin", OBSERVED_HEAD],
            cwd=ROOT, check=True, capture_output=True,
        )
        self.assertEqual(git_text("cat-file", "-t", OBSERVED_HEAD), "commit")

    def test_pr165_live_head_ci_pass_is_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], OBSERVED_HEAD)
        self.assertEqual(pr["current_branch_head_sha"], OBSERVED_HEAD)
        self.assertEqual(pr["previous_snapshot_head_sha"], PREVIOUS_HEAD)
        self.assertEqual(pr["head_ahead_by"], 507)
        self.assertEqual(pr["head_behind_by"], 0)
        self.assertEqual(pr["delta_from_previous_snapshot"]["ahead_by"], 19)
        self.assertEqual(pr["product_code_head_sha"], "71f07b71bf13374f78320fb1e5f9882c8f37b63e")
        self.assertEqual(pr["product_code_to_current_head_commits"], 161)
        self.assertIs(pr["product_source_paths_changed_since_product_code_head"], False)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], EXPECTED_RUN_IDS)
        self.assertEqual(pr["current_branch_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["current_branch_head_ci_run_ids"], EXPECTED_RUN_IDS)
        self.assertEqual(pr["workflow_artifact_count"], 0)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], OBSERVED_HEAD)
            self.assertIs(run["exact_head"], True)
            self.assertEqual(run["conclusion"], "success")
            self.assertIn("EXACT_HEAD_CHECKOUT=" + OBSERVED_HEAD, json.dumps(run))
            self.assertEqual(run["artifacts"], [])
        offline = next(r for r in pr["exact_head_ci"] if r["workflow"] == "Windows-all-auto Offline QA")
        self.assertEqual({job["tests_run"] for job in offline["jobs"]}, {815})
        self.assertEqual({job["conclusion"] for job in offline["jobs"]}, {"success"})
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt",
                      "local_checker_receipt", "local_gui_install_receipt"):
            self.assertIs(pr[field], False)

    def test_focus_current_source_has_stale_identity_and_no_authoritative_version(self):
        self.assertEqual(self.focus["current_source_pr"], 94)
        self.assertEqual(self.focus["current_source_sha"], FOCUS_SOURCE_SHA)
        self.assertEqual(self.focus["current_source_request"]["request_id"],
                         "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(self.focus["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(self.focus["current_source_request"]["artifact_id"], 15166202971)
        self.assertEqual(self.focus["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(self.focus["current_source_request"]["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(self.focus["current_source_request"]["package_version"])
        identity = self.focus["identity"]
        self.assertIs(identity["tracked_file_present"], True)
        self.assertEqual(identity["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(identity["tracked_request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertEqual(identity["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIs(identity["current_source_reuse_allowed"], False)
        self.assertIs(identity["current_source_official_return_received"], False)
        self.assertEqual(self.focus["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")
        self.assertIsNone(self.focus["package_version"])
        self.assertIs(self.focus["real_msix"], False)
        direct = self.overlay["direct_source_readback_20261201_0903"]["focus_session_desk"]
        self.assertEqual(direct["manifest_fields"], ["slug", "kind", "entry"])
        self.assertIs(direct["manifest_package_version_present"], False)
        self.assertEqual(direct["request_marker_status"], "404_NOT_FOUND")

    def test_file_integrity_pr160_is_only_a_preidentity_candidate(self):
        self.assertEqual(self.integrity["formal_source_pr"], 115)
        self.assertEqual(self.integrity["formal_source_sha"], FILE_FORMAL_SOURCE_SHA)
        candidate = self.integrity["candidate_source"]
        self.assertEqual(candidate["pr"], 160)
        self.assertEqual(candidate["head_sha"], FILE_CANDIDATE_SOURCE_SHA)
        self.assertEqual(candidate["request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertEqual(candidate["request_artifact_id"], 15375744468)
        direct = self.overlay["direct_source_readback_20261201_0903"]["file_integrity_ledger"]
        self.assertEqual(direct["candidate_exe_artifact_id"], 15377190763)
        self.assertEqual(direct["candidate_exe_artifact_sha256"], "76cdd2ac6d36059e0d2d3caefc32a30d1975b958ea132fa14a7f21cd05112928")
        self.assertEqual(direct["candidate_gui_artifact_id"], 15375919553)
        self.assertEqual(direct["candidate_gui_artifact_sha256"], "2099cb51828a72caffe8516bb053c01e02e4e90242111c832bcc92ec484bb0f5")
        self.assertIs(direct["these_are_msix"], False)
        self.assertEqual(candidate["status"], "DRY_RUN")
        self.assertEqual(candidate["package_status"], "NOT_BUILT")
        self.assertEqual(candidate["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["approved_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(self.integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(self.integrity["pr95_pr115_divergence"]["pr95_ahead_by"], 2)
        self.assertEqual(self.integrity["pr95_pr115_divergence"]["pr115_ahead_by"], 2)
        preflight = self.integrity["source_preflight"]
        self.assertEqual(preflight["pr"], 162)
        self.assertEqual(preflight["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertIs(preflight["product_makeappx_invoked"], False)
        self.assertIs(preflight["product_msix_created"], False)
        self.assertEqual(self.integrity["market_fit"]["provisional_score"], 60)
        self.assertEqual(self.integrity["market_fit"]["sale_threshold"], 80)
        self.assertIs(self.integrity["market_fit"]["sale_ready"], False)
        direct = self.overlay["direct_source_readback_20261201_0903"]["file_integrity_ledger"]
        self.assertEqual(direct["formal_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(direct["candidate_approved_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(direct["candidate_request_artifact_id"], 15375744468)
        self.assertIsNone(direct["candidate_package_version"])
        self.assertEqual(direct["preflight_qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")

    def test_pr161_and_pr171_exact_heads_are_still_only_offline_ci(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["branch_ref_compare_status"], "IDENTICAL")
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual({job["tests_run"] for job in pr161["jobs"]}, {493})
        self.assertIn("not product E2E", pr161["scope"])
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["branch_ref_compare_status"], "IDENTICAL")
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual({job["tests_run"] for job in pr171["jobs"]}, {626})
        self.assertTrue(pr171["store_upload_bridge_present"])
        self.assertEqual(pr171["eligible_fresh_unsold_products"], 0)
        self.assertIs(pr171["dry_run_started"], False)
        self.assertIs(pr171["live_started"], False)
        self.assertEqual(pr171["windows_automator_pin"]["commit_sha"],
                         "d3b8ed4ae7762a69d3fe2a90b64aa86ee938259b")
        self.assertIs(pr171["windows_automator_pin"]["revalidated_this_run"], False)

    def test_pr242_is_diverged_and_local_sync_manifest_is_not_a_receipt(self):
        assessment = self.overlay["pr242_restack_assessment"]
        self.assertEqual(assessment["head_sha"], "4599ac4d8b47291e342a5e24fa42b3fce43d246e")
        self.assertEqual(assessment["status"], "DIVERGED")
        self.assertEqual(assessment["ahead_by"], 5)
        self.assertEqual(assessment["behind_by"], 46)
        self.assertEqual(len(assessment["overlapping_paths"]), 7)
        manifest = assessment["local_code_sync_manifest"]
        self.assertEqual(manifest["product_count"], 1)
        self.assertEqual([item["product"] for item in manifest["products"]], ["Offline Notes Canary"])
        self.assertIs(manifest["signal_sprint_present"], False)
        self.assertIs(manifest["prism_route_3d_present"], False)
        self.assertIs(assessment["integrated_into_pr165"], False)
        self.assertIs(assessment["blind_merge_allowed"], False)
        receipt = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(receipt["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertIs(receipt["cloud_ci_promoted_to_local_pass"], False)

    def test_asset_owner_and_real_dimensions_are_preserved(self):
        assets = self.overlay["asset_dimension_contract_reconciliation_20261201_0903"]
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["png_bytes_modified_by_36"], False)
        self.assertEqual(assets["production_assets"]["focus_session_desk"]["StoreLogo"]["dimensions"], [300, 300])
        self.assertEqual(assets["production_assets"]["file_integrity_ledger"]["StoreLogo"]["dimensions"], [300, 300])
        self.assertEqual(assets["pr126_builder_expected"]["StoreLogo"], [300, 300])
        self.assertEqual(assets["pr165_transport_fixture_expected"]["StoreLogo"], [50, 50])
        self.assertIs(assets["pr165_50x50_is_synthetic_fixture_only"], True)
        self.assertIs(assets["production_intake_tested_against_real_msix"], False)

    def test_queue_keeps_existing_products_and_delivery_holds_only(self):
        self.assertIs(self.queue["new_product_generation_allowed"], False)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["supplemental_observation_key"], SUPPLEMENTAL_KEY)
        self.assertEqual(self.queue["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual([item["product"] for item in self.queue["priority"][:2]],
                         ["Focus Session Desk", "File Integrity Ledger"])
        for item in self.queue["priority"][:2]:
            self.assertEqual(item["hold_class"], "DELIVERY_HOLD")
            self.assertIs(item["functional_hold"], False)
            self.assertIs(item["product_frozen_for_package"], True)
            self.assertIs(item["real_msix"], False)
            self.assertIsNone(item["package_version"])
        self.assertIs(self.queue["store_submission_allowed"], False)
        self.assertIs(self.queue["certification_allowed"], False)
        self.assertIs(self.queue["publish_allowed"], False)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_both_transport_workflows_run_this_reconciliation(self):
        expected = [
            "ops/active_e2e_handoff_overlay_20261201_0903.json",
            "ops/completion_rush_queue_20261201_0903.json",
            "tests/test_current_live_product_reconciliation_20261201_0903.py",
            "Current live-head supplemental reconciliation 0903",
        ]
        for relative in (
            ".github/workflows/e2e-artifact-custody.yml",
            ".github/workflows/windows-e2e-transport-regression.yml",
        ):
            content = (ROOT / relative).read_text(encoding="utf-8")
            for value in expected:
                self.assertIn(value, content, relative)
        offline = (ROOT / ".github/workflows/offline-qa.yml").read_text(encoding="utf-8")
        self.assertIn("python -m unittest discover -s tests -v", offline)

    def test_store_partner_center_and_protected_repo_guards_remain_closed(self):
        safety = self.overlay["safety"]
        for field in (
            "store_submission_allowed", "certification_allowed", "publish_allowed",
            "merge_allowed", "force_push_allowed", "main_release_write_allowed",
            "partner_center_write", "identity_write", "version_write",
            "repositories_12_24_touched", "png_generation_or_modification",
            "product_source_changed", "prism_historical_identity_reused", "prism_cas_applied",
        ):
            self.assertIs(safety[field], False)
        self.assertIs(self.overlay["browser_context_readback"]["partner_center_readback_performed"], False)
        self.assertIs(self.overlay["browser_context_readback"]["partner_center_write_performed"], False)


if __name__ == "__main__":
    unittest.main()
