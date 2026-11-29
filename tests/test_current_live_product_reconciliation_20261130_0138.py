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
PR231_OBSERVED_HEAD = "bd27da5c604ca58d0000ada71d5db69761cc2348"
PR231_IMPLEMENTATION_HEAD = "545d69fc1eb04c23d05e986ebfa5a7fa3e501c8d"
PR231_RUNS = [46279172484, 46279172500, 46279172493]
STALE_PR231_HEAD = "545d69fc1eb04c23d05e986ebfa5a7fa3e501c8d"
STALE_PR231_RUNS = [46278272398, 46278272469, 46278272466]


class CurrentLiveProductReconciliation0138Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_0138.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_0138.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_byte_identical_and_historical_pointer_is_preserved(self):
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + bytes([0]) + self.ledger_raw
        ).hexdigest()
        self.assertEqual(len(self.ledger_raw), LEDGER_BYTES)
        self.assertEqual(actual, LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], LEDGER_KEY)
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_20261129_2058"]["pr165"]["head_sha"],
            "4b03d3d432fd10ea84f187a938ff7a6e08c7979f",
        )
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.overlay["canonical_ledger"]["blob_sha"], LEDGER_BLOB)
        self.assertFalse(self.overlay["canonical_ledger"]["modified_by_this_overlay"])

    def test_pr165_and_pr230_exact_head_ci_remain_green_but_product_e2e_is_hold(self):
        p165 = self.overlay["pr165"]
        self.assertEqual(p165["current_branch_tip_sha"], PR165_HEAD)
        self.assertEqual([x["run_id"] for x in p165["exact_head_ci"]], [46260234013, 46260234017, 46260234018])
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p165["exact_head_ci"]))
        self.assertEqual(p165["product_e2e_status"], "HOLD")
        self.assertFalse(p165["real_msix"])
        self.assertFalse(p165["github_backlog_receipt"])
        self.assertFalse(p165["local_pull_receipt"])
        self.assertFalse(p165["local_checker_receipt"])
        self.assertFalse(p165["local_gui_install_receipt"])

        p230 = self.overlay["pr230"]
        self.assertEqual(p230["head_sha"], PR230_HEAD)
        self.assertEqual(p230["base_sha"], PR165_HEAD)
        self.assertEqual((p230["ahead_by"], p230["behind_by"]), (3, 0))
        self.assertEqual([x["run_id"] for x in p230["exact_head_ci"]], [46269562792, 46269562761, 46269562770])
        self.assertTrue(all(x["head_sha"] == PR230_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p230["exact_head_ci"]))
        self.assertEqual(p230["product_e2e_status"], "HOLD")
        self.assertFalse(p230["real_product_msix_created"])
        self.assertFalse(p230["github_backlog_receipt"])
        self.assertFalse(p230["physical_local_pull_receipt"])
        self.assertFalse(p230["windows_checker_product_receipt"])
        self.assertFalse(p230["gui_install_receipt"])

    def test_pr231_current_observed_head_and_exact_ci_tuple_are_not_stale_or_self_referential(self):
        p = self.overlay["pr231"]
        self.assertEqual(p["head_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(p["observed_pr231_head_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(p["current_branch_tip_at_observation_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(p["implementation_head_sha"], PR231_IMPLEMENTATION_HEAD)
        self.assertEqual(p["base_sha"], PR230_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (13, 0))
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR231_RUNS)
        self.assertTrue(all(x["head_sha"] == PR231_OBSERVED_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertTrue(p["exact_head_checkout_verified"])
        self.assertEqual(p["artifact_count"], 0)
        self.assertEqual(p["changed_files"], [
            ".github/workflows/windows-e2e-transport-regression.yml",
            "all_auto/bridge_poll.py",
            "all_auto/local_app_identity_intake.py",
            "docs/FACTORY_TO_STORE_HANDOFF.md",
            "ops/active_e2e_handoff_overlay_20261130_0029.json",
            "ops/completion_rush_queue_20261130_0029.json",
            "tests/test_current_live_product_reconciliation_20261130_0029.py",
            "tests/test_local_app_identity_intake.py",
        ])
        self.assertFalse(p["product_source_paths_changed"])
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertFalse(p["real_product_msix_created"])
        self.assertFalse(p["github_backlog_receipt"])
        self.assertFalse(p["physical_local_pull_receipt"])
        self.assertFalse(p["windows_checker_product_receipt"])
        self.assertFalse(p["gui_install_receipt"])

        snapshot = self.overlay["snapshot_reconciliation"]
        self.assertEqual(snapshot["observed_pr231_head_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(snapshot["snapshot_parent_sha"], PR231_OBSERVED_HEAD)
        self.assertIsNone(snapshot["snapshot_commit_sha"])
        self.assertEqual(snapshot["exact_head_run_ids"], PR231_RUNS)
        self.assertTrue(snapshot["exact_head_checkout_verified"])
        self.assertTrue(snapshot["canonical_ledger_blob_unchanged"])
        self.assertNotEqual(p["head_sha"], STALE_PR231_HEAD)
        self.assertNotEqual([x["run_id"] for x in p["exact_head_ci"]], STALE_PR231_RUNS)

    def test_local_no_secret_intake_is_synthetic_only_and_not_a_product_build(self):
        p = self.overlay["local_identity_intake"]
        self.assertEqual(p["successor_pr"], 231)
        self.assertEqual(p["successor_head_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(p["implementation_head_sha"], PR231_IMPLEMENTATION_HEAD)
        self.assertEqual(p["status"], "IMPLEMENTED_AND_EXACT_HEAD_CI_PASS__SYNTHETIC_FIXTURES_ONLY")
        self.assertTrue(p["no_github_secret_or_token_required"])
        self.assertTrue(p["external_identity_file_required"])
        self.assertTrue(p["current_source_sha_and_branch_binding_required"])
        self.assertTrue(p["authoritative_four_part_version_required"])
        self.assertTrue(p["pinned_factory_cli_required"])
        self.assertFalse(p["actual_external_identity_received"])
        self.assertFalse(p["real_makeappx_invoked"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertFalse(p["partner_center_access"])
        self.assertFalse(p["store_write"])
        self.assertFalse(p["downstream_custody_backlog_pull_checker_gui_e2e"])
        self.assertEqual(p["windows_offline_tests"], 795)
        self.assertEqual(p["ubuntu_offline_tests"], 795)
        self.assertEqual(p["windows_only_symlink_skips"], 3)

    def test_focus_identity_is_historical_and_gui_artifact_does_not_contain_exe(self):
        focus = self.overlay["priority"][0]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["historical_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(focus["current_source_official_identity_return_received"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["tracked_identity_readback"]["blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(focus["tracked_identity_readback"]["identity_source_sha"], focus["historical_identity_source_sha"])
        self.assertFalse(focus["tracked_identity_readback"]["package_version_field_present"])
        self.assertFalse(focus["current_gui_artifact"]["contains_exe_bytes"])
        self.assertEqual(focus["current_gui_artifact"]["artifact_id"], 15153413358)
        self.assertEqual(focus["current_gui_artifact"]["tested_exe_sha256"], "d473931ecfc7e08910e5a682768f2c61360481534a9c30661e17c8856732208d")
        self.assertEqual(focus["market_fit_score"], 47)
        self.assertLess(focus["market_fit_score"], focus["sale_threshold"])
        self.assertEqual(focus["sale_decision"], "MARKET_FIT_HOLD__DO_NOT_SELL_BELOW_80")
        self.assertFalse(focus["real_msix"])

    def test_file_integrity_identity_404_and_pr95_pr115_divergence_are_preserved(self):
        item = self.overlay["priority"][1]
        self.assertEqual(item["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(item["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(item["current_source_approved_identity_present"])
        self.assertIsNone(item["package_version"])
        self.assertEqual(item["pr95_pr115_divergence"], "DIVERGED_2_AHEAD_2_BEHIND")
        self.assertTrue(item["current_gui_artifact"]["contains_exe_bytes"])
        self.assertEqual(item["current_gui_artifact"]["artifact_id"], 14934752145)
        self.assertEqual(item["current_gui_artifact"]["tested_exe_sha256"], "425e8f03397fc00a7b1442d58cc99d460fea53238e83c5b96500ac450bab85c6")
        self.assertEqual(item["market_fit_score"], 60)
        self.assertLess(item["market_fit_score"], item["sale_threshold"])
        self.assertFalse(item["real_msix"])

    def test_prism_and_signal_sprint_remain_held_without_identity_or_version_inference(self):
        prism, signal = self.overlay["priority"][2:]
        self.assertEqual(prism["current_source_sha"], "b03ce7b16c3f75c04fe20fdda224c45849eeba0d")
        self.assertEqual(prism["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertFalse(prism["old_identity_cas_reuse_allowed"])
        self.assertEqual(prism["physical_qa_sessions"], "0/6")
        self.assertFalse(signal["real_windows_uia_pass"])
        self.assertFalse(signal["real_msixvc"])

    def test_all_product_pipeline_and_store_authorities_remain_fail_closed(self):
        pipeline = self.overlay["pipeline"]
        for key in ("real_product_msix", "github_backlog_receipt", "local_pull_receipt",
                    "local_checker_product_receipt", "local_gui_install_receipt"):
            self.assertFalse(pipeline[key])
        self.assertEqual(pipeline["product_e2e_status"], "HOLD")
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test"]["dry_run_started"])
        self.assertFalse(self.overlay["store_upload_test"]["live_started"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "partner_center_write", "identity_write", "version_write",
                    "merge_allowed", "force_push_allowed", "main_release_write_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertFalse(self.overlay["store_submission_allowed"])
        self.assertFalse(self.overlay["certification_allowed"])
        self.assertFalse(self.overlay["publish_allowed"])

    def test_queue_and_overlay_share_current_observed_head_and_canonical_pointer(self):
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_latest_key"], LEDGER_KEY)
        self.assertEqual(self.queue["identity_intake_successor"]["head_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(self.queue["identity_intake_successor"]["implementation_head_sha"], PR231_IMPLEMENTATION_HEAD)
        self.assertEqual(self.queue["identity_intake_successor"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["identity_intake_successor"]["snapshot_parent_sha"], PR231_OBSERVED_HEAD)
        self.assertIsNone(self.queue["identity_intake_successor"]["snapshot_commit_sha"])
        self.assertEqual(self.queue["snapshot_branch_state"]["pr231"]["observed_head_sha"], PR231_OBSERVED_HEAD)
        self.assertEqual(self.queue["snapshot_followup"]["identity_intake_successor_head_sha"], PR231_OBSERVED_HEAD)
        self.assertFalse(self.queue["e2e_pass"])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
