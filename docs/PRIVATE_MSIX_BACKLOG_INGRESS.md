# Local real-MSIX → private GitHub backlog ingress

This is the first transport edge after the existing no-secret APP identity/build handoff. It is deliberately separate from GitHub Actions artifact custody and the later local pull/checker/GUI stages.

## What the ingress accepts

The operator supplies the existing local bundle produced by `scripts.local_app_identity_intake`:

- `handoff.json`
- `package.msix`
- `approved-identity.json`
- the exact `<slug>.build-receipt.json` emitted beside the build output

The script verifies, before any remote write:

- product slug, source repository, source branch, exact source SHA and request ID;
- explicit registration type (`MSIX_OR_PWA_APP` for this currently implemented APP path);
- the same authoritative four-part Package Version in approved Identity, handoff, MakeAppx receipt and embedded MSIX manifest;
- exact package SHA-256 and byte count;
- approved-Identity Git blob SHA and raw bytes;
- MakeAppx receipt status, source/request/Store ID/Version/package SHA, `makeappx_invoked=true`, `signature_status=UNSIGNED`, and no Store submission/publish;
- embedded MSIX identity and version through the existing `inspect_msix` parser.

A guessed Version, missing receipt, source drift, EXE, generic ZIP, or mismatched package is rejected before the destination is contacted.

## Destination policy

The destination must already exist, be explicitly approved by its owner for package custody, and be selected by the operator through the environment variable below. Merely being private and writable is not itself owner approval:

```powershell
$env:WINDOWS_E2E_PRIVATE_BACKLOG_REPOSITORY = "owner/existing-private-repo"
```

There is intentionally no default destination and no repository-creation behavior. The adapter checks GitHub's repository metadata and requires `private=true`, `archived=false`, and `permissions.push=true`. The public `Windows-all-auto` repository is not an eligible destination. The private `Windows-checker` repository is not selected automatically; its purpose is checker code, not an approved package backlog.

The script reads the existing local `gh auth token` session only. It does not read `GITHUB_TOKEN` / `GH_TOKEN`, does not require GitHub Actions Secrets, does not create credentials, and never logs the token. It does not create a repository, use public Releases, or call an external storage service.

## Create-only/idempotency contract

- A stable branch and manifest reservation are keyed by product + request + source repository/branch/SHA + registration type + authoritative Version.
- The package object path additionally includes the exact package SHA-256.
- Manifest and object writes omit an existing file SHA; they never update or overwrite.
- Same tuple + same package bytes returns `EXISTING_VERIFIED` after independent readback.
- Same tuple + different package bytes returns `HOLD/CONFLICT`; the existing manifest is preserved.
- A manifest reservation may remain if the object write is interrupted. A retry with the identical tuple and bytes can complete the missing object; a different package cannot reuse that reservation.
- The uploaded ZIP contains exactly six members: `manifest.json`, `handoff.json`, `transport_receipt.json`, `package.msix`, `approved-identity.json`, and `builder_receipt.json`. The archive verifier rejects missing/extra/duplicate members, directories, symlink entries, and mismatched member bytes. The script reads the object back and compares every byte and the bundle SHA-256 before returning `APPLIED`.
- Package size is capped at 90 MiB to stay below GitHub Contents API file-size limits. Larger packages require a separately approved private ingress; this script does not silently switch storage providers.

## Operator commands

Default mode is read-only dry-run:

```powershell
python -m scripts.private_msix_backlog_ingress `
  --bundle "<handoff-root>\handoff\factory-msix-handoff" `
  --builder-receipt "<handoff-root>\build\<slug>.build-receipt.json" `
  --registration-type MSIX_OR_PWA_APP
```

Only after the destination has been explicitly selected and its private/write permissions verified, an operator may invoke the create-only write on the local Windows machine:

```powershell
python -m scripts.private_msix_backlog_ingress `
  --bundle "<handoff-root>\handoff\factory-msix-handoff" `
  --builder-receipt "<handoff-root>\build\<slug>.build-receipt.json" `
  --registration-type MSIX_OR_PWA_APP `
  --receipt "<handoff-root>\private-backlog-receipt.json" `
  --apply
```

The `--apply` path refuses non-Windows execution. The operator must set the destination only after obtaining explicit owner approval; this script validates privacy and permissions but cannot independently establish that approval. The local receipt is create-only. If the remote write succeeds but local receipt creation fails, the command returns HOLD and a later run must read back the same remote reservation/object before it can be considered verified.

