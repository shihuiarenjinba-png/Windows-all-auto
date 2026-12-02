# Factory → Windows-all-auto → ローカルWindows 受け渡し設計

## 目標
アプリとゲームのFactoryが開発・テストを完了したら、MSIX候補・証拠・SHAをGitHub Actions Artifactとして渡す。
Windows-all-autoが自動取得・検証し、ローカルPCが引き取り、実機QA・商品登録工程へ移す。
**リポジトリにMSIXをコミットしない。ローカルにもHOLD品や同一パッケージを無制限保存しない。**

## 実装済みのデータ経路

1. Factory: Windows Runnerの .github/workflows/msix-export.yml。
   products/<slug>/main.py と公式確認済み approved-identity.json、PNG画像がそろった時だけ
   tools/build_windows_msix.py がPyInstaller→MakeAppxで unsigned QA MSIXを作る。
2. Factory: tools/msix_handoff.py が package.msix + handoff.json を生成。
   名前 factory-msix-handoff-<slug> のGitHub Actions Artifactとして最大5日保存。
3. Windows-all-auto: .github/workflows/factory-msix-intake.yml が毎時12,27,42,57分 (UTC) に確認。
   Factory用read-only tokenで新着artifactをダウンロードし、
   all_auto/handoff_bridge.py がMSIX内のIdentity、SHA、出所/ソースSHAを照合。
   ops/factory_handoff_ledger.json のArtifact IDで再取込を防止。
4. 受信合格品だけを verified-msix-local-qa-<run> として2日保存。
5. Windowsローカル: scripts/local_handoff_pull.py が gh CLI経由で受信済みArtifactを取得。
   複数Artifactの取りこぼし対策、同一SHAの重複回避、20パッケージ/2GiB上限。
   scripts/register_local_qa_pull.ps1 を所有者が明示実行した場合のみ
   タスクスケジューラに15分ごとの取得処理を設定。

## 初回に必要な設定

- Windows-all-auto の Settings → Secrets and variables → Actions:
  FACTORY_READ_TOKEN (Factory各repoに actions:read、AI-App-Factoryには contents:read も許可した fine-grained token。現行sourceの approved-identity.json を exact commit から読むために必要)。
  チャットやリポジトリへトークン文字列を書かない。
- Factoryの開発ブランチに実際の products/<slug>/main.py と
  products/<slug>/manifest.json が存在すること。
- 製品Identityが確定後、products/<slug>/store/approved-identity.json に
  reviewed:true / source:"partner_center" / store_id / name / publisher / version を記入し、
  対象の製品の画像資産 StoreLogo.png, Square150.png, Square44.png を入れる。
  これは実際にPartner Centerから確認した値のみ。推測・テスト用IDの転用は禁止。
- ローカルWindowsで gh CLIログイン後、
  python -m scripts.local_handoff_pull --target "<承認済みQA保管フォルダ>"
  を実行。無人実行を希望する場合だけ PowerShell登録スクリプトを実行する。

## 未完成で必ず止める工程

**現在のFactoryは依然として15分ごとの連続開発が稼働していない。**
製品コードの自動生成を本流へ反映するループ、実際のモデル生成実験、
商品IDの新規予約、認証済みMSIX署名、実機インストール、UI操作/スクリーンショット、
価格設定、セキュリティ確認、正式なMicrosoft Store提出は別工程。

新規製品のStore Identityが未確定なら先に新製品名予約・ID確認が必要。
本来は「Factoryで製品企画/コード生成 → Windows-all-autoで新製品登録とIdentity取得
→ Factoryへ承認済みIdentity返信 → Windows MSIX生成 → 受信 → ローカルQA
→ Windows-checker → Windows-Automator → 正式申請」という二段階経路が必要。
**Identity返却の自動実装はまだない。未登録製品はMSIXビルドをHOLDする。**

## 品質・経費・権限

- QA_UNSIGNEDはStoreへの実提出可能状態を意味しない。署名/WACK/Store審査は別途必要。
- ZIPとしてのMSIXフォーマット検査はインストール・起動成功の証明ではない。
- 完全なStore入力情報とセキュリティの本人確認なしで送信してはならない。
- 商品生成/ローカル取得は原則AI不要。Codexは開発・改修時だけ。Ollamaは任意。
- Actionsには実行時間/Artifact保管コスト、APIには利用料・制限がある。無限無料ではない。
- 15分GitHub scheduleはbest effort。遅延・欠落がある。
- 大量投入時、Artifact/製品のSHA・状態を管理し、UNKNOWNは自動再送しない。

