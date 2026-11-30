"""Current PR165 exact-head, product-source and fail-closed ledger reconciliation."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = "latest_execution_reconciliation_20261130_1332"
HEAD = "e389f6c0f2d24df3d5bb595b2551673e071d3ad9"
LEDGER_APPEND_COMMIT = "bd4346387352718f092027ba8dbf1136b64bb64b"
PREVIOUS_HEAD = "1b95502850a8472893b614a4617b893ffa7951e2"
EXPECTED_LEDGER_BLOB = "54b875876e5d81a0d2d86f57fec174cab904e41d"
EXPECTED_LEDGER_BYTES = 2638435
CI_RUNS = [46343921674, 46343921690, 46343921669]


class CurrentLiveProductReconciliation1332Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.run(["git", "show", "HEAD:ops/active_e2e_handoff.json"], check=True, stdout=subprocess.PIPE).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.obs = cls.ledger[KEY]
        cls.overlay = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261130_1332.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "ops/completion_rush_queue_20261130_1332.json").read_text(encoding="utf-8"))
        cls.overlay_2140 = json.loads((ROOT / "ops/active_e2e_handoff_overlay_20261130_2140.json").read_text(encoding="utf-8"))

    def test_reconciliation_fix_is_stacked_on_ledger_append_and_observed_head(self):
        # The historical reconciliation commits belong to the current PR165
        # base branch. Check them against that fetched ref, then verify this
        # successor remains stacked directly on the same base.
        base_ref = "refs/remotes/origin/pr165-base"
        for ancestor in (LEDGER_APPEND_COMMIT, HEAD):
            result = subprocess.run(
                ["git", "merge-base", ancestor, base_ref],
                check=False,
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
            self.assertEqual(
                result.returncode,
                0,
                msg=f"ancestor={ancestor} base_ref={base_ref} cwd={ROOT} stdout={result.stdout!r} stderr={result.stderr!r}",
            )
            self.assertEqual(result.stdout.strip(), ancestor, msg=ancestor)
        stacked = subprocess.run(
            ["git", "merge-base", base_ref, "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertEqual(stacked.returncode, 0, msg=stacked.stderr or "PR238 is not stacked on PR165 base")
        expected_base = subprocess.run(
            ["git", "rev-parse", base_ref], check=True, capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
        self.assertEqual(stacked.stdout.strip(), expected_base)

    def test_canonical_ledger_hash_and_historical_pointer(self):
        digest = hashlib.sha1(b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw).hexdigest()
        current_blob = subprocess.run(
            ["git", "rev-parse", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, text=True
        ).stdout.strip()
        self.assertEqual(digest, current_blob)
        self.assertEqual(self.overlay_2140["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.overlay_2140["canonical_ledger_reconciliation"]["canonical_ledger_bytes"], EXPECTED_LEDGER_BYTES)
        current_key = self.ledger["current_execution_reconciliation_key"]
        self.assertIn(current_key, self.ledger)
        self.assertEqual(self.ledger[current_key]["observed_at_utc"], self.ledger["current_execution_reconciliation_observed_at_utc"])
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261130_1134"], "latest_execution_reconciliation_20261130_1134")
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])

    def test_pr165_exact_head_ci_does_not_promote_product_e2e(self):
        p = self.obs["pr165"]
        self.assertEqual(p["head_sha"], HEAD)
        self.assertEqual(p["previous_snapshot_head_sha"], PREVIOUS_HEAD)
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (428, 0))
        self.assertEqual((p["delta_from_previous_snapshot"]["ahead_by"], p["delta_from_previous_snapshot"]["behind_by"]), (8, 0))
        self.assertFalse(p["delta_from_previous_snapshot"]["product_source_paths_changed"])
        self.assertEqual(p["product_code_to_current_head_commits"], 82)
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], CI_RUNS)
        self.assertTrue(all(x["head_sha"] == HEAD and x["conclusion"] == "success" and x["exact_head"] for x in p["exact_head_ci"]))
        self.assertEqual(p["exact_head_ci"][0]["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + HEAD)
        self.assertEqual(p["exact_head_ci"][1]["exact_head_checkout_log"], "EXACT_HEAD_CHECKOUT=" + HEAD)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])

    def test_focus_and_file_identity_version_gates(self):
        f = self.obs["products"]["focus_session_desk"]
        self.assertEqual(f["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(f["identity"]["blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(f["identity"]["tracked_identity_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(f["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(f["identity"]["current_source_official_return_received"])
        self.assertFalse(f["identity"]["tracked_identity_version_field_present"])
        self.assertEqual(f["package_version_status"], "AUTHORITATIVE_VALUE_REQUIRED")
        self.assertEqual(
            self.obs["authoritative_version_discovery"]["focus_session_desk"]["tracked_identity_package_version_gate"],
            "HOLD",
        )
        self.assertIsNone(f["package_version"])
        self.assertEqual(f["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(f["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(f["store_assets"]["owner"], "00")
        self.assertFalse(f["store_assets"]["bytes_modified_by_36"])
        self.assertEqual(f["market_fit"]["provisional_score"], 47)
        self.assertFalse(f["market_fit"]["sale_ready"])

        g = self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(g["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertFalse(g["identity"]["current_source_approved_identity_present"])
        self.assertEqual(g["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(g["package_version"])
        self.assertEqual(g["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(g["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(g["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual((g["pr95_pr115_divergence"]["pr95_ahead_by"], g["pr95_pr115_divergence"]["pr115_ahead_by"]), (2, 2))
        self.assertFalse(g["pr95_pr115_divergence"]["integration_performed"])
        self.assertEqual(g["market_fit"]["provisional_score"], 60)
        self.assertFalse(g["market_fit"]["sale_ready"])

    def test_authoritative_version_discovery_and_transport_remain_held(self):
        v = self.obs["authoritative_version_discovery"]
        self.assertEqual(v["status"], "NO_AUTHORITATIVE_CURRENT_SOURCE_VERSION_FOUND")
        self.assertIsNone(v["focus_session_desk"]["package_version"])
        self.assertFalse(v["focus_session_desk"]["tracked_identity_version_field_present"])
        self.assertFalse(v["file_integrity_ledger"]["current_source_approved_identity_present"])
        self.assertEqual(v["file_integrity_ledger"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(v["partner_center_readback"], "NOT_PERFORMED__ORIGINATING_AUTHENTICATED_BROWSER_CONTEXT_UNAVAILABLE")
        self.assertFalse(v["version_inferred"])
        t = self.obs["transport_contract"]
        self.assertEqual(t["exact_head_sha"], HEAD)
        self.assertEqual(t["exact_head_ci_run_ids"], CI_RUNS)
        self.assertFalse(t["real_product_msix_received"])
        self.assertFalse(t["signature_verified"])
        self.assertFalse(t["product_e2e_pass"])
        first = self.obs["first_unconnected_interval"]
        self.assertEqual(first["status"], "BLOCKED_ON_CURRENT_SOURCE_APPROVED_IDENTITY_AND_AUTHORITATIVE_VERSION")
        self.assertFalse(first["factory_builder"]["product_preflight_makeappx_invoked"])
        self.assertEqual(first["factory_builder"]["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")

    def test_pr161_pr171_and_store_upload_eligibility(self):
        self.assertEqual(self.obs["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.obs["pr161"]["exact_head_ci_run_id"], 42712757936)
        self.assertEqual(self.obs["pr161"]["conclusion"], "success")
        self.assertEqual(self.obs["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.obs["pr171"]["exact_head_ci_run_id"], 44437197470)
        self.assertEqual(self.obs["pr171"]["conclusion"], "success")
        s = self.obs["store_upload_test_eligibility"]
        self.assertEqual(s["eligible_fresh_unsold_products"], 0)
        self.assertFalse(s["dry_run_started"])
        self.assertFalse(s["live_started"])
        self.assertEqual((s["draft_saved"], s["hold"], s["unknown"], s["error"]), (0, 2, 0, 0))

    def test_overlay_queue_and_all_write_gates_are_consistent(self):
        self.assertEqual(self.overlay["pr165"]["head_sha"], HEAD)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], "2c8a9863b927f534694e28601903c6ea87cfb253")
        self.assertEqual(self.queue["source_observation"]["observation_key"], KEY)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], "2c8a9863b927f534694e28601903c6ea87cfb253")
        self.assertEqual(self.queue["pr165"]["head_sha"], HEAD)
        self.assertEqual([self.queue["priority"][0]["product"], self.queue["priority"][1]["product"]], ["Focus Session Desk", "File Integrity Ledger"])
        self.assertEqual(self.queue["status"], "HOLD")
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.ledger[field])
        for field in ("partner_center_write", "identity_write", "version_write", "repositories_12_24_touched", "png_generation_or_modification", "product_source_changed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.obs["safety"][field])
        self.assertEqual(self.obs["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.obs["local_code_sync_receipt_status"]["cloud_ci_promoted_to_local_pass"])


if __name__ == "__main__":
    unittest.main()