## Private backlog → local custody → checker

The paired read path is `scripts.private_msix_backlog_pull`. It checks the same existing repository is private and readable, derives the expected manifest/object paths from the immutable tuple, fetches the manifest and content-addressed object, independently reads the object again, hashes the downloaded bundle, verifies the embedded manifest/Identity/transport/MakeAppx receipts, and stages the exact MSIX through the existing `all_auto.handoff_bridge.stage_bundle` path.

Read-only dry-run:

```powershell
python -m scripts.private_msix_backlog_pull `
  --destination-repository "owner/existing-private-repo" `
  --branch "<backlog-branch>" `
  --manifest-path "backlog/<slug>/<idempotency-key>/manifest.json"
```

Local staging on Windows:

```powershell
python -m scripts.private_msix_backlog_pull `
  --destination-repository "owner/existing-private-repo" `
  --branch "<backlog-branch>" `
  --manifest-path "backlog/<slug>/<idempotency-key>/manifest.json" `
  --object-path "backlog/<slug>/<idempotency-key>/objects/<package-sha256>.zip" `
  --inbox "<local-qa-inbox>" `
  --apply
```

A successful local pull creates both the package-level `private-backlog-custody.json` and a create-only `.artifact-custody/backlog-<idempotency-key>.json` receipt. The existing `scripts.local_checker_queue` now accepts either the established GitHub Actions artifact receipt or this independently verified private-backlog receipt. It records the backlog reference in the checker receipt; it does not invent a run ID or artifact ID.

The checker remains a preflight only. Its result is still `HOLD` until the separate Windows GUI/install evidence is completed. The pull does not execute the package, sign it, submit it, or change Store state.

## Status boundaries

`DRY_RUN_READY`, `APPLIED`, and `EXISTING_VERIFIED` prove only this private backlog transport edge. They do **not** prove GitHub Actions artifact custody, local pull, Windows-checker, GUI installation, signing, product E2E, Partner Center draft save, certification, or publishing.

The controlled backlog-to-local pull and checker-queue consumer are implemented and covered by synthetic regression fixtures. Those tests do not exercise a real product package, approved live destination, remote GitHub readback, or Windows host. Central E2E therefore remains HOLD until one authoritative real MSIX is transferred to an explicitly approved private destination, independently read back, pulled on the target Windows host, and accepted by the actual checker.

Always false: `store_submission_allowed`, `certification_allowed`, `publish_allowed`.


## Operational correction — Factory-origin path remains separate

The existing Factory-origin route is already implemented by `.github/workflows/factory-msix-intake.yml`, `all_auto/bridge_poll.py`, `all_auto/handoff_bridge.py`, `scripts/local_handoff_pull.py`, and `scripts/local_checker_queue.py`. This local private-backlog adapter is an optional route for a locally-originated real MSIX; it is not a prerequisite for the Factory Actions Artifact route and must not replace it.

The latest reviewed intake evidence is run 46570735438 (job 142380954976, 2026-12-01 12:44:39 JST): `FACTORY_READ_TOKEN` was empty, so Factory transfer, local-QA republish and artifact-ledger checkpoint were skipped. The prior run 46423368001 showed the same HOLD. No token was read, created, changed or logged in this run. If the Factory route is used, an operator must configure the existing read-only permission scope (`actions:read` on Factory repositories and `contents:read` on AI-App-Factory) in the repository settings; do not put the token in chat or source control.

Product gates are earlier than transport. Focus PR163 source `dd052a8bf91cb468a885f0d3109bdf86c08715b2` / request `app-focus-session-desk-dd052a8bf91c` and File Integrity PR160 source `632d68e490cdc7ef4eaff90791c4411015c9d47d` / request `app-file-integrity-ledger-632d68e490cd` still lack current-source approved Identity and authoritative four-part Version. The current Factory producer bundle also needs the exact `approved-identity.json` bytes and `approved_identity_file_sha`; producer PR144 is separate owner-00 work. This adapter does not bypass those gates or synthesize the missing identity bundle.

No private backlog destination is selected by default. The existing private Windows-checker repository is not automatically treated as a package backlog. A real destination must be explicitly approved and configured before any local `--apply`; dry-run is the default. No real package, remote write, local pull, checker, GUI/install, Store draft or product E2E is implied by these contract tests.
