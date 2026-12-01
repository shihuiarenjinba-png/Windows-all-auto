import hashlib
import json
from io import BytesIO
from pathlib import Path
import struct
import unittest
import zipfile
import zlib

from scripts.private_msix_ingress import ingest_private_msix_bundle


ROOT = Path(__file__).resolve().parents[1]
STAMP = "20261202_0000"
HEAD = "aef2efa646e121d17344dd5c2ad57025204c36a6"
RUN_IDS = [46660256737, 46660256791, 46660256792]
LEDGER_BLOB = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
FOCUS_SOURCE = "dd052a8bf91cb468a885f0d3109bdf86c08715b2"
FILE_SOURCE = "632d68e490cdc7ef4eaff90791c4411015c9d47d"


def git_blob_sha(raw):
    return hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
    ).hexdigest()


def png_fixture(width, height):
    data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    chunk = b"IHDR" + data
    return (
        b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + chunk +
        struct.pack(">I", zlib.crc32(chunk)) +
        struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))
    )


def make_msix(extra_member=None):
    name = "ContractFixture.FileIntegrityLedger"
    publisher = "CN=CONTRACT-TEST-ONLY"
    version = "1.2.3.4"
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "AppxManifest.xml",
            '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">'
            f'<Identity Name="{name}" Publisher="{publisher}" Version="{version}"/>'
            "</Package>",
        )
        archive.writestr(
            "AppxBlockMap.xml",
            '<BlockMap xmlns="http://schemas.microsoft.com/appx/2010/blockmap"/>',
        )
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        )
        archive.writestr("Assets/StoreLogo.png", png_fixture(300, 300))
        archive.writestr("Assets/Square150.png", png_fixture(150, 150))
        archive.writestr("Assets/Square44.png", png_fixture(44, 44))
        if extra_member is not None:
            archive.writestr("Assets/contract-extra.txt", extra_member)
    return stream.getvalue()


