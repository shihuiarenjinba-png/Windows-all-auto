import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261201_2145"
KEY = f"latest_execution_reconciliation_{STAMP}"
HEAD = "ba1430d4047e450510b0e98f92dec031e12f300e"
PARENT = "8cd17cb97401995ff5471cf94b9edff98042abd2"
RUN_IDS = [46648983571, 46648983698, 46648983315]
FOCUS_ASSETS = {
    "StoreLogo_png": "8017427aabf0e30168a88353588dc2ffdc2cba6d",
    "Square150_png": "c6060306f202b662831039b95b1352689da023c7",
    "Square44_png": "466a795ea01e34a28ac1db9aa7dcf3308464dbd0",
}
FILE_ASSETS = {
    "StoreLogo_png": "e3c9a9426a1971f21175b9b045d4d5fef83f97d5",
    "Square150_png": "df892bd2fcf7b56f9facd94054b2b1385313b030",
    "Square44_png": "d57e7a25d2a9eaa2b54d00c610f3a1ad7d4a4d49",
}
DIMENSIONS = {"StoreLogo_png":[300,300],"Square150_png":[150,150],"Square44_png":[44,44]}


class CurrentLiveProductReconciliation2145Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger=json.loads((OPS/"active_e2e_handoff.json").read_text(encoding="utf-8"))
        cls.overlay=json.loads((OPS/f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue=json.loads((OPS/f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.previous=json.loads((OPS/"active_e2e_handoff_overlay_20261201_2133.json").read_text(encoding="utf-8"))
        cls.previous_test=(ROOT/"tests/test_current_live_product_reconciliation_20261201_2133.py").read_text(encoding="utf-8")
        cls.custody_test=(ROOT/"tests/test_github_artifact_custody.py").read_text(encoding="utf-8")

    def test_canonical_ledger_is_immutable_and_snapshot_advances(self):
        raw=(OPS/"active_e2e_handoff.json").read_bytes()
        normalized=raw.replace(bytes((13,10)),bytes((10,)))
        blob_sha=hashlib.sha1(b"blob "+str(len(normalized)).encode("ascii")+bytes((0,))+normalized).hexdigest()
        self.assertEqual(blob_sha,"3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"],blob_sha)
        self.assertIs(self.overlay["canonical_ledger_mutation_performed"],False)
        self.assertEqual(self.previous["current_execution_reconciliation_key"],"latest_execution_reconciliation_20261201_2133")
        self.assertEqual(self.overlay["reconciles_against"],"latest_execution_reconciliation_20261201_2133")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"],KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"],KEY)
        self.assertEqual(self.overlay["status"],"HOLD")
        self.assertIs(self.overlay["e2e_pass"],False)

    def test_2133_failed_ci_is_triaged_without_promoting_product_e2e(self):
        failed=self.overlay["superseded_ci_attempt"]
        self.assertEqual(failed["head_sha"],HEAD)
        self.assertEqual(failed["run_ids"],RUN_IDS)
        self.assertEqual(failed["status"],"FAIL__CORRECTION_REQUIRED")
        self.assertEqual(self.overlay["pr165"]["exact_head_ci_status"],"FAIL__TWO_FIXTURE_AND_TEST_ASSERTION_FAILURES")
        self.assertEqual(self.overlay["pr165"]["exact_head_ci_run_ids"],RUN_IDS)
        self.assertEqual(self.overlay["pr165"]["product_e2e_status"],"HOLD")
        self.assertIs(self.overlay["pr165"]["product_e2e_pass"],False)

    def test_2050_post_append_ci_remains_green_on_8cd_head(self):
        proof=self.overlay["pr165_prior_snapshot_post_append_ci_resolution"]
        self.assertEqual(proof["post_append_head_sha"],PARENT)
        self.assertEqual(proof["status"],"PASS_ALL_THREE_RUNS")
        self.assertEqual(proof["run_ids"],[46641031756,46641031628,46641031866])
        self.assertEqual(proof["offline_tests_per_os"],963)
        self.assertEqual(proof["artifact_count"],0)

    def test_current_head_and_new_commit_ci_are_pinned_fail_closed(self):
        pr=self.overlay["pr165"]
        self.assertEqual(pr["head_sha"],HEAD)
        self.assertEqual(pr["current_branch_head_parent_sha"],PARENT)
        self.assertEqual((pr["ahead_by"],pr["behind_by"]),(577,0))
        self.assertEqual(pr["changed_files_count"],177)
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"],HEAD)
        self.assertEqual(self.overlay["post_append_commit_ci_status"],"PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.overlay["post_append_commit_ci_run_ids"],[])
        self.assertIsNone(self.overlay["post_append_commit_ci_head_sha"])

    def test_both_storelogo_fixtures_now_match_verified_source_dimensions(self):
        contract=self.overlay["store_asset_dimension_contract"]
        self.assertEqual(contract["source_dimensions"],DIMENSIONS)
        self.assertEqual(contract["focus_asset_blob_shas"],FOCUS_ASSETS)
        self.assertEqual(contract["file_integrity_asset_blob_shas"],FILE_ASSETS)
        self.assertEqual(contract["previous_fixture_store_logo_dimensions"],[50,50])
        self.assertEqual(contract["corrected_fixture_store_logo_dimensions"],[300,300])
        self.assertEqual(contract["custody_fixture_corrected_store_logo_dimensions"],[300,300])
        self.assertIs(contract["png_bytes_modified_by_36"],False)
        self.assertIs(contract["msix_embedding_verified"],False)
        self.assertIn("bytes((13, 10))",self.previous_test)
        self.assertIn("bytes((0,))",self.previous_test)
        self.assertIn('("StoreLogo.png", 300)',self.custody_test)

    def test_transport_fixture_counts_are_corrected(self):
        plan=self.overlay["fixture_correction_plan"]
        self.assertEqual(plan["verified_previous_head_transport_class_test_count"],16)
        self.assertEqual(plan["verified_previous_head_transport_test_file_total_count"],21)
        self.assertEqual(plan["corrected_current_transport_class_test_count"],17)
        self.assertEqual(plan["corrected_current_transport_test_file_total_count"],22)
        transport=self.overlay["transport_contract"]["fail_closed_transport_regression"]
        self.assertEqual(transport["transport_class_test_count"],17)
        self.assertEqual(transport["test_file_total_test_count"],22)

    def test_focus_and_file_identity_version_and_msix_gates_remain_held(self):
        focus=self.overlay["products"]["focus_session_desk"]
        candidate=focus["source_successor_candidate"]
        self.assertEqual(candidate["head_sha"],"dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(candidate["request_id"],"app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(candidate["candidate_identity_file_readback"],"404_NOT_FOUND")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["msix_status"],"NOT_BUILT")
        file_product=self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file_product["source_freeze_owner"],"00")
        self.assertEqual(file_product["current_source_identity_readback"],"404_NOT_FOUND")
        self.assertIsNone(file_product["package_version"])
        self.assertIs(file_product["real_msix"],False)

    def test_private_ingress_and_local_execution_remain_missing(self):
        transport=self.overlay["transport_contract"]
        self.assertIs(transport["local_to_github_artifact_upload_implemented"],False)
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"],"NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")
        self.assertIs(transport["real_product_msix_received"],False)
        self.assertIs(transport["github_backlog_receipt"],False)
        self.assertIs(transport["local_pull_receipt_observed"],False)
        self.assertIs(transport["local_checker_receipt_observed"],False)
        self.assertIs(transport["local_gui_install_receipt_observed"],False)
        self.assertIs(transport["product_e2e_pass"],False)

    def test_pr161_pr171_store_and_safety_guards_remain_unchanged(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"],"71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["branch_compare_status"],"identical")
        self.assertEqual(self.overlay["pr171"]["head_sha"],"764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"],0)
        self.assertEqual(self.overlay["store_upload_test"]["dry_run_done"],0)
        self.assertEqual(self.overlay["store_upload_test"]["draft_saved"],0)
        self.assertEqual(self.overlay["store_upload_test"]["hold"],2)
        for field in ("store_submission_allowed","certification_allowed","publish_allowed"):
            self.assertIs(self.overlay["safety"][field],False)
            self.assertIs(self.queue[field],False)


if __name__=="__main__":
    unittest.main()
