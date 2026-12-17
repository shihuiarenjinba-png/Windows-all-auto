import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261202_1937"
KEY = "latest_execution_reconciliation_20261202_1937"
HEAD = "0a3f664123bc468ca35f059d1caf4021cf154599"
PREVIOUS_HEAD = "1dc75821039142aa1033a8ee633e8a32af728129"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PREVIOUS_OVERLAY_BLOB_SHA = "191d01c6102d54b1af8cb65ff5db87a1be648916"
PREVIOUS_QUEUE_BLOB_SHA = "df9cf0bea57619367214d76f25bceeeb31564a42"
RUN_IDS = [46836034108,46836034138,46836034266]


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation1937Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_path = OPS / "active_e2e_handoff.json"
        cls.previous_overlay_path = OPS / "active_e2e_handoff_overlay_20261202_1640.json"
        cls.previous_queue_path = OPS / "completion_rush_queue_20261202_1640.json"
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))
        cls.ledger = json.loads(cls.ledger_path.read_text(encoding="utf-8"))

    def test_canonical_ledger_is_immutable_and_overlay_chain_advances(self):
        self.assertEqual(git_blob_sha(self.ledger_path), LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(self.previous_overlay_path), PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(git_blob_sha(self.previous_queue_path), PREVIOUS_QUEUE_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["previous_overlay"]["blob_sha"], PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261202_1640")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertIs(self.queue["canonical_ledger_mutation_performed"], False)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.queue["status"], "HOLD")

    def test_pr165_current_branch_and_exact_head_ci_are_pinned(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertIsNone(pr["parent_sha"])
        self.assertEqual(pr["previous_observed_head_sha"], PREVIOUS_HEAD)
        self.assertEqual(pr["previous_observed_head_compare"], {"status":"ahead","ahead_by":4,"behind_by":0})
        self.assertEqual(pr["branch_ref_compare"]["status"], "identical")
        self.assertEqual(pr["compare_to_base"], {"status":"ahead","ahead_by":594,"behind_by":0,"total_commits":594})
        self.assertEqual(pr["changed_files_count"], 198)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertTrue(all(x["head_sha"] == HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertEqual(pr["exact_head_ci"][0]["artifact_count"], 0)
        self.assertEqual(pr["exact_head_ci"][1]["jobs"][0]["tests"], 1043)
        self.assertEqual(pr["exact_head_ci"][1]["jobs"][1]["tests"], 1043)
        self.assertIs(pr["product_e2e_pass"], False)
        for field in ("real_product_msix_received","github_backlog_receipt","local_pull_receipt_observed",
                      "local_checker_receipt_observed","local_gui_install_receipt_observed",
                      "local_windows_execution_receipt_observed","signature_verified"):
            self.assertIs(pr[field], False)
        self.assertIs(pr["current_head_commit_product_code_changed"], False)
        self.assertIs(pr["current_head_commit_store_asset_bytes_changed"], False)

    def test_pr161_pr171_and_pr167_current_heads_are_directly_pinned(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["branch_ref_compare"]["status"], "identical")
        self.assertEqual(p161["run_id"], 42712757936)
        self.assertEqual(p161["run_head_sha"], p161["head_sha"])
        self.assertEqual(p161["conclusion"], "success")
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["branch_ref_compare"]["status"], "identical")
        self.assertEqual(p171["push_run_id"], 44437190317)
        self.assertEqual(p171["pull_request_run_id"], 44437197470)
        self.assertEqual(p171["push_head_sha"], p171["head_sha"])
        self.assertEqual(p171["pull_request_head_sha"], p171["head_sha"])
        self.assertIs(p171["store_upload_dry_run_started"], False)
        p167 = self.overlay["pr167"]
        self.assertEqual(p167["head_sha"], "96a9619f336db3e4a581acde6c2c47b123daae6f")
        self.assertEqual(p167["branch_ref_compare"]["status"], "identical")
        self.assertEqual(p167["exact_head_ci_run_ids"], [46722971348,46722903584,46722903578])
        self.assertTrue(all(x["conclusion"] == "success" for x in p167["exact_head_ci"]))
        self.assertIs(p167["product_msix_created"], False)
        self.assertEqual(p167["exact_head_ci"][1]["artifact_kind"], "QA_ONLY_WINDOWS_EXE")
        self.assertEqual(p167["exact_head_ci"][2]["artifact_kind"], "QA_ONLY_SYNTHETIC_FIXTURE_NOT_PRODUCT_MSIX")

    def test_focus_current_identity_is_missing_and_historical_identity_is_not_reusable(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["candidate_pr"], 163)
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["candidate_source_branch_ref_compare"]["status"], "identical")
        self.assertEqual(focus["candidate_identity_file_readback"], "404_NOT_FOUND")
        historical = focus["formal_historical_identity"]
        self.assertEqual(historical["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(historical["request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertIs(historical["reusable_for_candidate"], False)
        self.assertIsNone(focus["candidate_package_version"])
        self.assertIs(focus["real_msix"], False)

    def test_file_integrity_identity_and_owner00_source_freeze_remain_held(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        for field in ("current_source_identity_file_readback","candidate_identity_file_readback",
                      "qa_successor_identity_file_readback"):
            self.assertEqual(product[field], "404_NOT_FOUND")
        self.assertEqual(product["formal_source_pr"], 115)
        self.assertEqual(product["candidate_source_pr"], 160)
        self.assertEqual(product["qa_successor_pr"], 164)
        self.assertEqual(product["source_freeze_owner"], "00")
        self.assertEqual(product["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(product["pr160_to_pr164_compare"], {"status":"ahead","ahead_by":3,"behind_by":0})
        self.assertEqual(product["pr164_changed_files"], [
            ".github/workflows/integrity-package-request.yml",
            ".github/workflows/integrity-store-assets-gate.yml",
            "products/file-integrity-ledger/tests/windows_exe_gui_smoke.py"
        ])
        self.assertTrue(all(v["identical"] for v in product["pr160_to_pr164_product_blob_comparison"].values()))
        self.assertEqual(product["pr167_preflight_pin"]["source_pr"], 160)
        self.assertTrue(product["pr167_preflight_pin"]["update_pending_owner00_freeze"])
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_msix"], False)

    def test_authoritative_version_is_not_inferred_and_partner_center_readback_is_not_claimed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertIsNone(version["focus_candidate_package_version"])
        self.assertIsNone(version["file_package_version"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(version["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_BROWSER_CONTEXT_UNAVAILABLE")

    def test_private_backlog_candidate_is_separate_diverged_and_not_applied(self):
        ingress = self.overlay["private_ingress_discovery"]
        self.assertEqual(ingress["windows_checker_repo"], "shihuiarenjinba-png/Windows-checker")
        self.assertEqual(ingress["visibility"], "private")
        self.assertIs(ingress["approved_ingress"], False)
        self.assertIs(ingress["verified_self_hosted_runner"], False)
        candidate = ingress["pr249_candidate"]
        self.assertEqual(candidate["head_sha"], "6e4b01ef8e036fc9d4ce3f92f0e7d97707c55f51")
        self.assertEqual(candidate["compare_to_current_pr165"], {"status":"diverged","ahead_by":22,"behind_by":7,"merge_base":"96aa1c5bc2604ed919a30315d67e4c305c1325e3"})
        self.assertIs(candidate["destination_configured"], False)
        self.assertIs(candidate["remote_write_performed"], False)
        self.assertIs(candidate["integrated_into_pr165"], False)
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertEqual(transport["local_to_github_artifact_upload_blocker"], "NO_APPROVED_PRIVATE_DESTINATION_OR_AUTHORIZED_LOCAL_APPLY")

    def test_local_code_sync_manifest_does_not_cover_focus_or_file(self):
        sync = self.overlay["local_code_sync"]
        self.assertIs(sync["user_pc_receipt"], False)
        self.assertEqual(sync["pr242_manifest"]["blob_sha"], "86fa68801283251fc26fdea5c65ddb484326319d")
        self.assertEqual([x["slug"] for x in sync["pr242_manifest"]["targets"]], ["offline-notes-canary"])
        self.assertIs(sync["pr242_manifest"]["focus_file_targets_present"], False)
        self.assertEqual(sync["current_pr165_manifest_readback"], "404_NOT_FOUND")
        self.assertEqual(sync["factory_handoff_ledger"]["processed_artifacts"], [])

    def test_canonical_signal_projection_is_current_while_active_product_is_historical(self):
        ledger = self.ledger
        self.assertIs(ledger["active_product_is_historical"], True)
        self.assertEqual(ledger["active_product_record_status"], "HISTORICAL_ONLY_NOT_CURRENT_REQUEST")
        self.assertIsNone(ledger["current_active_product"])
        self.assertEqual(ledger["active_product"]["source_sha"], "c058cbf7fe38e02d929c67d047d717ff74bd522e")
        signal = self.overlay["canonical_ledger_reconciliation"]["current_signal_sprint_projection"]
        self.assertEqual(signal["source_sha"], "1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertEqual(signal["request_id"], "game-signal-sprint-1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertEqual(ledger["latest_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_1844")
        self.assertIs(self.overlay["canonical_ledger_reconciliation"]["mutation_performed"], False)

    def test_assets_remain_owned_by_lane00_and_unchanged(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertIs(assets["bytes_modified_by_36"], False)
        self.assertIs(assets["duplicate_generation_required"], False)
        self.assertTrue(assets["file_pr160_pr164_all_five_product_blobs_identical"])
        self.assertIs(assets["msix_embedding_verified"], False)
        self.assertIs(self.overlay["safety"]["png_generation_or_modification"], False)

    def test_store_batch_and_all_write_guardrails_remain_closed(self):
        store = self.overlay["store_upload_test"]
        self.assertEqual((store["total"],store["dry_run_done"],store["draft_saved"],store["hold"],store["unknown"],store["error"]),(2,0,0,2,0,0))
        self.assertEqual(store["eligible_fresh_unsold_products"],0)
        self.assertIs(store["store_dry_run_started"],False)
        safety = self.overlay["safety"]
        for field in ("live_partner_center_write_allowed","partner_center_write_performed","identity_write_allowed",
                      "version_inference_allowed","prism_legacy_identity_cas_allowed","store_submission_allowed",
                      "certification_allowed","publish_allowed","merge_performed","main_write_performed",
                      "release_write_performed","force_push_performed","twelve_repo_touched","twentyfour_repo_touched",
                      "prism_repo_touched","game_gdk_repo_touched","godot_repo_touched","png_generation_or_modification",
                      "product_code_changed","store_write_performed","private_backlog_remote_write_performed"):
            self.assertIs(safety[field],False)

    def test_new_snapshot_records_post_append_ci_without_promoting_product_e2e(self):
        expected_runs = [46865738948,46865739035,46865738989]
        overlay_status = self.overlay["snapshot_commit_ci_status"]
        if overlay_status == "PENDING_AFTER_APPEND_COMMIT":
            self.assertEqual(self.overlay["snapshot_commit_ci_run_ids"],[])
        else:
            self.assertEqual(overlay_status,"PASS_ALL_THREE_RUNS_ON_PRE_STATUS_RECORD_HEAD")
            self.assertEqual(self.overlay["snapshot_commit_ci_run_ids"],expected_runs)
            self.assertEqual(self.overlay["pr165"]["post_append_commit_sha"],"e3b56b402fdddaaef40e9ae12633cf6127c5062d")
            self.assertTrue(all(x["head_sha"] == "e3b56b402fdddaaef40e9ae12633cf6127c5062d" and x["conclusion"] == "success"
                                for x in self.overlay["pr165"]["post_append_commit_ci"]))
        queue_status = self.queue["post_append_commit_ci_status"]
        if queue_status == "PENDING_AFTER_APPEND_COMMIT":
            self.assertEqual(self.queue["post_append_commit_ci_run_ids"],[])
        else:
            self.assertEqual(queue_status,"PASS_ALL_THREE_RUNS_ON_PRE_STATUS_RECORD_HEAD")
            self.assertEqual(self.queue["post_append_commit_ci_run_ids"],expected_runs)
            self.assertEqual(self.queue["post_append_commit_ci_head_sha"],"e3b56b402fdddaaef40e9ae12633cf6127c5062d")
        self.assertIs(self.queue["current_head_ci_confirmation"]["product_e2e_pass"],False)
        self.assertEqual(self.overlay["status_record_commit_ci_status"],"PENDING_AFTER_STATUS_RECEIPT_UPDATE")
        self.assertEqual(self.queue["status_record_commit_ci_status"],"PENDING_AFTER_STATUS_RECEIPT_UPDATE")


if __name__ == "__main__":
    unittest.main()
