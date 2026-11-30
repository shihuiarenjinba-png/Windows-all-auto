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
PR231_RUNS = [46279172484,46279172500,46279172493]
PR231_CHANGED = [
    ".github/workflows/windows-e2e-transport-regression.yml",
    "all_auto/bridge_poll.py",
    "all_auto/local_app_identity_intake.py",
    "docs/FACTORY_TO_STORE_HANDOFF.md",
    "ops/active_e2e_handoff_overlay_20261130_0029.json",
    "ops/completion_rush_queue_20261130_0029.json",
    "tests/test_current_live_product_reconciliation_20261130_0029.py",
    "tests/test_local_app_identity_intake.py"
]


class CurrentLiveProductReconciliation0032Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_0032.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_0032.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_blob_and_historical_pointer_are_unchanged(self):
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + bytes([0]) + self.ledger_raw
        ).hexdigest()
        self.assertEqual(len(self.ledger_raw), LEDGER_BYTES)
        self.assertEqual(actual, LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], LEDGER_KEY)
        self.assertEqual(
            self.ledger[LEDGER_KEY]["pr165"]["head_sha"],
            "4b03d3d432fd10ea84f187a938ff7a6e08c7979f",
        )
        self.assertEqual(self.ledger[LEDGER_KEY]["pr165"]["product_e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["canonical_ledger"]["blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.overlay["canonical_ledger"]["bytes"], LEDGER_BYTES)
        self.assertFalse(self.overlay["canonical_ledger"]["modified_by_this_overlay"])
        self.assertTrue(self.overlay["canonical_ledger"]["history_preserved"])

    def test_pr165_current_branch_tip_and_contract_ci_remain_held(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["current_branch_tip_sha"], PR165_HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(
            x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["github_backlog_receipt"])
        self.assertFalse(p["local_pull_receipt"])
        self.assertFalse(p["local_checker_receipt"])
        self.assertFalse(p["local_gui_install_receipt"])

    def test_pr230_custody_pull_checker_stack_is_exact_and_not_product_e2e(self):
        p = self.overlay["pr230"]
        self.assertEqual(p["head_sha"], PR230_HEAD)
        self.assertEqual(p["base_sha"], PR165_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (3, 0))
        self.assertTrue(p["draft"])
        self.assertFalse(p["merged"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(
            x["head_sha"] == PR230_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertFalse(p["product_source_paths_changed"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_live_pr231_head_and_exact_ci_run_tuple_are_reconciled(self):
        p = self.overlay["pr231"]
        self.assertEqual(p["number"], 231)
        self.assertEqual(p["base_sha"], PR230_HEAD)
        self.assertEqual(p["head_sha"], PR231_HEAD)
        self.assertEqual(p["observed_head_sha"], PR231_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (13, 0))
        self.assertEqual(p["changed_files"], PR231_CHANGED)
        self.assertEqual((p["additions"], p["deletions"]), (2783, 2))
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR231_RUNS)
        self.assertTrue(all(
            x["head_sha"] == PR231_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(
            p["exact_head_ci"][2]["platforms"],
            [
                {"platform": "ubuntu-latest", "tests": 795},
                {"platform": "windows-latest", "tests": 795, "skipped": 3},
            ],
        )
        self.assertEqual(p["artifact_count"], 0)
        self.assertFalse(p["product_source_paths_changed"])
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertFalse(p["real_product_msix_created"])
        self.assertFalse(p["github_backlog_receipt"])
        self.assertFalse(p["physical_local_pull_receipt"])
        self.assertFalse(p["windows_checker_product_receipt"])
        self.assertFalse(p["gui_install_receipt"])

    def test_snapshot_lineage_avoids_self_referential_commit_hash(self):
        expected = {
            "observed_pr231_head_sha": PR231_HEAD,
            "snapshot_parent_sha": PR231_HEAD,
            "snapshot_commit_sha": None,
        }
        for record in (self.overlay, self.queue):
            lineage = record["snapshot_lineage"]
            for key, value in expected.items():
                self.assertEqual(lineage[key], value)
            self.assertIn("cannot embed its own SHA", lineage["snapshot_commit_sha_note"])

    def test_local_no_secret_identity_intake_remains_synthetic_only(self):
        p = self.overlay["local_identity_intake"]
        self.assertEqual(p["successor_pr"], 231)
        self.assertEqual(p["successor_head_sha"], PR231_HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p["exact_head_ci_run_ids"], PR231_RUNS)
        self.assertEqual((p["windows_offline_tests"], p["ubuntu_offline_tests"]), (795, 795))
        self.assertEqual(p["windows_symlink_skips"], 3)
        self.assertTrue(p["no_github_secret_or_token_required"])
        self.assertTrue(p["external_identity_file_required"])
        self.assertTrue(p["current_source_sha_and_branch_binding_required"])
        self.assertTrue(p["authoritative_four_part_version_required"])
        self.assertTrue(p["pinned_factory_cli_required"])
        self.assertTrue(p["synthetic_fixtures_only"])
        self.assertFalse(p["actual_external_identity_received"])
        self.assertFalse(p["real_makeappx_invoked"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertFalse(p["partner_center_access"])
        self.assertFalse(p["store_write"])
        self.assertFalse(p["downstream_custody_backlog_pull_checker_gui_e2e"])

    def test_focus_and_file_integrity_remain_delivery_held(self):
        focus, file_item = self.overlay["priority"][:2]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["current_identity_binding"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["current_source_official_identity_return_received"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["package_version_status"], "AUTHORITATIVE_VALUE_REQUIRED")
        self.assertEqual(focus["market_fit_score"], 47)
        self.assertEqual(focus["sale_decision"], "MARKET_FIT_HOLD__DO_NOT_SELL_BELOW_80")
        self.assertEqual(focus["local_no_secret_identity_intake"]["implementation_head"], PR231_HEAD)
        self.assertFalse(focus["local_no_secret_identity_intake"]["actual_external_identity_received"])
        self.assertEqual(file_item["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(file_item["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_item["package_version"])
        self.assertEqual(file_item["package_version_status"], "AUTHORITATIVE_VALUE_REQUIRED")
        self.assertEqual(file_item["market_fit_score"], 60)
        self.assertEqual(file_item["pr95_pr115_divergence"], "DIVERGED_2_AHEAD_2_BEHIND")
        self.assertEqual(file_item["local_no_secret_identity_intake"]["implementation_head"], PR231_HEAD)
        self.assertFalse(file_item["local_no_secret_identity_intake"]["actual_external_identity_received"])

    def test_prism_old_identity_is_not_reused_and_signal_remains_functionally_held(self):
        prism, signal = self.overlay["priority"][2:]
        self.assertEqual(prism["current_source_sha"], "b03ce7b16c3f75c04fe20fdda224c45849eeba0d")
        self.assertEqual(prism["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertEqual(prism["current_source_identity_rebind"], "HOLD")
        self.assertFalse(prism["old_identity_cas_reuse_allowed"])
        self.assertEqual(prism["physical_qa_sessions"], "0/6")
        self.assertFalse(signal["real_windows_uia_pass"])
        self.assertFalse(signal["real_msixvc"])
        self.assertTrue(signal["functional_hold"])

    def test_pipeline_store_and_mutation_authority_remain_fail_closed(self):
        for key in ("real_product_msix", "github_backlog_receipt", "local_pull_receipt",
                    "local_checker_product_receipt", "local_gui_install_receipt"):
            self.assertFalse(self.overlay["pipeline"][key])
        self.assertEqual(self.overlay["pipeline"]["product_e2e_status"], "HOLD")
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test"]["dry_run_started"])
        self.assertFalse(self.overlay["store_upload_test"]["live_started"])
        for record in (self.overlay, self.queue):
            self.assertFalse(record["e2e_pass"])
            for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
                self.assertFalse(record[key])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "partner_center_write", "identity_write", "version_write",
                    "merge_allowed", "force_push_allowed", "main_release_write_allowed",
                    "repositories_12_24_touched", "png_generation_or_modification", "product_source_changed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertEqual(self.overlay["local_code_sync_receipt_status"],
                         "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")

    def test_queue_and_overlay_share_current_observation_and_reject_stale_tuple(self):
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_latest_key"], LEDGER_KEY)
        self.assertEqual(self.queue["source_observation"]["pr165_current_branch_tip_sha"], PR165_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr230_head_sha"], PR230_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr231_head_sha"], PR231_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr231_exact_head_ci_run_ids"], PR231_RUNS)
        self.assertEqual(self.queue["identity_intake_successor"]["head_sha"], PR231_HEAD)
        self.assertEqual(self.queue["identity_intake_successor"]["exact_head_ci_run_ids"], PR231_RUNS)
        self.assertEqual(self.queue["identity_intake_successor"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["status"],
                         "HOLD_PRODUCT_E2E__PR165_PR230_PR231_LIVE_HEAD_RECONCILED__ALL_CONTRACT_CI_PASS")
        self.assertNotEqual(self.overlay["pr231"]["head_sha"], "545d69fc1eb04c23d05e986ebfa5a7fa3e501c8d")
        self.assertNotEqual([x["run_id"] for x in self.overlay["pr231"]["exact_head_ci"]],
                            [46278272398, 46278272469, 46278272466])


if __name__ == "__main__":
    unittest.main()
