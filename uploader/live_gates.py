"""Shared fail-closed authorization gates for live Partner Center writes."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from uploader.device_families import device_family_plan
from uploader.core import UploadError, read_msix_manifest_metadata, verify_file


def _checker_gate_hold_reason(config: dict[str, Any]) -> str | None:
    if config.get("checker_gate_required") is not True:
        return None
    gate = config.get("windows_checker_gate")
    if not isinstance(gate, dict):
        return "WINDOWS_CHECKER_PACKAGE_GATE_REQUIRED"
    if (gate.get("schema_version") != "all-auto-checker-stage-gates/1"
            or gate.get("product_id") != config.get("product_id")
            or gate.get("submission_id") != config.get("submission_id")
            or str(gate.get("package_sha256", "")).lower() != str(config.get("expected_sha256", "")).lower()):
        return "WINDOWS_CHECKER_GATE_BINDING_MISMATCH"
    if gate.get("package_integrity") != "PASS" or gate.get("package_upload_prerequisite") != "PASS":
        return "WINDOWS_CHECKER_PACKAGE_INTEGRITY_HOLD"
    return None


def package_write_hold_reason(config: dict[str, Any], package: Path | None = None) -> str | None:
    """Return a stable hold code unless the exact package has all live approvals.

    This is intentionally shared by store orchestration and the legacy uploader
    so a direct CLI invocation cannot bypass the newer run-level QA gate.
    """
    provenance = config.get("source_package_provenance")
    if isinstance(provenance, dict):
        registered_sha = provenance.get("formal_package_sha256")
        expected_sha = str(config.get("expected_sha256", ""))
        if (provenance.get("status") == "MISMATCH" or
                (isinstance(registered_sha, str) and registered_sha.lower() != expected_sha.lower())):
            return "SOURCE_PRODUCT_PROFILE_PACKAGE_SHA_MISMATCH"
    if config.get("upload_approved") is not True:
        return "UPLOAD_NOT_APPROVED"
    if config.get("upload_scope") != "ONE_EXACT_MSIX_TO_EXISTING_DRAFT_PACKAGES_ONLY":
        return "UPLOAD_SCOPE_NOT_APPROVED"
    if config.get("certification_submission_authorized") is not False:
        return "CERTIFICATION_SCOPE_FORBIDDEN"
    if config.get("publish_authorized") is not False:
        return "PUBLISH_SCOPE_FORBIDDEN"

    policy = config.get("execution_policy")
    approval = policy.get("approval") if isinstance(policy, dict) else None
    if (not isinstance(policy, dict) or policy.get("status") != "OWNER_APPROVED"
            or policy.get("auto_execute_approved_sections") is not True
            or not isinstance(policy.get("approved_sections"), list)
            or "packages" not in policy["approved_sections"]):
        return "PERSISTED_PACKAGE_EXECUTION_APPROVAL_REQUIRED"
    if (not isinstance(approval, dict)
            or approval.get("product_id") != config.get("product_id")
            or approval.get("submission_id") != config.get("submission_id")
            or any(not isinstance(approval.get(k), str) or not approval[k].strip()
                   for k in ("approval_ref", "approved_by", "approved_at"))):
        return "PACKAGE_EXECUTION_APPROVAL_TARGET_MISMATCH"

    if config.get("local_runtime_qa_status") != "WINDOWS_REAL_DEVICE_QA_PASS_EXACT_PACKAGE":
        return "EXACT_PACKAGE_RUNTIME_QA_REQUIRED"
    qa = config.get("runtime_qa_receipt")
    if (not isinstance(qa, dict) or qa.get("status") != "WINDOWS_REAL_DEVICE_QA_PASS_EXACT_PACKAGE"
            or qa.get("product_id") != config.get("product_id")
            or qa.get("submission_id") != config.get("submission_id")
            or str(qa.get("package_sha256", "")).lower() != str(config.get("expected_sha256", "")).lower()
            or qa.get("identity") != config.get("identity_name")
            or qa.get("version") != config.get("version")
            or str(qa.get("architecture", "")).casefold() != str(config.get("architecture", "")).casefold()):
        return "EXACT_PACKAGE_QA_RECEIPT_REQUIRED"

    settings = config.get("device_family_settings")
    family = settings.get("approval") if isinstance(settings, dict) else None
    if (not isinstance(settings, dict) or settings.get("status") != "OWNER_APPROVED"
            or not isinstance(family, dict)
            or family.get("product_id") != config.get("product_id")
            or family.get("submission_id") != config.get("submission_id")
            or any(not isinstance(family.get(k), str) or not family[k].strip()
                   for k in ("approval_ref", "approved_by", "approved_at"))):
        return "DEVICE_FAMILY_OWNER_APPROVAL_REQUIRED"
    if package is not None:
        try:
            if package.name.casefold() != Path(str(config.get("path", ""))).name.casefold():
                return "PACKAGE_FILENAME_MISMATCH"
            job = verify_file(config, package, expected_sha256=config.get("expected_sha256"),
                              max_bytes=int(config.get("max_bytes", 4_000_000_000)))
            metadata = read_msix_manifest_metadata(package)
            # verify_file validates manifest Identity, Publisher, Version and
            # Architecture; this read additionally binds device-family approval.
            plan = device_family_plan(config, metadata.get("target_device_families", []))
            if plan.get("status") != "OWNER_APPROVED":
                return "DEVICE_FAMILY_OWNER_APPROVAL_REQUIRED"
            allowed = set(plan.get("recommended_store_device_families", []))
            selected = set(plan.get("approved_store_device_families", []))
            if not allowed or not allowed.issubset(selected):
                return "DEVICE_FAMILY_APPROVAL_INCOMPLETE"
            if str(qa.get("package_sha256", "")).lower() != job.sha256.lower():
                return "EXACT_PACKAGE_QA_SHA_MISMATCH"
        except (OSError, ValueError, UploadError):
            return "PACKAGE_VERIFICATION_FAILED"
    return _checker_gate_hold_reason(config)


def package_save_only_hold_reason(config: dict[str, Any], package: Path | None) -> str | None:
    """Gate a Save-only resume for a package already uploaded and hash-pinned by observation."""
    observation = config.get("manual_upload_observation")
    if not isinstance(observation, dict) or observation.get("status") != "UPLOADED_ANALYZED_PENDING_SAVE":
        return "STAGED_PACKAGE_OBSERVATION_REQUIRED"
    if (observation.get("product_id") != config.get("product_id")
            or observation.get("submission_id") != config.get("submission_id")
            or observation.get("package_file_name") != Path(str(config.get("path", ""))).name
            or str(observation.get("local_package_sha256", "")).lower() != str(config.get("expected_sha256", "")).lower()
            or observation.get("save_clicked") is not False
            or observation.get("certification_executed") is not False
            or observation.get("publish_executed") is not False):
        return "STAGED_PACKAGE_OBSERVATION_BINDING_MISMATCH"
    approval = config.get("packages_save_approval")
    if (not isinstance(approval, dict) or approval.get("status") != "OWNER_APPROVED"
            or approval.get("product_id") != config.get("product_id")
            or approval.get("submission_id") != config.get("submission_id")
            or str(approval.get("package_sha256", "")).lower() != str(config.get("expected_sha256", "")).lower()
            or any(not isinstance(approval.get(k), str) or not approval[k].strip()
                   for k in ("approval_ref", "approved_by", "approved_at"))):
        return "PACKAGES_SAVE_OWNER_APPROVAL_REQUIRED"
    if config.get("certification_submission_authorized") is not False or config.get("publish_authorized") is not False:
        return "CERTIFICATION_OR_PUBLISH_SCOPE_FORBIDDEN"
    capability = config.get("restricted_capability_approval")
    if (not isinstance(capability, dict) or capability.get("status") != "OWNER_APPROVED"
            or capability.get("product_id") != config.get("product_id")
            or capability.get("submission_id") != config.get("submission_id")
            or str(capability.get("package_sha256", "")).lower() != str(config.get("expected_sha256", "")).lower()
            or capability.get("capabilities") != ["runFullTrust"]
            or any(not isinstance(capability.get(k), str) or not capability[k].strip()
                   for k in ("approval_ref", "approved_by", "approved_at"))):
        return "RESTRICTED_CAPABILITY_OWNER_APPROVAL_REQUIRED"
    policy = config.get("execution_policy")
    run_approval = policy.get("approval") if isinstance(policy, dict) else None
    if (not isinstance(policy, dict) or policy.get("status") != "OWNER_APPROVED"
            or policy.get("auto_execute_approved_sections") is not True
            or "packages" not in policy.get("approved_sections", [])
            or not isinstance(run_approval, dict)
            or run_approval.get("product_id") != config.get("product_id")
            or run_approval.get("submission_id") != config.get("submission_id")
            or any(not isinstance(run_approval.get(k), str) or not run_approval[k].strip()
                   for k in ("approval_ref", "approved_by", "approved_at"))):
        return "PERSISTED_PACKAGE_SAVE_EXECUTION_APPROVAL_REQUIRED"
    if config.get("local_runtime_qa_status") != "WINDOWS_REAL_DEVICE_QA_PASS_EXACT_PACKAGE":
        return "EXACT_PACKAGE_RUNTIME_QA_REQUIRED"
    qa = config.get("runtime_qa_receipt")
    if (not isinstance(qa, dict) or qa.get("status") != "WINDOWS_REAL_DEVICE_QA_PASS_EXACT_PACKAGE"
            or qa.get("product_id") != config.get("product_id")
            or qa.get("submission_id") != config.get("submission_id")
            or str(qa.get("package_sha256", "")).lower() != str(config.get("expected_sha256", "")).lower()
            or qa.get("identity") != config.get("identity_name")
            or qa.get("version") != config.get("version")
            or str(qa.get("architecture", "")).casefold() != str(config.get("architecture", "")).casefold()):
        return "EXACT_PACKAGE_QA_RECEIPT_REQUIRED"
    family_settings = config.get("device_family_settings")
    family_approval = family_settings.get("approval") if isinstance(family_settings, dict) else None
    if (not isinstance(family_settings, dict) or family_settings.get("status") != "OWNER_APPROVED"
            or not isinstance(family_approval, dict)
            or family_approval.get("product_id") != config.get("product_id")
            or family_approval.get("submission_id") != config.get("submission_id")
            or any(not isinstance(family_approval.get(k), str) or not family_approval[k].strip()
                   for k in ("approval_ref", "approved_by", "approved_at"))):
        return "DEVICE_FAMILY_OWNER_APPROVAL_REQUIRED"
    if package is None or package.is_symlink():
        return "EXACT_PACKAGE_REQUIRED"
    try:
        verified = verify_file(config, package, expected_sha256=config.get("expected_sha256"),
                               max_bytes=int(config.get("max_bytes", 4_000_000_000)))
        metadata = read_msix_manifest_metadata(package)
    except (OSError, ValueError, UploadError):
        return "PACKAGE_VERIFICATION_FAILED"
    plan = device_family_plan(config, metadata.get("target_device_families", []))
    if (plan.get("status") != "OWNER_APPROVED"
            or set(plan.get("recommended_store_device_families", []))
               != set(plan.get("approved_store_device_families", []))
            or str(qa.get("package_sha256", "")).lower() != verified.sha256.lower()):
        return "DEVICE_FAMILY_OR_QA_BINDING_MISMATCH"
    approved_families = approval.get("approved_store_device_families")
    if not isinstance(approved_families, list) or set(approved_families) != set(plan.get("approved_store_device_families", [])):
        return "PACKAGES_SAVE_DEVICE_APPROVAL_MISMATCH"
    if not isinstance(approval.get("future_device_families_enabled"), bool):
        return "PACKAGES_SAVE_FUTURE_FAMILY_DECISION_REQUIRED"
    return _checker_gate_hold_reason(config)
