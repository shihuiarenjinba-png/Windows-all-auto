import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261202_1602"
KEY = "latest_execution_reconciliation_20261202_1602"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PREVIOUS_OVERLAY_BLOB_SHA = "0cb6cf92e8340cf736824c77846b3a5774b92398"
PR165_HEAD = "1dc75821039142aa1033a8ee633e8a32af728129"
PR251_HEAD = "f6f5a3b31f374932ad3743974d4e9e657d09fa26"
PR165_RUN_IDS = [46813107248, 46813107251, 46813107255]
PR251_RUN_IDS = [46828119823, 46828119770, 46828119713]


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation1602Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger_path = OPS / "active_e2e_handoff.json"
        cls.previous_path = OPS / "active_e2e_handoff_overlay_20261202_1347.json"
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_canonical_ledger_is_unchanged_and_overlay_pointer_advances(self):
        self.assertEqual(git_blob_sha(self.ledger_path), LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(self.previous_path), PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_parent_blob_sha"], LEDGER_BLOB_SHA)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["reconciles_against"], "latest_execution_reconciliation_20261202_1347")
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_pr165_current_head_and_exact_ci_are_not_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], PR165_HEAD)
        self.assertEqual(pr["branch_ref_compare"]["status"], "identical")
        self.assertEqual((pr["compare_to_base"]["ahead_by"], pr["compare_to_base"]["behind_by"]), (590, 0))
        self.assertEqual(pr["changed_files_count"], 195)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], PR165_RUN_IDS)
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["real_product_msix_received"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_checker_receipt_observed"], False)

    def test_pr251_private_backlog_contract_is_ci_green_but_not_applied(self):
        pr = self.overlay["pr251"]
        self.assertEqual(pr["base_sha"], PR165_HEAD)
        self.assertEqual(pr["head_sha"], PR251_HEAD)
        self.assertEqual((pr["compare_to_pr165"]["ahead_by"], pr["compare_to_pr165"]["behind_by"]), (3, 0))
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], PR251_RUN_IDS)
        self.assertTrue(all(x["head_sha"] == PR251_HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertTrue(pr["dry_run_default"])
        self.assertTrue(pr["apply_windows_only"])
        self.assertTrue(pr["explicit_destination_required"])
        self.assertFalse(pr["default_destination_selected"])
        self.assertFalse(pr["real_product_msix_transfer_performed"])
        self.assertFalse(pr["product_e2e_pass"])

    def test_pr161_and_pr171_exact_head_ci_do_not_promote_store_or_e2e(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["run_id"], 42712757936)
        self.assertEqual(p161["run_head_sha"], p161["head_sha"])
        self.assertEqual(p161["conclusion"], "success")
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["pull_request_run_id"], 44437197470)
        self.assertEqual(p171["pull_request_head_sha"], p171["head_sha"])
        self.assertEqual(p171["pull_request_conclusion"], "success")
        self.assertIs(p171["store_upload_dry_run_started"], False)

    def test_focus_current_source_identity_is_missing_and_historical_identity_is_not_reusable(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertEqual(focus["current_source_identity_file_readback_rechecked"], "404_NOT_FOUND")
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
        self.assertEqual(product["formal_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(product["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        for field in ("current_source_identity_file_readback", "candidate_identity_file_readback",
                      "current_source_identity_file_readback_rechecked", "candidate_identity_file_readback_rechecked"):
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
        self.assertEqual(version["browser_context_probe"], "FAILED_ORIGINATING_BROWSER_CONTEXT_REQUIRED")

    def test_private_ingress_requires_explicit_destination_and_was_not_used(self):
        ingress = self.overlay["private_ingress_discovery"]
        self.assertTrue(ingress["contract_implemented"])
        self.assertEqual(ingress["implementation_pr"], 251)
        self.assertTrue(ingress["explicit_destination_required"])
        self.assertFalse(ingress["destination_selected"])
        self.assertFalse(ingress["approved_destination"])
        self.assertFalse(ingress["verified_self_hosted_runner"])
        transport = self.overlay["transport_contract"]
        self.assertTrue(transport["local_to_github_artifact_upload_implemented"])
        self.assertFalse(transport["real_product_msix_received"])
        self.assertFalse(transport["github_backlog_receipt"])
        self.assertFalse(transport["local_pull_receipt"])
        self.assertFalse(transport["local_checker_receipt"])
        self.assertFalse(transport["local_gui_install_receipt"])
        self.assertFalse(transport["product_e2e_pass"])

    def test_factory_origin_route_is_not_misreported_as_completed_transfer(self):
        factory = self.overlay["factory_origin_route"]
        self.assertTrue(factory["preferred_when_configured"])
        self.assertEqual(factory["last_recorded_blocker"], "FACTORY_READ_TOKEN_EMPTY")
        self.assertEqual(factory["processed_artifacts"], [])
        self.assertFalse(factory["rechecked_this_run"])
        self.assertIs(factory["secret_value_read_or_logged"], False)

    def test_assets_remain_owned_by_00_and_are_not_regenerated(self):
        assets = self.overlay["asset_bytes_verification"]
        self.assertEqual(assets["owner"], "00")
        self.assertFalse(assets["revalidated_this_run"])
        self.assertFalse(assets["bytes_modified_by_36"])
        self.assertFalse(assets["duplicate_generation_required"])
        self.assertFalse(assets["msix_embedding_verified"])

    def test_local_code_sync_and_store_batch_remain_held(self):
        self.assertFalse(self.overlay["local_code_sync"]["user_pc_receipt"])
        store = self.overlay["store_upload_test"]
        self.assertEqual((store["total"], store["dry_run_done"], store["draft_saved"],
                          store["hold"], store["unknown"], store["error"]), (2, 0, 0, 2, 0, 0))
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["live_attempt_started"])
        self.assertFalse(store["store_dry_run_started"])

    def test_safety_flags_and_append_commit_ci_remain_fail_closed(self):
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                      "live_partner_center_write_allowed", "partner_center_write_performed",
                      "store_write_performed", "merge_performed", "main_write_performed",
                      "release_write_performed", "force_push_performed", "product_code_changed",
                      "png_generation_or_modification", "protected_12_24_repositories_touched",
                      "secret_values_read"):
            self.assertIs(self.overlay["safety"][field], False)
        self.assertEqual(self.queue["current_head_ci_confirmation"]["head_sha"], PR251_HEAD)
        self.assertEqual(self.queue["current_head_ci_confirmation"]["run_ids"], PR251_RUN_IDS)
        self.assertIs(self.queue["current_head_ci_confirmation"]["product_e2e_pass"], False)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")
        self.assertFalse(self.queue["canonical_ledger_mutation_performed"])


if __name__ == "__main__":
    unittest.main()
