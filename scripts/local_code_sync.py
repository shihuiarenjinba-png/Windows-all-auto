#!/usr/bin/env python3
"""Fail-closed exact-source local code sync for the initial three-product cohort.

This is source checkout/custody only. It does not build packages, read Identity,
install products, contact Partner Center, or authorize Store actions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXPECTED_PRODUCTS = (
    {
        "slug": "offline-notes-canary",
        "product": "Offline Notes Canary",
        "repository": "shihuiarenjinba-png/AI-App-Factory",
        "branch": "codex/app-canary-offline-notes-20261027",
        "source_sha": "b83702c8948991cc3bd31745db5df64afaf6010f",
    },
    {
        "slug": "signal-sprint",
        "product": "Signal Sprint",
        "repository": "shihuiarenjinba-png/AI-Game-Factory",
        "branch": "codex/signal-sprint-frozen-source-ref-20261124",
        "source_sha": "1a349faa41663c417c40710140a4d50c79b62b78",
    },
    {
        "slug": "prism-route-3d",
        "product": "Prism Route 3D",
        "repository": "shihuiarenjinba-png/3d-game-factory",
        "branch": "codex/prism-tower1-hud-clearance-fix-20261103",
        "source_sha": "b03ce7b16c3f75c04fe20fdda224c45849eeba0d",
    },
)
EXPECTED_SAFETY = {
    "identity_read": False,
    "package_bytes": False,
    "store_write": False,
    "product_source_write": False,
    "main_release_write": False,
    "merge": False,
    "force_push": False,
}
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,79}$")
UTC_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class SyncError(RuntimeError):
    """Safe, non-secret error suitable for a machine-readable HOLD."""


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise SyncError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _load_manifest(path: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink() or not path.is_file():
        raise SyncError("MANIFEST_MISSING_OR_LINKED")
    if path.stat().st_size > 128 * 1024:
        raise SyncError("MANIFEST_TOO_LARGE")
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise SyncError("MANIFEST_INVALID_JSON") from None
    if not isinstance(data, dict) or set(data) != {
        "schema_version", "record_type", "generated_at_utc", "products", "safety"
    }:
        raise SyncError("MANIFEST_SCHEMA_MISMATCH")
    if data.get("schema_version") != 1 or data.get("record_type") != "LOCAL_CODE_SYNC_MANIFEST":
        raise SyncError("MANIFEST_VERSION_UNSUPPORTED")
    if not isinstance(data.get("generated_at_utc"), str) or not UTC_STAMP.fullmatch(data["generated_at_utc"]):
        raise SyncError("MANIFEST_TIMESTAMP_INVALID")
    products = data.get("products")
    if not isinstance(products, list) or len(products) != 3:
        raise SyncError("EXACTLY_THREE_PRODUCTS_REQUIRED")
    if products != list(EXPECTED_PRODUCTS):
        raise SyncError("PRODUCT_SOURCE_PIN_MISMATCH")
    for item in products:
        if set(item) != {"slug", "product", "repository", "branch", "source_sha"}:
            raise SyncError("PRODUCT_RECORD_SCHEMA_MISMATCH")
        if not SLUG.fullmatch(item["slug"]) or not SHA40.fullmatch(item["source_sha"]):
            raise SyncError("PRODUCT_SOURCE_PIN_INVALID")
        if not item["repository"].startswith("shihuiarenjinba-png/"):
            raise SyncError("UNAPPROVED_REPOSITORY_OWNER")
        if not item["branch"] or item["branch"].startswith("/") or any(
            segment in {"", ".", ".."} for segment in item["branch"].split("/")
        ):
            raise SyncError("UNSAFE_BRANCH_REF")
    if data.get("safety") != EXPECTED_SAFETY:
        raise SyncError("SAFETY_POLICY_MISMATCH")
    return data, raw


def _execution_environment(force_cloud: bool = False) -> str:
    if force_cloud or os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        return "GITHUB_ACTIONS"
    return "LOCAL_WORKSTATION"


def _git(cwd: Path | None, *args: str) -> str:
    command = ["git", "-c", "credential.helper=", "-c", "core.askPass="]
    if cwd is not None:
        command.extend(["-C", str(cwd)])
    command.extend(str(arg) for arg in args)
    env = dict(os.environ)
    for key in list(env):
        upper = key.upper()
        if any(part in upper for part in ("TOKEN", "PASSWORD", "SECRET", "AUTH")):
            env.pop(key, None)
        elif upper in {"GIT_ASKPASS", "SSH_ASKPASS", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS"}:
            env.pop(key, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
            env=env,
        )
    except FileNotFoundError:
        raise SyncError("GIT_NOT_AVAILABLE") from None
    except subprocess.TimeoutExpired:
        raise SyncError("GIT_COMMAND_TIMEOUT") from None
    if result.returncode != 0:
        operation = args[0].upper() if args else "UNKNOWN"
        raise SyncError(f"GIT_COMMAND_FAILED_{operation}_{result.returncode}")
    return result.stdout.strip()


def _remote_branch_sha(url: str, branch: str) -> str:
    ref = f"refs/heads/{branch}"
    output = _git(None, "ls-remote", "--heads", url, ref)
    lines = [line.split() for line in output.splitlines() if line.strip()]
    if len(lines) != 1 or len(lines[0]) != 2 or lines[0][1] != ref:
        raise SyncError("REMOTE_BRANCH_READBACK_INVALID")
    if not SHA40.fullmatch(lines[0][0]):
        raise SyncError("REMOTE_BRANCH_SHA_INVALID")
    return lines[0][0]


def _ensure_directory(path: Path, reason: str) -> None:
    if path.is_symlink():
        raise SyncError(reason + "_LINKED")
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise SyncError(reason + "_UNAVAILABLE")


def _sync_product(
    root: Path,
    product: dict[str, str],
    *,
    remote_before_sha: str,
) -> dict[str, Any]:
    slug = product["slug"]
    repo_dir = root / slug
    if repo_dir.is_symlink():
        raise SyncError("PRODUCT_WORKTREE_LINKED:" + slug)
    if repo_dir.exists() and not repo_dir.is_dir():
        raise SyncError("PRODUCT_WORKTREE_INVALID:" + slug)
    repo_dir.mkdir(parents=True, exist_ok=True)
    git_dir = repo_dir / ".git"
    if git_dir.is_symlink():
        raise SyncError("GIT_METADATA_LINKED:" + slug)

    url = "https://github.com/" + product["repository"] + ".git"
    ref = "refs/heads/" + product["branch"]
    remote_before = remote_before_sha
    if not SHA40.fullmatch(remote_before):
        raise SyncError("REMOTE_BRANCH_SHA_INVALID")
    if remote_before != product["source_sha"]:
        raise SyncError("REMOTE_BRANCH_DRIFT:" + slug)

    if git_dir.exists():
        if not git_dir.is_dir():
            raise SyncError("GIT_METADATA_NOT_DIRECTORY:" + slug)
        origin = _git(repo_dir, "remote", "get-url", "origin")
        if origin != url:
            raise SyncError("ORIGIN_MISMATCH:" + slug)
        if _git(repo_dir, "status", "--porcelain", "--untracked-files=all"):
            raise SyncError("DIRTY_WORKTREE:" + slug)
    else:
        if any(repo_dir.iterdir()):
            raise SyncError("NONEMPTY_NONREPOSITORY_DIRECTORY:" + slug)
        _git(None, "init", "--quiet", str(repo_dir))
        if git_dir.is_symlink() or not git_dir.is_dir():
            raise SyncError("GIT_INIT_FAILED:" + slug)
        _git(repo_dir, "remote", "add", "origin", url)

    origin = _git(repo_dir, "remote", "get-url", "origin")
    if origin != url:
        raise SyncError("ORIGIN_MISMATCH:" + slug)
    if _git(repo_dir, "status", "--porcelain", "--untracked-files=all"):
        raise SyncError("DIRTY_WORKTREE:" + slug)

    _git(repo_dir, "fetch", "--no-tags", "--depth=1", "origin", ref)
    fetched_sha = _git(repo_dir, "rev-parse", "FETCH_HEAD")
    if fetched_sha != product["source_sha"]:
        raise SyncError("FETCHED_SHA_MISMATCH:" + slug)

    remote_after = _remote_branch_sha(url, product["branch"])
    if remote_after != product["source_sha"] or remote_after != remote_before:
        raise SyncError("REMOTE_BRANCH_MOVED_DURING_SYNC:" + slug)

    if _git(repo_dir, "status", "--porcelain", "--untracked-files=all"):
        raise SyncError("DIRTY_WORKTREE_BEFORE_CHECKOUT:" + slug)
    _git(repo_dir, "checkout", "--detach", product["source_sha"])
    measured_sha = _git(repo_dir, "rev-parse", "HEAD")
    if measured_sha != product["source_sha"] or measured_sha != fetched_sha:
        raise SyncError("CHECKED_OUT_SHA_MISMATCH:" + slug)
    if _git(repo_dir, "status", "--porcelain", "--untracked-files=all"):
        raise SyncError("WORKTREE_NOT_CLEAN_AFTER_SYNC:" + slug)
    top_level = Path(_git(repo_dir, "rev-parse", "--show-toplevel")).resolve()
    if os.path.normcase(str(top_level)) != os.path.normcase(str(repo_dir.resolve())):
        raise SyncError("WORKTREE_ROOT_MISMATCH:" + slug)

    return {
        "slug": slug,
        "product": product["product"],
        "repository": product["repository"],
        "branch": product["branch"],
        "expected_source_sha": product["source_sha"],
        "remote_branch_sha": remote_after,
        "fetched_sha": fetched_sha,
        "measured_source_sha": measured_sha,
        "checkout_mode": "DETACHED_EXACT_SHA",
        "worktree_clean": True,
    }


def _canonical_json(data: dict[str, Any]) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _write_create_only(path: Path, data: dict[str, Any], *, allow_identical_reuse: bool) -> bool:
    _ensure_directory(path.parent, "RECEIPT_DIRECTORY")
    if path.is_symlink():
        raise SyncError("RECEIPT_PATH_LINKED")
    raw = _canonical_json(data)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags, 0o600)
    except FileExistsError:
        if not allow_identical_reuse or path.is_symlink() or not path.is_file():
            raise SyncError("CREATE_ONLY_RECEIPT_CONFLICT") from None
        if path.read_bytes() != raw:
            raise SyncError("CREATE_ONLY_RECEIPT_CONFLICT")
        return False
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return True


def run_sync(
    manifest_path: Path,
    root_path: Path,
    *,
    run_id: str | None = None,
    force_cloud: bool = False,
) -> dict[str, Any]:
    manifest, manifest_raw = _load_manifest(manifest_path)
    run_id = run_id or uuid.uuid4().hex
    if not RUN_ID.fullmatch(run_id):
        raise SyncError("RUN_ID_INVALID")
    environment = _execution_environment(force_cloud)

    if root_path.is_symlink():
        raise SyncError("SYNC_ROOT_LINKED")
    root_path.mkdir(parents=True, exist_ok=True)
    if root_path.is_symlink() or not root_path.is_dir():
        raise SyncError("SYNC_ROOT_UNAVAILABLE")
    root = root_path.resolve()
    metadata = root / ".local-code-sync"
    _ensure_directory(metadata, "SYNC_METADATA")
    lock = metadata / "sync.lock"
    try:
        lock_fd = os.open(str(lock), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SyncError("SYNC_ALREADY_RUNNING") from None
    try:
        with os.fdopen(lock_fd, "w", encoding="utf-8") as stream:
            stream.write(run_id + "\n")
            stream.flush()
            os.fsync(stream.fileno())

        # Preflight every pinned remote ref before mutating any product worktree.
        # A later product's branch drift must not leave earlier products partially fetched.
        remote_pins: dict[str, str] = {}
        for product in manifest["products"]:
            url = "https://github.com/" + product["repository"] + ".git"
            remote_sha = _remote_branch_sha(url, product["branch"])
            if remote_sha != product["source_sha"]:
                raise SyncError("REMOTE_BRANCH_DRIFT:" + product["slug"])
            remote_pins[product["slug"]] = remote_sha

        records = [
            _sync_product(root, product, remote_before_sha=remote_pins[product["slug"]])
            for product in manifest["products"]
        ]
        measured = [record["measured_source_sha"] for record in records]
        if len(records) != 3 or len(set(record["slug"] for record in records)) != 3:
            raise SyncError("EXACTLY_THREE_MEASURED_PRODUCTS_REQUIRED")
        if measured != [product["source_sha"] for product in manifest["products"]]:
            raise SyncError("MEASURED_SOURCE_SHA_SET_MISMATCH")
        if any(
            record["remote_branch_sha"] != record["fetched_sha"]
            or record["fetched_sha"] != record["measured_source_sha"]
            or record["worktree_clean"] is not True
            for record in records
        ):
            raise SyncError("SOURCE_SYNC_EVIDENCE_INCOMPLETE")

        receipt = {
            "schema_version": 1,
            "record_type": "LOCAL_CODE_SYNC_SOURCE_RECEIPT",
            "status": "PASS",
            "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
            "execution_environment": environment,
            "source_sync_pass": True,
            "local_code_sync_pass": False,
            "source_sha_count": 3,
            "products": records,
            "product_e2e_pass": False,
            "e2e_pass": False,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
        }
        receipt_path = metadata / "receipt.json"
        created = _write_create_only(receipt_path, receipt, allow_identical_reuse=True)
        receipt_bytes = receipt_path.read_bytes()
        receipt_sha = hashlib.sha256(receipt_bytes).hexdigest()

        runs_dir = metadata / "runs"
        _ensure_directory(runs_dir, "RUN_RECEIPT_DIRECTORY")
        run_receipt = {
            "schema_version": 1,
            "record_type": "LOCAL_CODE_SYNC_RUN_RECEIPT",
            "run_id": run_id,
            "status": "PASS",
            "execution_environment": environment,
            "source_sync_pass": True,
            "local_code_sync_pass": False,
            "idempotent_reuse": not created,
            "main_receipt_sha256": receipt_sha,
            "source_sha_count": 3,
            "source_shas": measured,
            "created_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "product_e2e_pass": False,
            "e2e_pass": False,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
        }
        run_receipt_path = runs_dir / (run_id + ".json")
        _write_create_only(run_receipt_path, run_receipt, allow_identical_reuse=False)
        return {
            "status": "PASS",
            "source_sync_pass": True,
            "local_code_sync_pass": False,
            "execution_environment": environment,
            "idempotent_reuse": not created,
            "source_sha_count": 3,
            "source_shas": measured,
            "main_receipt": str(receipt_path),
            "main_receipt_sha256": receipt_sha,
            "run_receipt": str(run_receipt_path),
            "run_id": run_id,
            "product_e2e_pass": False,
            "e2e_pass": False,
        }
    finally:
        try:
            lock.unlink()
        except FileNotFoundError:
            pass


def _default_manifest() -> Path:
    return Path(__file__).resolve().parents[1] / "ops" / "local_code_sync_manifest_20261130.json"


def _default_root() -> Path:
    return Path.home() / "FreelanceAutomationHub" / "local-code-sync"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify and sync three exact public source checkouts.")
    parser.add_argument("command", choices=("sync",))
    parser.add_argument("--manifest", type=Path, default=_default_manifest())
    parser.add_argument("--root", type=Path, default=_default_root())
    parser.add_argument("--run-id")
    parser.add_argument(
        "--cloud-runner",
        action="store_true",
        help="Keep hosted CI/Task Scheduler evidence classified as cloud, never as a local PC PASS.",
    )
    args = parser.parse_args(argv)
    try:
        result = run_sync(
            args.manifest,
            args.root,
            run_id=args.run_id,
            force_cloud=args.cloud_runner,
        )
    except (SyncError, OSError) as exc:
        reason = str(exc) if isinstance(exc, SyncError) else "LOCAL_FILESYSTEM_ERROR"
        print(json.dumps({
            "status": "HOLD",
            "reason": reason,
            "source_sync_pass": False,
            "local_code_sync_pass": False,
            "product_e2e_pass": False,
            "e2e_pass": False,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
        }, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
