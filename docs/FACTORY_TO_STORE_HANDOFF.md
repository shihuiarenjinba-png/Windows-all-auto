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

## no-secret ローカルIdentity返却・MSIX handoff

Factory PR #144 exact HEAD `bbbfcf35fac714916b470178647c9e04ed3dc6ec` の pinned CLI blobs (`tools/build_windows_msix.py`=`5657eb0197c11c1f2d3dba90a9578898dcdadab5`, `tools/msix_handoff.py`=`0af522a214540a412ac3cc85742913c4812aabe5`) を使い、Partner Centerで確認した
approved-identity.json をWindows PC上の外部ファイルとして受け取る経路を追加した。
GitHub Secret APPROVED_IDENTITY_JSON_B64 は作成・設定・読取しない。

Windows-all-auto の作業ツリーから次を実行する。Factory tools checkoutはPR #144の
pinned CLI blobを含むbranch、product checkoutはFocusのPR #94またはFile IntegrityのPR #115のcurrent source branchを指定する。PR #95は旧系統なので、PR #115とのsource divergenceをレビューするまで使用しない。

```powershell
python -m all_auto.bridge_poll `
  --factory-tools-root "C:\work\AI-App-Factory-pr144" `
  --product-root "C:\work\Focus-Session-Desk-current-source" `
  --slug "focus-session-desk" `
  --approved-identity-file "C:\operator\approved-identity.json" `
  --out "D:\qa-handoff\focus-session-desk"
```

- Windows上でのみ実行。Factory tools rootとproduct rootは別々に指定し、両方ともAI-App-Factoryのoriginを確認する。source SHA/branch/request IDはproduct rootだけから取得する。Identityファイルとoutputは両worktree外の絶対パスを指定する。
- symlink/junction、path traversal、重複JSON key、oversize、source/branch/request mismatch、
  Store ID / Publisher / Package Name / four-part Version / Partner Center evidenceの不一致はHOLD。
- Factoryの既存 `--approved-identity-file` CLIへ同じ外部ファイルパスを渡し、
  build前後のbytesを再照合する。MakeAppx build receiptとMSIX SHAを確認し、
  `handoff.json` / `package.msix` / `approved-identity.json` の3点を検証する。
- 製品worktreeはread-only。署名、インストール、Partner Centerアクセス、
  GitHub upload、Store writeは行わない。Secret/tokenも要求しない。
- `local-app-identity-intake.json` は local build handoff receiptのみ。
  `github_artifact_custody` / backlog / local pull / checker / GUI / product E2E は
  すべて未実施のまま false。これはGitHub backlog receiptではない。
- PFN / Package SIDは現在のFactory approved-Identity schemaからMSIXへ伝搬されない。
  ファイルに含まれる場合も形式検査のみで、package/installed registrationとの一致証明ではない。
  推測・自動生成しない。

現在のFocus/Fileはcurrent-source approved Identityとauthoritative four-part Versionが
未受領のため、このコマンドを実製品に実行していない。synthetic fixture testsは
契約検証のみであり、real product MSIXを作った証拠ではない。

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


## local code sync canary

`ops/local_code_sync_manifest_20261130.json` は既存 APP `offline-notes-canary` 1件、source SHA `b83702c8948991cc3bd31745db5df64afaf6010f` のみを固定する単一 canary である。これは公開 source checkout の SHA/custody 確認だけを行い、Focus/File の source sync、Identity、Package、local checker、GUI、product E2E の証明ではない。receipt の `execution_environment` が `LOCAL_WORKSTATION` であることを実機で readback できるまで local code sync receipt は未確認とする。GitHub Actions または hosted Task Scheduler evidence を local PC receipt と扱わない。
