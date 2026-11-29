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
PR230_HEAD = "a74df7a3b6b617c26915426f05cb6dbeff032746"
PR230_RUNS = [46268791691, 46268791690, 46268791697]


class CurrentLiveProductReconciliation2141Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261129_2141.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "ops/completion_rush_queue_20261129_2141.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_blob_is_unchanged_and_latest_pointer_is_preserved(self):
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + bytes([0]) + self.ledger_raw
        ).hexdigest()
        self.assertEqual(len(self.ledger_raw), LEDGER_BYTES)
        self.assertEqual(actual, LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], LEDGER_KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261129_2058"]["pr165"]["head_sha"], "4b03d3d432fd10ea84f187a938ff7a6e08c7979f")
        self.assertEqual(self.ledger["latest_execution_reconciliation_20261129_2058"]["pr165"]["product_e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertFalse(self.overlay["canonical_ledger"]["modified_by_this_overlay"])

    def test_pr165_current_tip_and_exact_head_ci_are_reconciled(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["current_branch_tip_sha"], PR165_HEAD)
        self.assertEqual(p["canonical_snapshot_head_sha"], "4b03d3d432fd10ea84f187a938ff7a6e08c7979f")
        self.assertEqual(p["canonical_ledger_append_commit_sha"], "343ed516bbbfb9e03ea10400d129b3ff8b5f0a26")
        self.assertEqual(p["head_ahead_by"], 420)
        self.assertEqual(p["product_code_to_current_head_commits"], 74)
        self.assertFalse(p["product_code_paths_changed_since_product_code_head"])
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46260234013, 46260234017, 46260234018])
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_pr230_restack_is_directly_stacked_and_exact_head_ci_passes(self):
        p = self.overlay["pr230"]
        self.assertEqual(p["number"], 230)
        self.assertEqual(p["base_sha"], PR165_HEAD)
        self.assertEqual(p["head_sha"], PR230_HEAD)
        self.assertEqual((p["ahead_by"], p["behind_by"]), (1, 0))
        self.assertFalse(p["merged"])
        self.assertTrue(p["draft"])
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR230_RUNS)
        self.assertTrue(all(x["head_sha"] == PR230_HEAD and x["conclusion"] == "success" and x["exact_head_checkout"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][2]["platforms"], [{"platform": "ubuntu-latest", "tests": 761}, {"platform": "windows-latest", "tests": 761}])
        self.assertEqual(p["artifact_count"], 0)
        self.assertFalse(p["product_source_paths_changed"])
        self.assertFalse(p["real_product_msix_created"])
        self.assertFalse(p["physical_local_pull_receipt"])
        self.assertFalse(p["windows_checker_product_receipt"])
        self.assertFalse(p["gui_install_receipt"])
        self.assertFalse(p["product_e2e_status"] == "PASS")

    def test_old_pr223_225_226_lineages_are_selectively_restacked_not_blindly_merged(self):
        stale = {x["pr"]: x for x in self.overlay["stale_restack_sources"]}
        self.assertEqual((stale[223]["ahead_by"], stale[223]["behind_by"]), (8, 47))
        self.assertEqual((stale[225]["ahead_by"], stale[225]["behind_by"]), (13, 47))
        self.assertEqual((stale[226]["ahead_by"], stale[226]["behind_by"]), (22, 47))
        self.assertEqual(stale[223]["decision"], "SELECTIVE_CODE_RESTACKED_IN_PR230")
        self.assertEqual(stale[225]["decision"], "OLD_LEDGER_SNAPSHOT_NOT_COPIED")
        self.assertEqual(stale[226]["decision"], "OLD_LEDGER_SNAPSHOT_NOT_COPIED")

    def test_focus_current_source_identity_version_and_asset_embedding_remain_held(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(p["current_source_identity_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(p["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(p["current_source_official_identity_return_received"])
        self.assertIsNone(p["authoritative_four_part_package_version"])
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["store_assets_owner"], "00")
        self.assertEqual(p["store_asset_msix_embedding"], "NOT_VERIFIED")
        self.assertEqual(p["market_fit_score"], 47)
        self.assertFalse(p["sale_ready"])

    def test_file_integrity_current_source_identity_version_and_lineage_remain_held(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(p["current_source_approved_identity_present"])
        self.assertEqual(p["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(p["authoritative_four_part_package_version"])
        self.assertFalse(p["real_msix"])
        self.assertEqual(p["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertFalse(p["pr95_pr115_divergence"]["blind_merge_allowed"])
        self.assertEqual(p["market_fit_score"], 60)
        self.assertFalse(p["sale_ready"])

    def test_prism_old_identity_is_not_reused_and_physical_qa_is_still_zero(self):
        p = self.overlay["products"]["prism_route_3d"]
        self.assertEqual(p["current_source_sha"], "b03ce7b16c3f75c04fe20fdda224c45849eeba0d")
        self.assertEqual(p["historical_identity_source_sha"], "15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertEqual(p["current_source_identity_rebind"], "HOLD")
        self.assertFalse(p["old_identity_cas_reuse_allowed"])
        self.assertIsNone(p["authoritative_four_part_package_version"])
        self.assertEqual(p["physical_qa_sessions"], "0/6")
        self.assertFalse(p["real_msix"])

    def test_signal_sprint_remains_functional_qa_hold(self):
        p = self.overlay["products"]["signal_sprint"]
        self.assertTrue(p["functional_hold"])
        self.assertFalse(p["real_windows_uia_pass"])
        self.assertFalse(p["real_msixvc"])

    def test_factory_builder_and_downstream_product_evidence_are_not_overclaimed(self):
        p = self.overlay["pr126"]
        self.assertEqual(p["head_sha"], "857769d89fb19fc21d737d59f8cb72bb2ba0ad4b")
        self.assertEqual(p["exact_head_ci_run_ids"], [46168806328, 46168806279])
        self.assertEqual(p["makeappx_qa_fixture"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertFalse(p["product_makeappx_invoked"])
        self.assertFalse(p["product_msix_created"])
        pipe = self.overlay["pipeline"]
        self.assertFalse(pipe["github_backlog_receipt"])
        self.assertFalse(pipe["local_pull_receipt"])
        self.assertFalse(pipe["local_checker_product_receipt"])
        self.assertFalse(pipe["local_gui_install_receipt"])
        self.assertEqual(pipe["local_code_sync_receipt"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertEqual(pipe["product_e2e_status"], "HOLD")

    def test_store_batch_is_empty_and_all_write_authority_remains_disabled(self):
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "partner_center_write", "identity_write", "version_write", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])
        self.assertFalse(self.queue["e2e_pass"])

    def test_queue_and_overlay_share_current_pr165_pr230_and_ledger_pointers(self):
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_latest_key"], LEDGER_KEY)
        self.assertEqual(self.queue["pr165"]["head_sha"], PR165_HEAD)
        self.assertEqual(self.queue["transport_restack"]["head_sha"], PR230_HEAD)
        self.assertEqual(self.queue["transport_restack"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(self.queue["status"], "HOLD_PRODUCT_E2E__PR165_AND_PR230_EXACT_HEAD_CONTRACT_CI_PASS")
        self.assertEqual(self.queue["local_code_sync_receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")


if __name__ == "__main__":
    unittest.main()
