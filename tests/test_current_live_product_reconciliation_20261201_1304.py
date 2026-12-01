import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBSERVED_PARENT_SHA = "58eb43940bd73f5ba9d0ceb1a3c0c364aa19d8b5"
CURRENT_LEDGER_BLOB = "a4fd554415ba57bd4838d9ce6419d43b479fb4b7"
CANONICAL_KEY = "latest_execution_reconciliation_20261201_1248"
PR165_HEAD = "9efb377407103dc3083d5d7e3f0bc2cf44d1e6eb"
PR243_HEAD = "58eb43940bd73f5ba9d0ceb1a3c0c364aa19d8b5"
PR243_RUNS = [46572713073, 46572713054, 46572713032]


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


class CurrentLiveProductReconciliation1304Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = read_json("ops/active_e2e_handoff_overlay_20261201_1304.json")
        cls.queue = read_json("ops/completion_rush_queue_20261201_1304.json")
        cls.ledger = read_json("ops/active_e2e_handoff.json")
        cls.previous_overlay = read_json("ops/active_e2e_handoff_overlay_20261201_1248.json")

    def test_supplemental_overlay_preserves_canonical_ledger_and_pointer(self):
        self.assertEqual(git("rev-parse", "HEAD^"), OBSERVED_PARENT_SHA)
        self.assertEqual(git("rev-parse", "HEAD:ops/active_e2e_handoff.json"), CURRENT_LEDGER_BLOB)
        self.assertEqual(self.ledger["current_execution_reconciliation_key"], CANONICAL_KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], CANONICAL_KEY)
        self.assertEqual(self.ledger[CANONICAL_KEY], self.previous_overlay)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["blob_sha"], CURRENT_LEDGER_BLOB)
        self.assertIs(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_mutated_this_run"], False)
        self.assertIs(self.overlay["canonical_ledger_reconciliation"]["pointer_advanced"], False)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], CANONICAL_KEY)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_parent_blob_sha"], CURRENT_LEDGER_BLOB)
        self.assertIs(self.queue["source_observation"]["canonical_ledger_mutated_this_run"], False)

    def test_pr165_and_pr243_exact_head_ci_pass_without_product_e2e_promotion(self):
        pr165 = self.overlay["pr165"]
        self.assertEqual(pr165["head_sha"], PR165_HEAD)
        self.assertEqual(pr165["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr165["exact_head_ci"]], [46555439234, 46555439097, 46555439249])
        self.assertEqual(pr165["product_e2e_status"], "HOLD")
        pr243 = self.overlay["pr243"]
        self.assertEqual(pr243["head_sha"], PR243_HEAD)
        self.assertEqual(pr243["base_sha"], PR165_HEAD)
        self.assertEqual(pr243["ahead_by"], 47)
        self.assertEqual(pr243["behind_by"], 0)
        self.assertEqual(pr243["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr243["exact_head_ci"]], PR243_RUNS)
        for run in pr243["exact_head_ci"]:
            self.assertEqual(run["head_sha"], PR243_HEAD)
            self.assertIs(run["exact_head"], True)
            self.assertEqual(run["conclusion"], "success")
        offline = next(x for x in pr243["exact_head_ci"] if x["workflow"] == "Windows-all-auto Offline QA")
        self.assertEqual({x["tests_run"] for x in offline["jobs"]}, {906})
        self.assertEqual(self.overlay["transport_contract"]["exact_head_sha"], PR243_HEAD)
        self.assertEqual(self.overlay["transport_contract"]["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertIs(self.overlay["transport_contract"]["real_product_msix_received"], False)
        self.assertIs(self.overlay["transport_contract"]["product_e2e_pass"], False)
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_focus_identity_is_stale_and_version_and_export_gates_are_closed(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["identity"]["tracked_identity_blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(focus["identity"]["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIs(focus["identity"]["current_source_reuse_allowed"], False)
        self.assertIsNone(focus["package_version"])
        self.assertEqual(focus["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")
        self.assertIs(focus["real_msix"], False)
        self.assertIs(focus["github_backlog_receipt"], False)
        self.assertIs(focus["local_pull_receipt"], False)
        self.assertIs(focus["windows_checker_receipt"], False)
        self.assertIs(focus["local_gui_install_receipt"], False)
        self.assertEqual(self.overlay["direct_source_readback_20261201_1304"]["focus_session_desk"]["approved_identity_source_sha"],
                         "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertIs(self.overlay["authoritative_version_discovery"]["version_inferred"], False)

    def test_file_integrity_identity_and_version_remain_missing_and_lineage_is_not_merged(self):
        integrity = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(integrity["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(integrity["candidate_source"]["head_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(integrity["identity"]["current_source_identity_readback"], "404_NOT_FOUND")
        self.assertEqual(integrity["identity"]["candidate_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(integrity["package_version"])
        self.assertEqual(integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertIs(integrity["pr95_pr115_divergence"]["integration_performed"], False)
        self.assertIs(integrity["real_msix"], False)
        self.assertEqual(integrity["source_preflight"]["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")

    def test_pr161_and_pr171_remain_offline_or_dry_run_only(self):
        pr161 = self.overlay["pr161"]
        self.assertEqual(pr161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(pr161["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        pr171 = self.overlay["pr171"]
        self.assertEqual(pr171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(pr171["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        self.assertEqual(store["windows_automator_pin"]["commit_sha"], "d3b8ed4ae7762a69d3fe2a90b64aa86ee938259b")
        self.assertIs(store["windows_automator_pin"]["branch_head_advanced_beyond_pin"], True)
        self.assertIs(store["windows_automator_pin"]["revalidated_this_run"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(store[field], False)

    def test_local_sync_prism_signal_and_store_authority_stay_closed(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["receipt_status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT")
        self.assertIs(sync["cloud_ci_promoted_to_local_pass"], False)
        self.assertEqual(sync["manifest_product_count"], 1)
        self.assertEqual(sync["manifest_products"][0]["product"], "Offline Notes Canary")
        self.assertEqual(sync["requested_targets_missing"],
                         ["Focus Session Desk", "File Integrity Ledger", "Signal Sprint", "Prism Route 3D"])
        signal = self.overlay["products"]["signal_sprint"]
        self.assertIs(signal["real_windows_uia_pass"], False)
        self.assertIs(signal["real_msixvc"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                      "merge_allowed", "force_push_allowed", "main_release_write_allowed",
                      "partner_center_write_performed", "identity_write_performed", "version_write_performed",
                      "png_bytes_modified_by_36", "product_source_paths_changed", "repositories_12_24_touched",
                      "prism_historical_identity_reused", "prism_cas_applied"):
            self.assertIs(self.overlay["safety"][field], False)

    def test_only_operations_and_regression_paths_changed(self):
        changed = set(git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").splitlines())
        expected = {
            ".github/workflows/e2e-artifact-custody.yml",
            ".github/workflows/windows-e2e-transport-regression.yml",
            "ops/active_e2e_handoff_overlay_20261201_1304.json",
            "ops/completion_rush_queue_20261201_1304.json",
            "tests/test_current_live_product_reconciliation_20261201_1304.py",
        }
        self.assertEqual(changed, expected)
        self.assertFalse(any(path.startswith("products/") for path in changed))
        self.assertFalse(any("assets/" in path for path in changed))

    def test_both_transport_workflows_run_the_new_reconciliation(self):
        for relative in (
            ".github/workflows/e2e-artifact-custody.yml",
            ".github/workflows/windows-e2e-transport-regression.yml",
        ):
            content = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("ops/active_e2e_handoff_overlay_20261201_1304.json", content)
            self.assertIn("ops/completion_rush_queue_20261201_1304.json", content)
            self.assertIn("tests/test_current_live_product_reconciliation_20261201_1304.py", content)
            self.assertIn("Current live product reconciliation 1304", content)


if __name__ == "__main__":
    unittest.main()
