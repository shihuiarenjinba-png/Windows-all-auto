"""Create-only local real-MSIX ingress to an explicitly private GitHub backlog.

This is a transport step only. It does not build, sign, install, check, submit,
certify, publish, or claim product E2E. No GitHub Actions Secret is read.
The real adapter uses only the local GitHub CLI session (gh auth token).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from all_auto.handoff_bridge import inspect_msix
from scripts.github_artifact_custody import _SafeCrossOriginRedirectHandler

SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")
SLUG = re.compile(r"^[a-z][a-z0-9-]{3,39}$")
REQUEST_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,120}$")
BRANCH = re.compile(r"^codex/[A-Za-z0-9._/-]{1,120}$")
VERSION = re.compile(r"^\d{1,5}\.\d{1,5}\.\d{1,5}\.\d{1,5}$")
REGISTRATION_TYPES = {"MSIX_OR_PWA_APP": "APP"}
FACTORY_REPOSITORY = "shihuiarenjinba-png/AI-App-Factory"
MAX_PACKAGE_BYTES = 90 * 1024 * 1024
MAX_METADATA_BYTES = 64 * 1024
MAX_BUNDLE_BYTES = 99_000_000
MAX_HTTP_BYTES = MAX_BUNDLE_BYTES + 1024 * 1024
API_ROOT = "https://api.github.com"
DESTINATION_ENV = "WINDOWS_E2E_PRIVATE_BACKLOG_REPOSITORY"


class BacklogTransportError(Exception):
    """Sanitized transport error. Never carries a token or response body."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _hold(reason: str) -> dict:
    return {"status": "HOLD", "reason": reason, "product_e2e_pass": False}