## 実証状況の区別

「Python契約テストPASS」→「GitHub Actionsスクリプト起動PASS」→
「初めて実MSIXをFactoryから転送し中央のArtifactへ保存PASS」→
「ローカル実機MSIX動作/画像取得PASS」→「Partner Center下書き保存PASS」→
「審査提出PASS」を別々に報告する。下流を推測でPASSへ昇格させない。


## Private MSIX ingress contract — 2026-12-02

scripts/private_msix_ingress.py now defines the **contract only** for the missing local MSIX → private backlog edge.

- The input binds product slug, Factory repository/branch/source SHA, deterministic request ID, MSIX_OR_PWA_APP registration type, approved four-part Version, package SHA-256 and the MakeAppx builder receipt.
- The destination must be explicitly approved, private and create-only. The reservation key binds product + request + source; the object path additionally contains the package SHA-256.
- An identical replay returns EXISTING_VERIFIED without another write. Different bytes or tuple values under the same reservation return CONFLICT. A separate download/readback must match the uploaded bytes exactly.
- Dry-run performs zero writes and zero reads. Authentication/transport errors fail closed without echoing exception text or credential material.
- Tests use an in-memory fake transport only. No production GitHub Actions artifact adapter, private destination, credential, self-hosted runner, or live upload is configured. Do not substitute a public repository or Release, and do not create a GitHub Secret to bypass this gap.

This contract does not build a product MSIX and does not advance the Focus/File gates. Their current-source approved Identity and authoritative four-part Package Version are still missing. A future production adapter requires an approved private destination and explicit authorization for create-only upload plus independent download/readback.

## Operational readback — 2026-12-02 00:32 JST

The existing Factory-origin transport is already implemented by `.github/workflows/factory-msix-intake.yml`, `all_auto/bridge_poll.py`, `all_auto/handoff_bridge.py`, `scripts/local_handoff_pull.py`, and `scripts/local_checker_queue.py`. The separate `scripts/private_msix_ingress.py` fake-transport contract is an optional alternative for locally-originated packages; it is not a prerequisite for the Factory Actions Artifact route.

A live scheduled intake run confirms the current operational blocker:
- Run 46570735438, job 142380954976, 2026-12-01 12:44:39 JST.
- The job log shows `FACTORY_READ_TOKEN` empty and prints `HOLD: configure secret FACTORY_READ_TOKEN (actions:read on Factory repositories)`.
- The Factory transfer, local-QA artifact republish, and artifact-ledger checkpoint steps were all skipped.
- The current `ops/factory_handoff_ledger.json` contains an empty `processed_artifacts` list.
- The prior run 46423368001 shows the same empty-secret HOLD.

The product-side gate is earlier still. Focus PR163 exact source `dd052a8bf91cb468a885f0d3109bdf86c08715b2` has no approved Identity file and no authoritative four-part Version. Its observed export probe (run 46604163688, on earlier branch commit `c3a8fbf4d36e986ea26a48704df5a1b0444cfc06`) returned `MSIX_SELECTION_HOLD: approved Identity absent`; this is branch evidence, not an exact-current-source run. File Integrity PR160 exact source `632d68e490cdc7ef4eaff90791c4411015c9d47d` has the same missing Identity/Version state; exact-source export run 46415816443 returned the same HOLD and skipped product MakeAppx.

There is one further producer/consumer dependency after official Identity and Version are available. The current Factory `tools/msix_handoff.py` blob `0973f2b411287e6c82ca9dcc5a48c0673d0ebdeb` emits only `handoff.json` and `package.msix`. Windows-all-auto's current APP consumer requires those plus the exact `approved-identity.json` bytes and `approved_identity_file_sha`. Factory producer PR144 contains that bundle contract but remains a separate Draft and is not integrated into the current Focus PR163 or File PR160 branches. This is an owner-00 dependency; lane 36 must not duplicate or take over Factory producer work.

Therefore the actual sequence is: official source-bound Identity + Version → owner-00 producer bundle integration → real product MSIX → configure `FACTORY_READ_TOKEN` (actions:read on Factory repositories and contents:read on AI-App-Factory) → existing Factory artifact intake → local pull → Windows-checker → GUI and independent evidence. No token value belongs in chat or source control.
