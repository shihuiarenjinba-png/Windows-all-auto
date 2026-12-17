from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBSERVED_HEAD = "2afb9793e344cfe02e8121e96210a0108b1e9ca8"
OBSERVED_PARENT = "03385b8e6a9c69ba5b1926fb2b8abd77d3e65f80"
PREVIOUS_LEDGER_BLOB = "f6b4019dd3cb6029eef720b2c92597d14a1f00ed"
KEY = "latest_execution_reconciliation_20261201_0657"


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


class CurrentLiveProductReconciliation0657Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((ROOT / "ops/active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261201_0657.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "ops/completion_rush_queue_20261201_0657.json").read_text(encoding="utf-8"))
        cls.current_overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261201_0740.json").read_text(encoding="utf-8"))

    def test_exact_observed_pr165_head_and_three_ci_runs(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], OBSERVED_HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], OBSERVED_PARENT)
        self.assertEqual(pr["head_ahead_by"], 457)
        self.assertEqual(pr["head_behind_by"], 0)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], [46519290846, 46519290870, 46519290864])
        self.assertEqual(len(pr["exact_head_ci"]), 3)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], OBSERVED_HEAD)
            self.assertTrue(run["exact_head"])
            self.assertEqual(run["conclusion"], "success")
            self.assertEqual(run["exact_head_checkout_step"], "success")
        self.assertFalse(pr["product_source_paths_changed_since_product_code_head"])
        # The workflow's full-history exact-head gate verifies ancestry before tests.
        current_head = git("rev-parse", "HEAD")
        self.assertRegex(current_head, r"^[0-9a-f]{40}$")
        self.assertNotEqual(current_head, OBSERVED_HEAD)

    def test_append_only_canonical_ledger_and_historical_blob(self):
        historical_sha = self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"]
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], historical_sha)
        self.assertEqual(git("cat-file", "-t", historical_sha), "blob")
        current_meta = self.current_overlay["canonical_ledger_reconciliation"]
        self.assertNotEqual(git("rev-parse", "HEAD:ops/active_e2e_handoff.json"), current_meta["canonical_ledger_blob_sha"])
        self.assertEqual(git("cat-file", "-s", current_meta["canonical_ledger_blob_sha"]), str(current_meta["canonical_ledger_bytes"]))
        self.assertIn(current_meta["observation_key"], self.ledger)
        self.assertEqual(self.ledger[KEY]["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.ledger[current_meta["observation_key"]]["pr165"]["head_sha"], self.current_overlay["pr165"]["head_sha"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], PREVIOUS_LEDGER_BLOB)
        self.assertEqual(current_meta["previous_ledger_blob_sha"], "5e998ea619b4002d656a4d3112bc3fb9c6a3f08a")
        self.assertEqual(git("cat-file", "-t", current_meta["previous_ledger_blob_sha"]), "blob")
        subprocess.run(["git", "cat-file", "-e", PREVIOUS_LEDGER_BLOB], cwd=ROOT, check=True)

    def test_focus_and_file_integrity_remain_delivery_hold(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertFalse(integrity["real_msix"])
        self.assertFalse(self.overlay["pr165"]["github_backlog_receipt"])
        self.assertFalse(self.overlay["pr165"]["local_pull_receipt"])
        self.assertFalse(self.overlay["pr165"]["local_checker_receipt"])
        self.assertFalse(self.overlay["pr165"]["local_gui_install_receipt"])

    def test_first_unconnected_interval_and_asset_contract_stay_fail_closed(self):
        self.assertEqual(
            self.overlay["first_unconnected_interval"]["status"],
            "BLOCKED_BEFORE_SAFE_MSIX_BUILD__HARDENED_BUILDER_NOT_IN_CURRENT_PRODUCT_SOURCE_BRANCH",
        )
        self.assertEqual(self.overlay["builder_integration_reconciliation_20261201_0631"]["status"],
                         "NO_BRANCH_CURRENTLY_HAS_BOTH_CURRENT_PRODUCT_SOURCE_AND_HARDENED_BUILDER")
        self.assertEqual(self.overlay["asset_dimension_contract_reconciliation_20261201_0631"]["status"],
                         "UNRESOLVED_TEST_CONTRACT_CONFLICT__NO_REAL_MSIX_TESTED")
        self.assertEqual(self.overlay["transport_contract"]["exact_head_sha"], OBSERVED_HEAD)
        self.assertFalse(self.overlay["transport_contract"]["real_product_msix_received"])
        self.assertFalse(self.overlay["transport_contract"]["product_e2e_pass"])

    def test_pr161_pr171_are_independent_pins_and_store_batch_remains_held(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.overlay["pr171"]["conclusion"], "success")
        self.assertEqual(self.overlay["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test_eligibility"]["dry_run_started"])
        self.assertFalse(self.overlay["store_upload_test_eligibility"]["live_started"])
        self.assertEqual(self.overlay["local_code_sync_receipt_status"]["status"],
                         "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")

    def test_safety_flags_and_png_ownership_remain_closed(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertEqual(self.overlay["products"]["focus_session_desk"]["store_assets"]["owner"], "00")
        self.assertEqual(self.overlay["products"]["file_integrity_ledger"]["store_assets"]["owner"], "00")
        self.assertFalse(self.overlay["asset_dimension_contract_reconciliation_20261201_0631"]["png_bytes_modified_by_36"])
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.overlay["safety"]["product_source_changed"])
        self.assertFalse(self.overlay["safety"]["prism_historical_identity_reused"])
        self.assertFalse(self.overlay["safety"]["prism_cas_applied"])


if __name__ == "__main__":
    unittest.main()
