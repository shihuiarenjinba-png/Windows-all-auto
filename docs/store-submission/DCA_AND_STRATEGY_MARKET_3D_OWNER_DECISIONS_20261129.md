# DCA + STRATEGY MARKET 3D — consolidated owner decisions

Generated 2026-11-29 from the committed product profiles, DCA owner sheet, game MSIX manifest, and the recorded read-only/manual Packages observation. This is a decision record proposal, **not** authorization for a Partner Center write.

## Fixed product bindings

| Product | Existing Product / Store ID | Existing Draft | Fixed package candidate | Binding status |
|---|---|---|---|---|
| Data Contract Auditor | `9PDL4ZWSB45P` | `1152921505702212222` | **Historical:** v`1.0.0.0`, SHA `e2ca6fd81720dc270667e65db05404b6efdde5b2c0712bee2853e0608767db05`. **Newer candidate:** v`1.0.1.0`, SHA `5e21356f6e589cc1075099887b44b63a69d7f6b44742d39a43c6f256ab5a361a`. | Both bindings retained. 1.0.1.0 is not owner-adopted. Candidate source is `4ae2574982adf0cfd5aabc31f55f27b555283904`; its test-signed derivative passed Windows Server installed-package GUI QA. See [DCA detail sheet](DCA_OWNER_DECISIONS_20261128.md) and candidate registry. |
| STRATEGY MARKET 3D | `9NF8K3SGQZMK` | `1152921505702535862` | v`0.1.0.0`, x64, SHA `60abbb110ec56716013b67834e4de2f23f035006cc99556e419c9d46475d4d4a` | Existing unsigned candidate. Manual Packages observation says uploaded/analyzed but **not saved**; no automatic retry or reload. |

Both package identities use Publisher `CN=46263F21-A700-41DB-8C9B-114C22FB82FC`. DCA identity is `OkinawaDesktopTools.DataContractAuditor`; game identity is `OkinawaDesktopTools.strategy-market-3d`. Do not copy one product's approvals to the other.

## Evidence-backed proposals and decisions still needed

| Decision | Data Contract Auditor | STRATEGY MARKET 3D | Owner response |
|---|---|---|---|
| Formal version/package adoption | Historical release: `1.0.0.0 / e2ca…`. New candidate: `1.0.1.0 / 5e21356f…`; source commit `4ae2574…`, Artifact `15267053130`, run `46154390667`. Candidate installed-package QA passed on a test-signed derivative (source package SHA preserved; derivative SHA `014abc23…`). | Candidate v`0.1.0.0` / SHA `60ab…`; fixed local package and manually selected upload row are bound, but no clean source-origin/commit provenance. | DCA: `ADOPT 1.0.1.0 / 5e21356f…` or `KEEP HISTORICAL 1.0.0.0 / e2ca…` or `HOLD`. Game: `APPROVE candidate` or `HOLD`. Selection changes no config until recorded. Approval does not authorize upload. |
| Store device family | Candidate Windows 10/11 Desktop from `Windows.Desktop` manifest. | Candidate Windows 10/11 Desktop from `Windows.Desktop` manifest. Observation: unchecked before analysis; Partner Center auto-selected it as package rank 1 afterward. This is still an unsaved page state. | Each product: `APPROVE Desktop` or specify a Manifest-compatible choice. |
| Future device-family option | Historical observation showed the “Microsoft decide future device families” checkbox checked; current state must be observed before a future write. | Manual observation after analysis shows the same option checked; not saved. | Each product: `KEEP enabled` / `DISABLE`. |
| Category | Candidate `Productivity` from DCA product purpose. | No approved category evidence in the game record. | DCA: approve/replace. Game: provide exact Store category. |
| Price model and amount | No exact amount supported in the DCA source record. | No exact amount supported in the game source record. | Each product: `one-time paid` / `free` / `subscription`; exact JPY amount or explicit free/subscription terms. Blank means hold. |
| Markets | Historical observation recorded 240 markets; not asserted as current state. | No reliable market selection captured in the game observation. | DCA: `PRESERVE observed 240` or exact list. Game: exact market list or explicit preservation after current read-only observation. |
| Listing languages and copy | JA draft exists; EN is a translation candidate conditional on English UI/support readiness. Copy and disclosures are detailed in DCA sheet. | The UI/source strings found in the current package-aligned local tree are Japanese. A factual JA listing draft can be prepared; no English UI evidence is recorded. | DCA: approve exact JA draft; confirm EN readiness/copy. Game: approve JA-only or confirm EN localization and approve translated copy. |
| Screenshots / artwork | Icon concept approved; listing screenshots remain unapproved. Use genuine DCA runtime captures only. | No approved Store screenshots/assets recorded. The MSIX contains package logos, which do not approve listing screenshots. | Approve the exact captures/assets after visual review, or keep on hold. |
| Privacy / legal / rating | Candidate personal-data answer and IARC type described in DCA sheet; questionnaire answers and public policy URL still need owner confirmation. | Game can store local game progress; no approved privacy declaration, IARC answers, or policy URL recorded in this evidence set. | Review and provide the exact legal declarations, privacy URL, and questionnaire answers for each product. |
| Commercial rights / restricted capability | DCA dependency/commercial evidence is not certified in current record. | `runFullTrust` is technically required by the Electron `Windows.FullTrustApplication` entry and `electron.exe`; source rationale is recorded in the profile. Commercial capability approval is absent. | Provide/approve commercial rights evidence; separately approve the exact `runFullTrust` explanation per product. |
| QA policy | DCA candidate requires product-specific installed-package QA; derivative QA is not automatically promoted to fixed package. | Fixed unsigned MSIX has not passed install/restart/save-restore QA. Test-signed derivative driver is diagnostic only until QA policy is approved. | For each: approve/reject derivative-QA equivalence for the exact source and package hashes; otherwise require exact unsigned package QA on an admissible environment. |
| Packages Save / automation | Current execution profile remains `PLAN_ONLY`; no Save authorization implied here. | Current state is `UPLOADED_ANALYZED_PENDING_SAVE`, Save not clicked, Desktop auto-selected, future-device option checked, known `runFullTrust` warning, no errors. | Game: separately authorize one Save for the exact Product/Draft/SHA only after choosing both device settings. DCA: separately approve exact operation scope. |
| Certification / Publish | Not authorized. | Not authorized. | Remain disabled; separate future explicit approvals required. |

