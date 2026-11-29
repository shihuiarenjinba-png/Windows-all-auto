"""Run pinned, read-only Windows-data/Windows-checker package inspections.

The Store writer remains the existing approval-gated WAA/Automator browser
adapter. This module never builds from an unverified checkout or writes to
Partner Center.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Callable


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                            text=True, timeout=15, check=False)
    if result.returncode:
        raise ValueError("tool checkout Git metadata is unavailable")
    return result.stdout.strip()


def _resolve_checkout(*, key: str, tool: dict[str, Any], repo_root: Path) -> tuple[Path | None, str]:
    env_name = "ALL_AUTO_" + key.upper().replace("-", "_") + "_ROOT"
    candidates = []
    configured = os.environ.get(env_name)
    if configured:
        candidates.append(Path(configured).expanduser())
    runtime = repo_root.parent
    candidates.extend(runtime.glob(f"toolchain-checkouts-*/{key}-*"))
    candidates.extend(runtime.glob(f"toolchain-checkouts-*/{key.title()}-*"))
    expected_origin = str(tool["repository"]).removesuffix(".git").lower()
    expected_commit = str(tool["commit"]).lower()
    rejected: list[str] = []
    for candidate in candidates:
        root = candidate.resolve()
        if not root.is_dir():
            continue
        try:
            origin = _git(root, "remote", "get-url", "origin").removesuffix(".git").lower()
            head = _git(root, "rev-parse", "HEAD").lower()
            dirty = _git(root, "status", "--porcelain", "--untracked-files=all")
        except (OSError, subprocess.SubprocessError, ValueError):
            rejected.append("UNREADABLE_CHECKOUT")
            continue
        if origin != expected_origin or head != expected_commit or dirty:
            rejected.append("CHECKOUT_PIN_OR_CLEANLINESS_MISMATCH")
            continue
        return root, "PINNED_CLEAN_CHECKOUT"
    return None, (rejected[-1] if rejected else "TOOL_CHECKOUT_NOT_CONFIGURED")


def run_readonly_package_tools(*, product_key: str, product_type: str, package: Path,
                               package_sha256: str, identity: dict[str, str],
                               version: str, architecture: str, evidence_root: Path,
                               repo_root: Path,
                               runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run) -> dict[str, Any]:
    """Execute each available exact-pinned tool and bind outputs to exact bytes."""
    pin_path = repo_root / "ops" / "toolchain-pins.json"
    pins = json.loads(pin_path.read_text(encoding="utf-8"))
    if pins.get("schema_version") != "all-auto-toolchain-pins/1":
        raise ValueError("toolchain pin registry schema mismatch")
    package = package.resolve(strict=True)
    if hashlib.sha256(package.read_bytes()).hexdigest().lower() != package_sha256.lower():
        raise ValueError("toolchain package SHA changed before subprocess execution")
    evidence_root = evidence_root.resolve()
    evidence_root.mkdir(parents=True, exist_ok=False)
    results: dict[str, Any] = {
        "schema_version": "all-auto-readonly-toolchain-run/1", "product_key": product_key,
        "package_path": str(package), "package_sha256": package_sha256.lower(),
        "partner_center_writes": False, "certification_executed": False, "publish_executed": False,
        "tools": {},
    }
    outputs: dict[str, Path] = {}
    for key in ("windows-data", "windows-checker"):
        tool = pins["tools"][key]
        checkout, checkout_state = _resolve_checkout(key=key, tool=tool, repo_root=repo_root)
        entrypoint = checkout / "run.py" if checkout else None
        if checkout is None or entrypoint is None or not entrypoint.is_file():
            results["tools"][key] = {"status": checkout_state, "executed": False,
                                      "expected_commit": tool["commit"], "report_path": None}
            continue
        tool_out = evidence_root / key
        command: list[str]
        if key == "windows-data":
            command = [sys.executable, str(entrypoint), "inspect", str(package), "--output", str(tool_out)]
        else:
            data_report = outputs.get("windows-data")
            data_config = data_report.parent / "windows-checker-submission.json" if data_report else None
            report_path = tool_out.with_suffix(".json")
            command = [sys.executable, str(entrypoint), "--cli", "--type", product_type,
                       "--msix", str(package), "--report", str(report_path)]
            if data_config and data_config.is_file():
                command += ["--config", str(data_config)]
        try:
            completed = runner(command, cwd=str(checkout), capture_output=True, text=True,
                               timeout=900, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            results["tools"][key] = {"status": "TOOL_EXECUTION_FAILED", "executed": True,
                                      "checkout_commit": tool["commit"], "error_type": type(exc).__name__}
            continue
        if key == "windows-data":
            report_path = tool_out / "msix-identity-report.json"
        try:
            payload = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            results["tools"][key] = {"status": "TOOL_REPORT_MISSING_OR_INVALID", "executed": True,
                                      "exit_code": completed.returncode, "report_path": str(report_path)}
            continue
        if key == "windows-data":
            artifact = next((item for item in payload.get("artifacts", []) if item.get("kind") == "MSIX"), {})
            tool_sha = str(artifact.get("sha256", "")).lower()
            tool_identity = payload.get("identity", {})
            matched = (tool_sha == package_sha256.lower()
                       and tool_identity.get("name") == identity.get("name")
                       and tool_identity.get("publisher") == identity.get("publisher")
                       and tool_identity.get("version") == version
                       and str(tool_identity.get("architecture", "")).lower() == architecture.lower())
            status = "EXACT_PACKAGE_INSPECTED" if completed.returncode == 0 and matched else "TOOL_RESULT_MISMATCH"
            outputs["windows-data"] = report_path
            results["tools"][key] = {"status": status, "executed": True,
                                      "exit_code": completed.returncode, "checkout_commit": tool["commit"],
                                      "report_path": str(report_path), "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
                                      "package_sha256": tool_sha, "identity_match": matched}
        else:
            metadata = payload.get("metadata", {})
            actual = metadata.get("manifest", {})
            matched = (str(metadata.get("msix_sha256", "")).lower() == package_sha256.lower()
                       and actual.get("name") == identity.get("name")
                       and actual.get("publisher") == identity.get("publisher")
                       and actual.get("version") == version
                       and str(actual.get("architecture", "")).lower() == architecture.lower())
            verdict = str(payload.get("verdict", "UNKNOWN"))
            verdict_status = {
                "READY_CANDIDATE_NOT_CERTIFIED": "AUDIT_CANDIDATE_READY_NOT_CERTIFIED",
                "NEEDS_REVIEW": "AUDIT_NEEDS_REVIEW",
                "BLOCKED": "AUDIT_BLOCKED",
            }.get(verdict, "AUDIT_VERDICT_UNKNOWN")
            status = verdict_status if matched else "TOOL_RESULT_MISMATCH"
            results["tools"][key] = {"status": status, "executed": True,
                                      "exit_code": completed.returncode, "verdict": verdict,
                                      "checkout_commit": tool["commit"], "report_path": str(report_path),
                                      "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
                                      "package_sha256": str(metadata.get("msix_sha256", "")).lower(),
                                      "identity_match": matched}
    automator = pins["tools"]["windows-automator"]
    results["tools"]["windows-automator"] = {
        "status": "DELEGATED_TO_APPROVAL_GATED_WAA_ADAPTER",
        "executed": False, "checkout_commit": automator["commit"],
        "reason": "No Partner Center section has an execution approval in this run; no browser write was dispatched.",
    }
    results["runtime_qa"] = {"status": "REPORTED_BY_STORE_QA_ENGINE",
                              "execution": "not performed by this structural preflight"}
    return results
