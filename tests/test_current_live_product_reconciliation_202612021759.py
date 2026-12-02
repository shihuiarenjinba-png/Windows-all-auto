from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
STAMP = "202612021759"
OVERLAY_PATH = ROOT / "ops" / f"active_e2e_handoff_overlay_{STAMP}.json"
QUEUE_PATH = ROOT / "ops" / f"completion_rush_queue_{STAMP}.json"
CANONICAL_PATH = ROOT / "ops" / "active_e2e_handoff.json"
FACTORY_PATH = ROOT / "ops" / "factory_handoff_ledger.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def git_blob_sha(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


class CurrentLiveProductReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = load_json(OVERLAY_PATH)
        cls.queue = load_json(QUEUE_PATH)
        cls.canonical = load_json(CANONICAL_PATH)
        cls.factory = load_json(FACTORY_PATH)

    def test_append_only_snapshot_preserves_canonical_ledgers(self):
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["product_e2e_pass"], False)
        self.assertEqual(
            self.overlay["current_execution_reconciliation_key"],
            self.queue["current_execution_reconciliation_key"],
        )
        self.assertEqual(
            git_blob_sha(CANONICAL_PATH),
            self.overlay["canonical_ledger"]["blob_sha"],
        )
        self.assertEqual(
            git_blob_sha(FACTORY_PATH),
            self.overlay["factory_handoff_ledger"]["blob_sha"],
        )
        self.assertEqual(self.factory["processed_artifacts"], [])
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)

    def test_pr165_exact_current_head_and_infrastructure_ci_are_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], "0a3f664123bc468ca35f059d1caf4021cf154599")
        self.assertEqual(pr["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(pr["compare_to_base"]["ahead_by"], 594)
        self.assertEqual(pr["compare_to_base"]["behind_by"], 0)
        ci = pr["exact_head_ci"]
        self.assertEqual(ci["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([r["run_id"] for r in ci["runs"]], [46836034108, 46836034266, 46836034138])
        self.assertTrue(all(r["status"] == "SUCCESS" for r in ci["runs"]))
        self.assertTrue(all(r["artifact_count"] == 0 for r in ci["runs"]))
        self.assertIs(ci["product_e2e_pass"], False)

    def test_pr249_is_diverged_and_only_selected_paths_were_ported(self):
        source = self.overlay["pr249"]
        compare = source["compare_from_pr165"]
        self.assertEqual(compare["status"], "DIVERGED")
        self.assertEqual((compare["ahead_by"], compare["behind_by"]), (22, 7))
        self.assertEqual(compare["merge_base"], "96aa1c5bc2604ed919a30315d67e4c305c1325e3")
        integration = self.overlay["integration_plan"]
        self.assertEqual(integration["source_head_sha"], "6e4b01ef8e036fc9d4ce3f92f0e7d97707c55f51")
        self.assertEqual(
            set(integration["selected_production_files"]),
            {
                "docs/PRIVATE_MSIX_BACKLOG_INGRESS.md",
                "scripts/private_msix_backlog_ingress.py",
                "scripts/private_msix_backlog_pull.py",
                "tests/test_private_msix_backlog_ingress.py",
                "tests/test_private_msix_backlog_pull.py",
            },
        )
        self.assertEqual(len(integration["shared_paths_manually_reconciled"]), 4)
        self.assertIs(integration["stale_pr249_1037_1135_1144_overlays_queues_and_tests_copied"], False)
        self.assertTrue(all(r["status"] == "SUCCESS" and r["artifact_count"] == 0 for r in source["exact_head_ci"]["runs"]))

    def test_successor_pr253_exact_head_ci_passes_but_produces_no_product_artifact(self):
        pr = self.overlay["successor_pr253"]
        self.assertEqual(pr["number"], 253)
        self.assertEqual(pr["state"], "OPEN_DRAFT_UNMERGED")
        self.assertEqual(pr["base_sha"], "0a3f664123bc468ca35f059d1caf4021cf154599")
        self.assertEqual(pr["integration_commit_sha"], "81b303f9b125859350bfe6eff4eae1ea7656486a")
        self.assertEqual(pr["compare_to_base"], {"status": "AHEAD", "ahead_by": 1, "behind_by": 0})
        self.assertEqual(pr["changed_files_count"], 9)
        ci = pr["exact_head_ci"]
        self.assertEqual(ci["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([r["run_id"] for r in ci["runs"]], [46844294564, 46844294784, 46844294561])
        self.assertTrue(all(r["status"] == "SUCCESS" for r in ci["runs"]))
        self.assertTrue(all(r["artifact_count"] == 0 for r in ci["runs"]))
        self.assertEqual(ci["runs"][0]["ingress_tests"], 11)
        self.assertEqual(ci["runs"][0]["pull_tests"], 5)
        self.assertIs(ci["product_e2e_pass"], False)
        self.assertEqual(pr["current_head_sha"], "62f394bf023fbdb9c60881be63ca72595eb94c0a")
        self.assertEqual(pr["current_head_parent_sha"], "349a47869889a058444ea38c6194b5666c92f769")
        self.assertEqual(pr["current_head_compare_to_base"], {"status": "AHEAD", "ahead_by": 5, "behind_by": 0})
        current_ci = pr["current_head_exact_head_ci"]
        self.assertEqual(current_ci["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([r["run_id"] for r in current_ci["runs"]], [46845929224, 46845929339, 46845929294])
        self.assertTrue(all(r["status"] == "SUCCESS" and r["artifact_count"] == 0 for r in current_ci["runs"]))
        self.assertIs(current_ci["product_e2e_pass"], False)
        self.assertEqual(self.queue["current_head_ci_confirmation"]["head_sha"], pr["current_head_sha"])

    def test_focus_and_file_remain_delivery_hold_with_no_identity_or_version(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["current_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(focus["authoritative_package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertIs(focus["historical_identity"]["reusable_for_pr163"], False)

        file_lane = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file_lane["selected_source_pr"], 160)
        self.assertEqual(file_lane["selected_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(file_lane["selected_request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertIn("COMPLETED_REPORTED", file_lane["source_freeze_status"])
        self.assertEqual(file_lane["qa_only_pr"], 164)
        self.assertEqual(file_lane["qa_only_head_sha"], "c9b0705b44ecd7fde02e52ea0e225f3a8fd41865")
        self.assertEqual(file_lane["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_lane["authoritative_package_version"])
        self.assertIs(file_lane["real_msix"], False)

    def test_store_assets_are_owned_by_lane_00_and_were_not_modified(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertIs(assets["duplicate_generation_required"], False)
        self.assertEqual(assets["focus_blob_shas"]["StoreLogo_png"], "8017427aabf0e30168a88353588dc2ffdc2cba6d")
        self.assertEqual(assets["file_integrity_blob_shas"]["StoreLogo_png"], "e3c9a9426a1971f21175b9b045d4d5fef83f97d5")
        self.assertIs(assets["msix_embedding_verified"], False)

    def test_signal_sprint_canonical_pointer_is_historical_not_current(self):
        current = self.overlay["products"]["signal_sprint"]
        self.assertEqual(current["current_source_sha"], "1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertEqual(current["current_request_id"], "game-signal-sprint-1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertIs(current["independently_revalidated_by_36"], False)
        active = self.canonical["active_product"]
        self.assertEqual(active["source_sha"], "c058cbf7fe38e02d929c67d047d717ff74bd522e")
        self.assertIs(active["local_execution_result"]["historical_record"], True)
        self.assertIs(current["canonical_active_product_pointer_is_historical"], True)

    def test_private_backlog_code_is_not_a_real_ingress_or_local_e2e_receipt(self):
        transport = self.overlay["transport"]
        self.assertEqual(transport["adapter_pr"], 253)
        self.assertIs(transport["approved_private_destination"], False)
        self.assertIs(transport["local_gh_auth_token_accessed"], False)
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_private_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt"], False)
        self.assertIs(transport["local_checker_receipt"], False)
        self.assertIs(transport["local_gui_install_receipt"], False)
        self.assertIs(transport["product_e2e_pass"], False)

    def test_store_and_write_safety_gates_remain_closed(self):
        safety = self.overlay["safety"]
        for key in (
            "store_submission_allowed", "certification_allowed", "publish_allowed",
            "partner_center_write_performed", "merge_performed", "main_write_performed",
            "release_write_performed", "force_push_performed", "product_code_changed",
            "png_bytes_modified_by_36", "prism_repository_touched",
            "game_gdk_godot_repositories_touched", "local_credentials_accessed",
        ):
            self.assertIs(safety[key], False, key)
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertEqual(self.overlay["store_upload_test"]["dry_run_done"], 0)
        self.assertEqual(self.overlay["store_upload_test"]["hold"], 2)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_workflows_run_the_new_private_ingress_and_current_reconciliation_tests(self):
        for name in ("e2e-artifact-custody.yml", "windows-e2e-transport-regression.yml"):
            content = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("test_private_msix_backlog_ingress.py", content)
            self.assertIn("test_private_msix_backlog_pull.py", content)
            self.assertIn(f"test_current_live_product_reconciliation_{STAMP}.py", content)


if __name__ == "__main__":
    unittest.main()
