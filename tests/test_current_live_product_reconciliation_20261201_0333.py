import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops" / "active_e2e_handoff_overlay_20261201_0333.json"
QUEUE = ROOT / "ops" / "completion_rush_queue_20261201_0333.json"


class CurrentLiveProductReconciliation202612010333Tests(unittest.TestCase):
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

    def test_pr240_separates_product_source_and_builder_run_sha_without_claiming_e2e(self):
        p = self.overlay["pr240"]
        self.assertEqual(p["number"], 240)
        self.assertEqual(p["implementation_head_sha"], "effa2b1dc9bf639563b741fa488786de79699cfb")
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p["exact_head_checkout_sha"], p["implementation_head_sha"])
        self.assertTrue(p["contract_change"] == "PRODUCT_SOURCE_SHA_AND_FACTORY_BUILDER_RUN_SHA_ARE_SEPARATELY_BOUND")
        self.assertFalse(p["product_source_changed"])
        self.assertFalse(p["real_product_msix"])
        self.assertEqual(p["product_e2e_status"], "HOLD")

    def test_factory_source_pinned_export_is_tested_but_not_dispatched(self):
        p = self.overlay["factory_ai_app_factory_pr161"]
        export = self.overlay["source_pinned_export"]
        self.assertEqual(p["head_sha"], export["head_sha"])
        self.assertEqual(p["factory_core_ci"], "PASS")
        self.assertEqual(p["windows_contracts"], "PASS")
        self.assertEqual(p["windows_exe_smoke"], "SKIPPED")
        self.assertEqual(export["trigger"], "workflow_dispatch")
        self.assertTrue(p["workflow_dispatch_only"])
        self.assertTrue(export["manual_confirmation_required"])
        self.assertEqual(export["product_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(export["request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertFalse(export["workflow_dispatched"])
        self.assertFalse(export["real_msix_created"])

    def test_focus_identity_and_version_remain_source_bound_holds(self):
        p = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(p["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(p["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertNotEqual(p["identity"]["source_sha"], p["current_source_sha"])
        self.assertFalse(p["identity"]["current_source_reuse_allowed"])
        self.assertFalse(p["identity"]["current_source_official_return_received"])
        self.assertIs(self.overlay["authoritative_version_discovery"]["focus"]["tracked_identity_version_field_present"], False)
        self.assertIs(self.overlay["authoritative_version_discovery"]["focus"]["current_source_manifest_version_field_present"], False)
        self.assertIsNone(self.overlay["products"]["focus_session_desk"]["current_source_request"].get("authoritative_version"))
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["product_e2e_pass"])

    def test_file_integrity_identity_and_version_remain_held(self):
        p = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(p["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(p["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(p["identity"]["current_source_reuse_allowed"])
        self.assertIsNone(self.overlay["authoritative_version_discovery"]["file_integrity"].get("authoritative_version"))
        self.assertEqual(p["pr95_pr115_divergence"]["status"], "DIVERGED")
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


if __name__ == "__main__":
    unittest.main()
