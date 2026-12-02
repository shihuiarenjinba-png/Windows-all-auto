"""Offline private backlog readback -> local custody -> existing checker integration."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts.private_msix_backlog_ingress import (
    prepare_local_bundle,
    transfer_bundle,
)
from scripts.private_msix_backlog_pull import pull_private_backlog
from all_auto.handoff_bridge import validate_bundle
from scripts.local_checker_queue import check_local_queue

SOURCE_SHA = "a" * 40
PACKAGE_NAME = "OkinawaDesktopTools.FocusSessionDesk"
PUBLISHER = "CN=TEST_PUBLISHER"
VERSION = "1.0.0.0"
STORE_ID = "9PTESTING"
SLUG = "focus-session-desk"
REQUEST_ID = "app-" + SLUG + "-" + SOURCE_SHA[:12]
REGISTRATION_TYPE = "MSIX_OR_PWA_APP"
EXE_BYTES = bytes.fromhex("4D5A9000") + b"synthetic-builder-fixture-not-a-runnable-product"


def make_msix() -> bytes:
    manifest = (
        '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">'
        '<Identity Name="' + PACKAGE_NAME + '" Publisher="' + PUBLISHER
        + '" Version="' + VERSION + '"/>'
        '<Applications><Application Id="App" Executable="main.exe" '
        'EntryPoint="Windows.FullTrustApplication"/></Applications></Package>'
    ).encode("utf-8")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("AppxManifest.xml", manifest)
        archive.writestr("AppxBlockMap.xml", b'<BlockMap xmlns="http://schemas.microsoft.com/appx/2010/blockmap"/>')
        archive.writestr("[Content_Types].xml", b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        archive.writestr("main.exe", EXE_BYTES)
    return output.getvalue()


def make_fixture(root: Path):
    bundle = root / "handoff" / "factory-msix-handoff"
    bundle.mkdir(parents=True)
    package = make_msix()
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
        "approved_identity_file_sha": _git_blob(identity_raw),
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
    (bundle / "handoff.json").write_text(json.dumps(handoff, sort_keys=True), encoding="utf-8")
    (bundle / "approved-identity.json").write_bytes(identity_raw)
    (bundle / "package.msix").write_bytes(package)
    builder_path = root / "focus-session-desk.build-receipt.json"
    builder_path.write_text(json.dumps(builder, sort_keys=True), encoding="utf-8")
    return bundle, builder_path, package


def _git_blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


class FakePrivateTransport:
    def __init__(self, *, private=True, pull=True):
        self.private = private
        self.pull = pull
        self.branches = {}
        self.mutate_second_object_read = False
        self.object_reads = 0

    def inspect_repository(self, repository):
        return {"private": self.private, "archived": False, "push": True,
                "pull": self.pull, "default_branch": "main"}

    def branch_exists(self, repository, branch):
        return branch in self.branches

    def default_branch_sha(self, repository, default_branch):
        return "c" * 40

    def create_branch(self, repository, branch, base_sha):
        self.branches.setdefault(branch, {})
        return True

    def read_file(self, repository, branch, path):
        raw = self.branches.get(branch, {}).get(path)
        if raw is not None and path.endswith(".zip"):
            self.object_reads += 1
            if self.mutate_second_object_read and self.object_reads == 2:
                return raw[:-1] + bytes([raw[-1] ^ 1])
        return raw

    def create_file(self, repository, branch, path, content, message):
        files = self.branches.setdefault(branch, {})
        if path in files:
            return False
        files[path] = bytes(content)
        return True


class PrivateBacklogPullIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        bundle, builder, self.package = make_fixture(self.root)
        self.payload = prepare_local_bundle(bundle, builder, REGISTRATION_TYPE)
        self.transport = FakePrivateTransport()
        uploaded = transfer_bundle(self.payload, "owner/private-backlog", self.transport)
        self.assertEqual(uploaded["status"], "APPLIED")
        self.branch = self.payload["branch"]
        self.manifest_path = self.payload["manifest_path"]
        self.object_path = self.payload["object_path"]
        self.inbox = self.root / "inbox"

    def test_private_backlog_readback_stages_exact_msix_and_checker_accepts_custody(self):
        result = pull_private_backlog(
            "owner/private-backlog", self.branch, self.manifest_path,
            self.inbox, self.transport, object_path=self.object_path
        )
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(result["local_pull_status"], "VERIFIED")
        self.assertFalse(result["e2e_pass"])
        staged = self.inbox / "APP" / (SLUG + "-" + hashlib.sha256(self.package).hexdigest()[:12])
        self.assertEqual((staged / "package.msix").read_bytes(), self.package)
        receipt = self.inbox / ".artifact-custody" / ("backlog-" + self.payload["manifest"]["idempotency_key"] + ".json")
        saved = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertEqual(saved["custody_source"], "PRIVATE_GITHUB_BACKLOG")
        self.assertEqual(saved["status"], "CUSTODY_VERIFIED_ONLY")
        self.assertFalse(saved["e2e_pass"])
        self.assertEqual(saved["packages"][0]["local_sha256"], hashlib.sha256(self.package).hexdigest())

        checker = self.root / "checker"
        checker.mkdir()
        (checker / "run.py").write_text(
            "import argparse, json\n"
            "p=argparse.ArgumentParser()\n"
            "p.add_argument('--cli', action='store_true')\n"
            "p.add_argument('--type')\n"
            "p.add_argument('--msix')\n"
            "p.add_argument('--report')\n"
            "a=p.parse_args()\n"
            "open(a.report,'w',encoding='utf-8').write(json.dumps({'verdict':'NEEDS_REVIEW'}))\n"
            "raise SystemExit(1)\n",
            encoding="utf-8"
        )
        checked = check_local_queue(self.inbox, checker, self.root / "reports")
        self.assertEqual(checked["status"], "HOLD")
        self.assertFalse(checked["e2e_pass"])
        self.assertEqual(checked["checked"], 1)
        checker_receipt = checked["results"][0]
        self.assertEqual(checker_receipt["checker_verdict"], "NEEDS_REVIEW")
        self.assertEqual(checker_receipt["local_artifact_ids"], [])
        self.assertEqual(
            checker_receipt["local_private_backlog_refs"],
            ["owner/private-backlog#" + self.branch + ":" + self.object_path]
        )
        self.assertFalse(checker_receipt["submitted_to_store"])

    def test_identical_local_pull_replay_is_create_only(self):
        first = pull_private_backlog(
            "owner/private-backlog", self.branch, self.manifest_path,
            self.inbox, self.transport, object_path=self.object_path
        )
        second = pull_private_backlog(
            "owner/private-backlog", self.branch, self.manifest_path,
            self.inbox, self.transport, object_path=self.object_path
        )
        self.assertEqual(first["status"], "APPLIED")
        self.assertEqual(second["status"], "EXISTING_VERIFIED")
        self.assertEqual(second["local_receipt"], "EXISTING_VERIFIED")

    def test_public_or_non_readable_private_target_is_rejected_before_local_write(self):
        for transport in (FakePrivateTransport(private=False), FakePrivateTransport(pull=False)):
            result = pull_private_backlog(
                "owner/private-backlog", self.branch, self.manifest_path,
                self.inbox, transport, object_path=self.object_path
            )
            self.assertEqual(result["status"], "HOLD")
            self.assertFalse(self.inbox.exists())

    def test_mutated_independent_object_readback_holds_before_local_staging(self):
        self.transport.object_reads = 0
        self.transport.mutate_second_object_read = True
        result = pull_private_backlog(
            "owner/private-backlog", self.branch, self.manifest_path,
            self.inbox, self.transport, object_path=self.object_path
        )
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "BACKLOG_OBJECT_READBACK_CHANGED")
        self.assertFalse(self.inbox.exists())

    def test_private_custody_cannot_claim_signature_checker_or_gui(self):
        result = pull_private_backlog(
            "owner/private-backlog", self.branch, self.manifest_path,
            self.inbox, self.transport, object_path=self.object_path
        )
        self.assertEqual(result["status"], "APPLIED")
        staged = self.inbox / "APP" / (SLUG + "-" + hashlib.sha256(self.package).hexdigest()[:12])
        receipt = staged / "private-backlog-custody.json"
        data = json.loads(receipt.read_text(encoding="utf-8"))
        data["gui"] = "VERIFIED"
        receipt.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "independent private GitHub backlog custody receipt invalid"):
            validate_bundle(staged, SOURCE_SHA)

    def test_manifest_path_and_object_path_are_not_caller_selectable(self):
        result = pull_private_backlog(
            "owner/private-backlog", self.branch, self.manifest_path,
            self.inbox, self.transport, object_path="backlog/other/objects/" + "0" * 64 + ".zip"
        )
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "BACKLOG_MANIFEST_PATH_OR_IDEMPOTENCY_MISMATCH")
        self.assertFalse(self.inbox.exists())


if __name__ == "__main__":
    unittest.main()
