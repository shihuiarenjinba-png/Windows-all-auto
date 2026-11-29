"""Local no-secret APP Identity-return -> Factory MSIX handoff.

This is an explicit Windows operator action. It reads one external approved
Identity file, verifies source/request/version binding, invokes the pinned
Factory CLI with that same path, and verifies the three-file handoff bundle.
It does not use GitHub Secrets, upload to GitHub, install, sign, or submit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from urllib.parse import urlparse

from .handoff_bridge import inspect_msix

FACTORY_REPOSITORY = "shihuiarenjinba-png/AI-App-Factory"
FACTORY_SOURCE_URL = "https://github.com/" + FACTORY_REPOSITORY
BUILD_SCRIPT = "tools/build_windows_msix.py"
HANDOFF_SCRIPT = "tools/msix_handoff.py"
BUILD_SCRIPT_BLOB_SHA = "5657eb0197c11c1f2d3dba90a9578898dcdadab5"
HANDOFF_SCRIPT_BLOB_SHA = "0af522a214540a412ac3cc85742913c4812aabe5"
MAX_IDENTITY_BYTES = 64 * 1024
MAX_PACKAGE_BYTES = 300 * 1024 * 1024
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")
SLUG = re.compile(r"^[a-z][a-z0-9-]{3,39}$")
BRANCH = re.compile(r"^codex/[A-Za-z0-9._/-]{1,120}$")
STORE_ID = re.compile(r"^[A-Za-z0-9]{8,32}$")
PACKAGE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{2,49}$")
VERSION = re.compile(r"^\d{1,5}\.\d{1,5}\.\d{1,5}\.\d{1,5}$")
PFN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,100}_[A-Za-z0-9]{13}$")
PACKAGE_SID = re.compile(r"^S-1-15-2-(?:\d+-)*\d+$")


def _fail(code: str) -> None:
    raise ValueError(code)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("APP_IDENTITY_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
        check=False,
    )
    if result.returncode:
        _fail("APP_FACTORY_GIT_PREFLIGHT_FAILED")
    return result.stdout.strip()


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _reject_linked_components(path: Path, *, allow_missing_tail: bool = False) -> None:
    if not path.is_absolute() or any(part == ".." for part in path.parts):
        _fail("APP_IDENTITY_PATH_MUST_BE_ABSOLUTE_AND_TRAVERSAL_FREE")
    current = Path(path.anchor)
    missing = False
    for index, part in enumerate(path.parts[1:]):
        current = current / part
        if missing:
            continue
        try:
            info = current.lstat()
        except FileNotFoundError:
            if allow_missing_tail:
                missing = True
                continue
            _fail("APP_IDENTITY_PATH_COMPONENT_MISSING")
        if stat.S_ISLNK(info.st_mode) or getattr(current, "is_junction", lambda: False)():
            _fail("APP_IDENTITY_PATH_LINK_REJECTED")
        final = index == len(path.parts[1:]) - 1
        if final:
            if not stat.S_ISREG(info.st_mode) and not stat.S_ISDIR(info.st_mode):
                _fail("APP_IDENTITY_PATH_NOT_REGULAR")
        elif not stat.S_ISDIR(info.st_mode):
            _fail("APP_IDENTITY_PATH_COMPONENT_NOT_DIRECTORY")


def _git_blob_sha(raw: bytes) -> str:
    return hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
    ).hexdigest()


def _read_external_identity(path: Path, factory_roots: tuple[Path, ...]) -> tuple[dict, bytes]:
    candidate = Path(path)
    _reject_linked_components(candidate)
    resolved = candidate.resolve(strict=True)
    if any(_inside(resolved, root.resolve(strict=True)) for root in factory_roots):
        _fail("APP_IDENTITY_FILE_MUST_BE_OUTSIDE_FACTORY_WORKTREES")

    before = candidate.lstat()
    if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_IDENTITY_BYTES:
        _fail("APP_IDENTITY_FILE_EMPTY_OVERSIZED_OR_NOT_REGULAR")

    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(str(candidate), flags)
    except OSError:
        _fail("APP_IDENTITY_FILE_OPEN_FAILED")
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or opened.st_size != before.st_size:
            _fail("APP_IDENTITY_FILE_CHANGED_BEFORE_READ")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(MAX_IDENTITY_BYTES + 1)
        after = candidate.lstat()
        if stat.S_ISLNK(after.st_mode) or getattr(candidate, "is_junction", lambda: False)():
            _fail("APP_IDENTITY_FILE_CHANGED_TO_LINK")
        if candidate.resolve(strict=True) != resolved:
            _fail("APP_IDENTITY_FILE_PATH_CHANGED")
        before_key = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        after_key = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
        if before_key != after_key:
            _fail("APP_IDENTITY_FILE_CHANGED_DURING_READ")
    finally:
        os.close(descriptor)

    if len(raw) != opened.st_size or len(raw) > MAX_IDENTITY_BYTES:
        _fail("APP_IDENTITY_FILE_TRUNCATED_OR_OVERSIZED")
    try:
        identity = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        _fail("APP_IDENTITY_JSON_INVALID")
    if not isinstance(identity, dict):
        _fail("APP_IDENTITY_JSON_ROOT_NOT_OBJECT")
    return identity, raw


def _validate_identity(identity: dict, slug: str, source_sha: str, branch: str) -> None:
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        _fail("APP_PRODUCT_SLUG_INVALID")
    if not SHA40.fullmatch(source_sha) or not BRANCH.fullmatch(branch) or ".." in branch or "//" in branch:
        _fail("APP_FACTORY_SOURCE_REF_INVALID")

    expected = {
        "source_sha": source_sha,
        "verified_source_sha": source_sha,
        "expected_head_sha": source_sha,
        "source_branch": branch,
        "request_id": "app-" + slug + "-" + source_sha[:12],
        "product_type": "APP",
        "source_factory": "AI-App-Factory",
        "source_repository": FACTORY_REPOSITORY,
    }
    if any(identity.get(key) != value for key, value in expected.items()):
        _fail("APP_IDENTITY_SOURCE_OR_REQUEST_BINDING_MISMATCH")
    if (identity.get("reviewed") is not True
            or identity.get("source") != "partner_center"
            or identity.get("operator_verified") is not True):
        _fail("APP_IDENTITY_OPERATOR_APPROVAL_MISSING")

    store_id = identity.get("store_id")
    name = identity.get("name")
    publisher = identity.get("publisher")
    version = identity.get("version")
    display_name = identity.get("display_name")
    gate = identity.get("package_version_gate")
    verifier = identity.get("verified_by")
    if not isinstance(store_id, str) or not STORE_ID.fullmatch(store_id):
        _fail("APP_IDENTITY_STORE_ID_INVALID")
    if not isinstance(name, str) or not PACKAGE_NAME.fullmatch(name):
        _fail("APP_IDENTITY_PACKAGE_NAME_INVALID")
    if (not isinstance(publisher, str) or not publisher.startswith("CN=")
            or len(publisher) > 512
            or any(ord(c) < 32 or ord(c) == 127 for c in publisher)):
        _fail("APP_IDENTITY_PUBLISHER_INVALID")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        _fail("APP_IDENTITY_AUTHORITATIVE_FOUR_PART_VERSION_REQUIRED")
    if any(int(part) > 65535 for part in version.split(".")):
        _fail("APP_IDENTITY_VERSION_COMPONENT_OUT_OF_RANGE")
    if not isinstance(display_name, str) or not 1 <= len(display_name) <= 100:
        _fail("APP_IDENTITY_DISPLAY_NAME_INVALID")
    if not isinstance(gate, str) or gate.upper() not in {"PASS", "APPROVED", "VERIFIED"}:
        _fail("APP_IDENTITY_VERSION_GATE_NOT_APPROVED")
    if (not isinstance(verifier, str) or not 3 <= len(verifier) <= 100
            or any(ord(c) < 32 or ord(c) == 127 for c in verifier)):
        _fail("APP_IDENTITY_VERIFIER_MISSING")

    evidence = identity.get("evidence_url")
    try:
        parsed = urlparse(evidence) if isinstance(evidence, str) else None
        evidence_valid = (
            parsed is not None
            and parsed.scheme == "https"
            and parsed.hostname in ("partner.microsoft.com", "partnercenter.microsoft.com")
            and parsed.port in (None, 443)
            and not parsed.username
            and not parsed.password
            and not parsed.fragment
            and parsed.path.rstrip("/").casefold().endswith(
                ("/dashboard/products/" + store_id + "/identity").casefold()
            )
        )
    except ValueError:
        evidence_valid = False
    if not evidence_valid:
        _fail("APP_IDENTITY_PARTNER_CENTER_EVIDENCE_INVALID")

    # PFN/SID are not emitted by the currently pinned Factory handoff schema.
    # If an operator includes them, validate only their syntax; never derive them.
    pfn = identity.get("package_family_name")
    package_sid = identity.get("package_sid")
    if (pfn is None) != (package_sid is None):
        _fail("APP_IDENTITY_PFN_AND_PACKAGE_SID_MUST_BE_PAIRED")
    if pfn is not None:
        if not isinstance(pfn, str) or not PFN.fullmatch(pfn):
            _fail("APP_IDENTITY_PACKAGE_FAMILY_NAME_INVALID")
        if not isinstance(package_sid, str) or not PACKAGE_SID.fullmatch(package_sid):
            _fail("APP_IDENTITY_PACKAGE_SID_INVALID")
        parts = package_sid.split("-")[4:]
        if len(parts) < 1 or len(parts) > 16 or any(int(part) > 4294967295 for part in parts):
            _fail("APP_IDENTITY_PACKAGE_SID_INVALID")


def _factory_origin(root: Path) -> None:
    remote = _git(root, "remote", "get-url", "origin")
    parsed = urlparse(remote)
    if remote.startswith("git@github.com:"):
        repository = remote.split(":", 1)[1]
    elif parsed.hostname == "github.com":
        repository = parsed.path.lstrip("/")
    else:
        repository = ""
    if repository.endswith(".git"):
        repository = repository[:-4]
    if repository.casefold() != FACTORY_REPOSITORY.casefold():
        _fail("APP_FACTORY_ORIGIN_MISMATCH")


def _run_factory_command(argv: list[str], *, cwd: Path, timeout: int) -> None:
    result = subprocess.run(
        argv,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        # Do not echo builder output: it may contain operator-supplied Identity data.
        _fail("APP_FACTORY_CLI_FAILED")


def _assert_identity_unchanged(path: Path, roots: tuple[Path, ...], expected: bytes) -> None:
    _identity, current = _read_external_identity(path, roots)
    if current != expected:
        _fail("APP_IDENTITY_FILE_BYTES_CHANGED_DURING_FACTORY_BUILD")


def _write_receipt_once(path: Path, data: dict) -> None:
    raw = (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(str(path), flags, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def prepare_local_app_identity_handoff(
    factory_tools_root: Path,
    product_root: Path,
    slug: str,
    approved_identity_file: Path,
    output: Path,
) -> dict:
    """Build and verify a local APP handoff using the existing Factory CLI.

    The function intentionally requires Windows and an explicit operator file.
    Tests replace only the Factory subprocesses with deterministic QA fixtures.
    """
    if sys.platform != "win32":
        _fail("LOCAL_WINDOWS_BUILD_REQUIRED")
    tools_root = Path(factory_tools_root)
    source_root = Path(product_root)
    if (tools_root.is_symlink() or not tools_root.is_dir()
            or source_root.is_symlink() or not source_root.is_dir()):
        _fail("APP_FACTORY_OR_PRODUCT_ROOT_INVALID")
    tools_root = tools_root.resolve(strict=True)
    source_root = source_root.resolve(strict=True)
    _factory_origin(tools_root)
    _factory_origin(source_root)

    build_script = tools_root / BUILD_SCRIPT
    handoff_script = tools_root / HANDOFF_SCRIPT
    for script in (build_script, handoff_script):
        if script.is_symlink() or not script.is_file():
            _fail("APP_FACTORY_PINNED_CLI_MISSING")
    if _git(tools_root, "rev-parse", "HEAD:" + BUILD_SCRIPT) != BUILD_SCRIPT_BLOB_SHA:
        _fail("APP_FACTORY_BUILD_CLI_PIN_MISMATCH")
    if _git(tools_root, "rev-parse", "HEAD:" + HANDOFF_SCRIPT) != HANDOFF_SCRIPT_BLOB_SHA:
        _fail("APP_FACTORY_HANDOFF_CLI_PIN_MISMATCH")

    source_sha = _git(source_root, "rev-parse", "HEAD")
    branch = _git(source_root, "branch", "--show-current")
    if not SHA40.fullmatch(source_sha) or not BRANCH.fullmatch(branch) or ".." in branch or "//" in branch:
        _fail("APP_FACTORY_SOURCE_HEAD_OR_BRANCH_INVALID")
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        _fail("APP_PRODUCT_SLUG_INVALID")

    product = source_root / "products" / slug
    if product.is_symlink() or not product.is_dir():
        _fail("APP_PRODUCT_SOURCE_MISSING_OR_LINKED")
    manifest_path = product / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        _fail("APP_PRODUCT_MANIFEST_MISSING_OR_LINKED")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        _fail("APP_PRODUCT_MANIFEST_INVALID")
    if manifest.get("kind") != "app" or manifest.get("slug") != slug or manifest.get("entry") != "main.py":
        _fail("APP_PRODUCT_MANIFEST_NOT_APPROVED")

    identity_path = Path(approved_identity_file)
    roots = (tools_root, source_root)
    identity, identity_bytes = _read_external_identity(identity_path, roots)
    _validate_identity(identity, slug, source_sha, branch)
    if _git(source_root, "status", "--porcelain", "--", "products/" + slug):
        _fail("APP_PRODUCT_WORKTREE_NOT_CLEAN")

    output_path = Path(output)
    _reject_linked_components(output_path, allow_missing_tail=True)
    if output_path.exists():
        _fail("APP_OUTPUT_ALREADY_EXISTS")
    output_parent = output_path.parent.resolve(strict=True)
    if any(_inside(output_parent, item_root) for item_root in roots):
        _fail("APP_OUTPUT_MUST_BE_OUTSIDE_FACTORY_WORKTREES")

    # Pin the CLI's tracked bytes, not an unreviewed workflow or a mutable branch name.
    build_dir = output_path / "build"
    handoff_output = output_path / "handoff"
    package_path = build_dir / (slug + ".msix")
    output_path.mkdir(parents=False, exist_ok=False)
    try:
        _run_factory_command(
            [
                sys.executable, str(build_script), "--slug", slug, "--root", str(source_root),
                "--approved-identity-file", str(identity_path), "--output", str(build_dir),
            ],
            cwd=tools_root,
            timeout=900,
        )
        _assert_identity_unchanged(identity_path, roots, identity_bytes)
        if (build_dir.is_symlink() or not build_dir.is_dir()
                or build_dir.resolve(strict=True) != package_path.parent.resolve(strict=True)):
            _fail("APP_FACTORY_BUILD_DIRECTORY_INVALID")
        if package_path.is_symlink() or not package_path.is_file():
            _fail("APP_FACTORY_MSIX_OUTPUT_MISSING")
        if not 0 < package_path.stat().st_size <= MAX_PACKAGE_BYTES:
            _fail("APP_FACTORY_MSIX_SIZE_INVALID")
        built_package_bytes = package_path.stat().st_size
        built_package_sha = hashlib.sha256(package_path.read_bytes()).hexdigest()
        build_receipt_path = build_dir / (slug + ".build-receipt.json")
        if build_receipt_path.is_symlink() or not build_receipt_path.is_file() or build_receipt_path.stat().st_size > 32 * 1024:
            _fail("APP_FACTORY_BUILD_RECEIPT_MISSING_OR_INVALID")
        try:
            build_receipt = json.loads(build_receipt_path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            _fail("APP_FACTORY_BUILD_RECEIPT_INVALID")
        expected_build_receipt = {
            "status": "PASS",
            "source_sha": source_sha,
            "request_id": identity["request_id"],
            "store_id": identity["store_id"],
            "package_version": identity["version"],
            "msix_sha256": built_package_sha,
            "makeappx_invoked": True,
            "signature_status": "UNSIGNED",
            "store_submission": False,
            "publish": False,
        }
        if not isinstance(build_receipt, dict) or any(
            build_receipt.get(key) != value for key, value in expected_build_receipt.items()
        ):
            _fail("APP_FACTORY_BUILD_RECEIPT_BINDING_OR_MAKEAPPX_MISMATCH")

        _run_factory_command(
            [
                sys.executable, str(handoff_script), "--slug", slug,
                "--repository-root", str(source_root), "--approved-identity-file", str(identity_path),
                "--msix", str(package_path), "--output", str(handoff_output),
            ],
            cwd=tools_root,
            timeout=180,
        )
        _assert_identity_unchanged(identity_path, roots, identity_bytes)

        if handoff_output.is_symlink() or not handoff_output.is_dir():
            _fail("APP_FACTORY_HANDOFF_OUTPUT_DIRECTORY_INVALID")
        bundle = handoff_output / "factory-msix-handoff"
        if bundle.is_symlink() or not bundle.is_dir():
            _fail("APP_FACTORY_HANDOFF_DIRECTORY_MISSING")
        entries = list(bundle.iterdir())
        expected_names = {"handoff.json", "package.msix", "approved-identity.json"}
        if (any(p.is_symlink() or not p.is_file() for p in entries)
                or {p.name for p in entries} != expected_names):
            _fail("APP_FACTORY_HANDOFF_FILE_SET_INVALID")

        bundled_identity = (bundle / "approved-identity.json").read_bytes()
        if bundled_identity != identity_bytes:
            _fail("APP_FACTORY_HANDOFF_IDENTITY_BYTES_MISMATCH")
        identity_blob_sha = _git_blob_sha(identity_bytes)
        try:
            handoff = json.loads((bundle / "handoff.json").read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            _fail("APP_FACTORY_HANDOFF_METADATA_INVALID")
        if not isinstance(handoff, dict):
            _fail("APP_FACTORY_HANDOFF_METADATA_INVALID")

        package = bundle / "package.msix"
        package_details = inspect_msix(package)
        package_sha = package_details.get("sha256")
        package_bytes = package_details.get("bytes")
        if hashlib.sha256(package_path.read_bytes()).hexdigest() != built_package_sha:
            _fail("APP_FACTORY_BUILD_PACKAGE_CHANGED_AFTER_HANDOFF")
        if package_sha != built_package_sha or package_bytes != built_package_bytes:
            _fail("APP_FACTORY_BUILD_TO_HANDOFF_PACKAGE_BYTES_MISMATCH")
        expected_handoff = {
            "schema_version": 1,
            "source_repository": FACTORY_SOURCE_URL,
            "source_sha": source_sha,
            "expected_head_sha": source_sha,
            "factory_head_sha": source_sha,
            "type": "app",
            "slug": slug,
            "package": "package.msix",
            "status": "QA_UNSIGNED",
            "package_sha256": package_sha,
            "package_bytes": package_bytes,
            "identity": {key: identity[key] for key in ("name", "publisher", "version")},
            "request_id": identity["request_id"],
            "product_type": "APP",
            "source_factory": "AI-App-Factory",
            "source_branch": branch,
            "store_id": identity["store_id"],
            "display_name": identity["display_name"],
            "prebuilt_exe_sha256": package_details.get("executable_sha256"),
            "package_version_gate": identity["package_version_gate"],
            "approved_identity_file_sha": identity_blob_sha,
        }
        if any(handoff.get(key) != value for key, value in expected_handoff.items()):
            _fail("APP_FACTORY_HANDOFF_BINDING_OR_SHA_MISMATCH")
        if not SHA64.fullmatch(str(package_sha)) or type(package_bytes) is not int or package_bytes <= 0:
            _fail("APP_FACTORY_HANDOFF_PACKAGE_DIGEST_INVALID")
        if any(package_details.get(key) != identity.get(key) for key in ("name", "publisher", "version")):
            _fail("APP_FACTORY_MSIX_IDENTITY_VERSION_MISMATCH")
        if not isinstance(package_details.get("executable_sha256"), str) or not SHA64.fullmatch(package_details["executable_sha256"]):
            _fail("APP_FACTORY_MSIX_EXECUTABLE_SHA_MISSING")
        if _git(source_root, "status", "--porcelain", "--", "products/" + slug):
            _fail("APP_PRODUCT_WORKTREE_CHANGED_DURING_BUILD")
        _assert_identity_unchanged(identity_path, roots, identity_bytes)

        pfn_status = "NOT_SUPPLIED"
        sid_status = "NOT_SUPPLIED"
        if identity.get("package_family_name") is not None:
            pfn_status = "FORMAT_VALIDATED_ONLY"
            sid_status = "FORMAT_VALIDATED_ONLY"
        receipt = {
            "schema_version": 1,
            "status": "LOCAL_APP_HANDOFF_READY_PENDING_GITHUB_CUSTODY",
            "product_slug": slug,
            "source_sha": source_sha,
            "source_branch": branch,
            "request_id": identity["request_id"],
            "approved_identity_git_blob_sha": identity_blob_sha,
            "package_sha256": package_sha,
            "package_bytes": package_bytes,
            "package_family_name_status": pfn_status,
            "package_sid_status": sid_status,
            "github_artifact_custody": "NOT_STARTED",
            "github_backlog_receipt": False,
            "local_pull_receipt": False,
            "local_checker_receipt": False,
            "local_gui_install_receipt": False,
            "product_e2e_pass": False,
            "store_submission_allowed": False,
            "certification_allowed": False,
            "publish_allowed": False,
        }
        receipt_path = output_path / "local-app-identity-intake.json"
        _write_receipt_once(receipt_path, receipt)
        return {
            **receipt,
            "bundle_path": str(bundle),
            "receipt_path": str(receipt_path),
        }
    except BaseException:
        # Remove only the fresh output directory created by this invocation.
        if output_path.exists() and not output_path.is_symlink():
            import shutil
            shutil.rmtree(output_path, ignore_errors=True)
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Local no-secret APP Identity-return handoff")
    parser.add_argument("--factory-tools-root", required=True, type=Path)
    parser.add_argument("--product-root", required=True, type=Path)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--approved-identity-file", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        result = prepare_local_app_identity_handoff(
            args.factory_tools_root, args.product_root, args.slug,
            args.approved_identity_file, args.output
        )
        print(json.dumps({
            "status": result["status"],
            "product_slug": result["product_slug"],
            "bundle": "handoff/factory-msix-handoff",
            "receipt": "local-app-identity-intake.json",
        }, ensure_ascii=False))
        return 0
    except (ValueError, OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError):
        print("LOCAL_APP_IDENTITY_HOLD", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
