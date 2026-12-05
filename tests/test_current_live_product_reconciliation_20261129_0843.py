"""Exact-head transport CI and current APP request artifact reconciliation for 2026-11-29 08:43 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_0843.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_0843.json"
EXPECTED_LEDGER_SHA = "d5be746afe02d4c55d730836306bfb2edc42adac"
EXPECTED_LEDGER_BYTES = 2321725
EXPECTED_LEDGER_COMMIT = "94c4f3bf097be0870aca6a3a7801cd40a473c122"
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_0843"
EXPECTED_CODE_HEAD = "a1e1e4c213f2b15ff0a04caaaff824cc388d1498"
EXPECTED_PRODUCT_CODE_HEAD = "71f07b71bf13374f78320fb1e5f9882c8f37b63e"
EXPECTED_CI_RUNS = [46202871767, 46202871741, 46202871754]

class CurrentLiveProductReconciliation0843Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(
            ["git", "fetch", "--no-tags", "--depth=10", "origin", "codex/e2e-artifact-custody-20261114"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        subprocess.run(
            ["git", "fetch", "--no-tags", "--depth=1", "origin", EXPECTED_LEDGER_COMMIT],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        cls.ledger_raw = subprocess.run(
            ["git", "show", f"{EXPECTED_LEDGER_COMMIT}:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))

    def test_canonical_ledger_blob_sha_and_byte_length(self):
        self.assertEqual(len(self.ledger_raw), EXPECTED_LEDGER_BYTES)
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + b"\0" + self.ledger_raw
        ).hexdigest()
        self.assertEqual(actual, EXPECTED_LEDGER_SHA)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_0843"], EXPECTED_OBSERVATION_KEY)

    def test_current_pr165_exact_head_ci_is_pinned_and_not_product_e2e(self):
        obs = self.ledger[EXPECTED_OBSERVATION_KEY]
        self.assertEqual(obs["pr165_head"], EXPECTED_CODE_HEAD)
        self.assertEqual(obs["pr165_product_code_head"], EXPECTED_PRODUCT_CODE_HEAD)
        self.assertEqual(obs["pr165_exact_head_ci_run_ids"], EXPECTED_CI_RUNS)
        self.assertTrue(all(x["conclusion"] == "success" and x["head_sha"] == EXPECTED_CODE_HEAD for x in obs["pr165_exact_head_ci"]))
        self.assertEqual(obs["pr165_head_compare"]["ahead_by"], 379)
        self.assertEqual(obs["pr165_product_code_to_snapshot_compare"]["ahead_by"], 33)
        self.assertFalse(obs["pr165_product_code_changed"])
        self.assertFalse(obs["e2e_pass"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(obs[field])

    def test_specialized_workflows_pin_exact_pr_head(self):
        for path in (ROOT / ".github/workflows/e2e-artifact-custody.yml", ROOT / ".github/workflows/windows-e2e-transport-regression.yml"):
            content = path.read_text(encoding="utf-8")
            self.assertIn("github.event.pull_request.head.sha || github.sha", content)
            self.assertIn("EXACT_HEAD_CHECKOUT=$actual", content)
            self.assertIn("git rev-parse HEAD", content)

    def test_focus_and_file_request_artifacts_confirm_delivery_hold(self):
        evidence = self.overlay["request_artifact_evidence"]
        for product in ("focus_session_desk", "file_integrity_ledger"):
            item = evidence[product]
            self.assertTrue(item["dry_run"])
            self.assertEqual(item["status"], "DRY_RUN")
            self.assertEqual(item["package_status"], "NOT_BUILT")
            self.assertEqual(item["official_identity_status"], "UNVERIFIED")
            self.assertIsNone(item["package_version"])
            self.assertEqual(item["github_return_status"], "NOT_APPLIED")
            self.assertFalse(item["msix_build"])
        self.assertEqual(evidence["focus_session_desk"]["source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(evidence["file_integrity_ledger"]["source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")

    def test_identity_path_conflict_version_and_asset_ownership_remain_held(self):
        focus = self.overlay["products"]["focus_session_desk"]
        filep = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertTrue(focus["identity"]["external_input_path_conflict"])
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(filep["identity"]["current_source_approved_identity_present"])
        self.assertIsNone(filep["package_version"])
        self.assertEqual(filep["store_assets"]["owner"], "00")
        self.assertEqual(self.overlay["factory_handoff_schema_gap"]["owner"], "00")
        self.assertFalse(self.overlay["factory_handoff_schema_gap"]["focus_identity_path_conflict"]["create_handoff_has_external_identity_path_argument"])

    def test_pr161_pr171_and_store_safety_remain_separate(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.overlay["store_upload_test"]["dry_run_started"])
        self.assertFalse(self.overlay["store_upload_test"]["live_started"])
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][field])
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])

if __name__ == "__main__":
    unittest.main()
