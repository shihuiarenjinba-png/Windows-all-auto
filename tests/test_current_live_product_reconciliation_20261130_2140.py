"""Current PR165 exact-head and current-source builder/identity reconciliation."""
import hashlib
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
KEY = "latest_execution_reconciliation_20261130_2140"
OBSERVED_HEAD = "c49f406cc6d837045432d9c8eeeaf9e6ffb92c29"
EXPECTED_LEDGER_BLOB = "54b875876e5d81a0d2d86f57fec174cab904e41d"
EXPECTED_LEDGER_BYTES = 2638435
PR165_CI_RUNS = [46356970725, 46356970733, 46356970710]


class CurrentLiveProductReconciliation2140Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE
        ).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.obs = cls.ledger[KEY]
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_2140.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_2140.json").read_text(encoding="utf-8")
        )

    def test_reconciliation_commit_is_stacked_on_observed_live_head(self):
        head_sha = subprocess.run(["git", "rev-parse", "HEAD"], check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, text=True).stdout.strip()
        root = subprocess.run(["git", "rev-parse", "--show-toplevel"], check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, text=True).stdout.strip()
        history = set(subprocess.run(
            ["git", "rev-list", "HEAD"],
            check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, text=True
        ).stdout.splitlines())
        object_type = subprocess.run(["git", "cat-file", "-t", OBSERVED_HEAD], check=False, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        merge_base = subprocess.run(["git", "merge-base", OBSERVED_HEAD, head_sha], check=False, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertIn(
            OBSERVED_HEAD,
            history,
            msg=f"{OBSERVED_HEAD} is not reachable; root={root}; head={head_sha}; object_type={object_type.stdout.strip()}; merge_base={merge_base.stdout.strip()}; merge_error={merge_base.stderr.strip()}",
        )

    def test_append_only_ledger_blob_and_current_pointer(self):
        digest = hashlib.sha1(
            b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw
        ).hexdigest()
        current_blob = subprocess.run(
            ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
            check=True, cwd=ROOT, env=GIT_ENV, stdout=subprocess.PIPE, text=True
        ).stdout.strip()
        self.assertEqual(digest, current_blob)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261130_2140"], KEY)
        current_key = self.ledger["current_execution_reconciliation_key"]
        self.assertIn(current_key, self.ledger)
        self.assertEqual(self.ledger[current_key]["observed_at_utc"], self.ledger["current_execution_reconciliation_observed_at_utc"])
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_key"],
            "latest_execution_reconciliation_20261130_1332"
        )
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.obs["observed_at_utc"], "2026-11-30T12:40:13Z")

    def test_pr165_current_exact_head_ci_does_not_promote_product_e2e(self):
        p = self.obs["pr165"]
        self.assertEqual(p["head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["base_sha"], "145cd1f44bdec9e584eb0f045dd139ef330c6321")
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (432, 0))
        self.assertEqual(p["previous_snapshot_head_sha"], "e389f6c0f2d24df3d5bb595b2551673e071d3ad9")
        self.assertEqual((p["delta_from_previous_snapshot"]["ahead_by"], p["delta_from_previous_snapshot"]["behind_by"]), (4, 0))
        self.assertFalse(p["delta_from_previous_snapshot"]["product_source_paths_changed"])
        self.assertEqual(p["product_code_head_sha"], "71f07b71bf13374f78320fb1e5f9882c8f37b63e")
        self.assertEqual(p["product_code_to_current_head_commits"], 86)
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], PR165_CI_RUNS)
        self.assertTrue(all(x["head_sha"] == OBSERVED_HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][0]["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + OBSERVED_HEAD)
        self.assertEqual(p["exact_head_ci"][1]["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + OBSERVED_HEAD)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])

    def test_pr161_and_pr171_exact_head_push_ci_are_separate_from_merge_ref_runs(self):
        p161 = self.obs["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(p161["exact_head_ci_event"], "push")
        self.assertEqual(p161["conclusion"], "success")
        self.assertEqual(p161["pull_request_merge_ref_run_id"], 42712757936)
        self.assertTrue(p161["pull_request_merge_ref_was_not_used_as_exact_head_evidence"])
        p171 = self.obs["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(p171["exact_head_ci_event"], "push")
        self.assertEqual(p171["conclusion"], "success")
        self.assertEqual(p171["pull_request_merge_ref_run_id"], 44437197470)
        self.assertTrue(p171["store_upload_bridge_present"])
        self.assertEqual(p171["max_batch_candidates"], 20)
        self.assertEqual(self.obs["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.obs["store_upload_test_eligibility"]["dry_run_started"])
        self.assertFalse(self.obs["store_upload_test_eligibility"]["live_started"])

    def test_focus_and_file_current_identity_version_gates(self):
        focus = self.obs["products"]["focus_session_desk"]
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
        self.assertEqual(focus["hold_class"], "DELIVERY_HOLD")
        self.assertFalse(focus["real_msix"])
        integrity = self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertFalse(integrity["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(integrity["package_version"])
        self.assertEqual(integrity["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual((integrity["pr95_pr115_divergence"]["pr95_ahead_by"], integrity["pr95_pr115_divergence"]["pr115_ahead_by"]), (2, 2))
        self.assertFalse(integrity["pr95_pr115_divergence"]["integration_performed"])
        self.assertFalse(integrity["real_msix"])

    def test_hardened_builder_is_not_integrated_with_current_product_sources(self):
        b = self.obs["builder_integration"]
        self.assertEqual(b["status"], "NO_BRANCH_CURRENTLY_HAS_BOTH_CURRENT_PRODUCT_SOURCE_AND_HARDENED_BUILDER")
        self.assertFalse(b["current_product_branches"][0]["source_sha_binding_check"])
        self.assertFalse(b["current_product_branches"][0]["request_id_binding_check"])
        self.assertFalse(b["current_product_branches"][0]["package_version_gate_enforced"])
        self.assertEqual(b["hardened_builder"]["head_sha"], "857769d89fb19fc21d737d59f8cb72bb2ba0ad4b")
        self.assertTrue(b["hardened_builder"]["source_sha_binding_check"])
        self.assertEqual(b["hardened_builder"]["focus_main_py_at_builder_head"], "404_NOT_FOUND")
        self.assertEqual(b["hardened_builder"]["file_integrity_main_py_at_builder_head"], "404_NOT_FOUND")
        self.assertEqual(b["external_identity_input"]["head_sha"], "bbbfcf35fac714916b470178647c9e04ed3dc6ec")
        self.assertEqual(b["external_identity_input"]["current_focus_main_py"], "404_NOT_FOUND")
        self.assertEqual(b["external_identity_input"]["current_file_integrity_main_py"], "404_NOT_FOUND")

    def test_store_logo_dimension_conflict_remains_unresolved(self):
        c = self.obs["asset_dimension_contract"]
        self.assertEqual(c["status"], "UNRESOLVED_TEST_CONTRACT_CONFLICT__NO_REAL_MSIX_TESTED")
        self.assertEqual(c["hardened_builder_pr126"]["asset_dimensions"]["StoreLogo.png"], [300, 300])
        self.assertEqual(c["windows_all_auto_pr165_fixture"]["expected_dimensions"]["StoreLogo.png"], [50, 50])
        self.assertFalse(c["png_bytes_modified_by_36"])

    def test_local_receipts_and_all_store_write_gates_remain_closed(self):
        local = self.obs["local_code_sync_receipt_status"]
        self.assertEqual(local["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(local["cloud_ci_promoted_to_local_pass"])
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed", "partner_center_write", "identity_write", "version_write", "repositories_12_24_touched", "png_generation_or_modification", "product_source_changed", "prism_historical_identity_reused", "prism_cas_applied"):
            self.assertFalse(self.obs["safety"][field])


if __name__ == "__main__":
    unittest.main()
