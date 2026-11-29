from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from all_auto.toolchain_execution import run_readonly_package_tools


class ToolchainExecutionTests(unittest.TestCase):
    def _repo(self, root: Path) -> Path:
        repo = root / "waa"
        (repo / "ops").mkdir(parents=True)
        source_pins = Path(__file__).resolve().parents[1] / "ops/toolchain-pins.json"
        (repo / "ops/toolchain-pins.json").write_bytes(source_pins.read_bytes())
        return repo

    def test_missing_pinned_checkout_is_reported_without_execution_or_store_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); repo = self._repo(root); package = root / "candidate.msix"
            package.write_bytes(b"exact fixture"); digest = hashlib.sha256(package.read_bytes()).hexdigest()
            result = run_readonly_package_tools(
                product_key="fixture", product_type="app", package=package,
                package_sha256=digest, identity={"name": "Identity", "publisher": "Publisher"},
                version="1.0.0.0", architecture="x64", evidence_root=root / "evidence", repo_root=repo)
            self.assertEqual(result["tools"]["windows-data"]["status"], "TOOL_CHECKOUT_NOT_CONFIGURED")
            self.assertEqual(result["tools"]["windows-checker"]["status"], "TOOL_CHECKOUT_NOT_CONFIGURED")
            self.assertFalse(result["partner_center_writes"])
            self.assertFalse(result["tools"]["windows-automator"]["executed"])

    def test_exact_package_is_sent_to_both_pinned_readonly_tools_and_results_are_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); repo = self._repo(root); package = root / "candidate.msix"
            package.write_bytes(b"exact fixture"); digest = hashlib.sha256(package.read_bytes()).hexdigest()
            data_checkout = root / "Windows-data"; checker_checkout = root / "Windows-checker"
            data_checkout.mkdir(); checker_checkout.mkdir()
            (data_checkout / "run.py").write_text("", encoding="utf-8")
            (checker_checkout / "run.py").write_text("", encoding="utf-8")
            def resolve(*, key, tool, repo_root):
                return (data_checkout if key == "windows-data" else checker_checkout), "PINNED_CLEAN_CHECKOUT"

            def fake_runner(command, **kwargs):
                if "inspect" in command:
                    output = Path(command[command.index("--output") + 1]); output.mkdir()
                    report_path = output / "msix-identity-report.json"
                    payload = {"artifacts": [{"kind": "MSIX", "sha256": digest}],
                               "identity": {"name": "Identity", "publisher": "Publisher",
                                            "version": "1.0.0.0", "architecture": "x64"}}
                    report_path.write_text(json.dumps(payload), encoding="utf-8")
                    (output / "windows-checker-submission.json").write_text("{}", encoding="utf-8")
                else:
                    report_path = Path(command[command.index("--report") + 1])
                    report_path.parent.mkdir(parents=True, exist_ok=True)
                    payload = {"verdict": "NEEDS_REVIEW", "metadata": {
                        "msix_sha256": digest,
                        "manifest": {"name": "Identity", "publisher": "Publisher",
                                     "version": "1.0.0.0", "architecture": "x64"}}}
                    report_path.write_text(json.dumps(payload), encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, "", "")

            with patch("all_auto.toolchain_execution._resolve_checkout", side_effect=resolve):
                result = run_readonly_package_tools(
                    product_key="fixture", product_type="game", package=package,
                    package_sha256=digest, identity={"name": "Identity", "publisher": "Publisher"},
                    version="1.0.0.0", architecture="x64", evidence_root=root / "evidence",
                    repo_root=repo, runner=fake_runner)
            self.assertEqual(result["tools"]["windows-data"]["status"], "EXACT_PACKAGE_INSPECTED")
            self.assertEqual(result["tools"]["windows-checker"]["status"], "AUDIT_NEEDS_REVIEW")
            self.assertEqual(result["tools"]["windows-checker"]["verdict"], "NEEDS_REVIEW")
            self.assertFalse(result["partner_center_writes"])

    def test_changed_package_hash_is_rejected_before_any_tool_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); repo = self._repo(root); package = root / "candidate.msix"
            package.write_bytes(b"different")
            called = []
            with self.assertRaisesRegex(ValueError, "SHA changed"):
                run_readonly_package_tools(
                    product_key="fixture", product_type="app", package=package,
                    package_sha256="0" * 64, identity={}, version="1.0.0.0", architecture="x64",
                    evidence_root=root / "evidence", repo_root=repo,
                    runner=lambda *args, **kwargs: called.append(args))
            self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
