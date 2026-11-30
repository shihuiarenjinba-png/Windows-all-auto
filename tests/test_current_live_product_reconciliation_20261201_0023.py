"""Current PR165 exact-head, ledger, Focus/File identity/version and transport reconciliation."""
import hashlib
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
KEY = "latest_execution_reconciliation_20261201_0023"
OBSERVED_HEAD = "e3115a7d4f90335e4dfb6ee93738d7570757d241"
PREVIOUS_HEAD = "c49f406cc6d837045432d9c8eeeaf9e6ffb92c29"
EXPECTED_LEDGER_BLOB = "89ed08b797e7834e6e070e811b67573a9bf166b4"
EXPECTED_LEDGER_BYTES = 2671215
CI_RUNS = [46423935865, 46423935884, 46423935860]


class CurrentLiveProductReconciliation0023Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read the immutable 0023 ledger blob from Git history. The live
        # canonical ledger is allowed to advance; this test pins this snapshot.
        cls.raw = subprocess.run(
            ["git", "cat-file", "-p", EXPECTED_LEDGER_BLOB],
            check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE
        ).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.obs = cls.ledger[KEY]
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0023.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261201_0023.json").read_text(encoding="utf-8")
        )

    def test_observed_head_is_consistent_across_ledger_overlay_and_queue(self):
        # The workflow's pre-test checkout gate verifies real Git ancestry
        # before fixture suites run; this test checks the immutable snapshot pointers.
        self.assertEqual(self.obs["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.overlay["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_current_snapshot_head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.queue["pr165"]["current_branch_head_sha"], OBSERVED_HEAD)

    def test_append_only_ledger_hash_and_compatibility_pointers(self):
        digest = hashlib.sha1(b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw).hexdigest()
        self.assertEqual(len(self.raw), EXPECTED_LEDGER_BYTES)
        self.assertEqual(digest, EXPECTED_LEDGER_BLOB)
        self.assertEqual(
            subprocess.run(["git", "cat-file", "-t", EXPECTED_LEDGER_BLOB],
                           check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, text=True).stdout.strip(),
            "blob",
        )
        self.assertNotEqual(
            subprocess.run(["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
                           check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, text=True).stdout.strip(),
            EXPECTED_LEDGER_BLOB,
        )
        # The 0023 record remains immutable history; the current pointer advances independently.
        self.assertIn(KEY, self.ledger)
        self.assertEqual(self.ledger["current_execution_reconciliation_observed_at_utc"], "2026-11-30T15:23:37Z")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_0023"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261130_1332")
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.obs["observed_at_utc"], "2026-11-30T15:23:37Z")
        self.assertEqual(self.obs["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], "54b875876e5d81a0d2d86f57fec174cab904e41d")
        self.assertEqual(self.obs["canonical_ledger_reconciliation"]["previous_ledger_commit_sha"], "b546c9ed1d494ea4751af452e75695f69e5460d2")
        self.assertTrue(self.obs["canonical_ledger_reconciliation"]["historical_entries_preserved"])
        self.assertTrue(self.obs["canonical_ledger_reconciliation"]["append_only"])

    def test_pr165_exact_head_ci_is_distinct_from_product_e2e(self):
        p = self.obs["pr165"]
        self.assertEqual(p["head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["base_sha"], "145cd1f44bdec9e584eb0f045dd139ef330c6321")
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (436, 0))
        self.assertEqual(p["previous_snapshot_head_sha"], PREVIOUS_HEAD)
        self.assertEqual((p["delta_from_previous_snapshot"]["ahead_by"], p["delta_from_previous_snapshot"]["behind_by"]), (4, 0))
        self.assertFalse(p["delta_from_previous_snapshot"]["product_source_paths_changed"])
        self.assertEqual(p["product_code_head_sha"], "71f07b71bf13374f78320fb1e5f9882c8f37b63e")
        self.assertEqual(p["product_code_to_current_head_commits"], 90)
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], CI_RUNS)
        self.assertTrue(all(x["head_sha"] == OBSERVED_HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][0]["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + OBSERVED_HEAD)
        self.assertEqual(p["exact_head_ci"][1]["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + OBSERVED_HEAD)
        offline = p["exact_head_ci"][2]["jobs"]
        self.assertEqual([x["tests_run"] for x in offline], [764, 764])
        self.assertTrue(all(x["exact_head_checkout_log"] == "EXACT_HEAD_CHECKOUT=" + OBSERVED_HEAD for x in offline))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])

    def test_focus_and_file_current_identity_and_version_gates(self):
        focus = self.obs["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_official_return_received"])
        self.assertFalse(focus["identity"]["version_field_present"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["current_source_request"]["request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(focus["current_source_request"]["status"], "DRY_RUN")
        self.assertFalse(focus["real_msix"])

        integrity = self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(integrity["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(integrity["package_version"])
        self.assertEqual(integrity["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual((integrity["pr95_pr115_divergence"]["pr95_ahead_by"], integrity["pr95_pr115_divergence"]["pr115_ahead_by"]), (2, 2))
        self.assertFalse(integrity["real_msix"])

        discovery = self.obs["authoritative_version_discovery"]
        self.assertEqual(discovery["status"], "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertFalse(discovery["version_inferred"])
        self.assertEqual(discovery["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_AUTHENTICATED_BROWSER_CONTEXT_UNAVAILABLE")
        self.assertFalse(discovery["focus_session_desk"]["manifest_package_version_present"])
        self.assertFalse(discovery["file_integrity_ledger"]["manifest_package_version_present"])

    def test_hardened_builder_and_asset_contract_remain_fail_closed(self):
        b = self.obs["builder_integration"]
        self.assertEqual(b["status"], "NO_BRANCH_CURRENTLY_HAS_BOTH_CURRENT_PRODUCT_SOURCE_AND_HARDENED_BUILDER")
        self.assertEqual(b["current_product_branches"][0]["builder_blob_sha"], "2eb916689b6be961f76190674524e4f0ef440d0b")
        self.assertEqual(b["current_product_branches"][1]["builder_blob_sha"], "2eb916689b6be961f76190674524e4f0ef440d0b")
        self.assertEqual(b["hardened_builder"]["head_sha"], "857769d89fb19fc21d737d59f8cb72bb2ba0ad4b")
        self.assertEqual(b["hardened_builder"]["focus_main_py_at_builder_head"], "404_NOT_FOUND")
        self.assertEqual(b["hardened_builder"]["file_integrity_main_py_at_builder_head"], "404_NOT_FOUND")

        a = self.obs["asset_dimension_contract"]
        self.assertEqual(a["status"], "UNRESOLVED_TEST_CONTRACT_CONFLICT__NO_REAL_MSIX_TESTED")
        self.assertEqual(a["current_product_asset_gate"]["focus_pr94_store_logo"], "300x300")
        self.assertEqual(a["current_product_asset_gate"]["file_pr115_store_logo"], "300x300")
        self.assertEqual(a["hardened_builder_pr126"]["asset_dimensions"]["StoreLogo.png"], [300, 300])
        self.assertEqual(a["windows_all_auto_pr165_fixture"]["expected_dimensions"]["StoreLogo.png"], [50, 50])
        self.assertFalse(a["png_bytes_modified_by_36"])
        readback = a["current_product_asset_bytes_readback"]
        self.assertTrue(readback["read_only"])
        self.assertFalse(readback["modified_by_36"])
        self.assertEqual(readback["focus_session_desk"]["assets"]["StoreLogo.png"]["dimensions"], [300, 300])
        self.assertEqual(readback["file_integrity_ledger"]["assets"]["StoreLogo.png"]["dimensions"], [300, 300])

    def test_pr161_and_pr171_exact_heads_remain_separate(self):
        p161 = self.obs["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(p161["conclusion"], "success")
        self.assertEqual(p161["scope"], "Identity-state classification / Offline QA only; not product E2E")

        p171 = self.obs["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(p171["conclusion"], "success")
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertFalse(p171["dry_run_started"])
        self.assertFalse(p171["live_started"])

    def test_local_receipts_and_store_writes_remain_closed(self):
        self.assertEqual(self.obs["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.obs["local_code_sync_receipt_status"]["cloud_ci_promoted_to_local_pass"])
        for field in ("store_submission_allowed","certification_allowed","publish_allowed","merge_allowed","force_push_allowed","partner_center_write","identity_write","version_write","repositories_12_24_touched","png_generation_or_modification","product_source_changed","prism_historical_identity_reused","prism_cas_applied"):
            self.assertFalse(self.obs["safety"][field])
        self.assertEqual(self.obs["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.obs["store_upload_test_eligibility"]["dry_run_started"])
        self.assertFalse(self.obs["store_upload_test_eligibility"]["live_started"])

    def test_overlay_and_completion_queue_match_the_append_only_ledger(self):
        self.assertEqual(self.overlay["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["observation_key"], KEY)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.queue["pr165"]["current_branch_head_sha"], OBSERVED_HEAD)
        self.assertEqual([self.queue["priority"][0]["product"], self.queue["priority"][1]["product"]], ["Focus Session Desk", "File Integrity Ledger"])
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertFalse(self.queue["new_product_generation_allowed"])
        for field in ("store_submission_allowed","certification_allowed","publish_allowed"):
            self.assertFalse(self.queue[field])


if __name__ == "__main__":
    unittest.main()
