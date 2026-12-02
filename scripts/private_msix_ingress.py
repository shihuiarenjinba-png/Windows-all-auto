"""Fail-closed private MSIX ingress contract.

This module defines the boundary for a future approved private backlog adapter.
It intentionally contains no GitHub API client, credential handling, public
Release path, or production transport. The deterministic fake transport lives
only in the test suite.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha1, sha256
from io import BytesIO
import json
import re
import struct
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
import zipfile
import zlib

FACTORY_REPOSITORY = "shihuiarenjinba-png/AI-App-Factory"
FACTORY_URL = "https://github.com/" + FACTORY_REPOSITORY
MAX_IDENTITY_BYTES = 64 * 1024
MAX_PACKAGE_BYTES = 300 * 1024 * 1024
SLUG = re.compile(r"^[a-z][a-z0-9-]{3,39}$")
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")
BRANCH = re.compile(r"^codex/[A-Za-z0-9._/-]{1,120}$")
VERSION = re.compile(r"^\d{1,5}\.\d{1,5}\.\d{1,5}\.\d{1,5}$")
PACKAGE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{2,49}$")
STORE_ID = re.compile(r"^[A-Za-z0-9]{8,32}$")
REGISTRATION_TYPE = "MSIX_OR_PWA_APP"
PNG_SIZES = {
    "storelogo.png": (300, 300),
    "square150.png": (150, 150),
    "square44.png": (44, 44),
}


class ContractError(ValueError):
    """A safe, non-sensitive contract rejection."""


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise ContractError(reason)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("APPROVED_IDENTITY_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _git_blob_sha(raw: bytes) -> str:
    return sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
    ).hexdigest()


def _canonical_json_sha(value: dict) -> str:
    raw = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return sha256(raw).hexdigest()


def _parse_identity(raw: bytes) -> dict:
    _require(isinstance(raw, bytes), "APPROVED_IDENTITY_BYTES_REQUIRED")
    _require(0 < len(raw) <= MAX_IDENTITY_BYTES, "APPROVED_IDENTITY_SIZE_INVALID")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError, ContractError):
        raise ContractError("APPROVED_IDENTITY_JSON_INVALID") from None
    _require(isinstance(value, dict), "APPROVED_IDENTITY_ROOT_INVALID")
    return value


def _validate_msix(package: bytes, identity: dict) -> None:
    _require(isinstance(package, bytes), "PACKAGE_BYTES_REQUIRED")
    _require(0 < len(package) <= MAX_PACKAGE_BYTES, "PACKAGE_SIZE_INVALID")
    try:
        with zipfile.ZipFile(BytesIO(package)) as archive:
            members = archive.infolist()
            _require(1 <= len(members) <= 2000, "MSIX_ENTRY_COUNT_INVALID")
            normalized = [item.filename.replace("\\", "/").casefold() for item in members]
            _require(len(normalized) == len(set(normalized)), "MSIX_DUPLICATE_MEMBER")
            _require(archive.testzip() is None, "MSIX_ARCHIVE_CRC_INVALID")
            for item in members:
                name = item.filename.replace("\\", "/")
                _require(
                    not name.startswith("/") and ".." not in name.split("/") and
                    item.file_size <= MAX_PACKAGE_BYTES,
                    "MSIX_UNSAFE_MEMBER",
                )

            required_roots = {
                "appxmanifest.xml": "Package",
                "appxblockmap.xml": "BlockMap",
                "[content_types].xml": "Types",
            }
            documents = {}
            for expected_name, expected_root in required_roots.items():
                matches = [
                    item for item in members
                    if item.filename.replace("\\", "/").casefold() == expected_name
                ]
                _require(len(matches) == 1, "MSIX_REQUIRED_METADATA_MISSING")
                _require(0 < matches[0].file_size <= 2 * 1024 * 1024, "MSIX_METADATA_SIZE_INVALID")
                document = archive.read(matches[0])
                root = ET.fromstring(document)
                _require(root.tag.rsplit("}", 1)[-1] == expected_root, "MSIX_METADATA_ROOT_INVALID")
                documents[expected_name] = root

            manifest = documents["appxmanifest.xml"]
            identities = [
                node for node in manifest.iter()
                if node.tag.rsplit("}", 1)[-1] == "Identity"
            ]
            _require(len(identities) == 1, "MSIX_IDENTITY_CARDINALITY_INVALID")
            node = identities[0]
            _require(
                node.attrib.get("Name") == identity.get("name") and
                node.attrib.get("Publisher") == identity.get("publisher") and
                node.attrib.get("Version") == identity.get("version"),
                "MSIX_IDENTITY_VERSION_MISMATCH",
            )

            for asset_name, expected_size in PNG_SIZES.items():
                matches = [
                    item for item in members
                    if item.filename.replace("\\", "/").rsplit("/", 1)[-1].casefold() == asset_name
                ]
                _require(len(matches) == 1, "MSIX_STORE_ASSET_MISSING_OR_DUPLICATE")
                raw = archive.read(matches[0])
                _require(
                    len(raw) >= 33 and raw[:8] == b"\x89PNG\r\n\x1a\n" and
                    raw[12:16] == b"IHDR",
                    "MSIX_STORE_ASSET_INVALID_PNG",
                )
                _require(
                    struct.unpack(">II", raw[16:24]) == expected_size,
                    "MSIX_STORE_ASSET_DIMENSIONS_MISMATCH",
                )
                _require(
                    zlib.crc32(raw[12:29]) == struct.unpack(">I", raw[29:33])[0],
                    "MSIX_STORE_ASSET_INVALID_PNG",
                )
    except ContractError:
        raise
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, KeyError, ET.ParseError):
        raise ContractError("MSIX_ARCHIVE_INVALID") from None


def _validate_bundle(bundle: dict) -> tuple[dict, bytes, str, str, str]:
    _require(isinstance(bundle, dict), "BUNDLE_OBJECT_REQUIRED")
    handoff = bundle.get("handoff")
    builder = bundle.get("builder_receipt")
    _require(isinstance(handoff, dict), "HANDOFF_METADATA_REQUIRED")
    _require(isinstance(builder, dict), "BUILDER_RECEIPT_REQUIRED")
    identity_bytes = bundle.get("approved_identity_bytes")
    identity = _parse_identity(identity_bytes)
    package = bundle.get("package_bytes")
    _require(isinstance(package, bytes), "PACKAGE_BYTES_REQUIRED")
    _require(0 < len(package) <= MAX_PACKAGE_BYTES, "PACKAGE_SIZE_INVALID")

    slug = handoff.get("slug")
    source_sha = handoff.get("source_sha")
    source_branch = handoff.get("source_branch")
    request_id = handoff.get("request_id")
    registration_type = bundle.get("registration_type")
    version = identity.get("version")
    store_id = identity.get("store_id")
    name = identity.get("name")
    publisher = identity.get("publisher")

    _require(isinstance(slug, str) and SLUG.fullmatch(slug), "PRODUCT_SLUG_INVALID")
    _require(isinstance(source_sha, str) and SHA40.fullmatch(source_sha), "SOURCE_SHA_INVALID")
    _require(
        isinstance(source_branch, str) and BRANCH.fullmatch(source_branch) and
        ".." not in source_branch and "//" not in source_branch,
        "SOURCE_BRANCH_INVALID",
    )
    expected_request = "app-" + slug + "-" + source_sha[:12]
    _require(request_id == expected_request, "REQUEST_SOURCE_BINDING_MISMATCH")
    _require(registration_type == REGISTRATION_TYPE, "REGISTRATION_TYPE_MISMATCH")
    _require(handoff.get("source_repository") == FACTORY_URL, "SOURCE_REPOSITORY_MISMATCH")
    _require(
        handoff.get("expected_head_sha") == source_sha and
        handoff.get("factory_head_sha") == source_sha and
        handoff.get("source_branch") == source_branch and
        handoff.get("package_version_gate") == identity.get("package_version_gate"),
        "HANDOFF_SOURCE_DRIFT",
    )
    _require(
        handoff.get("type") == "app" and handoff.get("product_type") == "APP" and
        handoff.get("source_factory") == "AI-App-Factory" and
        handoff.get("status") == "QA_UNSIGNED",
        "HANDOFF_PRODUCT_OR_STATUS_INVALID",
    )
    _require(handoff.get("package") == "package.msix", "HANDOFF_PACKAGE_NAME_INVALID")
    _require(
        identity.get("source_repository") == FACTORY_REPOSITORY and
        identity.get("source_factory") == "AI-App-Factory" and
        identity.get("product_type") == "APP" and
        identity.get("source_branch") == source_branch and
        identity.get("source_sha") == source_sha and
        identity.get("verified_source_sha") == source_sha and
        identity.get("expected_head_sha") == source_sha and
        identity.get("request_id") == request_id,
        "IDENTITY_SOURCE_REQUEST_BINDING_MISMATCH",
    )
    _require(
        identity.get("reviewed") is True and
        identity.get("source") == "partner_center" and
        identity.get("operator_verified") is True,
        "IDENTITY_APPROVAL_NOT_VERIFIED",
    )
    _require(
        isinstance(store_id, str) and STORE_ID.fullmatch(store_id) and
        isinstance(name, str) and PACKAGE_NAME.fullmatch(name) and
        isinstance(publisher, str) and publisher.startswith("CN=") and len(publisher) <= 512 and
        all(ord(char) >= 32 and ord(char) != 127 for char in publisher) and
        isinstance(identity.get("display_name"), str) and 1 <= len(identity["display_name"]) <= 100,
        "IDENTITY_PACKAGE_FIELDS_INVALID",
    )
    _require(
        isinstance(version, str) and VERSION.fullmatch(version) and
        all(int(part) <= 65535 for part in version.split(".")),
        "AUTHORITATIVE_FOUR_PART_VERSION_REQUIRED",
    )
    _require(
        identity.get("package_version_gate") in {"PASS", "APPROVED", "VERIFIED"},
        "AUTHORITATIVE_VERSION_GATE_NOT_APPROVED",
    )
    evidence = identity.get("evidence_url")
    parsed = urlparse(evidence) if isinstance(evidence, str) else None
    try:
        evidence_port = parsed.port if parsed is not None else None
    except ValueError:
        evidence_port = -1
    _require(
        parsed is not None and parsed.scheme == "https" and
        parsed.hostname in {"partner.microsoft.com", "partnercenter.microsoft.com"} and
        evidence_port in {None, 443} and not parsed.username and not parsed.password and
        not parsed.query and not parsed.fragment and
        parsed.path.rstrip("/").casefold().endswith(
            ("/dashboard/products/" + store_id + "/identity").casefold()
        ),
        "PARTNER_CENTER_IDENTITY_EVIDENCE_INVALID",
    )

    identity_blob_sha = _git_blob_sha(identity_bytes)
    _require(
        handoff.get("approved_identity_file_sha") == identity_blob_sha,
        "APPROVED_IDENTITY_BLOB_SHA_MISMATCH",
    )
    _require(
        handoff.get("identity") == {
            "name": name, "publisher": publisher, "version": version
        } and handoff.get("store_id") == store_id and
        handoff.get("display_name") == identity.get("display_name"),
        "HANDOFF_IDENTITY_VERSION_MISMATCH",
    )
    digest = sha256(package).hexdigest()
    _require(
        handoff.get("package_sha256") == digest and
        handoff.get("package_bytes") == len(package) and
        builder.get("msix_sha256") == digest,
        "PACKAGE_SHA_OR_SIZE_MISMATCH",
    )
    _require(
        builder.get("status") == "PASS" and
        builder.get("source_sha") == source_sha and
        builder.get("request_id") == request_id and
        builder.get("store_id") == store_id and
        builder.get("package_version") == version and
        builder.get("makeappx_invoked") is True and
        builder.get("signature_status") == "UNSIGNED" and
        builder.get("store_submission") is False and
        builder.get("publish") is False,
        "BUILDER_RECEIPT_BINDING_OR_SCOPE_MISMATCH",
    )
    _validate_msix(package, identity)

    metadata = {
        "product_slug": slug,
        "source_repository": FACTORY_REPOSITORY,
        "source_branch": source_branch,
        "source_sha": source_sha,
        "request_id": request_id,
        "registration_type": registration_type,
        "package_version": version,
        "package_bytes": len(package),
        "package_sha256": digest,
        "builder_receipt_sha256": _canonical_json_sha(builder),
    }
    reservation_key = f"{slug}/{request_id}/{source_sha}"
    object_path = f"private-msix-backlog/{slug}/{request_id}/{source_sha}/{digest}.msix"
    return metadata, package, reservation_key, object_path, digest


def _validate_destination(destination: dict) -> dict:
    _require(isinstance(destination, dict), "PRIVATE_DESTINATION_REQUIRED")
    _require(
        destination.get("provider") == "github_actions_artifact_backlog" and
        destination.get("visibility") == "private" and
        destination.get("public") is False and
        destination.get("create_only") is True,
        "PRIVATE_CREATE_ONLY_DESTINATION_REQUIRED",
    )
    _require(destination.get("approved") is True, "PRIVATE_DESTINATION_APPROVAL_REQUIRED")
    destination_id = destination.get("destination_id")
    _require(
        isinstance(destination_id, str) and
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{2,79}", destination_id) is not None and
        ".." not in destination_id,
        "PRIVATE_DESTINATION_ID_INVALID",
    )
    forbidden = ("token", "secret", "password", "authorization", "credential")
    _require(
        not any(any(term in str(key).casefold() for term in forbidden) for key in destination),
        "CREDENTIAL_FIELDS_FORBIDDEN",
    )
    return {
        "provider": "github_actions_artifact_backlog",
        "destination_id": destination_id,
        "visibility": "private",
        "create_only": True,
    }


def _hold(reason: str, **extra) -> dict:
    return {
        "schema_version": 1,
        "status": "HOLD",
        "reason": reason,
        "write_count": 0,
        "readback_count": 0,
        "product_e2e_pass": False,
        "store_submission_allowed": False,
        "certification_allowed": False,
        "publish_allowed": False,
        **extra,
    }


def ingest_private_msix_bundle(
    bundle: dict,
    destination: dict,
    transport=None,
    *,
    dry_run: bool = False,
    observed_at_utc: str | None = None,
) -> dict:
    """Validate and hand a real MSIX to an approved private create-only adapter.

    The adapter must atomically reserve the product/request/source tuple and
    create the content-addressed object. A separate read() call must return the
    exact bytes. No production adapter is provided in this repository change.
    """
    try:
        metadata, package, reservation_key, object_path, digest = _validate_bundle(bundle)
        safe_destination = _validate_destination(destination)
        metadata["destination_id"] = safe_destination["destination_id"]
        timestamp = observed_at_utc or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        _require(isinstance(timestamp, str) and timestamp.endswith("Z") and len(timestamp) <= 40,
                 "OBSERVATION_TIMESTAMP_INVALID")
        try:
            parsed_timestamp = datetime.fromisoformat(timestamp[:-1] + "+00:00")
        except ValueError:
            raise ContractError("OBSERVATION_TIMESTAMP_INVALID") from None
        _require(parsed_timestamp.tzinfo is not None, "OBSERVATION_TIMESTAMP_INVALID")
    except ContractError as exc:
        return _hold(str(exc))

    if dry_run:
        return {
            "schema_version": 1,
            "status": "DRY_RUN_NO_WRITE",
            "destination": safe_destination,
            "reservation_key": reservation_key,
            "object_path": object_path,
            **metadata,
            "observed_at_utc": timestamp,
            "write_count": 0,
            "readback_count": 0,
            "private_backlog_receipt_status": "NOT_CREATED",
            "product_e2e_pass": False,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
        }

    if transport is None or not callable(getattr(transport, "create_only", None)) or not callable(getattr(transport, "read", None)):
        return _hold("PRIVATE_TRANSPORT_ADAPTER_NOT_CONFIGURED")

    try:
        result = transport.create_only(reservation_key, object_path, package, metadata)
        if not isinstance(result, dict):
            return _hold("PRIVATE_TRANSPORT_RESULT_INVALID")
        replay_status = result.get("status")
        if replay_status == "CONFLICT":
            return _hold(
                "IDEMPOTENCY_KEY_BOUND_TO_DIFFERENT_TUPLE_OR_BYTES",
                status="CONFLICT",
                reservation_key=reservation_key,
                object_path=object_path,
            )
        if replay_status not in {"APPLIED", "EXISTING_VERIFIED"} or result.get("object_path") != object_path:
            return _hold("PRIVATE_TRANSPORT_CREATE_ONLY_NOT_VERIFIED")
        readback = transport.read(object_path)
        if not isinstance(readback, bytes) or sha256(readback).hexdigest() != digest or readback != package:
            return _hold(
                "PRIVATE_INGRESS_READBACK_MISMATCH",
                write_count=1 if replay_status == "APPLIED" else 0,
                reservation_key=reservation_key,
                object_path=object_path,
            )
    except Exception:
        # Never echo provider exceptions: they can contain credential material.
        return _hold("PRIVATE_INGRESS_AUTH_OR_TRANSPORT_UNAVAILABLE")

    return {
        "schema_version": 1,
        "status": replay_status,
        "destination": safe_destination,
        "reservation_key": reservation_key,
        "object_path": object_path,
        **metadata,
        "observed_at_utc": timestamp,
        "readback_sha256": digest,
        "write_count": 1 if replay_status == "APPLIED" else 0,
        "readback_count": 1,
        "private_backlog_receipt_status": "READBACK_VERIFIED",
        "local_pull_status": "NOT_STARTED",
        "local_checker_status": "NOT_STARTED",
        "gui_install_status": "NOT_STARTED",
        "product_e2e_pass": False,
        "store_submission_allowed": False,
        "certification_allowed": False,
        "publish_allowed": False,
    }