def make_bundle(package=None):
    package = package if package is not None else make_msix()
    source_sha = "a" * 40
    branch = "codex/test-private-msix-ingress-contract"
    slug = "file-integrity-ledger"
    request_id = "app-" + slug + "-" + source_sha[:12]
    identity = {
        "source_repository": "shihuiarenjinba-png/AI-App-Factory",
        "source_factory": "AI-App-Factory",
        "product_type": "APP",
        "source_branch": branch,
        "source_sha": source_sha,
        "verified_source_sha": source_sha,
        "expected_head_sha": source_sha,
        "request_id": request_id,
        "reviewed": True,
        "source": "partner_center",
        "operator_verified": True,
        "store_id": "TEST00000000",
        "name": "ContractFixture.FileIntegrityLedger",
        "publisher": "CN=CONTRACT-TEST-ONLY",
        "display_name": "Synthetic Contract Fixture",
        "version": "1.2.3.4",
        "package_version_gate": "PASS",
        "evidence_url": "https://partner.microsoft.com/dashboard/products/TEST00000000/identity",
    }
    identity_bytes = (json.dumps(identity, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    digest = hashlib.sha256(package).hexdigest()
    handoff = {
        "schema_version": 1,
        "source_repository": "https://github.com/shihuiarenjinba-png/AI-App-Factory",
        "source_sha": source_sha,
        "expected_head_sha": source_sha,
        "factory_head_sha": source_sha,
        "type": "app",
        "slug": slug,
        "package": "package.msix",
        "status": "QA_UNSIGNED",
        "package_sha256": digest,
        "package_bytes": len(package),
        "identity": {
            "name": identity["name"],
            "publisher": identity["publisher"],
            "version": identity["version"],
        },
        "request_id": request_id,
        "product_type": "APP",
        "source_factory": "AI-App-Factory",
        "source_branch": branch,
        "store_id": identity["store_id"],
        "display_name": identity["display_name"],
        "package_version_gate": "PASS",
        "approved_identity_file_sha": git_blob_sha(identity_bytes),
    }
    builder = {
        "status": "PASS",
        "source_sha": source_sha,
        "request_id": request_id,
        "store_id": identity["store_id"],
        "package_version": identity["version"],
        "msix_sha256": digest,
        "makeappx_invoked": True,
        "signature_status": "UNSIGNED",
        "store_submission": False,
        "publish": False,
    }
    return {
        "handoff": handoff,
        "approved_identity_bytes": identity_bytes,
        "builder_receipt": builder,
        "package_bytes": package,
        "registration_type": "MSIX_OR_PWA_APP",
    }


DESTINATION = {
    "provider": "github_actions_artifact_backlog",
    "destination_id": "fake-private-backlog",
    "visibility": "private",
    "public": False,
    "create_only": True,
    "approved": True,
}


class FakePrivateArtifactTransport:
    def __init__(self):
        self.objects = {}
        self.reservations = {}
        self.write_count = 0
        self.read_count = 0
        self.auth_failure = False
        self.readback_override = None

    def create_only(self, reservation_key, object_path, payload, metadata):
        if self.auth_failure:
            raise PermissionError("token=DO_NOT_ECHO")
        existing = self.reservations.get(reservation_key)
        if existing is not None:
            if existing["payload"] != payload or existing["metadata"] != metadata:
                return {"status": "CONFLICT", "object_path": object_path}
            return {"status": "EXISTING_VERIFIED", "object_path": existing["object_path"]}
        if object_path in self.objects:
            return {"status": "CONFLICT", "object_path": object_path}
        self.objects[object_path] = payload
        self.reservations[reservation_key] = {
            "object_path": object_path,
            "payload": payload,
            "metadata": metadata,
        }
        self.write_count += 1
        return {"status": "APPLIED", "object_path": object_path}

    def read(self, object_path):
        self.read_count += 1
        if self.readback_override is not None:
            return self.readback_override
        return self.objects.get(object_path)


class PrivateMsixIngressTests(unittest.TestCase):
    def test_create_only_and_independent_readback(self):
        bundle = make_bundle()
        transport = FakePrivateArtifactTransport()
        result = ingest_private_msix_bundle(
            bundle, DESTINATION, transport,
            observed_at_utc="2026-12-02T00:00:00Z",
        )
        self.assertEqual(result["status"], "APPLIED")
        self.assertEqual(result["write_count"], 1)
        self.assertEqual(result["readback_count"], 1)
        self.assertEqual(result["package_sha256"], result["readback_sha256"])
        self.assertIn(result["package_sha256"], result["object_path"])
        self.assertEqual(transport.write_count, 1)
        self.assertEqual(transport.read_count, 1)
        self.assertFalse(result["product_e2e_pass"])
        self.assertFalse(result["store_submission_allowed"])

    def test_identical_replay_is_existing_verified_without_second_write(self):
        bundle = make_bundle()
        transport = FakePrivateArtifactTransport()
        first = ingest_private_msix_bundle(bundle, DESTINATION, transport)
        second = ingest_private_msix_bundle(bundle, DESTINATION, transport)
        self.assertEqual(first["status"], "APPLIED")
        self.assertEqual(second["status"], "EXISTING_VERIFIED")
        self.assertEqual(second["write_count"], 0)
        self.assertEqual(transport.write_count, 1)
        self.assertEqual(transport.read_count, 2)

    def test_same_reservation_with_different_valid_bytes_is_conflict(self):
        transport = FakePrivateArtifactTransport()
        first_bundle = make_bundle()
        first = ingest_private_msix_bundle(first_bundle, DESTINATION, transport)
        changed_bundle = make_bundle(make_msix(b"different package bytes"))
        second = ingest_private_msix_bundle(changed_bundle, DESTINATION, transport)
        self.assertEqual(first["status"], "APPLIED")
        self.assertEqual(second["status"], "CONFLICT")
        self.assertEqual(transport.write_count, 1)

    def test_source_drift_fails_closed(self):
        bundle = make_bundle()
        bundle["handoff"]["expected_head_sha"] = "0" * 40
        result = ingest_private_msix_bundle(bundle, DESTINATION, FakePrivateArtifactTransport())
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "HANDOFF_SOURCE_DRIFT")

    def test_request_drift_fails_closed(self):
        bundle = make_bundle()
        identity = json.loads(bundle["approved_identity_bytes"])
        identity["request_id"] = "app-file-integrity-ledger-wrong"
        bundle["approved_identity_bytes"] = (
            json.dumps(identity, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("utf-8")
        bundle["handoff"]["approved_identity_file_sha"] = git_blob_sha(bundle["approved_identity_bytes"])
        result = ingest_private_msix_bundle(bundle, DESTINATION, FakePrivateArtifactTransport())
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "IDENTITY_SOURCE_REQUEST_BINDING_MISMATCH")

    def test_version_drift_fails_closed(self):
        bundle = make_bundle()
        identity = json.loads(bundle["approved_identity_bytes"])
        identity["version"] = "1.2.3.5"
        bundle["approved_identity_bytes"] = (
            json.dumps(identity, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("utf-8")
        bundle["handoff"]["approved_identity_file_sha"] = git_blob_sha(bundle["approved_identity_bytes"])
        result = ingest_private_msix_bundle(bundle, DESTINATION, FakePrivateArtifactTransport())
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "HANDOFF_IDENTITY_VERSION_MISMATCH")

    def test_package_byte_mutation_fails_closed(self):
        bundle = make_bundle()
        bundle["package_bytes"] += b"tampered"
        result = ingest_private_msix_bundle(bundle, DESTINATION, FakePrivateArtifactTransport())
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PACKAGE_SHA_OR_SIZE_MISMATCH")

    def test_dry_run_performs_zero_writes_and_reads(self):
        transport = FakePrivateArtifactTransport()
        result = ingest_private_msix_bundle(
            make_bundle(), DESTINATION, transport, dry_run=True
        )
        self.assertEqual(result["status"], "DRY_RUN_NO_WRITE")
        self.assertEqual(result["write_count"], 0)
        self.assertEqual(result["readback_count"], 0)
        self.assertEqual(transport.write_count, 0)
        self.assertEqual(transport.read_count, 0)

    def test_public_destination_is_rejected_before_transport(self):
        destination = dict(DESTINATION, visibility="public", public=True)
        transport = FakePrivateArtifactTransport()
        result = ingest_private_msix_bundle(make_bundle(), destination, transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PRIVATE_CREATE_ONLY_DESTINATION_REQUIRED")
        self.assertEqual(transport.write_count, 0)

    def test_unapproved_destination_is_rejected(self):
        destination = dict(DESTINATION, approved=False)
        result = ingest_private_msix_bundle(
            make_bundle(), destination, FakePrivateArtifactTransport()
        )
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PRIVATE_DESTINATION_APPROVAL_REQUIRED")

    def test_auth_failure_is_sanitized(self):
        transport = FakePrivateArtifactTransport()
        transport.auth_failure = True
        result = ingest_private_msix_bundle(make_bundle(), DESTINATION, transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PRIVATE_INGRESS_AUTH_OR_TRANSPORT_UNAVAILABLE")
        self.assertNotIn("DO_NOT_ECHO", repr(result))
        self.assertNotIn("token", repr(result).casefold())

    def test_readback_digest_mismatch_is_hold(self):
        transport = FakePrivateArtifactTransport()
        transport.readback_override = b"not-the-uploaded-package"
        result = ingest_private_msix_bundle(make_bundle(), DESTINATION, transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PRIVATE_INGRESS_READBACK_MISMATCH")
        self.assertFalse(result["product_e2e_pass"])


    def test_destination_id_path_traversal_is_rejected(self):
        destination = dict(DESTINATION, destination_id="../../public")
        transport = FakePrivateArtifactTransport()
        result = ingest_private_msix_bundle(make_bundle(), destination, transport)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PRIVATE_DESTINATION_ID_INVALID")
        self.assertEqual(transport.write_count, 0)

    def test_registration_type_mismatch_fails_closed(self):
        bundle = make_bundle()
        bundle["registration_type"] = "GAME_MSIXVC"
        result = ingest_private_msix_bundle(bundle, DESTINATION, FakePrivateArtifactTransport())
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "REGISTRATION_TYPE_MISMATCH")

    def test_missing_transport_adapter_is_hold(self):
        result = ingest_private_msix_bundle(make_bundle(), DESTINATION, None)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], "PRIVATE_TRANSPORT_ADAPTER_NOT_CONFIGURED")


class CurrentExecutionReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ops = ROOT / "ops"
        cls.overlay = json.loads(
            (ops / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ops / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_preserved(self):
        raw = (ROOT / "ops/active_e2e_handoff.json").read_bytes()
        normalized = raw.replace(b"\r\n", b"\n")
        self.assertEqual(git_blob_sha(normalized), LEDGER_BLOB)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_parent_blob_sha"], LEDGER_BLOB)
        self.assertFalse(self.overlay["canonical_ledger_mutation_performed"])
        self.assertFalse(self.queue["canonical_ledger_mutation_performed"])

    def test_exact_pr165_head_and_ci_are_reconciled(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["current_branch_head_sha"], HEAD)
        self.assertEqual(pr["branch_compare_status"], "identical")
        self.assertEqual((pr["ahead_by"], pr["behind_by"], pr["changed_files_count"]), (584, 0, 183))
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], RUN_IDS)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertFalse(pr["real_msix"])
        proof = self.overlay["current_head_ci_confirmation"]
        self.assertEqual(proof["head_sha"], HEAD)
        self.assertTrue(proof["exact_head_checkout"])
        self.assertEqual(proof["run_ids"], RUN_IDS)
        self.assertTrue(all(item["conclusion"] == "success" for item in proof["runs"]))

    def test_focus_and_file_source_pointers_are_current(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_pr"], 163)
        self.assertEqual(focus["current_source_sha"], FOCUS_SOURCE)
        self.assertEqual(focus["current_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(focus["package_version"])
        self.assertFalse(focus["real_msix"])
        file_item = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file_item["current_source_pr"], 160)
        self.assertEqual(file_item["current_source_sha"], FILE_SOURCE)
        self.assertEqual(file_item["current_request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertEqual(file_item["source_freeze_status"], "FROZEN_BY_OWNER_00_ON_PR160")
        self.assertEqual(file_item["identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_item["package_version"])
        self.assertFalse(file_item["real_msix"])
        self.assertEqual(file_item["qa_successor_pr"], 164)
        self.assertEqual(file_item["qa_successor_scope"], "QA_ONLY_NOT_PACKAGE_SOURCE")

    def test_private_ingress_is_contract_only_and_all_downstream_gates_stay_hold(self):
        ingress = self.overlay["transport_contract"]
        self.assertTrue(ingress["private_ingress_contract_implemented"])
        self.assertTrue(ingress["fake_transport_only"])
        self.assertFalse(ingress["production_adapter_implemented"])
        self.assertFalse(ingress["local_to_github_artifact_upload_implemented"])
        self.assertFalse(ingress["approved_private_artifact_ingress_destination_identified"])
        self.assertFalse(ingress["real_product_msix_received"])
        self.assertFalse(ingress["github_backlog_receipt"])
        self.assertFalse(ingress["local_pull_receipt_observed"])
        self.assertFalse(ingress["local_checker_receipt_observed"])
        self.assertFalse(ingress["local_gui_install_receipt_observed"])
        self.assertFalse(self.overlay["product_e2e_pass"])
        self.assertFalse(self.overlay["store_submission_allowed"])
        self.assertFalse(self.overlay["certification_allowed"])
        self.assertFalse(self.overlay["publish_allowed"])
        self.assertEqual(self.queue["store_upload_test"]["eligible_fresh_unsold_products"], 0)
        self.assertEqual(self.queue["store_upload_test"]["hold"], 2)
        self.assertFalse(self.queue["store_upload_test"]["live_attempt_started"])


if __name__ == "__main__":
    unittest.main()
