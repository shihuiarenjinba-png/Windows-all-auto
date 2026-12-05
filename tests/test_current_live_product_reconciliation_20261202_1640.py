import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261202_1640"
KEY = "latest_execution_reconciliation_20261202_1640"
HEAD = "1dc75821039142aa1033a8ee633e8a32af728129"
PARENT = "b9a9a195750f21e6650176ce0f99e946705f2d6f"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PREVIOUS_OVERLAY_BLOB_SHA = "0cb6cf92e8340cf736824c77846b3a5774b92398"
RUN_IDS = [46813107248, 46813107251, 46813107255]


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation1640Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_path = OPS / "active_e2e_handoff.json"
        cls.previous_path = OPS / "active_e2e_handoff_overlay_20261202_1347.json"
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_remains_immutable_and_overlay_chain_advances(self):
        self.assertEqual(git_blob_sha(self.ledger_path), LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(self.previous_path), PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["previous_overlay"]["blob_sha"], PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261202_1347")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.queue["status"], "HOLD")

    def test_pr165_exact_head_ci_is_pinned_and_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["parent_sha"], PARENT)
        self.assertEqual(pr["branch_ref_compare"]["status"], "identical")
        self.assertEqual(pr["compare_to_base"], {"status":"ahead","ahead_by":590,"behind_by":0,"total_commits":590})
        self.assertEqual(pr["changed_files_count"], 195)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertTrue(all(x["head_sha"] == HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertIs(pr["product_e2e_pass"], False)
        for field in ("real_product_msix_received","github_backlog_receipt","local_pull_receipt_observed",
                      "local_checker_receipt_observed","local_gui_install_receipt_observed",
                      "local_windows_execution_receipt_observed","signature_verified"):
            self.assertIs(pr[field], False)
        self.assertIs(pr["current_head_commit_product_code_changed"], False)
        self.assertIs(pr["current_head_commit_store_asset_bytes_changed"], False)

    def test_pr161_and_pr171_exact_head_ci_remain_pinned(self):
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

    def test_focus_current_source_identity_is_missing_and_historical_identity_is_not_reusable(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["candidate_pr"], 163)
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["candidate_identity_file_readback"], "404_NOT_FOUND")
        historical = focus["formal_historical_identity"]
        self.assertEqual(historical["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(historical["request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertIs(historical["reusable_for_candidate"], False)
        self.assertIsNone(focus["candidate_package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["manifest"]["fields"], ["slug","kind","entry"])

    def test_file_integrity_current_identity_and_source_freeze_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        for field in ("current_source_identity_file_readback","candidate_identity_file_readback",
                      "qa_successor_identity_file_readback"):
            self.assertEqual(product[field], "404_NOT_FOUND")
        self.assertEqual(product["formal_source_pr"], 115)
        self.assertEqual(product["candidate_source_pr"], 160)
        self.assertEqual(product["qa_successor_pr"], 164)
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_msix"], False)

    def test_authoritative_version_is_not_inferred_and_partner_center_readback_is_not_claimed(self):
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
        self.assertIs(ingress["repository_visibility_verified"], True)
        self.assertEqual(ingress["status"], "NOT_ACCEPTED_AS_INGRESS__NO_VERIFIED_UPLOAD_OR_BACKLOG_CONTRACT")
        self.assertIs(ingress["approved_ingress"], False)
        self.assertIs(ingress["verified_self_hosted_runner"], False)
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_ARTIFACT_INGRESS_OR_VERIFIED_SELF_HOSTED_RUNNER")

    def test_real_msix_and_downstream_receipts_remain_false(self):
        transport = self.overlay["transport_contract"]
        for field in ("real_product_msix_received","github_backlog_receipt","local_pull_receipt",
                      "local_checker_receipt","local_gui_install_receipt","product_e2e_pass"):
            self.assertIs(transport[field], False)
        self.assertIs(self.overlay["pr165"]["signature_verified"], False)
        self.assertIs(self.overlay["local_code_sync"]["user_pc_receipt"], False)

    def test_assets_remain_owned_by_lane_00_and_are_not_modified_or_regenerated(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertIs(assets["duplicate_generation_required"], False)
        self.assertIs(assets["msix_embedding_verified"], False)
        self.assertIs(self.overlay["safety"]["png_generation_or_modification"], False)

    def test_store_and_repository_safety_controls_remain_closed(self):
        safety = self.overlay["safety"]
        for field in ("live_partner_center_write_allowed","partner_center_write_performed",
                      "identity_write_allowed","version_inference_allowed","prism_legacy_identity_cas_allowed",
                      "store_submission_allowed","certification_allowed","publish_allowed","merge_performed",
                      "main_write_performed","release_write_performed","force_push_performed",
                      "twelve_repo_touched","twentyfour_repo_touched","prism_repo_touched",
                      "game_gdk_repo_touched","godot_repo_touched","png_generation_or_modification",
                      "product_code_changed","store_write_performed"):
            self.assertIs(safety[field], False)

    def test_queue_pins_current_ci_and_keeps_append_commit_pending(self):
        ci = self.queue["current_head_ci_confirmation"]
        self.assertEqual(ci["head_sha"], HEAD)
        self.assertEqual(ci["parent_sha"], PARENT)
        self.assertEqual(ci["run_ids"], RUN_IDS)
        self.assertEqual(ci["status"], "PASS_ALL_THREE_RUNS")
        self.assertIs(ci["product_e2e_pass"], False)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertEqual(self.queue["post_append_commit_ci_run_ids"], [])
        for field in ("store_submission_allowed","certification_allowed","publish_allowed","merge_allowed","force_push_allowed"):
            self.assertIs(self.queue["policy"][field], False)


if __name__ == "__main__":
    unittest.main()
