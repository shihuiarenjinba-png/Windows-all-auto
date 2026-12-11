import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261202_1236"
KEY = "latest_execution_reconciliation_20261202_1236"
PREVIOUS_KEY = "latest_execution_reconciliation_20261202_1037"
HEAD = "96aa1c5bc2604ed919a30315d67e4c305c1325e3"
PARENT = "aec839cb9ecd1696208161509eac7bd2392f34f3"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
RUN_IDS = [46789420218, 46789420238, 46789420534]


class CurrentLiveProductReconciliation1236Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_path = OPS / "active_e2e_handoff.json"
        cls.previous = json.loads((OPS / "active_e2e_handoff_overlay_20261202_1037.json").read_text(encoding="utf-8"))
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_unchanged_and_append_only_pointer_advances(self):
        raw = self.ledger_path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
        blob_sha = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()
        self.assertEqual(blob_sha, LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], blob_sha)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_parent_blob_sha"], blob_sha)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["reconciles_against"], self.previous["current_execution_reconciliation_key"])
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.overlay["status"], "HOLD")

    def test_pr165_current_exact_head_and_three_ci_runs_are_verified(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["parent_sha"], PARENT)
        self.assertEqual(pr["branch_ref_compare"]["status"], "identical")
        self.assertEqual((pr["compare_to_base"]["ahead_by"], pr["compare_to_base"]["behind_by"]), (587, 0))
        self.assertEqual(pr["changed_files_count"], 189)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertTrue(all(run["head_sha"] == HEAD and run["conclusion"] == "success" for run in pr["exact_head_ci"]))
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["real_product_msix_received"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_checker_receipt_observed"], False)
        self.assertEqual(pr["current_head_commit_changed_paths"], [
            "ops/active_e2e_handoff_overlay_20261202_1037.json",
            "ops/completion_rush_queue_20261202_1037.json",
            "tests/test_current_live_product_reconciliation_20261202_1037.py"
        ])
        self.assertIs(pr["current_head_commit_product_code_changed"], False)

    def test_pr161_and_pr171_exact_head_ci_are_not_product_e2e(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["run_id"], 42712757936)
        self.assertEqual(p161["run_head_sha"], p161["head_sha"])
        self.assertEqual(p161["conclusion"], "success")
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["push_run_id"], 44437190317)
        self.assertEqual(p171["pull_request_run_id"], 44437197470)
        self.assertEqual(p171["push_head_sha"], p171["head_sha"])
        self.assertEqual(p171["pull_request_head_sha"], p171["head_sha"])
        self.assertEqual(p171["push_conclusion"], "success")
        self.assertEqual(p171["pull_request_conclusion"], "success")
        self.assertIs(p171["store_upload_dry_run_started"], False)

    def test_focus_current_source_does_not_reuse_historical_identity_or_version(self):
        focus = self.overlay["products"]["focus_session_desk"]
        old = focus["historical_identity"]
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(old["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertNotEqual(old["source_sha"], focus["candidate_source_sha"])
        self.assertEqual(old["request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertIs(old["version_field_present"], False)
        self.assertEqual(old["package_version_gate"], "HOLD")
        self.assertIs(old["reusable_for_current_source"], False)
        self.assertIsNone(focus["candidate_package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["manifest"]["fields"], ["slug", "kind", "entry"])

    def test_file_integrity_source_lineage_identity_and_version_stay_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["pr95_vs_pr115"], {"status": "diverged", "ahead_by": 2, "behind_by": 2})
        self.assertEqual(product["candidate_vs_formal"], {"status": "ahead", "ahead_by": 8, "behind_by": 0})
        self.assertEqual(product["qa_successor_vs_candidate"], {"status": "ahead", "ahead_by": 3, "behind_by": 0})
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(product["current_source_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(product["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(product["qa_successor_identity_file_readback"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["product_msix_created"], False)

    def test_direct_source_readback_and_version_absence_are_recorded(self):
        readback = self.overlay["authoritative_version_discovery"]["direct_source_readback"]
        focus = readback["focus_session_desk"]
        self.assertEqual(focus["candidate_pr163"]["approved_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(focus["candidate_pr163"]["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["formal_pr94"]["identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertIs(focus["formal_pr94"]["version_field_present"], False)
        file_product = readback["file_integrity_ledger"]
        for key in ("formal_pr115", "candidate_pr160", "qa_successor_pr164"):
            self.assertEqual(file_product[key]["approved_identity_file_readback"], "404_NOT_FOUND")
        version = self.overlay["authoritative_version_discovery"]
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_BROWSER_CONTEXT_UNAVAILABLE")

    def test_real_msix_and_private_backlog_gap_are_fail_closed(self):
        interval = self.overlay["first_unconnected_interval"]
        transport = self.overlay["transport_contract"]
        self.assertEqual(interval["status"], "BLOCKED_BEFORE_REAL_MSIX_BUILD__CURRENT_SOURCE_IDENTITY_AND_AUTHORITATIVE_VERSION_REQUIRED")
        self.assertIn("approved Identity (404)", interval["primary_gap"])
        self.assertIn("authoritative four-part Version", interval["primary_gap"])
        self.assertIs(interval["false_pass_prohibited"], True)
        self.assertEqual(transport["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertIs(transport["real_product_msix_received"], False)
        self.assertIs(transport["local_checker_receipt"], False)

    def test_store_asset_blob_ids_are_preserved_and_owner_00_retains_ownership(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertEqual(assets["focus_blob_shas"], {
            "StoreLogo_png": "8017427aabf0e30168a88353588dc2ffdc2cba6d",
            "Square150_png": "c6060306f202b662831039b95b1352689da023c7",
            "Square44_png": "466a795ea01e34a28ac1db9aa7dcf3308464dbd0"
        })
        self.assertEqual(assets["file_blob_shas"], {
            "StoreLogo_png": "e3c9a9426a1971f21175b9b045d4d5fef83f97d5",
            "Square150_png": "df892bd2fcf7b56f9facd94054b2b1385313b030",
            "Square44_png": "d57e7a25d2a9eaa2b54d00c610f3a1ad7d4a4d49"
        })
        self.assertIs(assets["focus_blobs_identical_pr94_pr163"], True)
        self.assertIs(assets["file_blobs_identical_pr95_pr115_pr160_pr164"], True)
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertIs(assets["duplicate_generation_required"], False)

    def test_local_code_sync_and_store_upload_test_remain_held(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(sync["user_pc_receipt"], False)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["status"], "HOLD__NO_ELIGIBLE_FRESH_UNSOLD_PRODUCT")
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual((store["dry_run_done"], store["draft_saved"], store["hold"], store["unknown"], store["error"]), (0, 0, 2, 0, 0))
        self.assertIs(store["live_attempt_started"], False)
        self.assertIs(self.overlay["pr171"]["store_upload_dry_run_started"], False)

    def test_all_prohibited_actions_remain_false(self):
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][field], False)
            self.assertIs(self.queue["policy"][field], False)
        for field in ("merge_performed", "main_write_performed", "release_write_performed", "force_push_performed", "partner_center_write_performed", "store_write_performed"):
            self.assertIs(self.overlay["safety"][field], False)

    def test_next_append_commit_is_pending_without_promoting_product_e2e(self):
        self.assertEqual(self.queue["current_head_ci_confirmation"]["head_sha"], HEAD)
        self.assertEqual(self.queue["current_head_ci_confirmation"]["run_ids"], RUN_IDS)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertIs(self.queue["current_head_ci_confirmation"]["product_e2e_pass"], False)


if __name__ == "__main__":
    unittest.main()
