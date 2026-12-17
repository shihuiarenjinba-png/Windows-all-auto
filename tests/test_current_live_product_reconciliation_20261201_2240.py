import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_2240"
KEY = "latest_execution_reconciliation_20261201_2240"
HEAD = "55dc7e7185e3b2e261788926802abdde6a30bb75"
RUN_IDS = [46649761223,46649761375,46649761244]
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
FOCUS_SOURCE_SHA = "dd052a8bf91cb468a885f0d3109bdf86c08715b2"
FILE_SOURCE_SHA = "33d612be2774ac155ea3d85289ec5cb7981c81c1"
FILE_CANDIDATE_SHA = "632d68e490cdc7ef4eaff90791c4411015c9d47d"


class CurrentLiveProductReconciliation2240Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_path = OPS / "active_e2e_handoff.json"
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261201_2145.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_unchanged_and_overlay_advances(self):
        raw = self.ledger_path.read_bytes()
        normalized = raw.replace(bytes((13, 10)), bytes((10,)))
        blob_sha = hashlib.sha1(
            b"blob " + str(len(normalized)).encode("ascii") + bytes((0,)) + normalized
        ).hexdigest()
        self.assertEqual(blob_sha, LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], blob_sha)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_parent_blob_sha"], blob_sha)
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"], False)
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.previous["current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_2145")
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261201_2145")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_pr165_exact_head_ci_is_green_without_promoting_product_e2e(self):
        pr = self.overlay["pr165"]
        proof = self.overlay["current_head_ci_confirmation"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"], "ba1430d4047e450510b0e98f92dec031e12f300e")
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual((pr["ahead_by"], pr["behind_by"], pr["commits"]), (578, 0, 578))
        self.assertEqual(pr["changed_files_count"], 180)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertEqual(proof["head_sha"], HEAD)
        self.assertEqual(proof["branch_ref_compare"]["status"], "identical")
        self.assertEqual(proof["compare_to_base"]["ahead_by"], 578)
        self.assertEqual(proof["status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(proof["run_ids"], RUN_IDS)
        self.assertTrue(proof["exact_head_checkout"])
        self.assertTrue(all(run["head_sha"] == HEAD and run["exact_head_checkout"] and run["conclusion"] == "success" for run in proof["runs"]))
        self.assertEqual(self.overlay["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"], HEAD)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["github_backlog_receipt"], False)

    def test_focus_uses_the_current_source_successor_without_reusing_old_identity(self):
        focus = self.overlay["products"]["focus_session_desk"]
        candidate = focus["source_successor_candidate"]
        self.assertEqual(candidate["pr_number"], 163)
        self.assertEqual(candidate["head_sha"], FOCUS_SOURCE_SHA)
        self.assertEqual(candidate["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(candidate["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(candidate["official_identity_status"], "NOT_COLLECTED")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["msix_status"], "NOT_BUILT")
        self.assertIs(candidate["stale_historical_identity_removed"], True)
        self.assertIs(focus["identity"]["current_source_reuse_allowed"], False)
        self.assertIs(focus["identity"]["current_source_official_identity_return_received"], False)
        self.assertIsNone(focus["package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertIs(candidate["store_asset_blobs_match_pr94"], True)
        self.assertIs(candidate["asset_bytes_changed"], False) if "asset_bytes_changed" in candidate else self.assertIs(candidate["store_asset_bytes_changed"], False)

    def test_file_integrity_waits_for_owner_00_source_freeze_and_current_identity(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["current_source_pr"], 115)
        self.assertEqual(product["current_source_sha"], FILE_SOURCE_SHA)
        self.assertEqual(product["candidate_source_pr"], 160)
        self.assertEqual(product["candidate_source_sha"], FILE_CANDIDATE_SHA)
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(product["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(product["identity"]["candidate_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_msix"], False)
        self.assertIs(product["local_to_github_artifact_upload_implemented"], False)

    def test_first_unconnected_segment_and_private_ingress_remain_fail_closed(self):
        interval = self.overlay["first_unconnected_interval"]
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["first_unconnected_segment"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertEqual(interval["status"], "BLOCKED_BEFORE_REAL_MSIX_BUILD__CURRENT_SOURCE_IDENTITY_AND_AUTHORITATIVE_VERSION_REQUIRED")
        self.assertIn("current-source approved Identity readback 404", interval["primary_gap"])
        self.assertIn("Package Version null", interval["primary_gap"])
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["github_backlog_receipt"], False)
        self.assertIs(transport["local_pull_receipt_observed"], False)
        self.assertIs(transport["local_checker_receipt_observed"], False)
        self.assertIs(transport["local_gui_install_receipt_observed"], False)
        self.assertIs(transport["product_e2e_pass"], False)
        ingress = self.overlay["local_artifact_ingress_assessment"]
        self.assertIs(ingress["approved_private_artifact_ingress_destination_identified"], False)
        self.assertEqual(ingress["decision"], "HOLD_UNTIL_APPROVED_PRIVATE_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertIs(ingress["public_git_or_release_upload_allowed"], False)

    def test_authoritative_version_is_not_inferred_and_partner_center_is_not_claimed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_FOUR_PART_VERSION_FOUND_IN_REVIEWED_GITHUB_EVIDENCE")
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_BROWSER_CONTEXT_UNAVAILABLE")

    def test_local_code_sync_and_store_upload_test_remain_held(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(sync["user_pc_receipt"], False)
        self.assertIs(sync["scheduler_receipt"], False)
        self.assertIs(sync["per_run_receipt"], False)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["status"], "HOLD__NO_ELIGIBLE_FRESH_UNSOLD_PRODUCT")
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual((store["dry_run_done"], store["draft_saved"], store["hold"], store["unknown"], store["error"]), (0, 0, 2, 0, 0))
        self.assertIs(store["live_attempt_started"], False)
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][field], False)
            self.assertIs(self.queue[field], False)
        self.assertIs(self.overlay["safety"]["merge_performed"], False)
        self.assertIs(self.overlay["safety"]["main_write_performed"], False)
        self.assertIs(self.overlay["safety"]["release_write_performed"], False)
        self.assertIs(self.overlay["safety"]["force_push_performed"], False)


if __name__ == "__main__":
    unittest.main()
