import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261202_1347"
KEY = "latest_execution_reconciliation_20261202_1347"
HEAD = "bf8ccc778ab16298876012f5a58e158ffffc6510"
PARENT = "96aa1c5bc2604ed919a30315d67e4c305c1325e3"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PREVIOUS_OVERLAY_BLOB_SHA = "a611802aa4df31063e279c4b9b74b624651d74e3"
RUN_IDS = [46804400194, 46804400190, 46804400221]


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation1347Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_path = OPS / "active_e2e_handoff.json"
        cls.previous_path = OPS / "active_e2e_handoff_overlay_20261202_1236.json"
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_unchanged_and_overlay_pointer_advances(self):
        self.assertEqual(git_blob_sha(self.ledger_path), LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(self.previous_path), PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_parent_blob_sha"], LEDGER_BLOB_SHA)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261202_1236")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_pr165_current_exact_head_and_ci_are_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["parent_sha"], PARENT)
        self.assertEqual(pr["branch_ref_compare"]["status"], "identical")
        self.assertEqual((pr["compare_to_base"]["ahead_by"], pr["compare_to_base"]["behind_by"]), (588, 0))
        self.assertEqual(pr["changed_files_count"], 192)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertTrue(all(x["head_sha"] == HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["real_product_msix_received"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_checker_receipt_observed"], False)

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

    def test_focus_identity_is_missing_on_candidate_and_historical_identity_is_not_reusable(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["candidate_identity_file_readback"], "404_NOT_FOUND")
        old = focus["formal_historical_identity"]
        self.assertEqual(old["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertNotEqual(old["source_sha"], focus["candidate_source_sha"])
        self.assertEqual(old["request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertIs(old["version_field_present"], False)
        self.assertIs(old["reusable_for_candidate"], False)
        self.assertIsNone(focus["candidate_package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["manifest"]["fields"], ["slug", "kind", "entry"])

    def test_file_integrity_identity_and_source_freeze_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        for field in ("current_source_identity_file_readback", "candidate_identity_file_readback", "qa_successor_identity_file_readback"):
            self.assertEqual(product[field], "404_NOT_FOUND")
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_msix"], False)

    def test_no_authoritative_version_or_partner_center_readback_is_claimed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_BROWSER_CONTEXT_UNAVAILABLE")

    def test_private_backlog_ingress_is_not_invented(self):
        ingress = self.overlay["private_ingress_discovery"]
        self.assertEqual(ingress["windows_checker_repo"], "shihuiarenjinba-png/Windows-checker")
        self.assertEqual(ingress["visibility"], "private")
        self.assertEqual(ingress["status"], "NOT_ACCEPTED_AS_INGRESS__NO_VERIFIED_UPLOAD_OR_BACKLOG_CONTRACT")
        self.assertIs(ingress["approved_ingress"], False)
        self.assertIs(ingress["verified_self_hosted_runner"], False)
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")

    def test_real_msix_and_all_downstream_receipts_remain_false(self):
        transport = self.overlay["transport_contract"]
        for field in ("real_product_msix_received", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt", "product_e2e_pass"):
            self.assertIs(transport[field], False)
        self.assertIs(self.overlay["pr165"]["signature_verified"], False)
        self.assertIs(self.overlay["local_code_sync"]["user_pc_receipt"], False)

    def test_assets_are_not_modified_or_regenerated_by_this_lane(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["revalidated_this_run"], False)
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertIs(assets["duplicate_generation_required"], False)
        self.assertIs(assets["msix_embedding_verified"], False)

    def test_store_upload_batch_remains_held_and_all_writes_are_disabled(self):
        store = self.overlay["store_upload_test"]
        self.assertEqual((store["total"], store["dry_run_done"], store["draft_saved"], store["hold"], store["unknown"], store["error"]), (2, 0, 0, 2, 0, 0))
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertIs(store["live_attempt_started"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][field], False)
            self.assertIs(self.queue["policy"][field], False)
        for field in ("partner_center_write_performed", "store_write_performed", "merge_performed", "main_write_performed", "release_write_performed", "force_push_performed", "png_generation_or_modification"):
            self.assertIs(self.overlay["safety"][field], False)

    def test_append_commit_ci_is_pending_without_promoting_e2e(self):
        self.assertEqual(self.queue["current_head_ci_confirmation"]["head_sha"], HEAD)
        self.assertEqual(self.queue["current_head_ci_confirmation"]["run_ids"], RUN_IDS)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertIs(self.queue["current_head_ci_confirmation"]["product_e2e_pass"], False)


if __name__ == "__main__":
    unittest.main()
