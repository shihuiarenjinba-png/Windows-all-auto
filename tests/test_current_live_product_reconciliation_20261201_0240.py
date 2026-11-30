"""Current PR238 exact-head and live product delivery reconciliation (2026-12-01 02:40 JST)."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER_BLOB = "89ed08b797e7834e6e070e811b67573a9bf166b4"
LEDGER_BYTES = 2671215
PR165_HEAD = "c243f2846fc8131777f91c1d4ab4e445e1f358da"
PR238_HEAD = "77536ca74e02f49389699edbc96fdc6c39dd62ac"


class CurrentLiveProductReconciliation0240Tests(unittest.TestCase):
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
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0240.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261201_0240.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_unchanged_and_overlay_is_append_only(self):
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
        self.assertFalse(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_updated"])
        self.assertFalse(self.queue["canonical_ledger_reconciliation"]["canonical_ledger_updated"])
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], LEDGER_BLOB)

    def test_pr165_failure_and_pr238_success_are_not_product_e2e(self):
        p165 = self.overlay["pr165"]
        self.assertEqual(p165["head_sha"], PR165_HEAD)
        self.assertEqual([x["run_id"] for x in p165["exact_head_ci"]], [46454426452, 46454426968, 46454426501])
        self.assertEqual([x["conclusion"] for x in p165["exact_head_ci"]], ["failure", "success", "failure"])
        self.assertEqual(p165["product_e2e_status"], "HOLD")
        p238 = self.overlay["pr238"]
        self.assertEqual(p238["observed_head_sha"], PR238_HEAD)
        self.assertEqual((p238["head_ahead_by"], p238["head_behind_by"]), (26, 0))
        self.assertEqual(p238["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p238["exact_head_ci"]], [46467119860, 46467120218, 46467119817])
        self.assertTrue(all(x["head_sha"] == PR238_HEAD and x["exact_head"] and x["conclusion"] == "success" for x in p238["exact_head_ci"]))
        self.assertTrue(all(x["exact_head_checkout_log"] == f"EXACT_HEAD_CHECKOUT={PR238_HEAD}" for x in p238["exact_head_ci"]))
        self.assertEqual(p238["ancestry_preflight"]["status"], "PASS")
        self.assertFalse(p238["product_source_paths_changed"])
        for field in ("real_product_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p238[field])
        self.assertEqual(self.queue["pr238"]["observed_head_sha"], PR238_HEAD)

    def test_pr161_and_pr171_push_runs_match_the_current_pr_heads(self):
        for key, expected_head, expected_run in (
            ("pr161", "71d9c2125b6aed44a86ca1872d48ad19963f3e63", 43403424936),
            ("pr171", "764721021f13be96364529650b44fb439770bac9", 44437190317),
        ):
            p = self.overlay[key]
            self.assertEqual(p["head_sha"], expected_head)
            self.assertEqual(p["run_head_sha"], expected_head)
            self.assertEqual(p["exact_head_ci_run_id"], expected_run)
            self.assertEqual(p["exact_head_ci_event"], "push")
            self.assertEqual(p["conclusion"], "success")
            self.assertTrue(p["exact_head"])
            self.assertTrue(p["pull_request_merge_ref_was_not_used_as_exact_head_evidence"])
        self.assertTrue(self.overlay["pr171"]["store_upload_bridge_present"])
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["pr171"]["dry_run_started"])
        self.assertFalse(self.overlay["pr171"]["live_started"])

    def test_focus_identity_request_version_and_assets_are_source_bound_or_held(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["current_source_request"]["request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(focus["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(focus["current_source_request"]["artifact_id"], 15166202971)
        self.assertEqual(focus["current_source_request"]["artifact_sha256"], "8f1862039297711a68bc33e8e25bea8cfc85f9926b269f0b2136bfa9986b503a")
        self.assertEqual(focus["identity"]["source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_reuse_allowed"])
        self.assertFalse(focus["identity"]["current_source_official_return_received"])
        self.assertFalse(focus["identity"]["version_field_present"])
        self.assertIsNone(focus["current_source_request"]["authoritative_version"])
        self.assertFalse(focus["manifest"]["package_version_present"])
        self.assertEqual(focus["manifest"]["fields"], ["slug", "kind", "entry"])
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(focus["store_assets"]["bytes_modified_by_36"])
        self.assertEqual(
            {k: v["blob_sha"] for k, v in focus["store_assets"]["assets"].items()},
            {
                "StoreLogo.png": "8017427aabf0e30168a88353588dc2ffdc2cba6d",
                "Square150.png": "c6060306f202b662831039b95b1352689da023c7",
                "Square44.png": "466a795ea01e34a28ac1db9aa7dcf3308464dbd0",
            },
        )
        self.assertFalse(focus["real_msix"])
        self.assertFalse(focus["github_backlog_receipt"])
        self.assertFalse(focus["local_pull_receipt"])
        self.assertFalse(focus["windows_checker_receipt"])
        self.assertFalse(focus["local_gui_install_receipt"])
        self.assertFalse(focus["product_e2e_pass"])
        self.assertEqual(focus["market_fit"]["provisional_score"], 47)
        self.assertFalse(focus["market_fit"]["sale_ready"])

    def test_file_identity_request_version_assets_and_pr_divergence_remain_held(self):
        item = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(item["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(item["current_source_request"]["request_id"], "app-file-integrity-ledger-33d612be2774")
        self.assertEqual(item["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(item["current_source_request"]["artifact_id"], 14934034365)
        self.assertEqual(item["current_source_request"]["artifact_sha256"], "697528b3b0769e3962eebfa0efcdcb026618cd378d97fc60c4f234017882527e")
        self.assertEqual(item["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(item["identity"]["current_source_approved_identity_present"])
        self.assertFalse(item["identity"]["current_source_reuse_allowed"])
        self.assertEqual(item["manifest"]["fields"], ["slug", "kind", "entry"])
        self.assertFalse(item["manifest"]["package_version_present"])
        self.assertIsNone(item["current_source_request"]["authoritative_version"])
        self.assertEqual(item["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual((item["pr95_pr115_divergence"]["pr95_ahead_by"], item["pr95_pr115_divergence"]["pr115_ahead_by"]), (2, 2))
        self.assertFalse(item["pr95_pr115_divergence"]["integration_performed"])
        self.assertEqual(
            {k: v["blob_sha"] for k, v in item["store_assets"]["assets"].items()},
            {
                "StoreLogo.png": "e3c9a9426a1971f21175b9b045d4d5fef83f97d5",
                "Square150.png": "df892bd2fcf7b56f9facd94054b2b1385313b030",
                "Square44.png": "d57e7a25d2a9eaa2b54d00c610f3a1ad7d4a4d49",
            },
        )
        self.assertFalse(item["store_assets"]["bytes_modified_by_36"])
        self.assertFalse(item["real_msix"])
        self.assertFalse(item["product_e2e_pass"])
        self.assertEqual(item["market_fit"]["provisional_score"], 60)
        self.assertFalse(item["market_fit"]["sale_ready"])

    def test_version_builder_transport_store_and_safety_gates_remain_closed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertEqual(version["status"], "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertFalse(version["version_inferred"])
        self.assertEqual(
            version["partner_center_readback"],
            "NOT_PERFORMED__ORIGINATING_AUTHENTICATED_BROWSER_CONTEXT_UNAVAILABLE",
        )
        builder = self.overlay["builder_integration"]
        self.assertEqual(builder["current_focus_builder_blob_sha"], "2eb916689b6be961f76190674524e4f0ef440d0b")
        self.assertEqual(builder["current_file_builder_blob_sha"], "2eb916689b6be961f76190674524e4f0ef440d0b")
        self.assertEqual(builder["hardened_builder_blob_sha"], "b9c8f896f6acc621024854bd226f37bbf2f26e01")
        self.assertFalse(builder["integration_performed"])
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["exact_head_sha"], PR238_HEAD)
        self.assertEqual(transport["exact_head_ci_run_ids"], [46467119860, 46467120218, 46467119817])
        for field in ("real_product_msix_created", "github_backlog_receipt", "physical_local_pull_receipt", "windows_checker_product_receipt", "local_gui_install_receipt", "product_e2e_pass"):
            self.assertFalse(transport[field])
        self.assertEqual(transport["artifact_count"], 0)
        self.assertEqual(self.overlay["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test_eligibility"]["dry_run_started"])
        self.assertFalse(self.overlay["store_upload_test_eligibility"]["live_started"])
        self.assertEqual(
            self.overlay["local_code_sync_receipt_status"]["status"],
            "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN",
        )
        safety = self.overlay["safety"]
        for field in (
            "e2e_pass", "store_submission_allowed", "certification_allowed", "publish_allowed",
            "partner_center_write", "identity_write", "version_write", "package_upload",
            "merge_allowed", "force_push_allowed", "main_release_write", "repositories_12_24_touched",
            "png_generation_or_modification", "product_source_changed", "prism_historical_identity_reused",
            "prism_cas_applied"
        ):
            self.assertFalse(safety[field])
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertFalse(self.queue["e2e_pass"])
        self.assertFalse(self.queue["new_product_generation_allowed"])
        self.assertEqual([x["product"] for x in self.queue["priority"][:2]], ["Focus Session Desk", "File Integrity Ledger"])
        self.assertEqual(self.queue["priority"][0]["state"], "POST_IDENTITY_UPGRADE")
        self.assertEqual(self.queue["priority"][1]["state"], "POST_IDENTITY_UPGRADE")


if __name__ == "__main__":
    unittest.main()
