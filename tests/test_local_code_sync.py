"""Regression tests for exact-source local code sync and fail-closed receipts."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import local_code_sync as sync


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "ops" / "local_code_sync_manifest_20261130.json"


class FakeGit:
    def __init__(self):
        self.by_url = {
            "https://github.com/" + item["repository"] + ".git": item
            for item in sync.EXPECTED_PRODUCTS
        }
        self.by_slug = {item["slug"]: item for item in sync.EXPECTED_PRODUCTS}
        self.origins = {}
        self.fetch_heads = {}
        self.checked_out = {}
        self.remote_reads = {}
        self.remote_drift = None
        self.drift_on_second_read = None
        self.fetch_override = {}
        self.dirty_slug = None
        self.calls = []

    def __call__(self, cwd, *args):
        self.calls.append((cwd, args))
        if args[0] == "ls-remote":
            item = self.by_url[args[2]]
            slug = item["slug"]
            count = self.remote_reads.get(slug, 0) + 1
            self.remote_reads[slug] = count
            sha = item["source_sha"]
            if self.remote_drift == slug:
                sha = "f" * 40
            if self.drift_on_second_read == slug and count >= 2:
                sha = "e" * 40
            return sha + "\t" + args[3]

        if args[0] == "init":
            repo_dir = Path(args[-1])
            repo_dir.mkdir(parents=True, exist_ok=True)
            (repo_dir / ".git").mkdir(exist_ok=True)
            return ""

        if args[:2] == ("remote", "add"):
            self.origins[str(cwd)] = args[-1]
            return ""

        if args[:2] == ("remote", "get-url"):
            return self.origins.get(str(cwd), "")

        if args[0] == "status":
            if cwd.name == self.dirty_slug:
                return " M protected.txt"
            return ""

        if args[0] == "fetch":
            slug = cwd.name
            self.fetch_heads[str(cwd)] = self.fetch_override.get(
                slug, self.by_slug[slug]["source_sha"]
            )
            return ""

        if args[:2] == ("rev-parse", "FETCH_HEAD"):
            return self.fetch_heads[str(cwd)]

        if args[0] == "checkout":
            self.checked_out[str(cwd)] = args[-1]
            return ""

        if args[:2] == ("rev-parse", "HEAD"):
            return self.checked_out.get(
                str(cwd), self.by_slug[cwd.name]["source_sha"]
            )

        if args[:2] == ("rev-parse", "--show-toplevel"):
            return str(cwd)

        raise AssertionError("Unexpected git command: " + repr(args))


class LocalCodeSyncTests(unittest.TestCase):
    def _manifest_copy(self, directory: Path) -> Path:
        target = directory / "manifest.json"
        target.write_bytes(MANIFEST.read_bytes())
        return target

    def test_manifest_pins_only_the_permitted_app_product_and_safety_policy(self):
        data, raw = sync._load_manifest(MANIFEST)
        self.assertEqual(len(data["products"]), 1)
        self.assertEqual(data["products"], list(sync.EXPECTED_PRODUCTS))
        self.assertEqual(data["safety"], sync.EXPECTED_SAFETY)
        self.assertFalse(data["safety"]["protected_repo_read"])
        self.assertTrue(raw)

    def test_manifest_rejects_any_second_product(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._manifest_copy(Path(tmp))
            data = json.loads(path.read_text(encoding="utf-8"))
            data["products"].append(dict(data["products"][0]))
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(sync.SyncError, "EXACTLY_ONE_ALLOWED_PRODUCT_REQUIRED"):
                sync._load_manifest(path)

    def test_manifest_excludes_protected_gdk_and_godot_repositories(self):
        data, _ = sync._load_manifest(MANIFEST)
        repositories = {item["repository"] for item in data["products"]}
        self.assertEqual(repositories, {"shihuiarenjinba-png/AI-App-Factory"})
        self.assertNotIn("shihuiarenjinba-png/AI-Game-Factory", repositories)
        self.assertNotIn("shihuiarenjinba-png/3d-game-factory", repositories)

    def test_manifest_rejects_identity_or_package_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._manifest_copy(Path(tmp))
            data = json.loads(path.read_text(encoding="utf-8"))
            data["products"][0]["approved_identity"] = "must-not-exist"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(sync.SyncError, "PRODUCT_SOURCE_PIN_MISMATCH"):
                sync._load_manifest(path)

    def test_exactly_one_allowed_source_sha_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            with patch.object(sync, "_git", fake):
                result = sync.run_sync(MANIFEST, Path(tmp) / "workspace", run_id="source-run-0001")
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["source_sync_pass"])
            self.assertFalse(result["local_code_sync_pass"])
            self.assertEqual(result["source_sha_count"], 1)
            self.assertEqual(result["source_shas"], [item["source_sha"] for item in sync.EXPECTED_PRODUCTS])
            receipt = json.loads(Path(result["main_receipt"]).read_text(encoding="utf-8"))
            self.assertEqual(len(receipt["products"]), 1)
            for item in receipt["products"]:
                self.assertEqual(item["remote_branch_sha"], item["fetched_sha"])
                self.assertEqual(item["fetched_sha"], item["measured_source_sha"])
                self.assertTrue(item["worktree_clean"])
            self.assertFalse(receipt["protected_repo_read"])
            self.assertFalse(receipt["local_code_sync_pass"])
            self.assertFalse(receipt["product_e2e_pass"])
            self.assertFalse(receipt["e2e_pass"])

    def test_replay_reuses_immutable_main_receipt_without_rewriting_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            root = Path(tmp) / "workspace"
            with patch.object(sync, "_git", fake):
                first = sync.run_sync(MANIFEST, root, run_id="source-run-0001")
                first_bytes = Path(first["main_receipt"]).read_bytes()
                second = sync.run_sync(MANIFEST, root, run_id="source-run-0002")
            self.assertFalse(first["idempotent_reuse"])
            self.assertTrue(second["idempotent_reuse"])
            self.assertEqual(Path(second["main_receipt"]).read_bytes(), first_bytes)
            second_run = json.loads(Path(second["run_receipt"]).read_text(encoding="utf-8"))
            self.assertTrue(second_run["idempotent_reuse"])
            self.assertEqual(second_run["source_sha_count"], 1)
            self.assertFalse(second_run["protected_repo_read"])
            self.assertFalse(second_run["local_code_sync_pass"])

    def test_cloud_runner_never_claims_local_code_sync_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            with patch.object(sync, "_git", fake):
                result = sync.run_sync(
                    MANIFEST, Path(tmp) / "workspace",
                    run_id="cloud-run-0001", force_cloud=True
                )
            receipt = json.loads(Path(result["main_receipt"]).read_text(encoding="utf-8"))
            self.assertEqual(receipt["execution_environment"], "GITHUB_ACTIONS")
            self.assertFalse(receipt["protected_repo_read"])
            self.assertFalse(result["protected_repo_read"])
            self.assertFalse(receipt["local_code_sync_pass"])
            self.assertFalse(result["local_code_sync_pass"])

    def test_remote_branch_drift_holds_before_fetch_or_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            fake.remote_drift = "offline-notes-canary"
            root = Path(tmp) / "workspace"
            with patch.object(sync, "_git", fake):
                with self.assertRaisesRegex(sync.SyncError, "REMOTE_BRANCH_DRIFT:offline-notes-canary"):
                    sync.run_sync(MANIFEST, root, run_id="drift-run-0001")
            self.assertFalse((root / ".local-code-sync" / "receipt.json").exists())
            mutating_git_ops = {"init", "fetch", "checkout"}
            self.assertFalse(
                any(args and args[0] in mutating_git_ops for _, args in fake.calls),
                "all remote refs must be preflighted before any product worktree mutation",
            )

    def test_remote_branch_moving_during_fetch_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            fake.drift_on_second_read = "offline-notes-canary"
            with patch.object(sync, "_git", fake):
                with self.assertRaisesRegex(sync.SyncError, "REMOTE_BRANCH_MOVED_DURING_SYNC:offline-notes-canary"):
                    sync.run_sync(MANIFEST, Path(tmp) / "workspace", run_id="moving-run-0001")

    def test_dirty_worktree_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            fake.dirty_slug = "offline-notes-canary"
            with patch.object(sync, "_git", fake):
                with self.assertRaisesRegex(sync.SyncError, "DIRTY_WORKTREE:offline-notes-canary"):
                    sync.run_sync(MANIFEST, Path(tmp) / "workspace", run_id="dirty-run-0001")
            self.assertFalse(any(args and args[0] == "fetch" and cwd.name == "offline-notes-canary"
                                 for cwd, args in fake.calls if cwd is not None))

    def test_existing_wrong_origin_is_a_hard_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace"
            repo_dir = root / "offline-notes-canary"
            (repo_dir / ".git").mkdir(parents=True)
            fake = FakeGit()
            fake.origins[str(repo_dir)] = "https://example.invalid/wrong.git"
            with patch.object(sync, "_git", fake):
                with self.assertRaisesRegex(sync.SyncError, "ORIGIN_MISMATCH:offline-notes-canary"):
                    sync.run_sync(MANIFEST, root, run_id="origin-run-0001")

    def test_nonrepository_nonempty_directory_is_not_adopted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace"
            repo_dir = root / "offline-notes-canary"
            repo_dir.mkdir(parents=True)
            (repo_dir / "keep.txt").write_text("untouched", encoding="utf-8")
            fake = FakeGit()
            with patch.object(sync, "_git", fake):
                with self.assertRaisesRegex(sync.SyncError, "NONEMPTY_NONREPOSITORY_DIRECTORY:offline-notes-canary"):
                    sync.run_sync(MANIFEST, root, run_id="nonrepo-run-0001")
            self.assertEqual((repo_dir / "keep.txt").read_text(encoding="utf-8"), "untouched")

    def test_fetched_sha_mismatch_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            fake.fetch_override["offline-notes-canary"] = "e" * 40
            with patch.object(sync, "_git", fake):
                with self.assertRaisesRegex(sync.SyncError, "FETCHED_SHA_MISMATCH:offline-notes-canary"):
                    sync.run_sync(MANIFEST, Path(tmp) / "workspace", run_id="fetch-run-0001")

    def test_tampered_create_only_receipt_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeGit()
            root = Path(tmp) / "workspace"
            with patch.object(sync, "_git", fake):
                first = sync.run_sync(MANIFEST, root, run_id="tamper-run-0001")
                Path(first["main_receipt"]).write_text("tampered\n", encoding="utf-8")
                with self.assertRaisesRegex(sync.SyncError, "CREATE_ONLY_RECEIPT_CONFLICT"):
                    sync.run_sync(MANIFEST, root, run_id="tamper-run-0002")

    def test_unsafe_run_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(sync.SyncError, "RUN_ID_INVALID"):
                sync.run_sync(MANIFEST, Path(tmp) / "workspace", run_id="../escape")


if __name__ == "__main__":
    unittest.main()
