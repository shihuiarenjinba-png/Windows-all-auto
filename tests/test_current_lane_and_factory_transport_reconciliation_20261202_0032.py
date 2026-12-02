import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261202_0032.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261202_0032.json").read_text(encoding="utf-8"))


class CurrentLaneAndFactoryTransportReconciliationTests(unittest.TestCase):

    def test_canonical_ledger_blob_is_pinned_and_unchanged(self):
        ledger = OVERLAY["canonical_ledger"]
        self.assertEqual(ledger["path"], "ops/active_e2e_handoff.json")
        self.assertEqual(ledger["blob_sha"], "3234405170082cf88d0d5700c8d6cecb2c46cb48")
        self.assertEqual(ledger["parent_commit"], "dea6f5b5610c6988f68cd6bb2fedfdafe58cdad4")
        self.assertEqual(ledger["status"], "PRESERVED")
        self.assertEqual(ledger["e2e_status"], "HOLD")

    def test_pr161_and_pr165_exact_heads_remain_distinct(self):
        self.assertEqual(OVERLAY["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertTrue(OVERLAY["pr161"]["branch_head_matches"])
        self.assertEqual(OVERLAY["pr165"]["head_sha"], "aef2efa646e121d17344dd5c2ad57025204c36a6")
        self.assertTrue(OVERLAY["pr165"]["branch_head_matches"])
        self.assertEqual(OVERLAY["pr165"]["e2e_status"], "HOLD")
        self.assertFalse(OVERLAY["pr165"]["real_product_msix"])

    def test_focus_current_source_has_no_approved_identity_or_version(self):
        focus = OVERLAY["products"]["focus_session_desk"]
        self.assertEqual(focus["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["approved_identity_status"], "NOT_COLLECTED")
        self.assertEqual(focus["approved_identity_file_at_exact_source"], "404_NOT_FOUND")
        self.assertEqual(focus["authoritative_package_version"], "UNAVAILABLE")
        self.assertEqual(focus["product_msix"], "NOT_BUILT")
        self.assertEqual(focus["delivery_state"], "DELIVERY_HOLD")

    def test_file_integrity_current_source_and_preflight_are_bound(self):
        product = OVERLAY["products"]["file_integrity_ledger"]
        self.assertEqual(product["source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertTrue(product["msix_export_probe"]["exact_current_source"])
        self.assertEqual(product["msix_export_probe"]["selection_result"],
                         "MSIX_SELECTION_HOLD: approved Identity absent")
        preflight = product["package_preflight"]
        self.assertEqual(preflight["identity"], "MISSING")
        self.assertEqual(preflight["version"], "UNAVAILABLE")
        self.assertFalse(preflight["product_msix_created"])

    def test_factory_intake_transport_is_real_but_secret_is_empty(self):
        intake = OVERLAY["existing_factory_artifact_transport"]
        self.assertEqual(intake["latest_observed_run"]["run_id"], 46570735438)
        self.assertEqual(intake["latest_observed_run"]["secret_value_status"],
                         "EMPTY_CONFIRMED_FROM_RUN_LOG")
        self.assertEqual(intake["latest_observed_run"]["transfer_step"], "SKIPPED")
        self.assertEqual(intake["artifact_ledger"]["content"]["processed_artifacts"], [])
        self.assertEqual(intake["components"][-1], "scripts/local_checker_queue.py")

    def test_producer_bundle_and_consumer_requirements_are_not_conflated(self):
        producer = OVERLAY["producer_consumer_contract"]
        self.assertFalse(producer["current_factory_msix_handoff_includes_approved_identity"])
        self.assertEqual(producer["current_factory_msix_handoff_outputs"],
                         ["handoff.json", "package.msix"])
        self.assertTrue(producer["windows_all_auto_consumer"]["requires_approved_identity_file_sha"])
        self.assertFalse(producer["producer_contract_pr"]["integrated_into_file_pr160_branch"])
        self.assertFalse(producer["producer_contract_pr"]["integrated_into_focus_pr163_branch"])

    def test_fake_private_ingress_is_not_mistaken_for_factory_artifact_route(self):
        private = OVERLAY["private_msix_ingress_contract"]
        self.assertEqual(private["implementation"], "FAKE_TRANSPORT_ONLY")
        self.assertIn("not a prerequisite", private["role"])
        self.assertEqual(OVERLAY["existing_factory_artifact_transport"]["implementation_status"],
                         "EXISTS")

    def test_local_and_store_e2e_are_not_promoted(self):
        local = OVERLAY["local_windows"]
        self.assertFalse(local["local_artifact_custody_receipt"])
        self.assertEqual(local["windows_checker"], "NOT_RUN")
        self.assertEqual(local["gui_install_or_launch"], "NOT_RUN")
        self.assertFalse(local["e2e_pass"])
        store = OVERLAY["store_upload_test"]
        self.assertEqual(store["hold"], 2)
        self.assertEqual(store["dry_run_done"], 0)
        self.assertFalse(store["store_submission_allowed"])
        self.assertFalse(store["certification_allowed"])
        self.assertFalse(store["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