## STRATEGY MARKET 3D current-source and QA distinction

The frozen MSIX SHA is unchanged. Its packaged `app.js`, `city3d.js`, `market-simulation.js`, `desktop/main.cjs`, and `index.html` hashes match the current local source files. They do **not** match the checked-out Git `HEAD` blobs; the source checkout is dirty and has no verified `origin`. This proves correspondence to the current local files, not to a clean, reproducible Git revision. The current candidate's source provenance therefore remains unresolved.

The game runtime driver now targets the installed app via UI Automation and requires visible week/economy change, strategy application, explicit save status, normal close, AUMID relaunch, restored week, continued gameplay, and screenshots. This driver has not yet been executed against the test-signed derivative. Windows Server automated UI and Windows 10/11 visual/DPI review remain separate. None of this establishes that the fixed unsigned MSIX itself installed or passed WACK.

The observed `runFullTrust` warning is the sole warning recorded for the manually uploaded game package. The profile binds this exact warning; unknown warnings/errors must stop. The page state is pending Save, not saved package evidence.

## Evidence-derived versus owner-set values

The following can be collected without making owner decisions: package filename/hash/manifest identity/version/architecture; pinned artifact/run/source identifiers; README and source-confirmed features; languages actually present in the UI; QA steps and receipt hashes; existing Product/Draft identifiers from an authenticated read; and current section statuses. These are evidence fields and remain time/source stamped.

The owner must choose: which DCA version becomes formal (1.0.0.0 or 1.0.1.0); per-product price model and exact price; markets; device-family/future-device choices; category; approved listing text/languages; Store images; privacy/IARC/legal answers; commercial rights and restricted-capability declarations; whether derivative QA satisfies the product QA policy; exact section-scoped Packages Save/upload authority; and publication mode. Certification and Publish always remain separate approvals.

### DCA 1.0.1.0 QA evidence summary (candidate only)

Actions run `46168766181`, artifact `15272478689`, source commit `4ae2574982adf0cfd5aabc31f55f27b555283904`. This is the repaired 1.0.1.0 candidate carrying the default output-path fix. The local frozen MSIX hash was recomputed as `5e21356f6e589cc1075099887b44b63a69d7f6b44742d39a43c6f256ab5a361a`. Test-signing produced a separate diagnostic derivative SHA `014abc23a00a45f3e888b427f272d2d8a13b6d2d8d266f8bf83f9025d1be9266`; the receipt records no changed payload members and only signature-related additions/metadata changes. On Windows Server 2025 Datacenter the derivative installed and launched. Its receipt records PASS for JA/EN switch, CSV compare (7 findings), XLSX compare (9 findings), three default-output files for both comparisons, duplicate/ambiguous CSV column error handling, normal exit, and AUMID relaunch. Screenshots were captured for QA evidence. This is not Windows 10/11 DPI/visual QA, does not make the derivative the Store candidate, and does not prove the original unsigned MSIX itself can be installed. The receipt does not claim game-style save/restore testing.

### Listing-copy drafts

Source-derived Japanese and English draft copy and the screenshot-capture plan are in [Store listing candidates](STORE_LISTING_CANDIDATES_DCA_STRATEGY_MARKET_3D_20261129.md). They are unapproved drafts. QA screenshots and Store listing images are distinct evidence sets; no screenshot is treated as an approved Store asset by generation alone.

## One-reply decision template

```text
DCA formal package: ADOPT 1.0.1.0 / SHA 5e21356f…; or KEEP historical 1.0.0.0 / SHA e2ca6fd8…; or HOLD
DCA device: APPROVE Desktop / replace ____
DCA future device families: KEEP enabled / DISABLE
DCA category: APPROVE Productivity / replace ____
DCA price: one-time / free / subscription; exact JPY ____
DCA markets: preserve historical 240 / exact list ____
DCA listings: JA approve/edit ____; English UI/support ready YES/NO; EN approve/edit ____
DCA images/privacy/IARC/commercial rights: ____
DCA derivative QA policy: accept for source 4ae2574… + package 5e21356f… / do not accept
DCA execution scope: PLAN_ONLY / approve exact section ____

Game package provenance: APPROVE candidate SHA 60ab… / HOLD
Game device: APPROVE Windows 10/11 Desktop / replace ____
Game future device families: KEEP enabled / DISABLE
Game category: ____
Game price: one-time / free / subscription; exact JPY ____
Game markets: ____
Game listing languages/copy: ____
Game screenshots/assets: approve exact set after review / HOLD
Game privacy/IARC answers and public policy URL: ____
Game commercial rights + runFullTrust explanation: ____
Game derivative QA policy: accept for exact source+package hashes / do not accept
Game Packages Save: approve one Save for Store ID 9NF8K3SGQZMK, Draft 1152921505702535862, SHA 60ab… / HOLD

Certification: NOT AUTHORIZED
Publish: NOT AUTHORIZED
```

An approval is persisted only for the named product, exact field/scope, and package/source binding. This document does not change product configuration or perform any Partner Center write.
