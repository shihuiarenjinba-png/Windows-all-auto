"""Current-head reconciliation: exact CI is not product E2E or Store readiness."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBS = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261201_0934.json").read_text(encoding="utf-8"))
QUEUE = json.loads((ROOT / "ops/completion_rush_queue_20261201_0934.json").read_text(encoding="utf-8"))


class CurrentLiveProductReconciliation0934(unittest.TestCase):
    def test_pr165_current_exact_head_ci_and_product_hold(self):
        p = OBS["pr165"]
        head = "cfab44a712784805c6a79322bd44ba5cd0e30714"
        self.assertEqual(p["head_sha"], head)
        self.assertEqual(p["current_branch_head_sha_at_observation"], head)
        self.assertEqual(p["head_ahead_by"], 515)
        self.assertEqual(p["head_behind_by"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(
            {x["run_id"] for x in p["exact_head_ci"]},
            {46544302864, 46544302902, 46544302844},
        )
        for run in p["exact_head_ci"]:
            self.assertEqual(run["head_sha"], head)
            self.assertTrue(run["exact_head"])
            self.assertEqual(run["conclusion"], "success")
            if "exact_head_checkout_log" in run:
                self.assertEqual(run["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + head)
            else:
                self.assertTrue(run["jobs"])
                for job in run["jobs"]:
                    self.assertEqual(job["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + head)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        self.assertFalse(p["real_msix"])
        self.assertFalse(p["github_backlog_receipt"])
        self.assertFalse(p["local_pull_receipt"])
        self.assertFalse(p["local_checker_receipt"])
        self.assertFalse(p["local_gui_install_receipt"])
        self.assertFalse(p["store_submission_allowed"])
        self.assertFalse(p["certification_allowed"])
        self.assertFalse(p["publish_allowed"])
        self.assertEqual(p["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_pr161_and_pr171_are_exact_ci_only(self):
        p161 = OBS["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(p161["conclusion"], "success")
        self.assertIn("not product E2E", p161["scope"])

        p171 = OBS["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(p171["conclusion"], "success")
        self.assertTrue(p171["store_upload_bridge_present"])
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertFalse(p171["dry_run_started"])
        self.assertFalse(p171["live_started"])
        self.assertFalse(p171["store_submission_allowed"])
        self.assertFalse(p171["certification_allowed"])
        self.assertFalse(p171["publish_allowed"])

    def test_focus_identity_is_stale_and_export_marker_is_absent(self):
        f = OBS["products"]["focus_session_desk"]
        self.assertEqual(f["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(f["current_request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(f["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(f["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(f["identity"]["current_source_official_identity_return_received"])
        self.assertEqual(f["identity"]["package_version_gate"], "HOLD")
        self.assertIsNone(f["package_version"])
        self.assertEqual(f["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")
        self.assertFalse(f["source_pinned_export_workflow"]["product_msix_created"])
        self.assertFalse(f["real_msix"])
        self.assertEqual(f["store_assets"]["owner"], "00")
        self.assertFalse(f["store_assets"]["bytes_modified_by_36"])
        self.assertFalse(f["market_fit"]["sale_ready"])

    def test_file_integrity_is_preidentity_and_lineage_diverged(self):
        f = OBS["products"]["file_integrity_ledger"]
        self.assertEqual(f["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(f["identity"]["current_source_approved_identity_present"])
        self.assertEqual(f["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(f["candidate_source"]["head_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(f["candidate_source"]["approved_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(f["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(f["pr95_pr115_divergence"]["pr95_ahead_by"], 2)
        self.assertEqual(f["pr95_pr115_divergence"]["pr115_ahead_by"], 2)
        self.assertIsNone(f["package_version"])
        self.assertFalse(f["real_msix"])
        self.assertEqual(f["source_preflight"]["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertFalse(f["source_preflight"]["product_makeappx_invoked"])
        self.assertFalse(f["source_preflight"]["product_msix_created"])
        self.assertFalse(f["candidate_source"]["exe_artifact_is_msix"])
        self.assertFalse(f["candidate_source"]["gui_artifact_is_msix"])
        self.assertEqual(f["store_assets"]["owner"], "00")
        self.assertFalse(f["store_assets"]["bytes_modified_by_36"])
        self.assertFalse(f["market_fit"]["sale_ready"])

    def test_real_transport_code_exists_but_no_real_product_artifact_is_available(self):
        t = OBS["transport_pipeline"]
        self.assertEqual(t["production_artifact_intake"], "all_auto.bridge_poll.intake")
        self.assertEqual(t["production_bundle_validation"], "all_auto.handoff_bridge.validate_bundle")
        self.assertEqual(t["independent_archive_and_package_custody"], "scripts.github_artifact_custody.verify_custody")
        self.assertTrue(t["real_package_transport_implemented"])
        self.assertTrue(t["source_bound_approved_identity_required"])
        self.assertTrue(t["authoritative_four_part_version_required"])
        self.assertTrue(t["independent_artifact_custody_required"])
        self.assertFalse(t["local_checker_and_gui_receipts_observed"])
        self.assertFalse(t["real_focus_or_file_msix_available"])
        self.assertFalse(t["real_transport_execution_this_run"])
        self.assertFalse(OBS["safety"]["store_submission_allowed"])
        self.assertFalse(OBS["safety"]["certification_allowed"])
        self.assertFalse(OBS["safety"]["publish_allowed"])
        self.assertFalse(OBS["safety"]["identity_write_allowed"])
        self.assertFalse(OBS["safety"]["version_write_allowed"])
        self.assertFalse(OBS["safety"]["merge_allowed"])
        self.assertFalse(OBS["safety"]["force_push_allowed"])

    def test_completion_queue_keeps_existing_product_order_and_no_new_products(self):
        self.assertFalse(QUEUE["new_product_generation_allowed"])
        self.assertEqual(
            [item["product"] for item in QUEUE["priority"]],
            ["Focus Session Desk", "File Integrity Ledger", "Prism Route 3D", "Signal Sprint"],
        )
        self.assertEqual([item["rank"] for item in QUEUE["priority"]], [1, 2, 3, 4])
        self.assertTrue(QUEUE["priority"][0]["product_frozen_for_package"])
        self.assertTrue(QUEUE["priority"][1]["product_frozen_for_package"])
        self.assertFalse(QUEUE["store_submission_allowed"])
        self.assertFalse(QUEUE["certification_allowed"])
        self.assertFalse(QUEUE["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
