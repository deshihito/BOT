# AGO CODE HARNESS

DeepAI Code の free (unmetered) モデルだけで回すコーディングエージェント。設計は [DESIGN.md](DESIGN.md)。

**提供形態は Web サービス（決定）**。Web 版の設計（サンドボックス、モデルゲートウェイ、出荷ゲートの3分割、GitHub 連携、ジョブキュー）は DESIGN.md §1.6。Web アプリは実装済み（下記）。公開ホスティング先は未決。

## Web サービスとして起動する

```bash
DEEPAI_API_KEY=... DISCORD_CLIENT_ID=... DISCORD_CLIENT_SECRET=... \
GITHUB_CLIENT_ID=... GITHUB_CLIENT_SECRET=... \
AGO_WEB_BASE_URL=https://<公開URL> \
python3 ago_harness.py web --port 8765
```

`AGO_WEB_BASE_PATH=/code` を付けると `/code` 配下で配信できる（agobot.app 組み込み時はこの形。Next 側 rewrites で `localhost:<port>/code` へ中継する、TACT-AIM と同じ方式）。

- ログインは Discord 必須。GitHub はユーザーごとにコネクタ式で接続し、その権限範囲でのみ clone / push / PR する
- ジョブはワーカープロセスで実行され、ワーカーの環境には DeepAI キー・GitHub トークン・Discord シークレットのいずれも渡らない。モデル呼び出しはモデルゲートウェイ経由（run ごとのトークン＋free-only をサーバー側で強制）
- PR 作成は出荷ゲート経由のみ：diff の秘密情報スキャン、`.github/workflows/` の変更拒否を通過したものだけが push される
- データは `AGO_WEB_DATA`（既定 `./web-data`）配下の SQLite＋ワークスペースに保存される。GitHub トークンを含むため、このディレクトリは秘密として扱うこと
- クォータ（暫定値、環境変数で変更可）：同時実行 全体3 / ユーザー1、`AGO_WEB_DAILY_TASKS` 既定 20/日
- テスト用：`AGO_HARNESS_FAKE_MODEL=1` でスクリプト化されたフェイクモデル、`AGO_HARNESS_DEV_LOGIN=1` で開発用ログインが有効になる（本番では絶対に有効化しない）

## 使い方

```bash
cd ~/workspace/ago-harness

# free モデル一覧（premier は設計上出てこない）
python3 ago_harness.py models

# タスク実行（対象プロジェクトで作業ブランチを切ってから編集する）
python3 ago_harness.py run "直してほしい内容" --dir /path/to/project
python3 ago_harness.py run "調査だけ" --dir /path/to/project --mode plan

# 設定UI（http://127.0.0.1:8765/ 、エージェント/サブエージェントの細かい設定と実行）
python3 ago_harness.py ui --dir /path/to/project

# セッション一覧 / 設定の表示・初期化
python3 ago_harness.py sessions --dir /path/to/project
python3 ago_harness.py config init
```

## 認証

DeepAI のキーは次のどちらか：
- 環境変数 `DEEPAI_API_KEY`（または `DEEPAI_CODE_API_KEY`）
- Muse 内で実行する場合は登録済みコネクタ `custom.deepai-code` の資格情報を自動で使う

キーがファイルやログ、モデルの見える場所に出ることはない。

## 実装済み

- エージェントループ（ネイティブ tool call、ステップ上限、同一エラー打ち切り、不正引数の自己修正）
- ツール: read_file / write_file（新規のみ）/ edit_file（完全一致）/ search_code / run_command / web_search（Bing、DDG フォールバック）/ web_fetch（SSRF ガード付き）
- guard: パス脱出禁止、.env・鍵・認証情報の読み取り拒否、run_command の環境から資格情報を除去
- free-only ガード: `/models` から動的判定し、premier は `--model` 指定でも実行段で遮断（フェイルクローズ）
- モード: plan / accept-edits / auto
- 成果物: 実行ごとに `.ago-harness/runs/<時刻>-<タスク>/` へ task.md / walkthrough.md / diff.patch（plan モードは implementation_plan.md）
- セッション保存と一覧（`.ago-harness/sessions/`）
- サブエージェント: プロファイル制（researcher / implementer / reviewer が既定）、`delegate_task` で git worktree 隔離実行
- 設定UI: メイン/サブエージェントのモデル・ステップ・max_tokens・使用ツール・追加 prompt・有効化を編集、全体設定（並行数、打ち切り、タイムアウト、Web検索 ON/OFF）、UI から実行＋ログ表示
- 設定ファイル: `ago-harness.config.json`（CLI と UI で共有）

## 未実装（設計のみ）

- セッションの履歴を引き継ぐ再開（保存と一覧は実装済み、会話の継続は未配線）
- 出荷ゲート（push/PR の決定的スクリプト。DESIGN.md §6 第2段）
- MCP 受け口、ルール/ワークフロー、ブラウザ検証、リモート実行（Phase 3）

## テスト

```bash
python3 -m unittest discover -s tests   # 14件（ネットワークなし）
```
