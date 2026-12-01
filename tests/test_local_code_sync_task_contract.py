"""Static contract checks for the Windows Task Scheduler sync proof."""
from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_local_code_sync_task.ps1"
MANIFEST = ROOT / "ops" / "local_code_sync_manifest_20261130.json"
WORKFLOW = ROOT / ".github" / "workflows" / "windows-e2e-transport-regression.yml"


class LocalCodeSyncTaskContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_task_is_one_shot_and_runs_as_current_user_without_elevation(self):
        self.assertIn("New-ScheduledTaskTrigger -Once", self.script)
        self.assertIn("-UserId $currentUser -LogonType $logonType -RunLevel Limited", self.script)
        self.assertNotIn("NT AUTHORITY\\SYSTEM", self.script)
        self.assertNotIn("-RunLevel Highest", self.script)
        self.assertIn("Unregister-ScheduledTask", self.script)

    def test_scheduler_execution_is_read_back_not_assumed(self):
        self.assertIn("Register-ScheduledTask", self.script)
        self.assertNotIn("Start-ScheduledTask", self.script)
        self.assertIn("$scheduledAt = (Get-Date).AddMinutes(2)", self.script)
        self.assertIn("task_trigger_type = \"SCHEDULED_ONCE\"", self.script)
        self.assertIn("Get-ScheduledTaskInfo", self.script)
        self.assertIn("LastTaskResult", self.script)
        self.assertIn("TASK_SCHEDULER_EXECUTION_TIMEOUT", self.script)
        self.assertIn("TASK_SCHEDULER_LAST_RESULT_", self.script)

    def test_exact_one_allowed_app_source_is_independently_reconciled(self):
        for field in (
            "expected_source_sha",
            "remote_branch_sha",
            "fetched_sha",
            "measured_source_sha",
            "source_sha_count",
            "SOURCE_SYNC_RECEIPT_EXACT_SOURCE_MISMATCH",
        ):
            self.assertIn(field, self.script)
        self.assertIn("@($MainReceipt.products).Count -ne 1", self.script)
        self.assertIn("$actualShas.Count -ne 1", self.script)

    def test_manifest_and_runner_exclude_protected_gdk_and_godot_repositories(self):
        self.assertEqual(len(self.manifest["products"]), 1)
        self.assertEqual(self.manifest["products"][0]["slug"], "offline-notes-canary")
        self.assertEqual(self.manifest["products"][0]["repository"], "shihuiarenjinba-png/AI-App-Factory")
        self.assertNotIn("AI-Game-Factory", self.script)
        self.assertNotIn("3d-game-factory", self.script)
        self.assertNotIn("AI-Game-Factory", json.dumps(self.manifest))
        self.assertNotIn("3d-game-factory", json.dumps(self.manifest))
        self.assertFalse(self.manifest["safety"]["protected_repo_read"])
        self.assertIn("protected_repo_read = $false", self.script)

    def test_replay_requires_expected_immutable_receipt_reuse(self):
        self.assertIn("[switch]$ExpectedIdempotentReuse", self.script)
        self.assertIn("$RunReceipt.idempotent_reuse -ne $ExpectReuse", self.script)
        self.assertIn("[System.IO.FileMode]::CreateNew", self.script)

    def test_cloud_execution_can_never_be_promoted_to_local_code_sync_pass(self):
        self.assertIn('$isCloud = $CloudRunner.IsPresent -or ($env:GITHUB_ACTIONS -eq "true")', self.script)
        self.assertIn('$localPass = (-not $isCloud)', self.script)
        self.assertIn("local_code_sync_pass = [bool]$localPass", self.script)
        self.assertIn('"--cloud-runner"', self.script)

    def test_product_e2e_and_store_authority_remain_false(self):
        for field in (
            "product_e2e_pass = $false",
            "e2e_pass = $false",
            "store_submission_allowed = $false",
            "certification_allowed = $false",
            "publish_allowed = $false",
        ):
            self.assertIn(field, self.script)

    def test_cloud_regression_workflow_does_not_fabricate_local_scheduler_receipts(self):
        # The transport workflow is hosted CI, not the user's Windows workstation.
        # It must not claim to execute the one-shot local Task Scheduler proof.
        self.assertIn("runs-on: ubuntu-latest", self.workflow)
        self.assertNotIn("runs-on: windows-latest", self.workflow)
        self.assertNotIn("-UseS4U -CloudRunner", self.workflow)
        self.assertNotIn(".local-code-sync/scheduler-runs/*.json", self.workflow)
        self.assertNotIn("actions/upload-artifact@v4", self.workflow)
        self.assertIn('$isCloud = $CloudRunner.IsPresent -or ($env:GITHUB_ACTIONS -eq "true")', self.script)
        self.assertIn('$localPass = (-not $isCloud)', self.script)
        self.assertIn("local_code_sync_pass = [bool]$localPass", self.script)
        self.assertIn('task_trigger_type = "SCHEDULED_ONCE"', self.script)


if __name__ == "__main__":
    unittest.main()
