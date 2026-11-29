"""Run pinned Windows-data/Windows-checker tasks and retain the Store write boundary.

WAA owns orchestration, product/SHA gates, and receipts. It dispatches only one
Partner Center browser backend. The current browser backend is WAA's existing
approval-gated adapter; the separate Windows-Automator checkout is not called in
parallel. Build requests are sent to Windows-data only with a source/version-bound
approval and exact post-build commit verification.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Callable


_PACKAGE_INTEGRITY_CODES = (
    "PKG_HASH", "PKG_BLOCKMAP_HASHES", "PKG_ZIP", "PKG_ARCH",
    "MANIFEST_NAME", "MANIFEST_PUBLISHER", "MANIFEST_VERSION",
    "MANIFEST_APPLICATION",
)


def derive_checker_gates(payload: dict[str, Any], *, product_id: str,
                         submission_id: str, package_sha256: str) -> dict[str, Any]:
    """Classify audit findings by release stage without treating listing gaps as package corruption."""
    findings = payload.get("findings")
    by_code = {str(item.get("code")): str(item.get("state"))
               for item in findings if isinstance(item, dict)} if isinstance(findings, list) else {}
    missing = [code for code in _PACKAGE_INTEGRITY_CODES if by_code.get(code) != "PASS"]
    integrity = "PASS" if not missing else "HOLD"
    blockers = [str(item.get("code")) for item in findings if isinstance(item, dict)
                and item.get("state") == "BLOCK"] if isinstance(findings, list) else []
    reviews = [str(item.get("code")) for item in findings if isinstance(item, dict)
               and item.get("state") == "REVIEW"] if isinstance(findings, list) else []
    ready_verdict = payload.get("verdict") == "READY_CANDIDATE_NOT_CERTIFIED"
    return {
        "schema_version": "all-auto-checker-stage-gates/1",
        "product_id": product_id, "submission_id": submission_id,
        "package_sha256": package_sha256.lower(),
        "package_integrity": integrity,
        "package_integrity_missing_checks": missing,
        "package_upload_prerequisite": integrity,
        "draft_content_completion": ("BLOCKED" if blockers else
                                     "CHECKER_FINDINGS_CLEAR_OTHER_SECTIONS_UNVERIFIED" if not reviews else
                                     "REVIEW_REQUIRED"),
        "draft_content_blockers": sorted(set(blockers)),
        "draft_content_reviews": sorted(set(reviews)),
        "certification": ("NOT_READY" if not ready_verdict or blockers or reviews
                          else "SEPARATE_OWNER_APPROVAL_REQUIRED"),
        "publish": "SEPARATE_CERTIFICATION_AND_OWNER_APPROVAL_REQUIRED",
        "checker_verdict": payload.get("verdict"),
    }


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
            if matched:
                results["gates"] = derive_checker_gates(
                    payload, product_id=identity.get("product_id", "") or "",
                    submission_id=identity.get("submission_id", "") or "",
                    package_sha256=package_sha256,
                )
    automator = pins["tools"]["windows-automator"]
    results["tools"]["windows-automator"] = {
        "status": "NOT_DISPATCHED_NO_APPROVED_SECTION",
        "executed": False, "checkout_commit": automator["commit"],
        "execution_owner": "WAA_APPROVAL_GATED_PARTNER_CENTER_ADAPTER",
        "reason": "No Partner Center section has an execution approval in this run; do not dispatch a second browser adapter.",
    }
    results["runtime_qa"] = {"status": "REPORTED_BY_STORE_QA_ENGINE",
                              "execution": "not performed by this structural preflight"}
    if "gates" not in results:
        results["gates"] = derive_checker_gates({}, product_id="", submission_id="",
                                                 package_sha256=package_sha256)
    return results


def run_windows_data_build(*, product_key: str, product_config: dict[str, Any],
                           evidence_root: Path, repo_root: Path,
                           runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run) -> dict[str, Any]:
    """Run the existing Windows-data build only for a source/version-bound owner approval.

    Windows-data resolves the branch and then checks out its exact resolved SHA. We
    compare the resulting report to the owner-pinned SHA before accepting any output;
    a branch race leaves the unique run workspace intact but marks every artifact HOLD.
    """
    request = product_config.get("build_request")
    if not isinstance(request, dict) or request.get("status") != "OWNER_APPROVED":
        return {"status": "BUILD_HOLD_OWNER_APPROVAL_REQUIRED", "executed": False,
                "reason": "NO_SOURCE_VERSION_BOUND_BUILD_APPROVAL"}
    required = ("approval_ref", "approved_by", "approved_at", "product_id", "submission_id",
                "repository", "source_branch", "source_commit", "identity_name", "publisher",
                "version", "architecture")
    if any(not isinstance(request.get(k), str) or not request[k].strip() for k in required):
        return {"status": "BUILD_HOLD_APPROVAL_RECORD_INCOMPLETE", "executed": False}
    if (request["product_id"] != product_config.get("product_id")
            or request["submission_id"] != product_config.get("submission_id")
            or request["repository"] != product_config.get("repository")
            or len(request["source_commit"]) != 40
            or any(c not in "0123456789abcdefABCDEF" for c in request["source_commit"])):
        return {"status": "BUILD_HOLD_PRODUCT_OR_SOURCE_BINDING_MISMATCH", "executed": False}
    pin = json.loads((repo_root / "ops" / "toolchain-pins.json").read_text(encoding="utf-8"))
    tool = pin["tools"]["windows-data"]
    checkout, checkout_state = _resolve_checkout(key="windows-data", tool=tool, repo_root=repo_root)
    if checkout is None or not (checkout / "run.py").is_file():
        return {"status": checkout_state, "executed": False, "tool_commit": tool["commit"]}
    evidence_root = evidence_root.resolve()
    evidence_root.mkdir(parents=True, exist_ok=False)
    workspace = evidence_root / "workspace"
    workspace.mkdir(parents=True, exist_ok=False)
    repository_url = "https://github.com/" + request["repository"]
    command = [sys.executable, str(checkout / "run.py"), "build", product_key,
               "--repo", repository_url, "--branch", request["source_branch"],
               "--workspace", str(workspace)]
    try:
        completed = runner(command, cwd=str(checkout), capture_output=True, text=True,
                           timeout=7200, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "BUILD_EXECUTION_FAILED", "executed": True,
                "tool_commit": tool["commit"], "error_type": type(exc).__name__,
                "evidence_root": str(evidence_root)}
    reports = list((workspace / "results").glob("*/msix-identity-report.json"))
    if len(reports) != 1:
        return {"status": "BUILD_REPORT_MISSING_OR_AMBIGUOUS", "executed": True,
                "tool_commit": tool["commit"], "exit_code": completed.returncode,
                "evidence_root": str(evidence_root), "report_count": len(reports)}
    report_path = reports[0]
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"status": "BUILD_REPORT_INVALID", "executed": True,
                "report_path": str(report_path), "evidence_root": str(evidence_root)}
    identity = report.get("identity", {})
    expected_matches = (
        str(report.get("source_head", "")).lower() == request["source_commit"].lower()
        and report.get("repository") == request["repository"]
        and identity.get("name") == request["identity_name"]
        and identity.get("publisher") == request["publisher"]
        and identity.get("version") == request["version"]
        and str(identity.get("architecture", "")).lower() == request["architecture"].lower()
    )
    msix = next((item for item in report.get("artifacts", []) if item.get("kind") == "MSIX"), None)
    status = "BUILD_OUTPUT_SOURCE_AND_IDENTITY_MATCH" if (
        completed.returncode == 0 and report.get("status") == "READY_CANDIDATE_NOT_CERTIFIED"
        and expected_matches and isinstance(msix, dict) and msix.get("sha256")
    ) else "BUILD_OUTPUT_HELD"
    return {"status": status, "executed": True, "exit_code": completed.returncode,
            "tool_commit": tool["commit"], "source_commit": report.get("source_head"),
            "expected_source_commit": request["source_commit"],
            "identity_match": expected_matches, "report_path": str(report_path),
            "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
            "msix_artifact": msix if status == "BUILD_OUTPUT_SOURCE_AND_IDENTITY_MATCH" else None,
            "artifact_workspace": str(workspace), "store_write_performed": False,
            "certification_executed": False, "publish_executed": False}
