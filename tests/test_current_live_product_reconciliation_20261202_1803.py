from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
STAMP = "20261202_1803"
OVERLAY_PATH = ROOT / "ops" / f"active_e2e_handoff_overlay_{STAMP}.json"
QUEUE_PATH = ROOT / "ops" / f"completion_rush_queue_{STAMP}.json"
CANONICAL_PATH = ROOT / "ops" / "active_e2e_handoff.json"
FACTORY_PATH = ROOT / "ops" / "factory_handoff_ledger.json"
PREVIOUS_OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_202612021759.json"
PREVIOUS_QUEUE = ROOT / "ops" / "completion_rush_queue_202612021759.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def git_blob_sha(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


class CurrentLiveProductReconciliation1803Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = load_json(OVERLAY_PATH)
        cls.queue = load_json(QUEUE_PATH)

    def test_append_only_snapshots_preserve_canonical_and_factory_ledgers(self):
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["product_e2e_pass"], False)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], "latest_execution_reconciliation_202612021803")
        self.assertEqual(self.queue["current_execution_reconciliation_key"], "latest_execution_reconciliation_202612021803")
        self.assertEqual(git_blob_sha(CANONICAL_PATH), "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(git_blob_sha(FACTORY_PATH), "c4eb580a8c07054f840e7464c2eef3febe443b0c")
        self.assertEqual(git_blob_sha(PREVIOUS_OVERLAY), "d7c2946756c9f9fec71a8091016f7fac63f36245")
        self.assertEqual(git_blob_sha(PREVIOUS_QUEUE), "287c96c6858a5d1afd3604114c9f8c2e40c49760")
        self.assertEqual(self.overlay["canonical_ledger"]["blob_sha"], "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(self.overlay["factory_handoff_ledger"]["blob_sha"], "c4eb580a8c07054f840e7464c2eef3febe443b0c")
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.overlay["factory_handoff_ledger"]["processed_artifacts"], [])

    def test_pr165_current_exact_head_ci_is_infrastructure_only(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], "0a3f664123bc468ca35f059d1caf4021cf154599")
        self.assertEqual(pr["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(pr["compare_to_base"]["ahead_by"], 594)
        self.assertEqual(pr["compare_to_base"]["behind_by"], 0)
        ci = pr["exact_head_ci"]
        self.assertEqual(ci["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([r["run_id"] for r in ci["runs"]], [46836034108, 46836034266, 46836034138])
        self.assertTrue(all(r["head_sha"] == pr["head_sha"] and r["status"] == "SUCCESS" and r["artifact_count"] == 0 for r in ci["runs"]))
        self.assertIs(ci["product_e2e_pass"], False)

    def test_pr161_and_pr171_exact_heads_remain_pinned(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci"]["run_id"], 42712757936)
        self.assertEqual(p161["exact_head_ci"]["run_head_sha"], p161["head_sha"])
        self.assertEqual(p161["exact_head_ci"]["status"], "SUCCESS_EXACT_COMMIT_SHA")
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci"]["push_run_id"], 44437190317)
        self.assertEqual(p171["exact_head_ci"]["pull_request_run_id"], 44437197470)
        self.assertEqual(p171["exact_head_ci"]["push_head_sha"], p171["head_sha"])
        self.assertEqual(p171["exact_head_ci"]["pull_request_head_sha"], p171["head_sha"])
        self.assertFalse(p171["store_upload_dry_run_started"])

    def test_pr253_is_the_clean_successor_on_current_pr165_head(self):
        pr = self.overlay["successor_pr253"]
        self.assertEqual(pr["base_sha"], "0a3f664123bc468ca35f059d1caf4021cf154599")
        self.assertEqual(pr["current_head_sha"], "0ce05823118be1589ee89ab01cd2555bb90d774c")
        self.assertEqual(pr["current_head_parent_sha"], "62f394bf023fbdb9c60881be63ca72595eb94c0a")
        self.assertEqual(pr["branch_ref_compare"], "IDENTICAL")
        self.assertEqual(pr["compare_to_base"], {"status": "AHEAD", "ahead_by": 6, "behind_by": 0})
        self.assertEqual(pr["changed_files_count"], 15)
        self.assertTrue(pr["mergeable"])
        ci = pr["exact_head_ci"]
        self.assertEqual(ci["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([r["run_id"] for r in ci["runs"]], [46846507590, 46846507614, 46846507612])
        self.assertTrue(all(r["head_sha"] == pr["current_head_sha"] and r["status"] == "SUCCESS" and r["artifact_count"] == 0 for r in ci["runs"]))
        self.assertEqual(ci["runs"][0]["ingress_tests"], 11)
        self.assertEqual(ci["runs"][0]["pull_tests"], 5)
        self.assertEqual(ci["runs"][2]["tests_per_platform"], 1079)
        self.assertIs(ci["product_e2e_pass"], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_pr249_is_diverged_and_older_successors_are_not_reused(self):
        compare = self.overlay["pr249"]["compare_from_pr165"]
        self.assertEqual(compare["status"], "DIVERGED")
        self.assertEqual((compare["ahead_by"], compare["behind_by"]), (22, 7))
        self.assertEqual(compare["merge_base"], "96aa1c5bc2604ed919a30315d67e4c305c1325e3")
        self.assertEqual(self.overlay["superseded_predecessors"]["pr251"]["base_sha"], "1dc75821039142aa1033a8ee633e8a32af728129")
        self.assertTrue(self.overlay["superseded_predecessors"]["pr251"]["superseded_by_pr253"])
        self.assertTrue(self.overlay["superseded_predecessors"]["pr252"]["stacked_on_superseded_lineage"])

    def test_focus_and_file_current_source_identity_and_version_remain_missing(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_pr"], 163)
        self.assertEqual(focus["current_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["current_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(focus["authoritative_package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertFalse(focus["historical_identity"]["reusable_for_pr163"])
        self.assertEqual(focus["manifest"]["fields"], ["slug", "kind", "entry"])
        file_lane = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file_lane["selected_source_pr"], 160)
        self.assertEqual(file_lane["selected_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(file_lane["selected_request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertEqual(file_lane["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(file_lane["qa_successor_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_lane["authoritative_package_version"])
        self.assertFalse(file_lane["real_msix"])
        self.assertIn("COMPLETED_REPORTED", file_lane["source_freeze_status"])

    def test_store_asset_git_blob_ids_are_reconfirmed_without_36_writes(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertTrue(assets["blob_ids_revalidated_this_run"])
        self.assertFalse(assets["bytes_modified_by_36"])
        self.assertFalse(assets["duplicate_generation_required"])
        self.assertEqual(assets["focus_blob_shas"]["StoreLogo_png"], "8017427aabf0e30168a88353588dc2ffdc2cba6d")
        self.assertEqual(assets["file_integrity_blob_shas"]["StoreLogo_png"], "e3c9a9426a1971f21175b9b045d4d5fef83f97d5")
        self.assertFalse(assets["msix_embedding_verified"])

    def test_private_backlog_adapter_is_code_only_and_fail_closed(self):
        transport = self.overlay["transport"]
        self.assertEqual(transport["adapter_pr"], 253)
        self.assertEqual(transport["adapter_head_sha"], "0ce05823118be1589ee89ab01cd2555bb90d774c")
        self.assertEqual(transport["adapter_tests"], {"ingress": 11, "pull": 5, "reconciliation_snapshot_tests": [10, 10], "offline_qa_tests_per_platform": 1079})
        self.assertFalse(transport["approved_private_destination"])
        self.assertFalse(transport["local_gh_auth_token_accessed"])
        self.assertFalse(transport["real_product_msix_received"])
        self.assertFalse(transport["github_private_backlog_receipt"])
        self.assertFalse(transport["local_pull_receipt"])
        self.assertFalse(transport["local_checker_receipt"])
        self.assertFalse(transport["local_gui_install_receipt"])
        self.assertFalse(transport["product_e2e_pass"])
        ingress = self.overlay["private_ingress_discovery"]
        self.assertFalse(ingress["production_destination_approved"])
        self.assertFalse(ingress["environment_variable_read"])
        self.assertFalse(ingress["local_auth_accessed"])
        self.assertFalse(ingress["windows_checker_repo"]["accepted_as_package_backlog"])
        self.assertEqual(ingress["windows_checker_repo"]["code_search_hits"], 0)

    def test_store_and_repository_safety_controls_remain_closed(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][key], False)
            self.assertIs(self.queue["policy"][key], False)
        for key in ("partner_center_write_performed", "merge_performed", "main_write_performed", "release_write_performed", "force_push_performed", "product_code_changed", "local_credentials_accessed"):
            self.assertIs(self.overlay["safety"][key], False)
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertEqual(self.overlay["store_upload_test"]["dry_run_done"], 0)
        self.assertEqual(self.overlay["store_upload_test"]["hold"], 2)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_workflows_include_this_exact_reconciliation_test(self):
        for name in ("e2e-artifact-custody.yml", "windows-e2e-transport-regression.yml"):
            content = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("active_e2e_handoff_overlay_20261202_1803.json", content)
            self.assertIn("completion_rush_queue_20261202_1803.json", content)
            self.assertIn("test_current_live_product_reconciliation_20261202_1803.py", content)
            self.assertIn("Current live-head and private MSIX adapter reconciliation 1803", content)


if __name__ == "__main__":
    unittest.main()
