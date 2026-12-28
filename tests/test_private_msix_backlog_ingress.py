"""Offline fail-closed tests for the private local-MSIX backlog ingress."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts.private_msix_backlog_ingress import (
    BacklogTransportError,
    prepare_local_bundle,
    transfer_bundle,
    _git_blob_sha1,
    extract_bundle_archive,
)

SOURCE_SHA = "a" * 40
PACKAGE_NAME = "OkinawaDesktopTools.FocusSessionDesk"
PUBLISHER = "CN=TEST_PUBLISHER"
VERSION = "1.0.0.0"
STORE_ID = "9PTESTING"
EXE_BYTES = bytes.fromhex("4D5A9000") + b"synthetic-builder-fixture-not-a-runnable-product"
SLUG = "focus-session-desk"
REQUEST_ID = "app-" + SLUG + "-" + SOURCE_SHA[:12]
REGISTRATION_TYPE = "MSIX_OR_PWA_APP"


def make_msix(extra: bytes = b"") -> bytes:
    manifest = (
        '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">'
        '<Identity Name="' + PACKAGE_NAME + '" Publisher="' + PUBLISHER
        + '" Version="' + VERSION + '"/>'
        '<Applications><Application Id="App" Executable="main.exe" '
        'EntryPoint="Windows.FullTrustApplication"/></Applications></Package>'
    ).encode("utf-8")
    blockmap = b'<BlockMap xmlns="http://schemas.microsoft.com/appx/2010/blockmap"/>'
    content_types = b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
    import io
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("AppxManifest.xml", manifest)
        archive.writestr("AppxBlockMap.xml", blockmap)
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("main.exe", EXE_BYTES)
        if extra:
            archive.writestr("payload.bin", extra)
    return output.getvalue()


def make_fixture(root: Path, package_extra: bytes = b"") -> tuple[Path, Path, bytes]:
    bundle = root / "handoff" / "factory-msix-handoff"
    bundle.mkdir(parents=True)
    package = make_msix(package_extra)
    package_sha = hashlib.sha256(package).hexdigest()
    identity = {
        "reviewed": True,
        "source": "partner_center",
        "operator_verified": True,
        "source_factory": "AI-App-Factory",
        "source_repository": "shihuiarenjinba-png/AI-App-Factory",
        "source_branch": "codex/focus-session-desk",
        "source_sha": SOURCE_SHA,
        "verified_source_sha": SOURCE_SHA,
        "expected_head_sha": SOURCE_SHA,
        "request_id": REQUEST_ID,
        "product_type": "APP",
        "store_id": STORE_ID,
        "display_name": "Focus Session Desk",
        "name": PACKAGE_NAME,
        "publisher": PUBLISHER,
        "version": VERSION,
        "package_version_gate": "PASS",
        "verified_by": "Windows operator",
        "evidence_url": "https://partner.microsoft.com/en-us/dashboard/products/" + STORE_ID + "/identity",
    }
    identity_raw = (json.dumps(identity, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    handoff = {
        "schema_version": 1,
        "source_repository": "https://github.com/shihuiarenjinba-png/AI-App-Factory",
        "source_sha": SOURCE_SHA,
        "expected_head_sha": SOURCE_SHA,
        "factory_head_sha": SOURCE_SHA,
        "type": "app",
        "slug": SLUG,
        "package": "package.msix",
        "status": "QA_UNSIGNED",
        "package_sha256": package_sha,
        "package_bytes": len(package),
        "identity": {"name": PACKAGE_NAME, "publisher": PUBLISHER, "version": VERSION},
        "request_id": REQUEST_ID,
        "product_type": "APP",
        "source_factory": "AI-App-Factory",
        "source_branch": "codex/focus-session-desk",
        "store_id": STORE_ID,
        "display_name": "Focus Session Desk",
        "prebuilt_exe_sha256": hashlib.sha256(EXE_BYTES).hexdigest(),
        "package_version_gate": "PASS",
        "approved_identity_file_sha": _git_blob_sha1(identity_raw),
    }
    builder = {
        "status": "PASS",
        "source_sha": SOURCE_SHA,
        "request_id": REQUEST_ID,
        "store_id": STORE_ID,
        "package_version": VERSION,
        "msix_sha256": package_sha,
        "makeappx_invoked": True,
        "signature_status": "UNSIGNED",
        "store_submission": False,
        "publish": False,
    }
    (bundle / "handoff.json").write_text(
        json.dumps(handoff, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )
    (bundle / "approved-identity.json").write_bytes(identity_raw)
    (bundle / "package.msix").write_bytes(package)
    builder_path = root / (SLUG + ".build-receipt.json")
    builder_path.write_text(
        json.dumps(builder, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )
    return bundle, builder_path, package


class FakePrivateTransport:
    def __init__(self, *, private=True, push=True, fail_auth=False, corrupt_readback=False):
        self.private = private
        self.push = push
        self.fail_auth = fail_auth
        self.corrupt_readback = corrupt_readback
        self.branches = {}
        self.file_writes = 0
        self.branch_writes = 0

    def inspect_repository(self, repository):
        if self.fail_auth:
            raise BacklogTransportError("GITHUB_AUTH_OR_PERMISSION_HOLD")
        return {
            "private": self.private,
            "archived": False,
            "push": self.push,
            "default_branch": "main",
        }

    def branch_exists(self, repository, branch):
        return branch in self.branches

    def default_branch_sha(self, repository, default_branch):
        return "c" * 40

    def create_branch(self, repository, branch, base_sha):
        if branch in self.branches:
            return False
        self.branches[branch] = {}
        self.branch_writes += 1
        return True

    def read_file(self, repository, branch, path):
        raw = self.branches.get(branch, {}).get(path)
        if raw is not None and self.corrupt_readback and path.endswith(".zip"):
            return raw[:-1] + bytes([raw[-1] ^ 1])
        return raw

    def create_file(self, repository, branch, path, content, message):
        files = self.branches.setdefault(branch, {})
        if path in files:
            return False
        files[path] = bytes(content)
        self.file_writes += 1
        return True


class PrivateMsixBacklogIngressTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bundle, self.builder, self.package = make_fixture(self.root)
        self.payload = prepare_local_bundle(self.bundle, self.builder, REGISTRATION_TYPE)

    def test_apply_and_identical_replay_are_create_only(self):
        transport = FakePrivateTransport()
        first = transfer_bundle(self.payload, "owner/private-backlog", transport)
        self.assertEqual(first["status"], "APPLIED")
        self.assertFalse(first["product_e2e_pass"])
        self.assertFalse(first["store_submission_allowed"])
        self.assertFalse(first["certification_allowed"])
        self.assertFalse(first["publish_allowed"])
        self.assertEqual(transport.file_writes, 2)

        second = transfer_bundle(self.payload, "owner/private-backlog", transport)
        self.assertEqual(second["status"], "EXISTING_VERIFIED")
        self.assertEqual(second["replay_status"], "IDENTICAL_REPLAY")
        self.assertEqual(transport.file_writes, 2)
        self.assertEqual(first["package_sha256"], hashlib.sha256(self.package).hexdigest())

    def test_same_tuple_different_package_bytes_conflicts_without_overwrite(self):
        transport = FakePrivateTransport()
        first = transfer_bundle(self.payload, "owner/private-backlog", transport)
        self.assertEqual(first["status"], "APPLIED")
        other_root = self.root / "other"
        other_root.mkdir()
        other_bundle, other_builder, _other_package = make_fixture(other_root, b"changed package payload")
        other_payload = prepare_local_bundle(other_bundle, other_builder, REGISTRATION_TYPE)
        self.assertEqual(other_payload["manifest"]["idempotency_key"], self.payload["manifest"]["idempotency_key"])
        self.assertNotEqual(other_payload["manifest"]["package_sha256"], self.payload["manifest"]["package_sha256"])

        result = transfer_bundle(other_payload, "owner/private-backlog", transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "IDEMPOTENCY_KEY_ALREADY_RESERVED_WITH_DIFFERENT_TUPLE_OR_BYTES")
        self.assertEqual(transport.file_writes, 2)

    def test_source_request_and_version_drift_are_rejected_before_transport(self):
        cases = (
            ("source", {"source_sha": "d" * 40}, "SOURCE_SHA_BINDING_INVALID"),
            ("request", {"request_id": "app-wrong-request"}, "APPROVED_IDENTITY_SOURCE_REQUEST_BINDING_INVALID"),
            ("version", {"package_version": "9.9.9.9"}, "BUILDER_RECEIPT_SOURCE_REQUEST_VERSION_OR_SHA_MISMATCH"),
        )
        for name, changes, expected in cases:
            with self.subTest(name=name):
                root = self.root / name
                root.mkdir()
                bundle, builder_path, _package = make_fixture(root)
                if name == "source":
                    handoff_path = bundle / "handoff.json"
                    handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
                    handoff.update(changes)
                    handoff_path.write_text(json.dumps(handoff), encoding="utf-8")
                elif name == "request":
                    handoff_path = bundle / "handoff.json"
                    handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
                    handoff.update(changes)
                    handoff_path.write_text(json.dumps(handoff), encoding="utf-8")
                else:
                    builder = json.loads(builder_path.read_text(encoding="utf-8"))
                    builder.update(changes)
                    builder_path.write_text(json.dumps(builder), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected):
                    prepare_local_bundle(bundle, builder_path, REGISTRATION_TYPE)

    def test_missing_authoritative_version_is_rejected(self):
        identity_path = self.bundle / "approved-identity.json"
        identity = json.loads(identity_path.read_text(encoding="utf-8"))
        identity["version"] = None
        identity_path.write_text(json.dumps(identity), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "AUTHORITATIVE_FOUR_PART_VERSION_REQUIRED"):
            prepare_local_bundle(self.bundle, self.builder, REGISTRATION_TYPE)

    def test_dry_run_performs_zero_remote_writes(self):
        transport = FakePrivateTransport()
        result = transfer_bundle(self.payload, "owner/private-backlog", transport, dry_run=True)
        self.assertEqual(result["status"], "DRY_RUN_READY")
        self.assertEqual(result["writes"], 0)
        self.assertEqual(transport.file_writes, 0)
        self.assertEqual(transport.branch_writes, 0)

    def test_public_or_archived_target_is_rejected_before_writes(self):
        public = FakePrivateTransport(private=False)
        result = transfer_bundle(self.payload, "owner/public-repo", public)
        self.assertEqual(result["reason"], "PRIVATE_TARGET_REQUIRED")
        self.assertEqual(public.file_writes, 0)
        self.assertEqual(public.branch_writes, 0)

    def test_missing_push_permission_is_rejected_before_writes(self):
        read_only = FakePrivateTransport(push=False)
        result = transfer_bundle(self.payload, "owner/private-backlog", read_only)
        self.assertEqual(result["reason"], "TARGET_WRITE_PERMISSION_REQUIRED")
        self.assertEqual(read_only.file_writes, 0)
        self.assertEqual(read_only.branch_writes, 0)

    def test_auth_error_is_sanitized_and_never_writes(self):
        transport = FakePrivateTransport(fail_auth=True)
        result = transfer_bundle(self.payload, "owner/private-backlog", transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "GITHUB_AUTH_OR_PERMISSION_HOLD")
        self.assertNotIn("token", json.dumps(result).lower())
        self.assertEqual(transport.file_writes, 0)

    def test_readback_byte_mutation_fails_closed(self):
        transport = FakePrivateTransport(corrupt_readback=True)
        result = transfer_bundle(self.payload, "owner/private-backlog", transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertIn(result["reason"], ("OBJECT_READBACK_BYTES_MISMATCH", "OBJECT_READBACK_SHA256_MISMATCH"))
        self.assertEqual(transport.file_writes, 2)

    def test_unsupported_registration_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "REGISTRATION_TYPE_UNSUPPORTED"):
            prepare_local_bundle(self.bundle, self.builder, "GDK_MSIXVC")

    def test_git_blob_sha_uses_nul_delimiter(self):
        raw = b"x"
        expected = hashlib.sha1(b"blob 1\0x").hexdigest()
        self.assertEqual(_git_blob_sha1(raw), expected)


    def test_private_backlog_archive_rejects_compressed_members_before_read(self):
        output = io.BytesIO()
        names = (
            "manifest.json", "handoff.json", "transport_receipt.json",
            "package.msix", "approved-identity.json", "builder_receipt.json",
        )
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                archive.writestr(name, b"{}" if name != "package.msix" else b"x")
        with self.assertRaisesRegex(ValueError, "PRIVATE_BACKLOG_ARCHIVE_COMPRESSION_UNSUPPORTED"):
            extract_bundle_archive(output.getvalue())

    def test_private_backlog_archive_rejects_oversized_metadata_before_crc_read(self):
        output = io.BytesIO()
        values = {
            "manifest.json": b"x" * (64 * 1024 + 1),
            "handoff.json": b"{}",
            "transport_receipt.json": b"{}",
            "package.msix": b"x",
            "approved-identity.json": b"{}",
            "builder_receipt.json": b"{}",
        }
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
            for name, raw in values.items():
                archive.writestr(name, raw)
        with self.assertRaisesRegex(ValueError, "PRIVATE_BACKLOG_METADATA_OVERSIZED"):
            extract_bundle_archive(output.getvalue())


if __name__ == "__main__":
    unittest.main()
