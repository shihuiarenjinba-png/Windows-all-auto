"""Supplemental PR165/PR238 exact-head and product HOLD reconciliation."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER_BLOB = "89ed08b797e7834e6e070e811b67573a9bf166b4"
LEDGER_BYTES = 2671215
PR165_HEAD = "c243f2846fc8131777f91c1d4ab4e445e1f358da"
PR238_HEAD = "b62721927597ad0e48e92ba52998179f82adebac"


class CurrentLiveProductReconciliation0148Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True,
            stdout=subprocess.PIPE,
            cwd=ROOT,
        ).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0148.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261201_0148.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_unchanged_and_supplemented_append_only(self):
        digest = hashlib.sha1(
            b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw
        ).hexdigest()
        self.assertEqual(len(self.raw), LEDGER_BYTES)
        self.assertEqual(digest, LEDGER_BLOB)
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_key"],
            "latest_execution_reconciliation_20261130_1332",
        )
        self.assertEqual(
            self.ledger["current_execution_reconciliation_key"],
            "latest_execution_reconciliation_20261201_0023",
        )
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_key_20261201_0023"],
            "latest_execution_reconciliation_20261201_0023",
        )
        self.assertEqual(
            self.ledger["current_execution_reconciliation_observed_at_utc"],
            "2026-11-30T15:23:37Z",
        )
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(
            self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"],
            LEDGER_BLOB,
        )
        self.assertFalse(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_updated"])
        self.assertEqual(self.queue["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertFalse(self.queue["canonical_ledger_reconciliation"]["canonical_ledger_updated"])

    def test_pr165_current_head_and_failure_are_not_promoted_to_product_e2e(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], PR165_HEAD)
        self.assertEqual(p["base_sha"], "145cd1f44bdec9e584eb0f045dd139ef330c6321")
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (438, 0))
        self.assertEqual(p["previous_snapshot_head_sha"], "e3115a7d4f90335e4dfb6ee93738d7570757d241")
        self.assertEqual((p["delta_from_previous_snapshot"]["ahead_by"], p["delta_from_previous_snapshot"]["behind_by"]), (2, 0))
        self.assertFalse(p["delta_from_previous_snapshot"]["product_source_paths_changed"])
        self.assertEqual(p["product_code_to_current_head_commits"], 92)
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(
            [x["run_id"] for x in p["exact_head_ci"]],
            [46454426452, 46454426968, 46454426501],
        )
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual([x["conclusion"] for x in p["exact_head_ci"]], ["failure", "success", "failure"])
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])

    def test_pr238_successor_passes_all_three_exact_head_ci_lanes(self):
        p = self.overlay["pr238"]
        self.assertEqual(p["number"], 238)
        self.assertEqual(p["base_sha"], PR165_HEAD)
        self.assertEqual(p["observed_head_sha"], PR238_HEAD)
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (18, 0))
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(
            [x["run_id"] for x in p["exact_head_ci"]],
            [46466052684, 46466052659, 46466052742],
        )
        self.assertTrue(all(x["head_sha"] == PR238_HEAD and x["exact_head"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertEqual(p["ancestry_preflight"]["status"], "PASS")
        self.assertEqual(
            p["ancestry_preflight"]["historical_ancestors_verified"],
            ["bd4346387352718f092027ba8dbf1136b64bb64b", "e389f6c0f2d24df3d5bb595b2551673e071d3ad9"],
        )
        self.assertFalse(p["product_source_paths_changed"])
        self.assertEqual(self.queue["pr238"]["observed_head_sha"], PR238_HEAD)
        self.assertEqual(self.queue["pr238"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")

    def test_pr161_and_pr171_exact_push_runs_are_separate_from_merge_refs(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(p161["exact_head_ci_event"], "push")
        self.assertEqual(p161["conclusion"], "success")
        self.assertTrue(p161["pull_request_merge_ref_was_not_used_as_exact_head_evidence"])
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(p171["exact_head_ci_event"], "push")
        self.assertEqual(p171["conclusion"], "success")
        self.assertTrue(p171["store_upload_bridge_present"])
        self.assertEqual(p171["max_batch_candidates"], 20)

    def test_focus_and_file_identity_version_and_delivery_holds_remain_exact(self):
        products = self.overlay["products"]
        focus = products["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_official_return_received"])
        self.assertFalse(focus["identity"]["version_field_present"])
        self.assertEqual(focus["identity"]["package_version_gate"], "HOLD")
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(focus["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(focus["store_assets"]["bytes_modified_by_36"])
        self.assertEqual(focus["market_fit"]["provisional_score"], 47)
        self.assertFalse(focus["market_fit"]["sale_ready"])
        self.assertFalse(focus["real_msix"])
        self.assertFalse(focus["github_backlog_receipt"])
        self.assertFalse(focus["local_pull_receipt"])
        self.assertFalse(focus["windows_checker_receipt"])
        self.assertFalse(focus["local_gui_install_receipt"])
        integrity = products["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(integrity["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(integrity["package_version"])
        self.assertEqual(integrity["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertFalse(integrity["pr95_pr115_divergence"]["integration_performed"])
        self.assertEqual(integrity["store_assets"]["owner"], "00")
        self.assertFalse(integrity["store_assets"]["bytes_modified_by_36"])
        self.assertEqual(integrity["market_fit"]["provisional_score"], 60)
        self.assertFalse(integrity["market_fit"]["sale_ready"])
        self.assertFalse(integrity["real_msix"])

    def test_authoritative_version_store_local_and_safety_gates_remain_closed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertFalse(version["version_inferred"])
        self.assertEqual(
            version["partner_center_readback"],
            "NOT_PERFORMED__ORIGINATING_AUTHENTICATED_BROWSER_CONTEXT_UNAVAILABLE",
        )
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["exact_head_sha"], PR238_HEAD)
        self.assertEqual(transport["exact_head_ci_run_ids"], [46466052684, 46466052659, 46466052742])
        for field in ("real_product_msix_received", "signature_verified", "product_e2e_pass", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(transport[field])
        eligibility = self.overlay["store_upload_test_eligibility"]
        self.assertEqual(eligibility["eligible_fresh_unsold_products"], 0)
        self.assertFalse(eligibility["dry_run_started"])
        self.assertFalse(eligibility["live_started"])
        self.assertEqual(self.overlay["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        safety = self.overlay["safety"]
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed", "partner_center_write", "identity_write", "version_write", "repositories_12_24_touched", "png_generation_or_modification", "product_source_changed", "prism_historical_identity_reused", "prism_cas_applied"):
            self.assertFalse(safety[field])
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertFalse(self.queue["e2e_pass"])
        self.assertFalse(self.queue["new_product_generation_allowed"])
        self.assertEqual(self.queue["priority"][0]["product"], "Focus Session Desk")
        self.assertEqual(self.queue["priority"][1]["product"], "File Integrity Ledger")


if __name__ == "__main__":
    unittest.main()
