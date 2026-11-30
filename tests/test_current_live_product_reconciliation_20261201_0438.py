import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261201_0438.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261201_0438.json"


class CurrentLiveProductReconciliation202612010438Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_remains_unchanged_and_e2e_held(self):
        o = self.overlay
        canonical = o["canonical_ledger_reconciliation"]
        self.assertEqual(o["status"], "HOLD")
        self.assertIs(o["e2e_pass"], False)
        self.assertEqual(canonical["status"], "SUPPLEMENTAL_OVERLAY_ONLY__CANONICAL_LEDGER_UNCHANGED")
        self.assertIs(canonical["canonical_ledger_updated"], False)
        self.assertEqual(canonical["canonical_ledger_blob_sha"], "89ed08b797e7834e6e070e811b67573a9bf166b4")
        self.assertEqual(canonical["canonical_current_execution_reconciliation_key"], "latest_execution_reconciliation_20261201_0023")

    def test_pr240_exact_head_ci_is_reconciled_without_product_e2e_claim(self):
        p = self.overlay["pr240"]
        self.assertEqual(p["number"], 240)
        self.assertEqual(p["verified_pr_head_sha"], "0b6ac6ae44c2501fe11c53c53fb6ded4a661d867")
        self.assertEqual(p["exact_head_checkout_sha"], p["verified_pr_head_sha"])
        self.assertEqual(p["exact_head_ci_run_ids"], [46489345095, 46489345121, 46489345345])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p["offline_qa_tests"], 791)
        self.assertTrue(p["contract_change"] == "PRODUCT_SOURCE_SHA_AND_FACTORY_BUILDER_RUN_SHA_ARE_SEPARATELY_BOUND")
        self.assertFalse(p["product_source_changed"])
        self.assertFalse(p["real_product_msix"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_factory_pr161_uses_a_runnable_marker_trigger_and_exact_head_ci(self):
        p = self.overlay["factory_ai_app_factory_pr161"]
        export = self.overlay["source_pinned_export"]
        self.assertEqual(p["head_sha"], "967bca0e62d66beb9c1219c22168ed6b9d2aeebb")
        self.assertEqual(p["factory_core_ci"], "PASS")
        self.assertEqual(p["windows_contracts"], "PASS")
        self.assertEqual(p["factory_core_ci_tests"], 278)
        self.assertEqual(p["windows_contracts_tests"], 278)
        self.assertEqual(p["windows_exe_smoke"], "SKIPPED")
        self.assertEqual(export["trigger"], "push")
        self.assertEqual(export["marker_path"], "ops/focus-session-desk-msix-export.request.json")
        self.assertTrue(export["operator_confirmation_marker_required"])
        self.assertTrue(export["workflow_dispatch_removed"])
        self.assertFalse(export["default_branch_workflow_file_present"])
        self.assertFalse(export["request_marker_committed"])
        self.assertFalse(export["workflow_dispatched"])
        self.assertFalse(export["real_msix_created"])
        self.assertFalse(p["product_source_changed"])

    def test_focus_identity_and_version_remain_source_bound_holds(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(p["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertEqual(p["identity"]["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(p["identity"]["current_source_reuse_allowed"])
        self.assertFalse(p["identity"]["current_source_official_return_received"])
        self.assertIs(self.overlay["authoritative_version_discovery"]["focus"]["tracked_identity_version_field_present"], False)
        self.assertIs(self.overlay["authoritative_version_discovery"]["focus"]["current_source_manifest_version_field_present"], False)
        self.assertIsNone(p["current_source_request"].get("authoritative_version"))
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["product_e2e_pass"])

    def test_file_integrity_identity_and_version_remain_held(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(p["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(p["identity"]["current_source_reuse_allowed"])
        self.assertIsNone(self.overlay["authoritative_version_discovery"]["file_integrity"].get("authoritative_version"))
        self.assertEqual(p["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(p["pr95_pr115_divergence"]["pr95_ahead_by"], 2)
        self.assertEqual(p["pr95_pr115_divergence"]["pr115_ahead_by"], 2)
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["product_e2e_pass"])

    def test_local_code_sync_and_store_authority_are_never_promoted(self):
        sync = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(sync["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertIs(sync["local_code_sync_pass"], False)
        self.assertEqual(sync["exact_three_sha_receipt"], "NOT_OBSERVED")
        store = self.overlay["store_upload_test_eligibility"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        for key in ("e2e_pass", "store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][key], False)

    def test_completion_queue_keeps_existing_products_in_rank_order(self):
        items = self.queue["completion_rush"]
        self.assertEqual([x["product"] for x in items], [
            "Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"
        ])
        self.assertTrue(all(x["status"] in ("DELIVERY_HOLD", "SOURCE_REBIND_REQUIRED", "LOCAL_CODE_SYNC_HOLD") for x in items))
        self.assertFalse(self.queue["new_products_allowed"])
        self.assertFalse(self.queue["e2e_pass"])
        self.assertEqual(self.queue["store_upload_test_batch"]["eligible_fresh_unsold"], 0)
        self.assertFalse(self.queue["completion_rush"][0]["request_marker_committed"])
        self.assertFalse(self.queue["transport_pipeline"]["real_package_received"])


if __name__ == "__main__":
    unittest.main()
