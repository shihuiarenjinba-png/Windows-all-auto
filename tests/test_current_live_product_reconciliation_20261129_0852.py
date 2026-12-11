"""Exact-head E2E transport and ledger reconciliation for 2026-11-29 08:52 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_0852.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_0852.json"
EXPECTED_LEDGER_SHA = "42310011c3c1ab02e25f5ff035b9b1d6029547be"
EXPECTED_LEDGER_BYTES = 2352685
EXPECTED_LEDGER_COMMIT = "ba2ba8cc3f3f2818c87721124ee10692c5ab94dd"
EXPECTED_OBSERVATION_KEY = "latest_execution_reconciliation_20261129_0852"
EXPECTED_CODE_HEAD = "f206ffaa98f740f0af53789eafffc2b9fb81337d"
EXPECTED_CI_RUNS = [46203626153, 46203626107, 46203626103]

class CurrentLiveProductReconciliation0852Tests(unittest.TestCase):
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
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_0852"], EXPECTED_OBSERVATION_KEY)

    def test_exact_head_ci_is_not_product_e2e(self):
        obs = self.ledger[EXPECTED_OBSERVATION_KEY]
        self.assertEqual(obs["pr165_head"], EXPECTED_CODE_HEAD)
        self.assertEqual(obs["pr165_exact_head_ci_run_ids"], EXPECTED_CI_RUNS)
        self.assertTrue(all(x["conclusion"] == "success" and x["head_sha"] == EXPECTED_CODE_HEAD for x in obs["pr165_exact_head_ci"]))
        self.assertEqual(obs["pr165_head_compare"]["ahead_by"], 384)
        self.assertEqual(obs["pr165_product_code_to_snapshot_compare"]["ahead_by"], 38)
        self.assertFalse(obs["pr165_product_code_changed"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(obs[field])

    def test_all_historical_ledger_tests_fetch_their_exact_commit(self):
        cases = {
            "0852": "ba2ba8cc3f3f2818c87721124ee10692c5ab94dd",
            "0248": "e9d42a64225951a038517003e6fc42a093b39a1e",
            "0323": "c8749330db0723b9e52a0442f0d6f9aa41f3c88e",
            "0440": "4b3c6d954cc724762b69d11365e64bc55cd645da",
        }
        for suffix, commit in cases.items():
            content = (ROOT / f"tests/test_current_live_product_reconciliation_20261129_{suffix}.py").read_text(encoding="utf-8")
            self.assertIn('["git", "fetch", "--no-tags", "--depth=1", "origin", EXPECTED_LEDGER_COMMIT]', content)
            self.assertIn(commit, content)

    def test_request_artifacts_and_delivery_holds_remain_unpromoted(self):
        evidence = self.overlay["request_artifact_evidence"]
        for product in ("focus_session_desk", "file_integrity_ledger"):
            item = evidence[product]
            self.assertTrue(item["dry_run"])
            self.assertEqual(item["package_status"], "NOT_BUILT")
            self.assertEqual(item["official_identity_status"], "UNVERIFIED")
            self.assertIsNone(item["package_version"])
            self.assertEqual(item["github_return_status"], "NOT_APPLIED")
        focus = self.overlay["products"]["focus_session_desk"]
        filep = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertTrue(focus["identity"]["external_input_path_conflict"])
        self.assertFalse(filep["identity"]["current_source_approved_identity_present"])
        self.assertEqual(self.overlay["factory_handoff_schema_gap"]["owner"], "00")

    def test_store_and_repository_safety_remain_closed(self):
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
