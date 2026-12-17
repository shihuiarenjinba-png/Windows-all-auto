import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from all_auto import local_app_identity_intake as intake


class LocalAppIdentityIntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.tools_root = self.base / "AI-App-Factory-tools"
        self.product_root = self.base / "AI-App-Factory-product"

        (self.tools_root / "tools").mkdir(parents=True)
        (self.tools_root / "tools" / "build_windows_msix.py").write_text(
            "# pinned build CLI fixture\n", encoding="utf-8"
        )
        (self.tools_root / "tools" / "msix_handoff.py").write_text(
            "# pinned handoff CLI fixture\n", encoding="utf-8"
        )
        self.git(self.tools_root, "init")
        self.git(self.tools_root, "checkout", "-b", "codex/pinned-tools")
        self.git(self.tools_root, "config", "user.email", "fixture@example.invalid")
        self.git(self.tools_root, "config", "user.name", "Fixture")
        self.git(self.tools_root, "add", ".")
        self.git(self.tools_root, "commit", "-m", "pinned tools fixture")
        self.git(self.tools_root, "remote", "add", "origin",
                 "https://github.com/shihuiarenjinba-png/AI-App-Factory.git")
        self.build_blob = self.git(self.tools_root, "rev-parse", "HEAD:tools/build_windows_msix.py")
        self.handoff_blob = self.git(self.tools_root, "rev-parse", "HEAD:tools/msix_handoff.py")

        product = self.product_root / "products" / "demo-product"
        product.mkdir(parents=True)
        (product / "manifest.json").write_text(json.dumps({
            "kind": "app", "slug": "demo-product", "entry": "main.py"
        }), encoding="utf-8")
        (product / "main.py").write_text("print('fixture')\n", encoding="utf-8")
        self.git(self.product_root, "init")
        self.git(self.product_root, "checkout", "-b", "codex/fixture-branch")
        self.git(self.product_root, "config", "user.email", "fixture@example.invalid")
        self.git(self.product_root, "config", "user.name", "Fixture")
        self.git(self.product_root, "add", ".")
        self.git(self.product_root, "commit", "-m", "fixture product source")
        self.git(self.product_root, "remote", "add", "origin",
                 "https://github.com/shihuiarenjinba-png/AI-App-Factory.git")
        self.source_sha = self.git(self.product_root, "rev-parse", "HEAD")
        self.branch = self.git(self.product_root, "branch", "--show-current")

        operator = self.base / "operator"
        operator.mkdir()
        self.identity_path = operator / "approved-identity.json"
        self.identity = {
            "reviewed": True,
            "source": "partner_center",
            "operator_verified": True,
            "source_sha": self.source_sha,
            "verified_source_sha": self.source_sha,
            "expected_head_sha": self.source_sha,
            "source_branch": self.branch,
            "request_id": "app-demo-product-" + self.source_sha[:12],
            "product_type": "APP",
            "source_factory": "AI-App-Factory",
            "source_repository": intake.FACTORY_REPOSITORY,
            "store_id": "9PTESTING",
            "display_name": "Demo Product",
            "name": "OkinawaDesktopTools.DemoProduct",
            "publisher": "CN=Fixture Publisher",
            "version": "1.2.3.4",
            "package_version_gate": "APPROVED",
            "verified_by": "Local Operator",
            "evidence_url": "https://partner.microsoft.com/en-us/dashboard/products/9PTESTING/identity",
        }
        self.identity_bytes = json.dumps(
            self.identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        self.identity_path.write_bytes(self.identity_bytes)
        self.output = self.base / "handoff-output"
        self.calls = []
        self.mutate_identity_after_build = False
        self.bad_identity_bundle = False
        self.fail_build = False

    def git(self, root, *args):
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, encoding="utf-8", check=True, timeout=20
        )
        return result.stdout.strip()

    def _arg(self, argv, name):
        return Path(argv[argv.index(name) + 1])

    def _package_bytes(self):
        import io
        buffer = io.BytesIO()
        xml = (
            b'<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">'
            b'<Identity Name="OkinawaDesktopTools.DemoProduct" Publisher="CN=Fixture Publisher" Version="1.2.3.4"/>'
            b'<Applications><Application Id="App" Executable="main.exe"/></Applications></Package>'
        )
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("AppxManifest.xml", xml)
            archive.writestr("AppxBlockMap.xml", b"<BlockMap/>")
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr("main.exe", b"fixture executable")
        return buffer.getvalue()

    def fake_factory_command(self, argv, *, cwd, timeout):
        self.calls.append((list(argv), Path(cwd)))
        script = Path(argv[1]).name
        self.assertEqual(Path(cwd).resolve(strict=True), self.tools_root.resolve(strict=True))
        if script == "build_windows_msix.py":
            if self.fail_build:
                raise ValueError("APP_FACTORY_CLI_FAILED")
            self.assertEqual(self._arg(argv, "--root").resolve(strict=True), self.product_root.resolve(strict=True))
            out = self._arg(argv, "--output")
            slug = argv[argv.index("--slug") + 1]
            out.mkdir(parents=True, exist_ok=True)
            package_bytes = self._package_bytes()
            (out / (slug + ".msix")).write_bytes(package_bytes)
            receipt = {
                "status": "PASS",
                "source_sha": self.source_sha,
                "request_id": self.identity["request_id"],
                "store_id": self.identity["store_id"],
                "package_version": self.identity["version"],
                "msix_sha256": hashlib.sha256(package_bytes).hexdigest(),
                "makeappx_invoked": True,
                "signature_status": "UNSIGNED",
                "store_submission": False,
                "publish": False,
            }
            (out / (slug + ".build-receipt.json")).write_text(
                json.dumps(receipt), encoding="utf-8"
            )
            if self.mutate_identity_after_build:
                changed = dict(self.identity, version="9.9.9.9")
                self.identity_path.write_text(json.dumps(changed), encoding="utf-8")
            return

        if script != "msix_handoff.py":
            raise AssertionError("unexpected Factory CLI")
        self.assertEqual(self._arg(argv, "--repository-root").resolve(strict=True), self.product_root.resolve(strict=True))
        slug = argv[argv.index("--slug") + 1]
        package_path = self._arg(argv, "--msix")
        identity_path = self._arg(argv, "--approved-identity-file")
        output = self._arg(argv, "--output")
        identity_bytes = identity_path.read_bytes()
        identity = json.loads(identity_bytes.decode("utf-8"))
        details = intake.inspect_msix(package_path)
        bundle = output / "factory-msix-handoff"
        bundle.mkdir(parents=True)
        (bundle / "package.msix").write_bytes(package_path.read_bytes())
        bundled_identity = identity_bytes
        if self.bad_identity_bundle:
            bundled_identity += b" "
        (bundle / "approved-identity.json").write_bytes(bundled_identity)
        handoff = {
            "schema_version": 1,
            "source_repository": intake.FACTORY_SOURCE_URL,
            "source_sha": self.source_sha,
            "expected_head_sha": self.source_sha,
            "factory_head_sha": self.source_sha,
            "type": "app",
            "slug": slug,
            "package": "package.msix",
            "status": "QA_UNSIGNED",
            "package_sha256": details["sha256"],
            "package_bytes": details["bytes"],
            "identity": {
                "name": details["name"],
                "publisher": details["publisher"],
                "version": details["version"],
            },
            "request_id": identity["request_id"],
            "product_type": "APP",
            "source_factory": "AI-App-Factory",
            "source_branch": self.branch,
            "store_id": identity["store_id"],
            "display_name": identity["display_name"],
            "prebuilt_exe_sha256": details["executable_sha256"],
            "package_version_gate": identity["package_version_gate"],
            "approved_identity_file_sha": intake._git_blob_sha(identity_bytes),
        }
        if self.bad_identity_bundle:
            handoff["approved_identity_file_sha"] = "0" * 40
        (bundle / "handoff.json").write_text(
            json.dumps(handoff, sort_keys=True), encoding="utf-8"
        )

    def run_intake(self):
        with patch.object(intake.sys, "platform", "win32"), \
             patch.object(intake, "BUILD_SCRIPT_BLOB_SHA", self.build_blob), \
             patch.object(intake, "HANDOFF_SCRIPT_BLOB_SHA", self.handoff_blob), \
             patch.object(intake, "_run_factory_command", side_effect=self.fake_factory_command):
            return intake.prepare_local_app_identity_handoff(
                self.tools_root, self.product_root, "demo-product",
                self.identity_path, self.output
            )

    def test_local_handoff_uses_same_external_bytes_without_github_credentials(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": "", "GH_TOKEN": "", "FACTORY_READ_TOKEN": ""}):
            self.assertTrue(os.environ.get("PATH"))
            self.assertFalse(any(os.environ.get(name) for name in ("GITHUB_TOKEN", "GH_TOKEN", "FACTORY_READ_TOKEN")))
            result = self.run_intake()
        self.assertEqual(result["status"], "LOCAL_APP_HANDOFF_READY_PENDING_GITHUB_CUSTODY")
        self.assertEqual(len(self.calls), 2)
        passed_paths = [
            str(self._arg(call, "--approved-identity-file"))
            for call, _cwd in self.calls
        ]
        self.assertEqual(passed_paths, [str(self.identity_path), str(self.identity_path)])
        self.assertTrue(all(cwd.resolve(strict=True) == self.tools_root.resolve(strict=True) for _call, cwd in self.calls))
        self.assertEqual(self._arg(self.calls[0][0], "--root").resolve(strict=True), self.product_root.resolve(strict=True))
        self.assertEqual(self._arg(self.calls[1][0], "--repository-root").resolve(strict=True), self.product_root.resolve(strict=True))
        bundle = Path(result["bundle_path"])
        self.assertEqual(
            {path.name for path in bundle.iterdir()},
            {"handoff.json", "package.msix", "approved-identity.json"},
        )
        self.assertEqual((bundle / "approved-identity.json").read_bytes(), self.identity_bytes)
        handoff = json.loads((bundle / "handoff.json").read_text(encoding="utf-8"))
        self.assertEqual(
            handoff["approved_identity_file_sha"], intake._git_blob_sha(self.identity_bytes)
        )
        receipt = json.loads(Path(result["receipt_path"]).read_text(encoding="utf-8"))
        self.assertFalse(receipt["github_backlog_receipt"])
        self.assertFalse(receipt["local_checker_receipt"])
        self.assertFalse(receipt["product_e2e_pass"])
        self.assertFalse(receipt["store_submission_allowed"])
        self.assertFalse(receipt["certification_allowed"])
        self.assertFalse(receipt["publish_allowed"])
        serialized_receipt = json.dumps(receipt)
        for raw_value in ("CN=Fixture Publisher", "OkinawaDesktopTools.DemoProduct",
                          "1.2.3.4", "9PTESTING"):
            self.assertNotIn(raw_value, serialized_receipt)
        self.assertEqual(
            self.git(self.product_root, "status", "--porcelain", "--", "products/demo-product"), ""
        )

    def test_stale_source_binding_fails_before_factory_cli(self):
        self.identity["source_sha"] = "0" * 40
        self.identity_path.write_text(json.dumps(self.identity), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SOURCE_OR_REQUEST_BINDING"):
            self.run_intake()
        self.assertEqual(self.calls, [])
        self.assertFalse(self.output.exists())

    def test_missing_or_non_four_part_version_fails_closed(self):
        self.identity["version"] = "1.2.3"
        self.identity_path.write_text(json.dumps(self.identity), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "FOUR_PART_VERSION_REQUIRED"):
            self.run_intake()
        self.assertEqual(self.calls, [])

    def test_missing_operator_verification_fails_closed(self):
        self.identity["operator_verified"] = False
        self.identity_path.write_text(json.dumps(self.identity), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "OPERATOR_APPROVAL_MISSING"):
            self.run_intake()
        self.assertEqual(self.calls, [])

    def test_identity_inside_product_worktree_is_rejected(self):
        inside = self.product_root / "products" / "demo-product" / "approved-identity.json"
        inside.write_bytes(self.identity_bytes)
        with self.assertRaisesRegex(ValueError, "OUTSIDE_FACTORY_WORKTREES"):
            self.run_intake_with_path(inside)
        self.assertEqual(self.calls, [])

    def test_identity_inside_tools_worktree_is_rejected(self):
        inside = self.tools_root / "approved-identity.json"
        inside.write_bytes(self.identity_bytes)
        with self.assertRaisesRegex(ValueError, "OUTSIDE_FACTORY_WORKTREES"):
            self.run_intake_with_path(inside)
        self.assertEqual(self.calls, [])

    def test_duplicate_json_keys_are_rejected(self):
        self.identity_path.write_bytes(b'{"source_sha":"a","source_sha":"b"}')
        with self.assertRaisesRegex(ValueError, "JSON_INVALID"):
            self.run_intake()
        self.assertEqual(self.calls, [])

    @unittest.skipIf(os.name == "nt", "symlink creation may require Windows privilege")
    def test_symlinked_identity_path_is_rejected(self):
        link = self.base / "operator" / "identity-link.json"
        link.symlink_to(self.identity_path)
        with self.assertRaisesRegex(ValueError, "PATH_LINK_REJECTED"):
            self.run_intake_with_path(link)
        self.assertEqual(self.calls, [])

    def run_intake_with_path(self, path):
        with patch.object(intake.sys, "platform", "win32"), \
             patch.object(intake, "BUILD_SCRIPT_BLOB_SHA", self.build_blob), \
             patch.object(intake, "HANDOFF_SCRIPT_BLOB_SHA", self.handoff_blob), \
             patch.object(intake, "_run_factory_command", side_effect=self.fake_factory_command):
            return intake.prepare_local_app_identity_handoff(
                self.tools_root, self.product_root, "demo-product", path, self.output
            )

    def test_identity_file_mutation_during_build_is_rejected(self):
        self.mutate_identity_after_build = True
        with self.assertRaisesRegex(ValueError, "BYTES_CHANGED"):
            self.run_intake()
        self.assertFalse(self.output.exists())

    def test_bundle_identity_bytes_and_sha_must_match_exact_input(self):
        self.bad_identity_bundle = True
        with self.assertRaisesRegex(ValueError, "IDENTITY_BYTES_MISMATCH"):
            self.run_intake()
        self.assertFalse(self.output.exists())

    def test_factory_tool_hashes_are_pinned(self):
        with patch.object(intake.sys, "platform", "win32"), \
             patch.object(intake, "BUILD_SCRIPT_BLOB_SHA", "0" * 40):
            with self.assertRaisesRegex(ValueError, "BUILD_CLI_PIN_MISMATCH"):
                intake.prepare_local_app_identity_handoff(
                    self.tools_root, self.product_root, "demo-product",
                    self.identity_path, self.output
                )
        self.assertFalse(self.output.exists())

    def test_output_cannot_be_inside_product_worktree(self):
        inside = self.product_root / "products" / "demo-product" / "out"
        with patch.object(intake.sys, "platform", "win32"), \
             patch.object(intake, "BUILD_SCRIPT_BLOB_SHA", self.build_blob), \
             patch.object(intake, "HANDOFF_SCRIPT_BLOB_SHA", self.handoff_blob):
            with self.assertRaisesRegex(ValueError, "OUTPUT_MUST_BE_OUTSIDE_FACTORY_WORKTREES"):
                intake.prepare_local_app_identity_handoff(
                    self.tools_root, self.product_root, "demo-product",
                    self.identity_path, inside
                )
        self.assertFalse(inside.exists())

    def test_pfn_and_package_sid_must_be_paired_and_well_formed_when_supplied(self):
        self.identity["package_family_name"] = "OkinawaDesktopTools.DemoProduct_abcdefghijklm"
        self.identity_path.write_text(json.dumps(self.identity), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "PFN_AND_PACKAGE_SID_MUST_BE_PAIRED"):
            self.run_intake()
        self.assertEqual(self.calls, [])

    def test_factory_failure_does_not_leave_partial_output(self):
        self.fail_build = True
        with self.assertRaisesRegex(ValueError, "FACTORY_CLI_FAILED"):
            self.run_intake()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
