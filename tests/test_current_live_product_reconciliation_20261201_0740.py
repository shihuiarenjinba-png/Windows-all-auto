"""Exact-head PR165, canonical-ledger, and product-delivery reconciliation for 2026-12-01 0740."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEAD = "b993aa574db061f88fb8da83ba48f2a22b727ab9"
PARENT = "7b1db69e43059c2f5e0934b6a246161da497befb"
PREVIOUS_HEAD = "2afb9793e344cfe02e8121e96210a0108b1e9ca8"
KEY = "latest_execution_reconciliation_20261201_0740"
PREVIOUS_LEDGER_BLOB = "5e998ea619b4002d656a4d3112bc3fb9c6a3f08a"
PREVIOUS_CORRECTION_BLOB = "d30d259e50955eff239d2022f168d1bc9f4ad0bc"
HISTORICAL_LEDGER_BLOB = "5ae85129ddf9a449e65732b77ec304442e50f12f"
POST_APPEND_HEAD = "b6e6ac7a5302b600985accb20d4d7636e32fe46f"
METADATA_CORRECTION_HEAD = "03e13f010f7727adc3698bbdffec13f37d198dc1"
RUNS = [46523326367, 46523326136, 46523326118]


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


class CurrentLiveProductReconciliation0740Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_text = (ROOT / "ops/active_e2e_handoff.json").read_text(encoding="utf-8")
        cls.ledger = json.loads(cls.ledger_text)
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0740.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261201_0740.json").read_text(encoding="utf-8")
        )

    def test_current_exact_head_and_partial_ci_are_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], PARENT)
        self.assertEqual((pr["head_ahead_by"], pr["head_behind_by"]), (461, 0))
        self.assertEqual(pr["previous_snapshot_head_sha"], PREVIOUS_HEAD)
        self.assertEqual(pr["delta_from_previous_snapshot"]["ahead_by"], 4)
        self.assertFalse(pr["delta_from_previous_snapshot"]["product_source_paths_changed"])
        self.assertEqual(pr["exact_head_ci_status"], "PARTIAL_FAIL_OFFLINE_QA_STALE_HISTORICAL_POINTER_ASSERTION")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUNS)
        self.assertEqual([x["conclusion"] for x in pr["exact_head_ci"]], ["success", "success", "failure"])
        self.assertTrue(all(x["head_sha"] == HEAD and x["exact_head"] for x in pr["exact_head_ci"]))
        self.assertTrue(all(x["exact_head_checkout_step"] == "success" for x in pr["exact_head_ci"]))
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.ledger[KEY]["pr165"]["head_sha"], HEAD)
        self.assertEqual(self.ledger["pr165_current_branch_head_sha"], HEAD)
        self.assertEqual(self.ledger["pr165_current_branch_head_parent_sha"], PARENT)
        self.assertEqual(self.ledger["pr165_current_branch_head_ci_status"], pr["exact_head_ci_status"])
        self.assertEqual(self.ledger["pr165_current_branch_head_ci_run_ids"], RUNS)
        self.assertEqual(self.ledger["pr165_last_verified_head_sha"], "c68adc79ecf8a0c6ad4b538146648391b1b4eddb")
        self.assertEqual(self.ledger["pr165_last_all_three_exact_head_ci_pass_sha_20261201_0740"], PREVIOUS_HEAD)
        self.assertEqual(self.ledger["pr165_current_branch_head_snapshot_commit_ci_status"], "PARTIAL_FAIL_LEGACY_LAST_VERIFIED_POINTER_ASSERTION")
        self.assertEqual(self.overlay["post_append_commit_ci"]["head_sha"], POST_APPEND_HEAD)
        self.assertEqual(self.overlay["post_append_commit_ci"]["status"], "PARTIAL_FAIL_LEGACY_LAST_VERIFIED_POINTER_ASSERTION")
        self.assertEqual(self.overlay["post_append_commit_ci"]["run_ids"], [46531720576, 46531720429, 46531720459, 46531712779])
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(pr[field])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_offline_failure_is_a_stale_historical_pointer_assertion_only(self):
        failure = self.overlay["ci_failure_analysis"]
        self.assertEqual(failure["run_id"], 46523326118)
        self.assertEqual(failure["failed_jobs"], [142217654590, 142217655014])
        self.assertEqual(
            failure["failed_test"],
            "test_current_live_product_reconciliation_20261125.CurrentLiveProductReconciliationTests.test_pr165_exact_head_ci_is_not_product_e2e",
        )
        self.assertEqual(failure["expected_parent_sha"], "5292b3bf3ef6e8cb28fcfd1fa9f4ee000975437e")
        self.assertEqual(failure["actual_parent_sha_in_0657_ledger"], "03385b8e6a9c69ba5b1926fb2b8abd77d3e65f80")
        self.assertIn("test-only", failure["scope"])

    def test_focus_and_file_integrity_remain_delivery_held_before_msix(self):
        products = self.overlay["products"]
        focus = products["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        integrity = products["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertFalse(integrity["real_msix"])
        self.assertEqual(
            self.overlay["first_unconnected_interval"]["status"],
            "BLOCKED_BEFORE_SAFE_MSIX_BUILD__HARDENED_BUILDER_NOT_IN_CURRENT_PRODUCT_SOURCE_BRANCH",
        )
        self.assertEqual(
            self.overlay["builder_integration_reconciliation_20261201_0631"]["status"],
            "NO_BRANCH_CURRENTLY_HAS_BOTH_CURRENT_PRODUCT_SOURCE_AND_HARDENED_BUILDER",
        )
        self.assertEqual(
            self.overlay["asset_dimension_contract_reconciliation_20261201_0631"]["status"],
            "UNRESOLVED_TEST_CONTRACT_CONFLICT__NO_REAL_MSIX_TESTED",
        )
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertEqual(integrity["store_assets"]["owner"], "00")
        self.assertFalse(self.overlay["asset_dimension_contract_reconciliation_20261201_0631"]["png_bytes_modified_by_36"])

    def test_authoritative_version_and_partner_center_gates_are_not_inferred(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertFalse(version["version_inferred"])
        self.assertEqual(
            version["partner_center_readback"],
            "NOT_PERFORMED__ORIGINATING_AUTHENTICATED_BROWSER_CONTEXT_UNAVAILABLE",
        )
        self.assertFalse(version["focus_session_desk"]["current_source_identity_return_received"])
        self.assertFalse(version["file_integrity_ledger"]["current_source_identity_return_received"])
        self.assertIsNone(version["focus_session_desk"]["package_version"])
        self.assertIsNone(version["file_integrity_ledger"]["package_version"])

    def test_pr161_pr171_store_batch_and_local_receipt_are_separate(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.overlay["pr171"]["conclusion"], "success")
        eligibility = self.overlay["store_upload_test_eligibility"]
        self.assertEqual(eligibility["eligible_fresh_unsold_products"], 0)
        self.assertFalse(eligibility["dry_run_started"])
        self.assertFalse(eligibility["live_started"])
        self.assertEqual(
            self.overlay["local_code_sync_receipt_status"]["status"],
            "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN",
        )

    def test_append_only_ledger_and_fast_forward_snapshot_handoff(self):
        meta = self.overlay["canonical_ledger_reconciliation"]
        self.assertEqual(meta["previous_ledger_blob_sha"], PREVIOUS_LEDGER_BLOB)
        self.assertEqual(meta["observation_key"], KEY)
        self.assertEqual(git("rev-parse", "HEAD:ops/active_e2e_handoff.json"), meta["canonical_ledger_blob_sha"])
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], meta["canonical_ledger_blob_sha"])
        self.assertEqual(self.queue["source_observation"]["previous_canonical_ledger_blob_sha"], PREVIOUS_LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["pr165_current_snapshot_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["exact_head_ci_run_ids"], RUNS)
        self.assertEqual(self.ledger[KEY]["canonical_ledger_reconciliation"]["snapshot_commit_parent_sha"], HEAD)
        self.assertEqual(git("cat-file", "-t", PREVIOUS_LEDGER_BLOB), "blob")
        self.assertEqual(git("cat-file", "-t", PREVIOUS_CORRECTION_BLOB), "blob")
        self.assertEqual(git("cat-file", "-t", HISTORICAL_LEDGER_BLOB), "blob")
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["snapshot_commit_parent_sha"], METADATA_CORRECTION_HEAD)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["snapshot_metadata_commit_ci"], "PASS_ALL_THREE_EXACT_HEAD_CI")
        self.assertEqual(self.overlay["metadata_correction_commit_ci"]["head_sha"], METADATA_CORRECTION_HEAD)
        self.assertEqual(self.overlay["metadata_correction_commit_ci"]["status"], "PASS_ALL_THREE_EXACT_HEAD_CI")
        self.assertEqual(self.overlay["metadata_correction_commit_ci"]["run_ids"], [46532399253, 46532399267, 46532399252])
        self.assertEqual(self.ledger["correction_reconciliation_20261201_0755"]["correction_commit_ci_status"], "PASS_ALL_THREE_EXACT_HEAD_CI")
        self.assertEqual(self.ledger["correction_reconciliation_20261201_0755"]["correction_commit_ci_run_ids"], [46532399253, 46532399267, 46532399252])
        self.assertEqual(self.ledger["pr165_metadata_branch_head_sha_20261201_0800"], METADATA_CORRECTION_HEAD)
        self.assertEqual(self.ledger["pr165_metadata_branch_head_ci_status_20261201_0800"], "PASS_ALL_THREE_EXACT_HEAD_CI")
        self.assertEqual(self.queue["source_observation"]["pr165_head_after_ledger_append"], POST_APPEND_HEAD)
        self.assertEqual(self.queue["source_observation"]["post_append_commit_ci_status"], "PARTIAL_FAIL_LEGACY_LAST_VERIFIED_POINTER_ASSERTION")
        self.assertEqual(self.queue["source_observation"]["post_append_commit_ci_run_ids"], [46531720576, 46531720429, 46531720459, 46531712779])
        # The workflow's full-history exact-head gate verifies the snapshot ancestry.
        current_head = git("rev-parse", "HEAD")
        self.assertRegex(current_head, r"^[0-9a-f]{40}$")
        self.assertNotEqual(current_head, HEAD)
        names = git("diff", "--name-only", f"{HEAD}..HEAD").splitlines()
        self.assertTrue(names)
        self.assertFalse(any(name.startswith("products/") for name in names))
        self.assertFalse(any(name.endswith("/main.py") for name in names))
        self.assertFalse(any(name.endswith((".png", ".msix", ".exe")) for name in names))

    def test_store_safety_and_protected_repositories_remain_closed(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
            self.assertFalse(self.ledger[key])
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.overlay["safety"]["product_source_changed"])
        self.assertFalse(self.overlay["safety"]["prism_historical_identity_reused"])
        self.assertFalse(self.overlay["safety"]["prism_cas_applied"])
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertFalse(self.queue["new_product_generation_allowed"])
        self.assertEqual(self.queue["priority"][0]["product"], "Focus Session Desk")
        self.assertEqual(self.queue["priority"][1]["product"], "File Integrity Ledger")


if __name__ == "__main__":
    unittest.main()
