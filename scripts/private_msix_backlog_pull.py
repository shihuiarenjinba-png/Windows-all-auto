"""Read back a private GitHub MSIX backlog object into the existing local QA inbox.

This is read-only toward GitHub. It creates local custody receipts only after
independent manifest/object readback and exact package-byte verification.
It never signs, installs, submits, certifies, publishes or claims product E2E.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from datetime import datetime, timezone

from all_auto.handoff_bridge import stage_bundle
from all_auto.lane_queue import relative_package_path
from scripts.private_msix_backlog_ingress import (
    BacklogTransportError,
    GitHubPrivateRepoTransport,
    _canonical_json,
    _local_gh_token,
    _repo_name,
    extract_bundle_archive,
    SHA40,
    SHA64,
    SLUG,
    REQUEST_ID,
    _version_valid,
)

def _hold(reason: str) -> dict:
    return {"status": "HOLD", "reason": reason, "e2e_pass": False}


def _write_receipt_once(inbox: Path, key: str, data: dict) -> str:
    root = inbox / ".artifact-custody"
    if root.is_symlink():
        raise ValueError("LOCAL_CUSTODY_DIRECTORY_LINKED")
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("LOCAL_CUSTODY_DIRECTORY_UNAVAILABLE")
    path = root / ("backlog-" + key + ".json")
    if path.is_symlink():
        raise ValueError("LOCAL_CUSTODY_RECEIPT_LINKED")
    raw = _canonical_json(data)
    if path.exists():
        if not path.is_file() or path.read_bytes() != raw:
            raise ValueError("LOCAL_CUSTODY_RECEIPT_CONFLICT")
        return "EXISTING_VERIFIED"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(str(path), flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return "CREATED"


def pull_private_backlog(destination_repository: str, branch: str, manifest_path: str,
                         inbox: Path, transport, *, dry_run: bool = False,
                         object_path: str | None = None) -> dict:
    """Download, verify, stage and create a local custody receipt."""
    try:
        destination = _repo_name(destination_repository)
        target = transport.inspect_repository(destination)
        if (not isinstance(target, dict) or target.get("private") is not True
                or target.get("archived") is not False):
            return _hold("PRIVATE_TARGET_REQUIRED")
        if target.get("pull") is not True:
            return _hold("TARGET_READ_PERMISSION_REQUIRED")
        if not isinstance(branch, str) or not branch.startswith("backlog/"):
            return _hold("BACKLOG_BRANCH_INVALID")
        if not isinstance(manifest_path, str) or not manifest_path.startswith("backlog/"):
            return _hold("BACKLOG_MANIFEST_PATH_INVALID")
        if not transport.branch_exists(destination, branch):
            return _hold("BACKLOG_BRANCH_NOT_FOUND")
        manifest_raw = transport.read_file(destination, branch, manifest_path)
        if not isinstance(manifest_raw, (bytes, bytearray)):
            return _hold("BACKLOG_MANIFEST_NOT_FOUND")
        manifest = json.loads(bytes(manifest_raw).decode("utf-8"))
        if not isinstance(manifest, dict):
            return _hold("BACKLOG_MANIFEST_INVALID")
        slug = manifest.get("product_slug")
        source_sha = manifest.get("source_sha")
        source_branch = manifest.get("source_branch")
        source_repository = manifest.get("source_repository")
        request_id = manifest.get("request_id")
        registration_type = manifest.get("registration_type")
        package_version = manifest.get("package_version")
        package_sha = manifest.get("package_sha256")
        idempotency_key = manifest.get("idempotency_key")
        if (not isinstance(slug, str) or not SLUG.fullmatch(slug)
                or not isinstance(source_sha, str) or not SHA40.fullmatch(source_sha)
                or not isinstance(source_branch, str) or not source_branch.startswith("codex/")
                or source_repository != "shihuiarenjinba-png/AI-App-Factory"
                or not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id)
                or registration_type != "MSIX_OR_PWA_APP"
                or not _version_valid(package_version)
                or not isinstance(package_sha, str) or not SHA64.fullmatch(package_sha)
                or not isinstance(idempotency_key, str) or not SHA64.fullmatch(idempotency_key)):
            return _hold("BACKLOG_MANIFEST_SOURCE_REQUEST_VERSION_INVALID")
        tuple_data = {
            "product_slug": slug,
            "request_id": request_id,
            "source_repository": source_repository,
            "source_branch": source_branch,
            "source_sha": source_sha,
            "registration_type": registration_type,
            "package_version": package_version,
        }
        expected_key = hashlib.sha256(_canonical_json(tuple_data)).hexdigest()
        expected_branch = "backlog/" + slug + "-" + source_sha[:12] + "-" + expected_key[:20]
        base_path = "backlog/" + slug + "/" + expected_key
        expected_manifest_path = base_path + "/manifest.json"
        expected_object_path = base_path + "/objects/" + package_sha + ".zip"
        if (idempotency_key != expected_key or branch != expected_branch
                or manifest_path != expected_manifest_path
                or (object_path is not None and object_path != expected_object_path)):
            return _hold("BACKLOG_MANIFEST_PATH_OR_IDEMPOTENCY_MISMATCH")
        object_path = expected_object_path
        object_raw = transport.read_file(destination, branch, object_path)
        if not isinstance(object_raw, (bytes, bytearray)):
            return _hold("BACKLOG_OBJECT_NOT_FOUND")
        object_readback = transport.read_file(destination, branch, object_path)
        if object_readback != object_raw:
            return _hold("BACKLOG_OBJECT_READBACK_CHANGED")
        bundle_sha = hashlib.sha256(object_raw).hexdigest()
        if hashlib.sha256(object_readback).hexdigest() != bundle_sha:
            return _hold("BACKLOG_OBJECT_READBACK_SHA_MISMATCH")
        parts = extract_bundle_archive(bytes(object_readback))
        if parts["manifest_bytes"] != bytes(manifest_raw):
            return _hold("BACKLOG_MANIFEST_OBJECT_MISMATCH")
        manifest_readback = transport.read_file(destination, branch, manifest_path)
        if manifest_readback != bytes(manifest_raw):
            return _hold("BACKLOG_MANIFEST_READBACK_CHANGED")
        if hashlib.sha256(object_raw).hexdigest() != bundle_sha:
            return _hold("BACKLOG_OBJECT_READBACK_SHA_MISMATCH")
        package = parts["package_bytes"]
        manifest_sha = hashlib.sha256(manifest_raw).hexdigest()
        package_size = len(package)
        private_receipt = {
            "schema_version": 1,
            "status": "CUSTODY_VERIFIED_ONLY",
            "custody_source": "PRIVATE_GITHUB_BACKLOG",
            "e2e_pass": False,
            "destination_repository": destination,
            "repository_private": True,
            "private_target_verified": True,
            "readback_status": "VERIFIED",
            "branch": branch,
            "manifest_path": manifest_path,
            "object_path": object_path,
            "manifest_sha256": manifest_sha,
            "bundle_sha256": bundle_sha,
            "downloaded_bundle_sha256": bundle_sha,
            "source_repository": source_repository,
            "source_sha": source_sha,
            "source_branch": source_branch,
            "product_slug": slug,
            "request_id": request_id,
            "registration_type": registration_type,
            "package_version": package_version,
            "idempotency_key": idempotency_key,
            "package_sha256": package_sha,
            "package_bytes": package_size,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
            "signature": "NOT_VERIFIED",
            "checker": "NOT_VERIFIED",
            "gui": "NOT_VERIFIED",
            "product_e2e_pass": False,
            "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        if dry_run:
            return {
                "status": "DRY_RUN_READY",
                "destination_repository": destination,
                "branch": branch,
                "manifest_path": manifest_path,
                "object_path": object_path,
                "manifest_sha256": manifest_sha,
                "bundle_sha256": bundle_sha,
                "package_sha256": package_sha,
                "package_bytes": package_size,
                "writes": 0,
                "e2e_pass": False,
            }
        target_inbox = Path(inbox)
        if target_inbox.is_symlink():
            return _hold("LOCAL_INBOX_LINKED")
        target_inbox.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="private-msix-backlog-") as temp:
            source = Path(temp) / "bundle"
            source.mkdir()
            for name, key in (
                ("handoff.json", "handoff_bytes"),
                ("package.msix", "package_bytes"),
                ("transport_receipt.json", "transport_receipt_bytes"),
                ("approved-identity.json", "approved_identity_bytes"),
            ):
                (source / name).write_bytes(parts[key])
            (source / "private-backlog-custody.json").write_bytes(_canonical_json(private_receipt))
            staged = stage_bundle(source, target_inbox, source_sha)
        local_package = target_inbox / relative_package_path(staged) / "package.msix"
        if local_package.is_symlink() or not local_package.is_file():
            return _hold("LOCAL_STAGED_MSIX_MISSING")
        local_bytes = local_package.read_bytes()
        local_sha = hashlib.sha256(local_bytes).hexdigest()
        if local_sha != package_sha or len(local_bytes) != package_size or local_bytes != package:
            return _hold("LOCAL_STAGED_MSIX_READBACK_MISMATCH")
        root_receipt = {
            **private_receipt,
            "local_pull_status": "VERIFIED",
            "packages": [{
                "product_type": "APP",
                "slug": slug,
                "request_id": request_id,
                "source_sha": source_sha,
                "package_sha256": package_sha,
                "package_bytes": package_size,
                "local_sha256": local_sha,
                "local_pull_status": "VERIFIED",
            }],
        }
        receipt_status = _write_receipt_once(target_inbox, idempotency_key, root_receipt)
        return {
            "status": "EXISTING_VERIFIED" if receipt_status == "EXISTING_VERIFIED" else "APPLIED",
            "destination_repository": destination,
            "branch": branch,
            "manifest_path": manifest_path,
            "object_path": object_path,
            "manifest_sha256": manifest_sha,
            "bundle_sha256": bundle_sha,
            "package_sha256": package_sha,
            "package_bytes": package_size,
            "local_pull_status": "VERIFIED",
            "local_receipt": receipt_status,
            "checker_receipt": False,
            "gui_install_receipt": False,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
            "e2e_pass": False,
        }
    except BacklogTransportError as exc:
        return _hold(exc.code)
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return _hold("PRIVATE_BACKLOG_PULL_OR_LOCAL_CUSTODY_UNAVAILABLE")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only GitHub download plus create-only local custody into the Windows QA inbox."
    )
    parser.add_argument("--destination-repository", default=os.environ.get("WINDOWS_E2E_PRIVATE_BACKLOG_REPOSITORY"))
    parser.add_argument("--branch", required=True)
    parser.add_argument("--manifest-path", required=True)
    parser.add_argument("--object-path")
    parser.add_argument("--inbox", type=Path)
    parser.add_argument("--apply", action="store_true",
                        help="Stage verified package and create local custody receipt; default is read-only dry-run")
    args = parser.parse_args(argv)
    try:
        if not args.destination_repository:
            raise ValueError("PRIVATE_BACKLOG_DESTINATION_NOT_CONFIGURED")
        if args.apply and sys.platform != "win32":
            raise ValueError("LOCAL_WINDOWS_OPERATOR_REQUIRED")
        if args.apply and args.inbox is None:
            raise ValueError("LOCAL_INBOX_REQUIRED")
        token = _local_gh_token()
        transport = GitHubPrivateRepoTransport(token)
        result = pull_private_backlog(
            args.destination_repository, args.branch, args.manifest_path,
            args.inbox or Path("."), transport, dry_run=not args.apply,
            object_path=args.object_path
        )
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result.get("status") in ("DRY_RUN_READY", "APPLIED", "EXISTING_VERIFIED") else 2
    except ValueError as exc:
        reason = str(exc)
        if reason not in (
            "PRIVATE_BACKLOG_DESTINATION_NOT_CONFIGURED",
            "LOCAL_WINDOWS_OPERATOR_REQUIRED",
            "LOCAL_INBOX_REQUIRED",
            "LOCAL_GH_CLI_AUTH_REQUIRED",
        ):
            reason = "PRIVATE_BACKLOG_PULL_PREFLIGHT_INVALID"
        print(json.dumps(_hold(reason), ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 2
    except (OSError, BacklogTransportError):
        print(json.dumps(_hold("PRIVATE_BACKLOG_PULL_PREFLIGHT_UNAVAILABLE"), sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
