from __future__ import annotations

import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

from uploader.receipts import ReceiptJournal, new_execution_receipt
from uploader.run import main


class FakePort:
    def __init__(self):
        self.preflight_calls = 0
        self.readonly_reconcile_calls = 0
        self.save_calls = 0
        self.upload_calls = 0

    def preflight_target(self, job, *, recovery_required=False):
        self.preflight_calls += 1
        assert recovery_required is True
        return {"status": "READY_EXACT_DRAFT_TAB", "read_only": True}

    def reconcile_saved_package_current_view(self, job, previous_receipt):
        self.readonly_reconcile_calls += 1
        assert previous_receipt["result"] == "SAVED_AND_RECONCILED"
        return {"status": "DUPLICATE_CONFIRMED", "partner_center_confirmed": True,
                "partner_center_confirmation": "UI_PACKAGE_ROW_AND_VALIDATION_SHA_UNOBSERVABLE",
                "product_id": job.product_id, "submission_id": job.submission_id,
                "package_file_name": job.file_name, "sha256": job.sha256,
                "save_skipped": True, "file_reselected_or_uploaded": False,
                "page_reloaded": False, "navigation_performed": False}

    def resume_uploaded_package_save_and_reconcile(self, *_args):
        self.save_calls += 1
        return {"status": "SAVED_AND_RECONCILED"}


class FakeConnection:
    def __init__(self, port): self.port = port
    def __enter__(self): return self.port
    def __exit__(self, *_args): return None


class SaveOnlyRunTests(unittest.TestCase):
    def _package(self, path: Path) -> str:
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("AppxManifest.xml", '''<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"><Identity Name="Example.Product" Publisher="CN=Example" Version="1.0.0.0" ProcessorArchitecture="x64" /><Dependencies><TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.0.0" MaxVersionTested="10.0.22621.0" /></Dependencies></Package>''')
            archive.writestr("payload.bin", b"fixture")
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_prior_success_runs_current_view_reconcile_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); package = root / "candidate.msix"; digest = self._package(package)
            config = {"schema_version": 1, "product_name": "Example Product", "product_id": "9ABCDEF12345",
                      "submission_id": "1152921505700000001", "repository": "owner/repo", "ref": "a" * 40,
                      "path": package.name, "version": "1.0.0.0", "destination": "microsoft_partner_center_existing_draft",
                      "identity_name": "Example.Product", "publisher": "CN=Example", "architecture": "x64",
                      "expected_sha256": digest, "upload_approved": False,
                      "certification_submission_authorized": False, "publish_authorized": False,
                      "expected_existing_package_names": [], "expected_replaced_package_names": []}
            config_path = root / "job.json"; config_path.write_text(json.dumps(config), encoding="utf-8")
            workdir = root / "state"; journal = ReceiptJournal(workdir / "durable-ledger" / "receipts")
            journal.append(new_execution_receipt(
                product_id=config["product_id"], submission_id=config["submission_id"],
                package_file_name=package.name, sha256=digest, result="SAVED_AND_RECONCILED",
                partner_center_confirmation="UI_PACKAGE_ROW_AND_VALIDATION_SHA_UNOBSERVABLE"))
            port = FakePort()
            stdout = io.StringIO()
            with patch("uploader.run.package_save_only_hold_reason", return_value="SHOULD_NOT_BLOCK_READ_ONLY_RECONCILE"), \
                    patch("uploader.run.PartnerCenterCDPConnection", return_value=FakeConnection(port)), \
                    patch("all_auto.cdp_discovery.resolve_local_edge_cdp", return_value=SimpleNamespace(endpoint="http://127.0.0.1:9223")), \
                    patch("sys.argv", ["uploader.run", "--config", str(config_path), "--package", str(package),
                                        "--workdir", str(workdir), "--execute", "--resume-save"]), \
                    contextlib.redirect_stdout(stdout):
                code = main()
            result = json.loads(stdout.getvalue().strip())
            self.assertEqual(code, 0)
            self.assertEqual(result["status"], "DUPLICATE_CONFIRMED")
            self.assertTrue(result["save_skipped"])
            self.assertEqual(port.preflight_calls, 1)
            self.assertEqual(port.readonly_reconcile_calls, 1)
            self.assertEqual(port.save_calls, 0)
            self.assertEqual(port.upload_calls, 0)


if __name__ == "__main__":
    unittest.main()
