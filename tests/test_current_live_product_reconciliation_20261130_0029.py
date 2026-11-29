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
PR231_HEAD = "545d69fc1eb04c23d05e986ebfa5a7fa3e501c8d"
PR231_RUNS = [46278272398, 46278272469, 46278272466]


class CurrentLiveProductReconciliation0029Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_0029.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_0029.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_unchanged_and_historical_pointer_is_preserved(self):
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
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_20261129_2058"]["pr165"]["product_e2e_status"],
            "HOLD",
        )
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertFalse(self.overlay["canonical_ledger"]["modified_by_this_overlay"])

    def test_pr165_current_tip_and_exact_head_ci_remain_reconciled(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["current_branch_tip_sha"], PR165_HEAD)
        self.assertEqual(p["canonical_snapshot_head_sha"], "4b03d3d432fd10ea84f187a938ff7a6e08c7979f")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertFalse(p["real_msix"])

    def test_pr230_is_the_verified_custody_local_pull_checker_parent(self):
        p = self.overlay["pr230"]
        self.assertEqual(p["head_sha"], PR230_HEAD)
        self.assertEqual(p["base_sha"], PR165_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (3, 0))
        self.assertTrue(p["draft"])
        self.assertFalse(p["merged"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(x["head_sha"] == PR230_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][2]["platforms"], [{"platform": "ubuntu-latest", "tests": 772}, {"platform": "windows-latest", "tests": 772}])
        self.assertFalse(p["product_source_paths_changed"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr231_successor_is_exactly_stacked_and_all_three_workflows_pass(self):
        p = self.overlay["pr231"]
        self.assertEqual(p["number"], 231)
        self.assertEqual(p["base_sha"], PR230_HEAD)
        self.assertEqual(p["head_sha"], PR231_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (5, 0))
        self.assertTrue(p["draft"])
        self.assertFalse(p["merged"])
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR231_RUNS)
        self.assertTrue(all(x["head_sha"] == PR231_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][2]["platforms"], [{"platform": "ubuntu-latest", "tests": 786}, {"platform": "windows-latest", "tests": 786}])
        self.assertEqual(len(p["changed_files"]), 5)
        self.assertFalse(p["product_source_paths_changed"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_local_no_secret_identity_intake_is_only_a_synthetic_preflight_contract(self):
        p = self.overlay["local_identity_intake"]
        self.assertEqual(p["successor_pr"], 231)
        self.assertEqual(p["successor_head_sha"], PR231_HEAD)
        self.assertEqual(p["status"], "IMPLEMENTED_AND_EXACT_HEAD_CI_PASS__SYNTHETIC_FIXTURES_ONLY")
        self.assertTrue(p["no_github_secret_or_token_required"])
        self.assertTrue(p["external_identity_file_required"])
        self.assertTrue(p["current_source_sha_and_branch_binding_required"])
        self.assertTrue(p["authoritative_four_part_version_required"])
        self.assertTrue(p["pinned_factory_cli_required"])
        self.assertFalse(p["real_makeappx_invoked"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertFalse(p["partner_center_access"])
        self.assertFalse(p["store_write"])
        self.assertFalse(p["downstream_custody_backlog_pull_checker_gui_e2e"])

    def test_focus_and_file_integrity_remain_delivery_held(self):
        focus, file_item = self.overlay["priority"][:2]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertFalse(focus["current_source_official_identity_return_received"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["market_fit_score"], 47)
        self.assertEqual(focus["sale_decision"], "MARKET_FIT_HOLD__DO_NOT_SELL_BELOW_80")
        self.assertFalse(focus["local_no_secret_identity_intake"]["actual_external_identity_received"])
        self.assertEqual(file_item["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(file_item["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_item["package_version"])
        self.assertEqual(file_item["market_fit_score"], 60)
        self.assertEqual(file_item["pr95_pr115_divergence"], "DIVERGED_2_AHEAD_2_BEHIND")
        self.assertFalse(file_item["local_no_secret_identity_intake"]["actual_external_identity_received"])

    def test_prism_and_signal_sprint_remain_held(self):
        prism, signal = self.overlay["priority"][2:]
        self.assertEqual(prism["current_source_sha"], "b03ce7b16c3f75c04fe20fdda224c45849eeba0d")
        self.assertEqual(prism["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertEqual(prism["physical_qa_sessions"], "0/6")
        self.assertFalse(signal["real_windows_uia_pass"])
        self.assertFalse(signal["real_msixvc"])

    def test_product_pipeline_and_store_permissions_remain_fail_closed(self):
        self.assertFalse(self.overlay["pipeline"]["real_product_msix"])
        self.assertFalse(self.overlay["pipeline"]["github_backlog_receipt"])
        self.assertFalse(self.overlay["pipeline"]["local_pull_receipt"])
        self.assertFalse(self.overlay["pipeline"]["local_checker_product_receipt"])
        self.assertFalse(self.overlay["pipeline"]["local_gui_install_receipt"])
        self.assertEqual(self.overlay["pipeline"]["product_e2e_status"], "HOLD")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "partner_center_write", "identity_write", "version_write",
                    "merge_allowed", "force_push_allowed", "main_release_write_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertFalse(self.queue["e2e_pass"])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])

    def test_queue_and_overlay_share_current_heads_and_ledger_pointer(self):
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_latest_key"], LEDGER_KEY)
        self.assertEqual(self.queue["pr165"]["head_sha"], PR165_HEAD)
        self.assertEqual(self.queue["transport_restack"]["head_sha"], PR230_HEAD)
        self.assertEqual(self.queue["identity_intake_successor"]["head_sha"], PR231_HEAD)
        self.assertEqual(self.queue["identity_intake_successor"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["status"], "HOLD_PRODUCT_E2E__PR165_PR230_PR231_EXACT_HEAD_CONTRACT_CI_PASS")


if __name__ == "__main__":
    unittest.main()
