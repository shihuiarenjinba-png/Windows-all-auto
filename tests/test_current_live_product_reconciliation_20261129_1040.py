"""Current-head Windows E2E and delivery reconciliation for 2026-11-29 10:40 JST."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_1040.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_1040.json"
LEDGER = ROOT / "ops/active_e2e_handoff.json"
HEAD = "09fb668432530bf0133faf0c1a192078282c1ebe"
LEDGER_COMMIT = "6570dc4b3675ee06785806a54c66919e3e58e820"
LEDGER_BLOB = "8ca8a256c387c6a3d78fb5ce67ebc6cc18e44e83"
CI_RUNS = [46207699241, 46207699188, 46207699166]


class CurrentHeadReconciliation1040Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))
        cls.ledger = json.loads(LEDGER.read_text(encoding="utf-8"))

    def test_live_pr165_head_and_exact_ci_are_current(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha_at_observation"], HEAD)
        self.assertEqual(p["head_compare"]["ahead_by"], 392)
        self.assertEqual(p["product_code_to_snapshot_compare"]["ahead_by"], 46)
        self.assertEqual(p["previous_observed_snapshot_head_sha"], "2790039a66a6f235b2f72e2bba31abdc9cd89692")
        self.assertEqual(p["additional_snapshot_commits_after_0937"], 4)
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], CI_RUNS)
        self.assertTrue(all(x["conclusion"] == "success" and x["head_sha"] == HEAD
                            and x["exact_head_checkout"] == HEAD for x in p["exact_head_ci"]))
        self.assertFalse(p["product_code_changed"])
        self.assertEqual(self.overlay["snapshot_branch_state"]["current_snapshot_head_sha"], HEAD)

    def test_canonical_ledger_was_appended_without_replacing_history(self):
        reconciliation = self.overlay["canonical_ledger_reconciliation"]
        self.assertEqual(reconciliation["status"], "APPEND_ONLY_UPDATE_APPLIED")
        self.assertTrue(reconciliation["write_performed"])
        self.assertEqual(reconciliation["new_canonical_ledger_commit_sha"], LEDGER_COMMIT)
        self.assertEqual(reconciliation["new_canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1040"],
                         "latest_execution_reconciliation_20261129_1040")
        snapshot = self.ledger["latest_execution_reconciliation_20261129_1040"]
        self.assertEqual(snapshot["pr165_head"], HEAD)
        self.assertFalse(snapshot["e2e_pass"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_focus_remains_delivery_hold_and_historical_identity_is_not_reused(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["hold_class"], "DELIVERY_HOLD")
        self.assertFalse(focus["functional_hold"])
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"],
                         "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_reuse_allowed"])
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        self.assertIn("PR144_EXTERNAL_IDENTITY_INPUT_PATH_PENDING", focus["blockers"])
        self.assertEqual(self.overlay["factory_handoff_schema_gap"]["owner"], "00")

    def test_file_integrity_remains_delivery_hold_without_current_identity(self):
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["hold_class"], "DELIVERY_HOLD")
        self.assertFalse(product["functional_hold"])
        self.assertEqual(product["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(product["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(product["package_version"])
        self.assertFalse(product["real_msix"])

    def test_pr161_and_pr171_exact_heads_are_directly_confirmed(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci"][0]["run_id"], 42712757936)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci"][0]["conclusion"], "success")
        self.assertIn("not product E2E", self.overlay["pr161"]["scope"])
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci"][0]["run_id"], 44437197470)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci"][0]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["pr171"]["dry_run_started"])
        self.assertFalse(self.overlay["pr171"]["live_started"])

    def test_factory_artifact_contract_is_aligned_but_external_input_is_pending(self):
        factory = self.overlay["factory_handoff_schema_gap"]
        self.assertEqual(factory["implementation_head"], "e0962580b04d9b91f20c08cde276b89ddfffd8cc")
        self.assertEqual(factory["artifact_members"],
                         ["handoff.json", "package.msix", "approved-identity.json"])
        self.assertEqual(factory["status"],
                         "ARTIFACT_SCHEMA_IMPLEMENTED__EXTERNAL_CURRENT_SOURCE_IDENTITY_INPUT_PENDING")
        self.assertFalse(self.overlay["pr144"]["real_product_msix_created"])

    def test_file_integrity_pr95_and_pr115_remain_diverged(self):
        divergence = self.overlay["canonical_ledger_reconciliation"]
        state = self.ledger["file_integrity_pr95_pr115_divergence_20261129_1040"]
        self.assertEqual(state["status"], "DIVERGED")
        self.assertEqual(state["pr95_ahead_by"], 2)
        self.assertEqual(state["pr115_ahead_by"], 2)
        self.assertFalse(state["integration_performed"])

    def test_version_and_local_code_sync_are_not_inferred(self):
        discovery = self.overlay["authoritative_version_discovery"]
        self.assertEqual(discovery["status"], "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertFalse(discovery["version_inferred"])
        self.assertIn("NOT_PERFORMED", discovery["partner_center_readback"])
        self.assertEqual(self.overlay["local_code_sync_receipt_status"]["status"],
                         "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.overlay["local_code_sync_receipt_status"]["cloud_ci_promoted_to_local_pass"])

    def test_queue_order_and_store_authority_remain_closed(self):
        products = self.queue["priority"]
        self.assertEqual(products[0]["product"], "Focus Session Desk")
        self.assertEqual(products[1]["product"], "File Integrity Ledger")
        self.assertEqual(self.queue["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.queue["store_upload_test_eligibility"]["dry_run_started"])
        self.assertFalse(self.queue["store_upload_test_eligibility"]["live_started"])
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertFalse(self.queue[field])
            self.assertFalse(self.overlay["safety"][field])
        self.assertFalse(self.overlay["safety"]["merge_allowed"])
        self.assertFalse(self.overlay["safety"]["force_push_allowed"])
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])
        self.assertFalse(self.overlay["safety"]["png_generation_or_modification"])


if __name__ == "__main__":
    unittest.main()
