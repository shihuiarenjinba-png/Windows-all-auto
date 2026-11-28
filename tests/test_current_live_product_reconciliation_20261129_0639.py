"""Exact-head PR165 ledger + PR223 local custody/checker reconciliation for 2026-11-29 05:45 JST."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "ops/active_e2e_handoff_overlay_20261129_0639.json"
QUEUE = ROOT / "ops/completion_rush_queue_20261129_0639.json"

PR165_BRANCH = "codex/e2e-artifact-custody-20261114"
PR223_BRANCH = "codex/36-custody-checker-a879-restack-20261129-0538"
PR225_BRANCH = "codex/36-e2e-exact-head-snapshot-20261129-0639"
EXPECTED_PR165_HEAD = "a87973b296867687cbbdac24e51de0587b6806e5"
EXPECTED_PR223_HEAD = "59f478ff33545dccc98b68623b0ed0815170375a"
EXPECTED_LEDGER_COMMIT = "4b3c6d954cc724762b69d11365e64bc55cd645da"
EXPECTED_LEDGER_SHA = "378a81f7381dfff3ff91f5c651edec8fb62627e8"
EXPECTED_LEDGER_BYTES = 2289803
EXPECTED_PR165_CI = [46184261716,46184261680,46184261706]
EXPECTED_PR223_CI = [46188048566,46188048527,46188048479]
EXPECTED_PR225_HEAD = "cc12085e59a766806b3f2eae44b4925618fb55b1"
EXPECTED_PR225_CI = [46193065741,46193065718,46193065717]
EXPECTED_FOCUS_SOURCE = "b6b69464a9c7450489338bc7542fd22cf190ed42"
EXPECTED_FOCUS_HISTORICAL_SOURCE = "8b00bc4e90828c4282463826873aa8dfd2eb93f4"
EXPECTED_FOCUS_IDENTITY_BLOB = "00c56e85ec7590783284e372ba100a3127614971"
EXPECTED_FILE_SOURCE = "33d612be2774ac155ea3d85289ec5cb7981c81c1"
EXPECTED_FILE_HISTORICAL_SOURCE = "d1108d12f7d1697af30400f97c7db39cba5e6791"
EXPECTED_PR144_HEAD = "e0962580b04d9b91f20c08cde276b89ddfffd8cc"
EXPECTED_PR161_HEAD = "71d9c2125b6aed44a86ca1872d48ad19963f3e63"
EXPECTED_PR171_HEAD = "764721021f13be96364529650b44fb439770bac9"


class CurrentLiveProductReconciliation0639Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for branch in (PR165_BRANCH, PR223_BRANCH, PR225_BRANCH):
            subprocess.run(
                ["git", "fetch", "--no-tags", "--depth=10", "origin", branch],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
        cls.ledger_raw = subprocess.run(
            ["git", "show", f"{EXPECTED_LEDGER_COMMIT}:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        cls.ledger = json.loads(cls.ledger_raw.decode("utf-8"))
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))
        cls.pr223_custody = subprocess.run(
            ["git", "show", f"{EXPECTED_PR223_HEAD}:scripts/github_artifact_custody.py"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr223_pull = subprocess.run(
            ["git", "show", f"{EXPECTED_PR223_HEAD}:scripts/local_handoff_pull.py"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr223_checker = subprocess.run(
            ["git", "show", f"{EXPECTED_PR223_HEAD}:scripts/local_checker_queue.py"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr225_custody_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR225_HEAD}:.github/workflows/e2e-artifact-custody.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr225_transport_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR225_HEAD}:.github/workflows/windows-e2e-transport-regression.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr165_custody_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR165_HEAD}:.github/workflows/e2e-artifact-custody.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr165_transport_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR165_HEAD}:.github/workflows/windows-e2e-transport-regression.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr165_offline_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR165_HEAD}:.github/workflows/offline-qa.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr223_custody_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR223_HEAD}:.github/workflows/e2e-artifact-custody.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr223_transport_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR223_HEAD}:.github/workflows/windows-e2e-transport-regression.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.pr223_offline_workflow = subprocess.run(
            ["git", "show", f"{EXPECTED_PR223_HEAD}:.github/workflows/offline-qa.yml"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout.decode("utf-8")
        cls.current_custody_workflow = (ROOT / ".github/workflows/e2e-artifact-custody.yml").read_text(encoding="utf-8")
        cls.current_transport_workflow = (ROOT / ".github/workflows/windows-e2e-transport-regression.yml").read_text(encoding="utf-8")

    def test_canonical_ledger_blob_sha_bytes_and_commit(self):
        self.assertEqual(len(self.ledger_raw), EXPECTED_LEDGER_BYTES)
        actual = hashlib.sha1(
            b"blob " + str(len(self.ledger_raw)).encode("ascii") + b"\0" + self.ledger_raw
        ).hexdigest()
        self.assertEqual(actual, EXPECTED_LEDGER_SHA)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["latest_canonical_snapshot_head_sha"], EXPECTED_PR165_HEAD)

    def test_pr165_exact_head_ci_and_product_code_reconciliation(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha_at_observation"], EXPECTED_PR165_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PR_EVENT_CI_PASS__CUSTODY_TRANSPORT_CHECKOUT_NOT_PINNED")
        self.assertEqual(pr["offline_qa_exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(pr["exact_head_ci_run_ids"], EXPECTED_PR165_CI)
        self.assertEqual(pr["head_compare"]["ahead_by"], 373)
        self.assertEqual(pr["head_compare"]["behind_by"], 0)
        self.assertEqual(pr["product_code_to_snapshot_compare"]["ahead_by"], 27)
        self.assertEqual(pr["product_code_to_snapshot_compare"]["behind_by"], 0)
        self.assertFalse(pr["product_code_changed"])
        self.assertEqual(self.overlay["snapshot_branch_state"]["current_snapshot_head_sha"], EXPECTED_PR165_HEAD)

    def test_pr223_restacks_custody_local_pull_and_checker_on_exact_pr165_head(self):
        pr = self.overlay["pr223"]
        self.assertEqual(pr["head_sha"], EXPECTED_PR223_HEAD)
        self.assertEqual(pr["base_sha"], EXPECTED_PR165_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PR_EVENT_CI_PASS__CUSTODY_TRANSPORT_CHECKOUT_NOT_PINNED")
        self.assertEqual(pr["offline_qa_exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(pr["exact_head_ci_run_ids"], EXPECTED_PR223_CI)
        self.assertEqual(pr["changed_files"], 8)
        self.assertFalse(pr["product_code_changed"])
        self.assertIn("def verify_queue_artifact_custody(", self.pr223_custody)
        self.assertIn("class _SafeCrossOriginRedirectHandler", self.pr223_custody)
        self.assertIn("record_custody_receipt", self.pr223_pull)
        self.assertIn("os.O_EXCL", self.pr223_pull)
        self.assertIn("_load_local_custody_index", self.pr223_checker)
        self.assertIn("verified local artifact custody receipt", self.pr223_checker)

    def test_transport_ci_is_not_real_product_e2e(self):
        transport = self.overlay["transport_contract"]
        self.assertEqual(transport["exact_head_sha"], EXPECTED_PR225_HEAD)
        self.assertEqual(transport["exact_head_ci_run_ids"], EXPECTED_PR225_CI)
        self.assertEqual(transport["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertTrue(transport["exact_head_checkout_enforced"])
        self.assertFalse(transport["real_product_msix_received"])
        self.assertFalse(transport["github_backlog_receipt"])
        self.assertFalse(transport["local_pull_receipt"])
        self.assertFalse(transport["local_checker_receipt"])
        self.assertFalse(transport["local_gui_install_receipt"])
        self.assertFalse(transport["product_e2e_pass"])
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_focus_current_source_identity_and_version_remain_held(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], EXPECTED_FOCUS_SOURCE)
        self.assertEqual(focus["identity"]["blob_sha"], EXPECTED_FOCUS_IDENTITY_BLOB)
        self.assertEqual(focus["identity"]["historical_source_sha"], EXPECTED_FOCUS_HISTORICAL_SOURCE)
        self.assertEqual(focus["identity"]["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertFalse(focus["identity"]["current_source_reuse_allowed"])
        self.assertTrue(focus["delivery_hold"])
        self.assertFalse(focus["functional_hold"])
        self.assertTrue(focus["sale_readiness_hold"])
        self.assertEqual(focus["quality_score"], 54)
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])

    def test_file_integrity_has_separate_functional_and_delivery_holds(self):
        filep = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(filep["current_source_sha"], EXPECTED_FILE_SOURCE)
        self.assertEqual(filep["identity"]["historical_identity_source_sha"], EXPECTED_FILE_HISTORICAL_SOURCE)
        self.assertFalse(filep["identity"]["current_source_approved_identity_present"])
        self.assertTrue(filep["functional_hold"])
        self.assertEqual(filep["functional_hold_reason"], "PAID_VALUE_DIFFERENTIATION_NOT_PROVEN")
        self.assertTrue(filep["delivery_hold"])
        self.assertTrue(filep["delivery_work_allowed"])
        self.assertTrue(filep["sale_readiness_hold"])
        self.assertEqual(filep["quality_score"], 60)
        self.assertEqual(filep["sale_decision"], "DO_NOT_SELL_BELOW_80")
        self.assertFalse(filep["source_pr_mergeable"])
        self.assertFalse(filep["merge_attempted"])
        self.assertIsNone(filep["package_version"])
        self.assertFalse(filep["real_msix"])

    def test_pr144_external_identity_input_path_conflict_remains_owned_by_00(self):
        gap = self.overlay["factory_handoff_schema_gap"]
        conflict = gap["focus_identity_path_conflict"]
        self.assertEqual(gap["implementation_pr"], 144)
        self.assertEqual(gap["implementation_head"], EXPECTED_PR144_HEAD)
        self.assertEqual(gap["owner"], "00")
        self.assertTrue(conflict["verify_inputs_uses_hardcoded_identity_path"])
        self.assertFalse(conflict["create_handoff_has_external_identity_path_argument"])
        self.assertEqual(conflict["tracked_blob_sha"], EXPECTED_FOCUS_IDENTITY_BLOB)
        self.assertFalse(gap["real_product_msix_created"])

    def test_pr161_pr171_and_store_upload_gates(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], EXPECTED_PR161_HEAD)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci"][0]["run_id"], 42712757936)
        self.assertEqual(self.overlay["pr171"]["head_sha"], EXPECTED_PR171_HEAD)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci"][0]["run_id"], 44437197470)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        self.assertEqual(store["draft_saved"], 0)

    def test_file_source_pr115_mergeability_is_not_resolved(self):
        filep = self.overlay["products"]["file_integrity_ledger"]
        self.assertFalse(filep["source_pr_mergeable"])
        self.assertFalse(filep["merge_attempted"])

    def test_no_user_pc_receipt_or_store_write(self):
        sync = self.overlay["local_code_sync_receipt_status"]
        self.assertEqual(sync["status"], "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(self.overlay["safety"]["store_submission_allowed"])
        self.assertFalse(self.overlay["safety"]["certification_allowed"])
        self.assertFalse(self.overlay["safety"]["publish_allowed"])
        self.assertFalse(self.overlay["safety"]["merge_allowed"])
        self.assertFalse(self.overlay["safety"]["force_push_allowed"])
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])

    def test_overlay_queue_and_canonical_ledger_consistency(self):
        self.assertEqual(self.overlay["path"], "ops/active_e2e_handoff_overlay_20261129_0639.json")
        self.assertEqual(self.queue["path"], "ops/completion_rush_queue_20261129_0639.json")
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], EXPECTED_LEDGER_SHA)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_commit_sha"], EXPECTED_LEDGER_COMMIT)
        self.assertEqual(self.queue["pr165"]["head_sha"], EXPECTED_PR165_HEAD)
        self.assertEqual(self.queue["pr223"]["head_sha"], EXPECTED_PR223_HEAD)
        self.assertEqual(self.overlay["pr225"]["head_sha"], EXPECTED_PR225_HEAD)
        self.assertEqual(self.queue["pr225"]["head_sha"], EXPECTED_PR225_HEAD)
        self.assertEqual(self.queue["source_observation"]["pr225_head_sha"], EXPECTED_PR225_HEAD)
        self.assertFalse(self.queue["store_submission_allowed"])
        self.assertFalse(self.queue["certification_allowed"])
        self.assertFalse(self.queue["publish_allowed"])



    def test_older_pr165_and_pr223_custody_workflows_were_not_exact_head_pinned(self):
        for workflow in (
            self.pr165_custody_workflow, self.pr165_transport_workflow,
            self.pr223_custody_workflow, self.pr223_transport_workflow,
        ):
            self.assertNotIn("ref: ${{ github.event.pull_request.head.sha || github.sha }}", workflow)
            self.assertNotIn("Assert exact PR head checkout", workflow)
        for workflow in (self.pr165_offline_workflow, self.pr223_offline_workflow):
            self.assertIn("ref: ${{ github.event.pull_request.head.sha || github.sha }}", workflow)
            self.assertIn("Pin exact PR head for evidence checks", workflow)
        audit = self.overlay["ci_checkout_pin_audit"]
        self.assertEqual(audit["pr165"]["custody_transport_checkout"], "NOT_EXPLICITLY_PINNED__DEFAULT_PULL_REQUEST_CHECKOUT")
        self.assertEqual(audit["pr223"]["custody_transport_checkout"], "NOT_EXPLICITLY_PINNED__DEFAULT_PULL_REQUEST_CHECKOUT")
        self.assertEqual(audit["pr225"]["custody_transport_checkout"], "EXPLICIT_HEAD_SHA_PIN_AND_ASSERTION")

    def test_pr225_successor_is_stacked_on_pr223_and_exact_head_ci_passed(self):
        pr = self.overlay["pr225"]
        self.assertEqual(pr["head_sha"], EXPECTED_PR225_HEAD)
        self.assertEqual(pr["base_sha"], EXPECTED_PR223_HEAD)
        self.assertEqual(pr["parent_head_sha"], EXPECTED_PR223_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertEqual(pr["exact_head_ci_run_ids"], EXPECTED_PR225_CI)
        self.assertTrue(pr["exact_head_checkout_enforced"])
        self.assertTrue(all(item["conclusion"] == "success" for item in pr["exact_head_ci"]))
        self.assertFalse(pr["product_code_changed"])
        self.assertFalse(pr["real_product_msix_received"])
        self.assertFalse(pr["github_backlog_receipt"])
        self.assertFalse(pr["local_pull_receipt"])
        self.assertFalse(pr["windows_checker_receipt"])
        self.assertFalse(pr["local_gui_install_receipt"])
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertFalse(self.overlay["e2e_pass"])

    def test_pr225_transport_workflows_checkout_and_assert_exact_pr_head(self):
        for workflow in (self.pr225_custody_workflow, self.pr225_transport_workflow):
            self.assertIn("ref: ${{ github.event.pull_request.head.sha || github.sha }}", workflow)
            self.assertIn("Assert exact PR head checkout", workflow)
            self.assertIn("EXACT_HEAD_CHECKOUT=$actual", workflow)
            self.assertIn("test_current_live_product_reconciliation_20261129_0545.py", workflow)
        for workflow in (self.current_custody_workflow, self.current_transport_workflow):
            self.assertIn("ref: ${{ github.event.pull_request.head.sha || github.sha }}", workflow)
            self.assertIn("Assert exact PR head checkout", workflow)
            self.assertIn("EXACT_HEAD_CHECKOUT=$actual", workflow)
            self.assertIn("test_current_live_product_reconciliation_20261129_0639.py", workflow)
        self.assertEqual(self.overlay["transport_contract"]["current_successor_pr"], 225)
        self.assertEqual(self.overlay["transport_contract"]["current_successor_head_sha"], EXPECTED_PR225_HEAD)
        self.assertEqual(self.overlay["transport_contract"]["successor_exact_head_ci_run_ids"], EXPECTED_PR225_CI)
        self.assertTrue(self.overlay["transport_contract"]["exact_head_checkout_enforced"])

    def test_pr225_snapshot_keeps_product_and_store_authority_fail_closed(self):
        self.assertFalse(self.overlay["pr225"]["real_product_msix_received"])
        self.assertFalse(self.overlay["pr225"]["merge_allowed"])
        self.assertFalse(self.overlay["pr225"]["force_push_allowed"])
        self.assertFalse(self.overlay["safety"]["store_submission_allowed"])
        self.assertFalse(self.overlay["safety"]["certification_allowed"])
        self.assertFalse(self.overlay["safety"]["publish_allowed"])
        self.assertFalse(self.overlay["safety"]["repositories_12_24_touched"])

if __name__ == "__main__":
    unittest.main()