def _canonical_json(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _json_object(raw: bytes, code: str) -> dict:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise ValueError(code) from None
    if not isinstance(value, dict):
        raise ValueError(code)
    return value


def _git_blob_sha1(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def _repo_name(value: str) -> str:
    if not isinstance(value, str) or len(value) > 200:
        raise ValueError("SOURCE_REPOSITORY_INVALID")
    if value.startswith("https://"):
        parsed = urllib.parse.urlsplit(value)
        if (parsed.scheme != "https" or parsed.hostname != "github.com"
                or parsed.username or parsed.password or parsed.port not in (None, 443)
                or parsed.query or parsed.fragment):
            raise ValueError("SOURCE_REPOSITORY_INVALID")
        name = parsed.path.strip("/")
        if name.endswith(".git"):
            name = name[:-4]
    else:
        name = value
    if name.count("/") != 1:
        raise ValueError("SOURCE_REPOSITORY_INVALID")
    owner, repo = name.split("/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", repo):
        raise ValueError("SOURCE_REPOSITORY_INVALID")
    return owner + "/" + repo


def _read_regular(path: Path, limit: int, code: str) -> bytes:
    candidate = Path(path)
    if candidate.is_symlink() or not candidate.is_file():
        raise ValueError(code)
    size = candidate.stat().st_size
    if not 0 < size <= limit:
        raise ValueError(code)
    raw = candidate.read_bytes()
    if len(raw) != size or len(raw) > limit:
        raise ValueError(code)
    return raw


def _version_valid(value) -> bool:
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        return False
    return all(int(part) <= 65535 for part in value.split("."))


def _build_bundle_archive(manifest_bytes: bytes, handoff_bytes: bytes,
                          transport_receipt_bytes: bytes, package_bytes: bytes,
                          identity_bytes: bytes, builder_receipt_bytes: bytes) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, raw in (
            ("manifest.json", manifest_bytes),
            ("handoff.json", handoff_bytes),
            ("transport_receipt.json", transport_receipt_bytes),
            ("package.msix", package_bytes),
            ("approved-identity.json", identity_bytes),
            ("builder_receipt.json", builder_receipt_bytes),
        ):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = (0o100600 << 16)
            archive.writestr(info, raw)
    raw = output.getvalue()
    if len(raw) > MAX_BUNDLE_BYTES:
        raise ValueError("BACKLOG_BUNDLE_TOO_LARGE")
    return raw


def verify_bundle_archive(raw: bytes, expected_manifest: bytes, expected_handoff: bytes,
                          expected_transport_receipt: bytes, expected_package: bytes,
                          expected_identity: bytes, expected_builder_receipt: bytes) -> bool:
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_BUNDLE_BYTES:
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            expected = {"manifest.json", "handoff.json", "transport_receipt.json",
                        "package.msix", "approved-identity.json", "builder_receipt.json"}
            expected_bytes = {
                "manifest.json": expected_manifest,
                "handoff.json": expected_handoff,
                "transport_receipt.json": expected_transport_receipt,
                "package.msix": expected_package,
                "approved-identity.json": expected_identity,
                "builder_receipt.json": expected_builder_receipt,
            }
            if (set(names) != expected or len(names) != len(expected)
                    or any(item.is_dir() for item in infos)
                    or any(item.compress_type != zipfile.ZIP_STORED
                           or item.file_size != len(expected_bytes[item.filename])
                           or item.compress_size != item.file_size
                           for item in infos)
                    or archive.testzip() is not None):
                return False
            for item in infos:
                mode = (item.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    return False
            return (
                archive.read("manifest.json") == expected_manifest
                and archive.read("handoff.json") == expected_handoff
                and archive.read("transport_receipt.json") == expected_transport_receipt
                and archive.read("package.msix") == expected_package
                and archive.read("approved-identity.json") == expected_identity
                and archive.read("builder_receipt.json") == expected_builder_receipt
            )
    except (OSError, ValueError, zipfile.BadZipFile, KeyError, RuntimeError):
        return False


def extract_bundle_archive(raw: bytes) -> dict:
    """Parse and independently verify a private backlog object after download."""
    if not isinstance(raw, (bytes, bytearray)) or not 0 < len(raw) <= MAX_BUNDLE_BYTES:
        raise ValueError("PRIVATE_BACKLOG_OBJECT_SIZE_INVALID")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            expected = {
                "manifest.json", "handoff.json", "transport_receipt.json",
                "package.msix", "approved-identity.json", "builder_receipt.json",
            }
            if (set(names) != expected or len(names) != len(expected)
                    or any(item.is_dir() for item in infos)):
                raise ValueError("PRIVATE_BACKLOG_ARCHIVE_FILE_SET_INVALID")
            # Only the writer's six-member ZIP_STORED format is accepted.
            # Enforce declared uncompressed sizes before testzip()/read() so a
            # compressed or oversized member cannot act as a decompression bomb.
            metadata_names = {
                "manifest.json", "handoff.json", "transport_receipt.json",
                "approved-identity.json", "builder_receipt.json",
            }
            for item in infos:
                if item.compress_type != zipfile.ZIP_STORED or item.compress_size != item.file_size:
                    raise ValueError("PRIVATE_BACKLOG_ARCHIVE_COMPRESSION_UNSUPPORTED")
                limit = MAX_PACKAGE_BYTES if item.filename == "package.msix" else MAX_METADATA_BYTES
                if not 0 < item.file_size <= limit:
                    code = ("PRIVATE_BACKLOG_PACKAGE_OVERSIZED" if item.filename == "package.msix"
                            else "PRIVATE_BACKLOG_METADATA_OVERSIZED")
                    raise ValueError(code)
            if sum(item.file_size for item in infos) > MAX_BUNDLE_BYTES:
                raise ValueError("PRIVATE_BACKLOG_ARCHIVE_UNCOMPRESSED_SIZE_INVALID")
            if archive.testzip() is not None:
                raise ValueError("PRIVATE_BACKLOG_ARCHIVE_CRC_INVALID")
            for item in infos:
                mode = (item.external_attr >> 16) & 0o170000
                if mode == 0o120000 or item.filename.startswith("/") or ".." in item.filename.split("/"):
                    raise ValueError("PRIVATE_BACKLOG_ARCHIVE_PATH_INVALID")
            parts = {name: archive.read(name) for name in expected}
    except (OSError, zipfile.BadZipFile, KeyError, RuntimeError):
        raise ValueError("PRIVATE_BACKLOG_ARCHIVE_INVALID") from None

    manifest_raw = parts["manifest.json"]
    handoff_raw = parts["handoff.json"]
    transport_raw = parts["transport_receipt.json"]
    package_raw = parts["package.msix"]
    identity_raw = parts["approved-identity.json"]
    builder_raw = parts["builder_receipt.json"]
    if any(len(parts[name]) > MAX_METADATA_BYTES for name in (
        "manifest.json", "handoff.json", "transport_receipt.json",
        "approved-identity.json", "builder_receipt.json"
    )):
        raise ValueError("PRIVATE_BACKLOG_METADATA_OVERSIZED")
    manifest = _json_object(manifest_raw, "PRIVATE_BACKLOG_MANIFEST_INVALID")
    handoff = _json_object(handoff_raw, "PRIVATE_BACKLOG_HANDOFF_INVALID")
    transport = _json_object(transport_raw, "PRIVATE_BACKLOG_TRANSPORT_RECEIPT_INVALID")
    identity = _json_object(identity_raw, "PRIVATE_BACKLOG_IDENTITY_INVALID")
    builder = _json_object(builder_raw, "PRIVATE_BACKLOG_BUILDER_RECEIPT_INVALID")
    package_sha = hashlib.sha256(package_raw).hexdigest()
    if (manifest.get("schema_version") != 1
            or manifest.get("record_type") != "LOCAL_REAL_MSIX_PRIVATE_BACKLOG"
            or manifest.get("artifact_kind") != "REAL_MSIX"
            or manifest.get("package_sha256") != package_sha
            or manifest.get("package_bytes") != len(package_raw)
            or manifest.get("handoff_sha256") != hashlib.sha256(handoff_raw).hexdigest()
            or manifest.get("transport_receipt_sha256") != hashlib.sha256(transport_raw).hexdigest()
            or manifest.get("approved_identity_sha256") != hashlib.sha256(identity_raw).hexdigest()
            or manifest.get("builder_receipt_sha256") != hashlib.sha256(builder_raw).hexdigest()
            or manifest.get("approved_identity_git_blob_sha") != _git_blob_sha1(identity_raw)):
        raise ValueError("PRIVATE_BACKLOG_MANIFEST_DIGEST_MISMATCH")
    source_repo = manifest.get("source_repository")
    source_sha = manifest.get("source_sha")
    source_branch = manifest.get("source_branch")
    request_id = manifest.get("request_id")
    version = manifest.get("package_version")
    slug = manifest.get("product_slug")
    identity_fields = {
        "name": identity.get("name"),
        "publisher": identity.get("publisher"),
        "version": identity.get("version"),
    }
    if (source_repo != FACTORY_REPOSITORY or not isinstance(source_sha, str) or not SHA40.fullmatch(source_sha)
            or not isinstance(source_branch, str) or not BRANCH.fullmatch(source_branch)
            or not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id)
            or not isinstance(slug, str) or not SLUG.fullmatch(slug)
            or not _version_valid(version)
            or manifest.get("registration_type") != "MSIX_OR_PWA_APP"
            or manifest.get("product_type") != "APP"
            or manifest.get("identity") != identity_fields):
        raise ValueError("PRIVATE_BACKLOG_SOURCE_REQUEST_VERSION_BINDING_INVALID")
    if (handoff.get("source_sha") != source_sha or handoff.get("expected_head_sha") != source_sha
            or handoff.get("factory_head_sha") != source_sha or handoff.get("slug") != slug
            or handoff.get("request_id") != request_id or handoff.get("source_branch") != source_branch
            or _repo_name(handoff.get("source_repository")) != source_repo
            or manifest.get("source_repository_url") != handoff.get("source_repository")
            or handoff.get("package_sha256") != package_sha or handoff.get("package_bytes") != len(package_raw)
            or handoff.get("identity") != identity_fields):
        raise ValueError("PRIVATE_BACKLOG_HANDOFF_BINDING_MISMATCH")
    if (identity.get("source_sha") != source_sha or identity.get("verified_source_sha") != source_sha
            or identity.get("expected_head_sha") != source_sha or identity.get("request_id") != request_id
            or identity.get("source_branch") != source_branch or identity.get("version") != version
            or identity.get("source_repository") != source_repo or identity.get("reviewed") is not True
            or identity.get("source") != "partner_center" or identity.get("operator_verified") is not True):
        raise ValueError("PRIVATE_BACKLOG_APPROVED_IDENTITY_BINDING_MISMATCH")
    if (transport.get("status") != "SOURCE_BOUND_VERSION_APPROVED"
            or transport.get("source_sha") != source_sha or transport.get("expected_head_sha") != source_sha
            or transport.get("factory_head_sha") != source_sha or transport.get("request_id") != request_id
            or transport.get("source_branch") != source_branch or transport.get("package_version") != version
            or transport.get("package_sha256") != package_sha or transport.get("package_bytes") != len(package_raw)
            or transport.get("identity") != identity_fields
            or transport.get("store_submission_allowed") is not False
            or transport.get("certification_allowed") is not False
            or transport.get("publish_allowed") is not False):
        raise ValueError("PRIVATE_BACKLOG_TRANSPORT_BINDING_MISMATCH")
    if (builder.get("status") != "PASS" or builder.get("source_sha") != source_sha
            or builder.get("request_id") != request_id or builder.get("package_version") != version
            or builder.get("msix_sha256") != package_sha or builder.get("makeappx_invoked") is not True
            or builder.get("signature_status") != "UNSIGNED"
            or builder.get("store_submission") is not False or builder.get("publish") is not False):
        raise ValueError("PRIVATE_BACKLOG_BUILDER_RECEIPT_BINDING_MISMATCH")
    return {
        "manifest": manifest,
        "manifest_bytes": manifest_raw,
        "handoff_bytes": handoff_raw,
        "transport_receipt_bytes": transport_raw,
        "package_bytes": package_raw,
        "approved_identity_bytes": identity_raw,
        "builder_receipt_bytes": builder_raw,
    }


def prepare_local_bundle(bundle_dir: Path, builder_receipt_path: Path,
                         registration_type: str) -> dict:
    """Validate the existing local APP handoff and pinned MakeAppx receipt."""
    if registration_type not in REGISTRATION_TYPES:
        raise ValueError("REGISTRATION_TYPE_UNSUPPORTED")
    bundle = Path(bundle_dir)
    if bundle.is_symlink() or not bundle.is_dir():
        raise ValueError("LOCAL_HANDOFF_BUNDLE_UNAVAILABLE")
    entries = list(bundle.iterdir())
    if (any(item.is_symlink() or not item.is_file() for item in entries)
            or {item.name for item in entries} != {
                "handoff.json", "package.msix", "approved-identity.json"
            }):
        raise ValueError("LOCAL_HANDOFF_BUNDLE_CONTENT_INVALID")

    handoff_raw = _read_regular(bundle / "handoff.json", MAX_METADATA_BYTES, "HANDOFF_METADATA_INVALID")
    identity_raw = _read_regular(bundle / "approved-identity.json", MAX_METADATA_BYTES, "APPROVED_IDENTITY_INVALID")
    builder_raw = _read_regular(Path(builder_receipt_path), MAX_METADATA_BYTES, "BUILDER_RECEIPT_INVALID")
    package_path = bundle / "package.msix"
    package_bytes = _read_regular(package_path, MAX_PACKAGE_BYTES, "REAL_MSIX_MISSING_OR_OVERSIZED")
    handoff = _json_object(handoff_raw, "HANDOFF_METADATA_INVALID")
    identity = _json_object(identity_raw, "APPROVED_IDENTITY_INVALID")
    builder = _json_object(builder_raw, "BUILDER_RECEIPT_INVALID")

    slug = handoff.get("slug")
    source_repo = _repo_name(handoff.get("source_repository"))
    source_sha = handoff.get("source_sha")
    source_branch = handoff.get("source_branch")
    request_id = handoff.get("request_id")
    package_version = identity.get("version")
    product_type = handoff.get("product_type")
    registration_product_type = REGISTRATION_TYPES[registration_type]

    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        raise ValueError("PRODUCT_SLUG_INVALID")
    if source_repo != FACTORY_REPOSITORY or handoff.get("source_factory") != "AI-App-Factory":
        raise ValueError("SOURCE_REPOSITORY_NOT_APPROVED_FOR_APP_INGRESS")
    if (not isinstance(source_sha, str) or not SHA40.fullmatch(source_sha)
            or handoff.get("expected_head_sha") != source_sha
            or handoff.get("factory_head_sha") != source_sha):
        raise ValueError("SOURCE_SHA_BINDING_INVALID")
    if (not isinstance(source_branch, str) or not BRANCH.fullmatch(source_branch)
            or ".." in source_branch or "//" in source_branch or "\\" in source_branch):
        raise ValueError("SOURCE_BRANCH_INVALID")
    if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
        raise ValueError("REQUEST_ID_INVALID")
    if product_type != registration_product_type or handoff.get("type") != "app":
        raise ValueError("REGISTRATION_TYPE_MISMATCH")
    if handoff.get("status") != "QA_UNSIGNED" or handoff.get("package") != "package.msix":
        raise ValueError("HANDOFF_NOT_REAL_MSIX")
    if not _version_valid(package_version):
        raise ValueError("AUTHORITATIVE_FOUR_PART_VERSION_REQUIRED")
    if (identity.get("reviewed") is not True or identity.get("source") != "partner_center"
            or identity.get("operator_verified") is not True
            or identity.get("source_factory") != "AI-App-Factory"
            or identity.get("source_repository") != source_repo
            or identity.get("source_branch") != source_branch
            or identity.get("source_sha") != source_sha
            or identity.get("verified_source_sha") != source_sha
            or identity.get("expected_head_sha") != source_sha
            or identity.get("request_id") != request_id
            or identity.get("product_type") != product_type
            or identity.get("package_version_gate") not in ("PASS", "APPROVED", "VERIFIED")):
        raise ValueError("APPROVED_IDENTITY_SOURCE_REQUEST_BINDING_INVALID")

    store_id = identity.get("store_id")
    name = identity.get("name")
    publisher = identity.get("publisher")
    display_name = identity.get("display_name")
    if (not isinstance(store_id, str) or not re.fullmatch(r"[A-Za-z0-9]{8,32}", store_id)
            or not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{2,49}", name)
            or not isinstance(publisher, str) or not publisher.startswith("CN=")
            or not isinstance(display_name, str) or not 1 <= len(display_name) <= 100):
        raise ValueError("APPROVED_IDENTITY_FIELDS_INVALID")
    evidence = identity.get("evidence_url")
    parsed = urllib.parse.urlsplit(evidence) if isinstance(evidence, str) else None
    if (parsed is None or parsed.scheme != "https"
            or parsed.hostname not in ("partner.microsoft.com", "partnercenter.microsoft.com")
            or parsed.username or parsed.password or parsed.fragment):
        raise ValueError("PARTNER_CENTER_EVIDENCE_INVALID")

    package_sha = hashlib.sha256(package_bytes).hexdigest()
    package_size = len(package_bytes)
    identity_git_blob_sha = _git_blob_sha1(identity_raw)
    if (handoff.get("approved_identity_file_sha") != identity_git_blob_sha
            or handoff.get("package_sha256") != package_sha
            or handoff.get("package_bytes") != package_size
            or handoff.get("identity") != {"name": name, "publisher": publisher, "version": package_version}
            or handoff.get("request_id") != request_id
            or handoff.get("store_id") != store_id
            or handoff.get("source_branch") != source_branch
            or handoff.get("package_version_gate") not in ("PASS", "APPROVED", "VERIFIED")):
        raise ValueError("HANDOFF_PACKAGE_OR_IDENTITY_BINDING_INVALID")

    expected_builder = {
        "status": "PASS",
        "source_sha": source_sha,
        "request_id": request_id,
        "store_id": store_id,
        "package_version": package_version,
        "msix_sha256": package_sha,
        "makeappx_invoked": True,
        "signature_status": "UNSIGNED",
        "store_submission": False,
        "publish": False,
    }
    if any(builder.get(key) != value for key, value in expected_builder.items()):
        raise ValueError("BUILDER_RECEIPT_SOURCE_REQUEST_VERSION_OR_SHA_MISMATCH")

    details = inspect_msix(package_path)
    if (details.get("sha256") != package_sha or details.get("bytes") != package_size
            or details.get("name") != name or details.get("publisher") != publisher
            or details.get("version") != package_version):
        raise ValueError("MSIX_MANIFEST_IDENTITY_VERSION_OR_SHA_MISMATCH")
    prebuilt_exe_sha = handoff.get("prebuilt_exe_sha256")
    if not isinstance(prebuilt_exe_sha, str) or not SHA64.fullmatch(prebuilt_exe_sha):
        raise ValueError("APP_BUILDER_EXECUTABLE_SHA_REQUIRED")
    if details.get("executable_sha256") != prebuilt_exe_sha:
        raise ValueError("MSIX_EXECUTABLE_BUILDER_RECEIPT_MISMATCH")

    transport_receipt = {
        "schema_version": 1,
        "status": "SOURCE_BOUND_VERSION_APPROVED",
        "source_sha": source_sha,
        "expected_head_sha": source_sha,
        "factory_head_sha": source_sha,
        "source_repository": handoff.get("source_repository"),
        "product_type": "APP",
        "source_factory": "AI-App-Factory",
        "package_sha256": package_sha,
        "package_bytes": package_size,
        "identity": handoff.get("identity"),
        "approval_source": "partner_center",
        "package_version_gate": "PASS",
        "operator_verified": True,
        "store_submission_allowed": False,
        "certification_allowed": False,
        "publish_allowed": False,
        "approved_identity_file_sha": identity_git_blob_sha,
        "package_version": package_version,
        "verified_by": identity.get("verified_by"),
        "evidence_url": identity.get("evidence_url"),
        "request_id": request_id,
        "source_branch": source_branch,
        "store_id": store_id,
        "display_name": display_name,
        "prebuilt_exe_sha256": prebuilt_exe_sha,
    }
    transport_receipt_bytes = _canonical_json(transport_receipt)

    tuple_data = {
        "product_slug": slug,
        "request_id": request_id,
        "source_repository": source_repo,
        "source_branch": source_branch,
        "source_sha": source_sha,
        "registration_type": registration_type,
        "package_version": package_version,
    }
    idempotency_key = hashlib.sha256(_canonical_json(tuple_data)).hexdigest()
    manifest = {
        "schema_version": 1,
        "record_type": "LOCAL_REAL_MSIX_PRIVATE_BACKLOG",
        **tuple_data,
        "product_type": product_type,
        "source_repository_url": handoff.get("source_repository"),
        "store_id": store_id,
        "identity": {"name": name, "publisher": publisher, "version": package_version},
        "package_sha256": package_sha,
        "package_bytes": package_size,
        "artifact_kind": "REAL_MSIX",
        "signature_status": "UNSIGNED",
        "builder_receipt_sha256": hashlib.sha256(builder_raw).hexdigest(),
        "handoff_sha256": hashlib.sha256(handoff_raw).hexdigest(),
        "transport_receipt_sha256": hashlib.sha256(transport_receipt_bytes).hexdigest(),
        "approved_identity_sha256": hashlib.sha256(identity_raw).hexdigest(),
        "approved_identity_git_blob_sha": identity_git_blob_sha,
        "idempotency_key": idempotency_key,
        "store_submission_allowed": False,
        "certification_allowed": False,
        "publish_allowed": False,
        "product_e2e_pass": False,
    }
    manifest_bytes = _canonical_json(manifest)
    bundle_archive = _build_bundle_archive(
        manifest_bytes, handoff_raw, transport_receipt_bytes, package_bytes, identity_raw, builder_raw
    )
    object_sha = hashlib.sha256(bundle_archive).hexdigest()
    base_path = "backlog/" + slug + "/" + idempotency_key
    return {
        "manifest": manifest,
        "manifest_bytes": manifest_bytes,
        "handoff_bytes": handoff_raw,
        "transport_receipt_bytes": transport_receipt_bytes,
        "package_bytes_raw": package_bytes,
        "approved_identity_bytes": identity_raw,
        "builder_receipt_bytes": builder_raw,
        "bundle_bytes": bundle_archive,
        "bundle_sha256": object_sha,
        "branch": "backlog/" + slug + "-" + source_sha[:12] + "-" + idempotency_key[:20],
        "manifest_path": base_path + "/manifest.json",
        "object_path": base_path + "/objects/" + package_sha + ".zip",
        "tuple": tuple_data,
    }


def transfer_bundle(payload: dict, destination_repository: str, transport,
                    *, dry_run: bool = False) -> dict:
    """Private-only, create-only manifest reservation + content-addressed object."""
    try:
        destination = _repo_name(destination_repository)
        if not isinstance(payload, dict) or not isinstance(payload.get("manifest"), dict):
            return _hold("INGRESS_PAYLOAD_INVALID")
        target = transport.inspect_repository(destination)
        if (not isinstance(target, dict) or target.get("private") is not True
                or target.get("archived") is not False):
            return _hold("PRIVATE_TARGET_REQUIRED")
        if target.get("push") is not True or not isinstance(target.get("default_branch"), str):
            return _hold("TARGET_WRITE_PERMISSION_REQUIRED")
        if dry_run:
            return {
                "status": "DRY_RUN_READY",
                "destination_repository": destination,
                "branch": payload["branch"],
                "manifest_path": payload["manifest_path"],
                "object_path": payload["object_path"],
                "package_sha256": payload["manifest"]["package_sha256"],
                "package_bytes": payload["manifest"]["package_bytes"],
                "writes": 0,
                "product_e2e_pass": False,
            }

        branch = payload["branch"]
        if not transport.branch_exists(destination, branch):
            base_sha = transport.default_branch_sha(destination, target["default_branch"])
            transport.create_branch(destination, branch, base_sha)

        manifest_path = payload["manifest_path"]
        manifest_existing = transport.read_file(destination, branch, manifest_path)
        if manifest_existing is not None:
            if manifest_existing != payload["manifest_bytes"]:
                return _hold("IDEMPOTENCY_KEY_ALREADY_RESERVED_WITH_DIFFERENT_TUPLE_OR_BYTES")
            manifest_was_existing = True
        else:
            created = transport.create_file(
                destination, branch, manifest_path, payload["manifest_bytes"],
                "Reserve local MSIX backlog tuple (create-only)"
            )
            if created:
                manifest_was_existing = False
            else:
                manifest_existing = transport.read_file(destination, branch, manifest_path)
                if manifest_existing != payload["manifest_bytes"]:
                    return _hold("MANIFEST_CREATE_ONLY_CONFLICT")
                manifest_was_existing = True

        object_path = payload["object_path"]
        object_existing = transport.read_file(destination, branch, object_path)
        if object_existing is not None:
            if object_existing != payload["bundle_bytes"]:
                return _hold("CONTENT_ADDRESSED_OBJECT_CONFLICT")
            object_was_existing = True
        else:
            created = transport.create_file(
                destination, branch, object_path, payload["bundle_bytes"],
                "Store content-addressed local MSIX backlog object (create-only)"
            )
            if created:
                object_was_existing = False
            else:
                object_existing = transport.read_file(destination, branch, object_path)
                if object_existing != payload["bundle_bytes"]:
                    return _hold("OBJECT_CREATE_ONLY_CONFLICT")
                object_was_existing = True

        read_manifest = transport.read_file(destination, branch, manifest_path)
        read_object = transport.read_file(destination, branch, object_path)
        if read_manifest != payload["manifest_bytes"]:
            return _hold("MANIFEST_READBACK_MISMATCH")
        if not verify_bundle_archive(
            read_object or b"", payload["manifest_bytes"], payload["handoff_bytes"],
            payload["transport_receipt_bytes"], payload["package_bytes_raw"],
            payload["approved_identity_bytes"], payload["builder_receipt_bytes"]
        ):
            return _hold("OBJECT_READBACK_BYTES_MISMATCH")
        if hashlib.sha256(read_object).hexdigest() != payload["bundle_sha256"]:
            return _hold("OBJECT_READBACK_SHA256_MISMATCH")

        status = "EXISTING_VERIFIED" if manifest_was_existing and object_was_existing else "APPLIED"
        replay = ("IDENTICAL_REPLAY" if status == "EXISTING_VERIFIED"
                  else "RESUMED_OR_NEW_CREATE_ONLY_WRITE")
        manifest = payload["manifest"]
        return {
            "status": status,
            "destination_repository": destination,
            "branch": branch,
            "manifest_path": manifest_path,
            "object_path": object_path,
            "source_repository": manifest["source_repository"],
            "source_branch": manifest["source_branch"],
            "source_sha": manifest["source_sha"],
            "request_id": manifest["request_id"],
            "registration_type": manifest["registration_type"],
            "package_version": manifest["package_version"],
            "package_sha256": manifest["package_sha256"],
            "package_bytes": manifest["package_bytes"],
            "bundle_sha256": payload["bundle_sha256"],
            "replay_status": replay,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
            "local_pull_receipt": False,
            "checker_receipt": False,
            "gui_install_receipt": False,
            "product_e2e_pass": False,
            "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        }
    except BacklogTransportError as exc:
        return _hold(exc.code)
    except (OSError, ValueError, TypeError, KeyError, urllib.error.URLError):
        return _hold("PRIVATE_BACKLOG_TRANSPORT_UNAVAILABLE")


class GitHubPrivateRepoTransport:
    """GitHub Contents API adapter; refuses public, archived or non-writable repos."""

    def __init__(self, token: str):
        if not isinstance(token, str) or not token.strip():
            raise BacklogTransportError("LOCAL_GH_AUTH_REQUIRED")
        self._token = token.strip()
        self._opener = urllib.request.build_opener(_SafeCrossOriginRedirectHandler())

    def _request(self, method: str, path: str, body: dict | None = None,
                 *, accept: str = "application/vnd.github+json") -> tuple[int, bytes]:
        if not path.startswith("/repos/") or "\r" in path or "\n" in path:
            raise BacklogTransportError("GITHUB_API_PATH_INVALID")
        data = None if body is None else json.dumps(body, separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(
            API_ROOT + path,
            data=data,
            headers={
                "Authorization": "Bearer " + self._token,
                "Accept": accept,
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "windows-all-auto-private-msix-backlog",
                **({"Content-Type": "application/json"} if data is not None else {}),
            },
            method=method,
        )
        try:
            with self._opener.open(request, timeout=45) as response:
                raw = response.read(MAX_HTTP_BYTES + 1)
                if len(raw) > MAX_HTTP_BYTES:
                    raise BacklogTransportError("GITHUB_RESPONSE_TOO_LARGE")
                return response.status, raw
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 409, 422):
                return exc.code, b""
            if exc.code in (401, 403):
                raise BacklogTransportError("GITHUB_AUTH_OR_PERMISSION_HOLD") from None
            raise BacklogTransportError("GITHUB_API_REQUEST_FAILED") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise BacklogTransportError("GITHUB_API_UNAVAILABLE") from None

    def inspect_repository(self, repository: str) -> dict:
        status, raw = self._request("GET", "/repos/" + repository)
        if status != 200:
            raise BacklogTransportError("PRIVATE_TARGET_METADATA_UNAVAILABLE")
        data = _json_object(raw, "PRIVATE_TARGET_METADATA_INVALID")
        if data.get("full_name", "").casefold() != repository.casefold():
            raise BacklogTransportError("PRIVATE_TARGET_REPOSITORY_MISMATCH")
        permissions = data.get("permissions")
        return {
            "private": data.get("private") is True,
            "archived": data.get("archived") is True,
            "push": isinstance(permissions, dict) and permissions.get("push") is True,
            "pull": isinstance(permissions, dict) and permissions.get("pull") is True,
            "default_branch": data.get("default_branch"),
        }

    def branch_exists(self, repository: str, branch: str) -> bool:
        path = "/repos/" + repository + "/branches/" + urllib.parse.quote(branch, safe="")
        status, _raw = self._request("GET", path)
        if status == 404:
            return False
        if status == 200:
            return True
        raise BacklogTransportError("GITHUB_BRANCH_READ_FAILED")

    def default_branch_sha(self, repository: str, default_branch: str) -> str:
        path = "/repos/" + repository + "/branches/" + urllib.parse.quote(default_branch, safe="")
        status, raw = self._request("GET", path)
        if status != 200:
            raise BacklogTransportError("GITHUB_DEFAULT_BRANCH_READ_FAILED")
        data = _json_object(raw, "GITHUB_DEFAULT_BRANCH_METADATA_INVALID")
        sha = data.get("commit", {}).get("sha") if isinstance(data.get("commit"), dict) else None
        if not isinstance(sha, str) or not SHA40.fullmatch(sha):
            raise BacklogTransportError("GITHUB_DEFAULT_BRANCH_SHA_INVALID")
        return sha

    def create_branch(self, repository: str, branch: str, base_sha: str) -> bool:
        status, _raw = self._request(
            "POST", "/repos/" + repository + "/git/refs",
            {"ref": "refs/heads/" + branch, "sha": base_sha}
        )
        if status == 201:
            return True
        if status == 422:
            return False
        raise BacklogTransportError("GITHUB_BRANCH_CREATE_FAILED")

    def read_file(self, repository: str, branch: str, path: str) -> bytes | None:
        encoded_path = urllib.parse.quote(path, safe="/")
        query = urllib.parse.urlencode({"ref": branch})
        status, raw = self._request(
            "GET", "/repos/" + repository + "/contents/" + encoded_path + "?" + query,
            accept="application/vnd.github.raw+json"
        )
        if status == 404:
            return None
        if status != 200:
            raise BacklogTransportError("GITHUB_BACKLOG_READ_FAILED")
        return raw

    def create_file(self, repository: str, branch: str, path: str,
                    content: bytes, message: str) -> bool:
        if len(content) > MAX_BUNDLE_BYTES:
            raise BacklogTransportError("GITHUB_BACKLOG_FILE_TOO_LARGE")
        encoded_path = urllib.parse.quote(path, safe="/")
        body = {
            "message": message,
            "content": base64.b64encode(content).decode("ascii"),
            "branch": branch,
        }
        status, _raw = self._request(
            "PUT", "/repos/" + repository + "/contents/" + encoded_path, body
        )
        if status in (200, 201):
            return True
        if status in (409, 422):
            return False
        raise BacklogTransportError("GITHUB_BACKLOG_CREATE_ONLY_WRITE_FAILED")


def _local_gh_token() -> str:
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("LOCAL_GH_CLI_AUTH_REQUIRED") from None
    token = result.stdout.strip() if result.returncode == 0 else ""
    if not token or len(token) > 4096 or any(ord(char) < 33 for char in token):
        raise ValueError("LOCAL_GH_CLI_AUTH_REQUIRED")
    return token


def _write_receipt_once(path: Path, data: dict) -> None:
    candidate = Path(path)
    if candidate.is_symlink() or candidate.exists():
        raise ValueError("LOCAL_RECEIPT_EXISTS_OR_LINKED")
    if candidate.parent.is_symlink() or not candidate.parent.is_dir():
        raise ValueError("LOCAL_RECEIPT_PARENT_UNAVAILABLE")
    raw = _canonical_json(data)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(str(candidate), flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            candidate.unlink()
        except OSError:
            pass
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Create-only local real-MSIX ingress to an explicitly private GitHub backlog."
    )
    parser.add_argument("--bundle", required=True, type=Path,
                        help="Existing handoff/factory-msix-handoff directory")
    parser.add_argument("--builder-receipt", required=True, type=Path,
                        help="Exact <slug>.build-receipt.json from the local MakeAppx build directory")
    parser.add_argument("--registration-type", required=True, choices=sorted(REGISTRATION_TYPES))
    parser.add_argument("--destination-repository", default=os.environ.get(DESTINATION_ENV),
                        help="Existing private owner/repo; no default repository is selected")
    parser.add_argument("--receipt", type=Path,
                        help="New local receipt path (required with --apply)")
    parser.add_argument("--apply", action="store_true",
                        help="Create the private branch/manifest/object; default is read-only dry-run")
    args = parser.parse_args(argv)

    try:
        if not args.destination_repository:
            raise ValueError("PRIVATE_BACKLOG_DESTINATION_NOT_CONFIGURED")
        if args.apply and sys.platform != "win32":
            raise ValueError("LOCAL_WINDOWS_OPERATOR_REQUIRED")
        if args.apply and args.receipt is None:
            raise ValueError("LOCAL_RECEIPT_PATH_REQUIRED")
        if args.apply and args.receipt is not None:
            if args.receipt.is_symlink() or args.receipt.exists():
                raise ValueError("LOCAL_RECEIPT_EXISTS_OR_LINKED")
            if args.receipt.parent.is_symlink() or not args.receipt.parent.is_dir():
                raise ValueError("LOCAL_RECEIPT_PARENT_UNAVAILABLE")
        payload = prepare_local_bundle(args.bundle, args.builder_receipt, args.registration_type)
        token = _local_gh_token()
        transport = GitHubPrivateRepoTransport(token)
        result = transfer_bundle(
            payload, args.destination_repository, transport, dry_run=not args.apply
        )
        if result.get("status") in ("APPLIED", "EXISTING_VERIFIED"):
            if args.receipt is None:
                result = _hold("LOCAL_RECEIPT_PATH_REQUIRED_AFTER_REMOTE_WRITE")
            elif args.receipt.exists():
                result = _hold("LOCAL_RECEIPT_EXISTS_REQUIRES_READBACK_RECONCILIATION")
            else:
                try:
                    _write_receipt_once(args.receipt, result)
                    result["local_receipt"] = "CREATED"
                except (OSError, ValueError):
                    result = _hold("REMOTE_WRITE_WITHOUT_LOCAL_RECEIPT__READBACK_REQUIRED")
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result.get("status") in ("DRY_RUN_READY", "APPLIED", "EXISTING_VERIFIED") else 2
    except ValueError as exc:
        reason = str(exc)
        allowed = {
            "PRIVATE_BACKLOG_DESTINATION_NOT_CONFIGURED",
            "LOCAL_WINDOWS_OPERATOR_REQUIRED",
            "LOCAL_RECEIPT_PATH_REQUIRED",
            "LOCAL_RECEIPT_EXISTS_OR_LINKED",
            "LOCAL_RECEIPT_PARENT_UNAVAILABLE",
            "LOCAL_GH_CLI_AUTH_REQUIRED",
            "LOCAL_HANDOFF_BUNDLE_UNAVAILABLE",
            "LOCAL_HANDOFF_BUNDLE_CONTENT_INVALID",
            "HANDOFF_METADATA_INVALID",
            "APPROVED_IDENTITY_INVALID",
            "BUILDER_RECEIPT_INVALID",
            "REAL_MSIX_MISSING_OR_OVERSIZED",
            "PRODUCT_SLUG_INVALID",
            "SOURCE_REPOSITORY_INVALID",
            "SOURCE_REPOSITORY_NOT_APPROVED_FOR_APP_INGRESS",
            "SOURCE_SHA_BINDING_INVALID",
            "SOURCE_BRANCH_INVALID",
            "REQUEST_ID_INVALID",
            "REGISTRATION_TYPE_MISMATCH",
            "HANDOFF_NOT_REAL_MSIX",
            "AUTHORITATIVE_FOUR_PART_VERSION_REQUIRED",
            "APPROVED_IDENTITY_SOURCE_REQUEST_BINDING_INVALID",
            "APPROVED_IDENTITY_FIELDS_INVALID",
            "PARTNER_CENTER_EVIDENCE_INVALID",
            "HANDOFF_PACKAGE_OR_IDENTITY_BINDING_INVALID",
            "BUILDER_RECEIPT_SOURCE_REQUEST_VERSION_OR_SHA_MISMATCH",
            "MSIX_MANIFEST_IDENTITY_VERSION_OR_SHA_MISMATCH",
            "BACKLOG_BUNDLE_TOO_LARGE",
        }
        if reason not in allowed:
            reason = "PRIVATE_BACKLOG_PREFLIGHT_INVALID"
        print(json.dumps(_hold(reason), ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 2
    except (OSError, BacklogTransportError, subprocess.TimeoutExpired):
        print(json.dumps(_hold("PRIVATE_BACKLOG_PREFLIGHT_UNAVAILABLE"), sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
