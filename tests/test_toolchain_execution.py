from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from all_auto.toolchain_execution import (derive_checker_gates, run_readonly_package_tools,
                                          run_windows_data_build)


class ToolchainExecutionTests(unittest.TestCase):
    def test_store_listing_block_does_not_masquerade_as_package_integrity_failure(self):
        payload = {"verdict": "BLOCKED", "findings": [
            {"code": code, "state": "PASS"} for code in (
                "PKG_HASH", "PKG_BLOCKMAP_HASHES", "PKG_ZIP", "PKG_ARCH",
                "MANIFEST_NAME", "MANIFEST_PUBLISHER", "MANIFEST_VERSION", "MANIFEST_APPLICATION")
        ] + [
            {"code": "IMG_MISSING", "state": "BLOCK"},
            {"code": "STORE_DESCRIPTION", "state": "BLOCK"},
            {"code": "GAME_SMOKE", "state": "REVIEW"},
        ]}
        gates = derive_checker_gates(payload, product_id="P", submission_id="D", package_sha256="A" * 64)
        self.assertEqual(gates["package_integrity"], "PASS")
        self.assertEqual(gates["package_upload_prerequisite"], "PASS")
        self.assertEqual(gates["draft_content_completion"], "BLOCKED")
        self.assertEqual(gates["certification"], "NOT_READY")
        self.assertEqual(gates["publish"], "SEPARATE_CERTIFICATION_AND_OWNER_APPROVAL_REQUIRED")

    def test_missing_integrity_finding_fails_closed(self):
        gates = derive_checker_gates({"verdict": "NEEDS_REVIEW", "findings": []},
                                     product_id="P", submission_id="D", package_sha256="A" * 64)
        self.assertEqual(gates["package_integrity"], "HOLD")
        self.assertIn("PKG_BLOCKMAP_HASHES", gates["package_integrity_missing_checks"])

    def test_manufacturing_requires_source_and_version_bound_owner_approval(self):
        result = run_windows_data_build(product_key="strategy-market-3d",
            product_config={"product_id": "P", "submission_id": "D",
                             "repository": None},
            evidence_root=Path("unused"), repo_root=Path("unused"))
        self.assertEqual(result["status"], "BUILD_HOLD_OWNER_APPROVAL_REQUIRED")
        self.assertFalse(result["executed"])

    def test_manufacturing_accepts_only_exact_pinned_report_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); repo = self._repo(root); checkout = root / "Windows-data"
            checkout.mkdir(); (checkout / "run.py").write_text("", encoding="utf-8")
            request = {"status": "OWNER_APPROVED", "approval_ref": "owner-ref",
                       "approved_by": "owner", "approved_at": "2026-11-29",
                       "product_id": "P", "submission_id": "D",
                       "repository": "owner/game", "source_branch": "release-candidate",
                       "source_commit": "a" * 40, "identity_name": "Identity",
                       "publisher": "Publisher", "version": "1.2.3.4", "architecture": "x64"}
            product = {"product_id": "P", "submission_id": "D", "repository": "owner/game",
                       "build_request": request}
            workspace_holder = {}
            def runner(command, **kwargs):
                workspace = Path(command[command.index("--workspace") + 1])
                workspace_holder["workspace"] = workspace
                result_dir = workspace / "results" / "one-build"
                result_dir.mkdir(parents=True)
                report = {"status": "READY_CANDIDATE_NOT_CERTIFIED",
                          "source_head": "a" * 40, "repository": "owner/game",
                          "identity": {"name": "Identity", "publisher": "Publisher",
                                       "version": "1.2.3.4", "architecture": "x64"},
                          "artifacts": [{"kind": "MSIX", "path": "candidate.msix",
                                         "sha256": "b" * 64, "size": 100}]}
                (result_dir / "msix-identity-report.json").write_text(json.dumps(report), encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, "", "")
            with patch("all_auto.toolchain_execution._resolve_checkout", return_value=(checkout, "PINNED_CLEAN_CHECKOUT")):
                result = run_windows_data_build(product_key="strategy-market-3d",
                    product_config=product, evidence_root=root / "build-evidence",
                    repo_root=repo, runner=runner)
            self.assertEqual(result["status"], "BUILD_OUTPUT_SOURCE_AND_IDENTITY_MATCH")
            self.assertEqual(result["source_commit"], "a" * 40)
            self.assertFalse(result["store_write_performed"])

            request["source_commit"] = "c" * 40
            with patch("all_auto.toolchain_execution._resolve_checkout", return_value=(checkout, "PINNED_CLEAN_CHECKOUT")):
                mismatch = run_windows_data_build(product_key="strategy-market-3d",
                    product_config=product, evidence_root=root / "build-evidence-mismatch",
                    repo_root=repo, runner=runner)
            self.assertEqual(mismatch["status"], "BUILD_OUTPUT_HELD")
            self.assertIsNone(mismatch["msix_artifact"])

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
