"""Append-only PR165 exact-head and Focus/File delivery-hold reconciliation."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBSERVED_HEAD = "42ae1163e6ed74c3f899a8505a46797d164b149f"
PREVIOUS_SNAPSHOT_HEAD = "234354c095894648e6c3e1cc96c94115e8ee2baa"
EXPECTED_RUNS = [46513768535,46513767973,46513767964]
LEDGER_BLOB_SHA = "f6b4019dd3cb6029eef720b2c92597d14a1f00ed"
LEDGER_BYTES = 2722397
OBSERVATION_KEY = "latest_execution_reconciliation_20261201_0631"


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


class CurrentLiveProductReconciliation0631Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0631.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261201_0631.json").read_text(encoding="utf-8")
        )
        cls.ledger_text = (ROOT / "ops/active_e2e_handoff.json").read_text(encoding="utf-8")
        cls.ledger = json.loads(cls.ledger_text)
        cls.previous_overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0602.json").read_text(encoding="utf-8")
        )
        cls.current_overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261201_0740.json").read_text(encoding="utf-8")
        )

    def test_exact_head_ci_is_current_and_distinct_from_product_e2e(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["current_branch_head_sha"], OBSERVED_HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(p["exact_head_ci_run_ids"], EXPECTED_RUNS)
        self.assertTrue(all(x["head_sha"] == OBSERVED_HEAD and x["exact_head"] and x["conclusion"] == "success" for x in p["exact_head_ci"]))
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for key in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[key])
        self.assertEqual(self.ledger[OBSERVATION_KEY]["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.ledger[OBSERVATION_KEY]["pr165"]["exact_head_ci_run_ids"], EXPECTED_RUNS)
        self.assertFalse(self.ledger[OBSERVATION_KEY]["e2e_pass"])

    def test_canonical_ledger_append_only_pointer_and_blob_sha(self):
        current_meta = self.current_overlay["canonical_ledger_reconciliation"]
        self.assertIn(current_meta["observation_key"], self.ledger)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_0631"], OBSERVATION_KEY)
        self.assertIn("latest_execution_reconciliation_20261201_0023", self.ledger)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_0023"], "latest_execution_reconciliation_20261201_0023")
        historical_raw = subprocess.run(
            ["git", "cat-file", "-p", current_meta["canonical_ledger_blob_sha"]],
            cwd=ROOT, check=True, capture_output=True
        ).stdout
        historical_ledger = json.loads(historical_raw.decode("utf-8"))
        self.assertEqual(len(historical_raw), current_meta["canonical_ledger_bytes"])
        self.assertEqual(
            git("cat-file", "-s", current_meta["canonical_ledger_blob_sha"]),
            str(current_meta["canonical_ledger_bytes"]),
        )
        self.assertEqual(historical_ledger["updated_at_utc"], current_meta["ledger_updated_at_utc"])
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_bytes"], LEDGER_BYTES)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_bytes"], LEDGER_BYTES)
        self.assertEqual(git("cat-file", "-s", "89ed08b797e7834e6e070e811b67573a9bf166b4"), "2671215")
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], "89ed08b797e7834e6e070e811b67573a9bf166b4")
        self.assertEqual(self.queue["source_observation"]["previous_canonical_ledger_blob_sha"], "89ed08b797e7834e6e070e811b67573a9bf166b4")

    def test_historical_0023_ledger_blob_remains_immutable_and_reachable(self):
        historical_raw = subprocess.run(
            ["git", "cat-file", "-p", "89ed08b797e7834e6e070e811b67573a9bf166b4"],
            cwd=ROOT, check=True, capture_output=True
        ).stdout
        historical = json.loads(historical_raw.decode("utf-8"))
        self.assertEqual(len(historical_raw), 2671215)
        self.assertEqual(historical["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(
            historical["latest_execution_reconciliation_key_20261201_0023"],
            "latest_execution_reconciliation_20261201_0023",
        )
        self.assertEqual(
            historical["current_execution_reconciliation_key"],
            "latest_execution_reconciliation_20261201_0023",
        )
        self.assertNotEqual(
            git("rev-parse", "HEAD:ops/active_e2e_handoff.json"),
            "89ed08b797e7834e6e070e811b67573a9bf166b4",
        )

    def test_metadata_commit_is_directly_stacked_on_observed_head_without_product_edits(self):
        # The workflow's pre-test exact-head fetch gate verifies ancestry
        # against the full remote history. This snapshot regression checks the
        # resulting checkout and its tree-level metadata delta independently.
        repo_root = Path(git("rev-parse", "--show-toplevel")).resolve()
        self.assertEqual(repo_root, ROOT.resolve())
        current_head = git("rev-parse", "HEAD")
        self.assertRegex(current_head, r"^[0-9a-f]{40}$")
        self.assertNotEqual(current_head, OBSERVED_HEAD)
        historical_meta = self.current_overlay["canonical_ledger_reconciliation"]
        self.assertNotEqual(
            git("rev-parse", "HEAD:ops/active_e2e_handoff.json"),
            historical_meta["canonical_ledger_blob_sha"],
        )
        self.assertEqual(
            git("cat-file", "-s", historical_meta["canonical_ledger_blob_sha"]),
            str(historical_meta["canonical_ledger_bytes"]),
        )
        names = git("diff", "--name-only", f"{OBSERVED_HEAD}..HEAD").splitlines()
        self.assertTrue(names)
        self.assertFalse(any(n.startswith("products/") for n in names))
        self.assertFalse(any(n.endswith("/main.py") for n in names))
        self.assertFalse(any("StoreLogo.png" in n or "Square150.png" in n or "Square44.png" in n for n in names))
        self.assertEqual(self.previous_overlay["pr165"]["head_sha"], PREVIOUS_SNAPSHOT_HEAD)

    def test_focus_and_file_current_source_identity_version_blockers_are_preserved(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_official_return_received"])
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertFalse(integrity["real_msix"])
        self.assertEqual(self.overlay["first_unconnected_interval"]["status"], "BLOCKED_BEFORE_SAFE_MSIX_BUILD__HARDENED_BUILDER_NOT_IN_CURRENT_PRODUCT_SOURCE_BRANCH")

    def test_pr161_pr171_and_local_code_sync_remain_separate(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.overlay["pr161"]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.overlay["pr171"]["conclusion"], "success")
        self.assertEqual(self.overlay["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertEqual(self.overlay["local_code_sync_receipt_status"]["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertEqual(self.queue["status"], "HOLD")

    def test_safety_and_png_ownership_remain_closed(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed", "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][key])
        self.assertEqual(self.overlay["products"]["focus_session_desk"]["store_assets"]["owner"], "00")
        self.assertEqual(self.overlay["products"]["file_integrity_ledger"]["store_assets"]["owner"], "00")
        self.assertFalse(self.overlay["asset_dimension_contract"]["png_bytes_modified_by_36"])
        self.assertEqual(self.overlay["store_upload_test_eligibility"]["eligible_fresh_unsold_products"], 0)
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(self.ledger["e2e_status"], "HOLD")


if __name__ == "__main__":
    unittest.main()
