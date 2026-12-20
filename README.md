# CyberWire Discord Digest

学習テーマ、公式技術ブログ、CyberWire の新着を短い日本語の図解にして Discord に届けます。最初の画面で問いと答えが分かり、GIF では図の各部分が順に強調されます。

<img src="docs/digest-preview.png" width="420" alt="ルーターが宛先のIPアドレスから次の送り先を決める図解">

Mac mini で手元の Claude Code や Codex を使う場合は [投稿せずに比較する手順と配信の切り替え](docs/mac-mini.md) を参照してください。

## システム構成

[![CyberWire Discord Digestの構成図](docs/architecture.svg)](docs/architecture.md)

処理フローと外部サービスの役割は[構成図の解説](docs/architecture.md)にまとめています。

## 動作

- 6時間ごと（UTCの `00:17`, `06:17`, `12:17`, `18:17`）にGitHub Actionsで実行
- 公式Transcriptがあれば最優先で利用
- TranscriptがなければRSSの公式音声をGeminiに渡す
- 音声処理に失敗した場合だけ公式Show Notesへフォールバック
- Discordにはタイトル、番組名、公開日、公式リンク、日本語解説、使用した根拠を投稿
- 投稿成功後にだけ `state/episodes.json` を更新し、同じ回の二重投稿を防止

初期基準は次のとおりです。これら以前の回は通常投稿されません。

- CyberWire Daily: Ep 2630（2026-09-04）
- Hacking Humans: Ep 401（2026-09-03）

## 初回設定

### 1. Gemini APIキーを取得

[Google AI Studio](https://aistudio.google.com/app/apikey) でAPIキーを作成します。このキーはチャット、Issue、ソースコードへ貼り付けないでください。

### 2. Discord Webhookを作成

投稿先チャンネルの「チャンネルの編集」→「連携サービス」→「ウェブフック」から新規Webhookを作り、Webhook URLをコピーします。

### 3. GitHub Secretsへ登録

このリポジトリの「Settings」→「Secrets and variables」→「Actions」→「New repository secret」で、次の2件を登録します。

| Secret名 | 値 |
|---|---|
| `GEMINI_API_KEY` | Google AI Studioで取得したAPIキー |
| `DISCORD_WEBHOOK_URL` | DiscordでコピーしたWebhook URL |

### 4. テスト投稿

GitHubの「Actions」→「Podcast Digest」→「Run workflow」を開き、`test_mode` をオンにして実行します。各番組の最新回をテスト投稿しますが、既読状態は変更しません。

テスト投稿を確認できたら設定完了です。以後は新しい回が見つかったときだけ自動投稿されます。

## ローカル実行

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY="..."
export DISCORD_WEBHOOK_URL="..."
python podcast_digest.py
```

最新回を既読状態を変えずに試す場合は `TEST_MODE=true` を追加します。

## 補足

- Geminiは `gemini-4-hydrogen` → `gemini-3.8-flash` → `gemini-3.6-flash` の順で利用します。Hydrogenが503を返した場合に限り、5秒後に1度だけ同じモデルを再試行します。混雑・一時的な障害時やHydrogenが利用できない場合（404）は次のモデルに切り替えます。Liteモデルは使用しません。
- モデル順を変更する場合は `GEMINI_MODELS` 環境変数へカンマ区切りで指定します。Hydrogenと、FlashシリーズのうちLiteを除いたモデルに対応します。
- GitHub Actionsの定期実行は混雑時に遅れることがあります。
- 公開リポジトリでもGitHub Secretsの値はソースコードには保存されません。ただし、ログへキーを出力する変更は加えないでください。
- 無料枠やモデル提供条件は変更される可能性があるため、Google AI Studio側の利用状況も確認してください。

---

# Engineering Digest（MVP）

既存の Security Digest を維持しながら、駆け出しエンジニア向けの学習と実践的な公式技術ブログ解説を追加します。サーバー常駐、Bot token、DB、コマンドは不要です。

| 配信 | チャンネル例 | スケジュール（JST、遅延あり） |
|---|---|---|
| One Concept a Day | daily-learning | 平日 08:07 |
| Engineering Digest | tech-digest | 毎日 19:37、良質な記事がある場合のみ最大1件 |
| Security Digest | 既存のチャンネル | 既存設定どおり6時間ごとに新着確認 |

## 設定

既存の `GEMINI_API_KEY` と `DISCORD_WEBHOOK_URL` は変更不要です。
Discordに新規チャンネルを2つ作り、各Webhook URLをGitHub Actions Secretsに登録します。

| Secret | 役割 |
|---|---|
| `DISCORD_LEARNING_WEBHOOK_URL` | 学習コンテンツ配信 |
| `DISCORD_TECH_WEBHOOK_URL` | テックブログ配信 |

Webhook URLは認証情報です。チャット・ソース・Issueに貼らないでください。Secret未設定の新規定期配信はスキップし、既読状態を変えません。

## 安全なテスト順

1. PRの **Digest CI** が成功することを確認（ネットワークや秘密情報なしで動作）。
2. マージ後、Actions → **Engineering Digest** → Run workflow で kind=`learning`, mode=`dry-run`。記事・GIFまたはPNG・Discord payloadをartifactから確認。Discordには投稿されません。
3. 同様に kind=`tech`, mode=`dry-run`。記事の候補がなければ配信なしが正常です。
4. mode=`test` にするとTEST表記付きの実投稿を1件行い、既読状態は更新しません。
5. 既存の **Podcast Digest** のtest_modeを使ってSecurityのV2表示を確認。
6. 通常の定期配信はmainブランチで有効になります。最初のテスト投稿と通常投稿は同じ内容になり得ます。手動のsendは当日未投稿の場合のみ状態を更新します。

ローカル（Ubuntu: `sudo apt-get install fonts-noto-cjk`、その他OSはNoto Sans CJKのフォントパスを `DIGEST_FONT_PATH` で指定）:

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m engineering_digest learning --mode preview --output out/learning
python -m engineering_digest tech --mode preview --output out/tech
python -m engineering_digest learning --mode dry-run
python -m engineering_digest tech --mode dry-run
```

previewは固定のIPルーティングまたはDatabricksの障害調査の見本をネットワーク・APIキーを使わず生成します。dry-runは実際のAI・情報源を使いますが、投稿せず `out/` に出力します。testは明示的なWebhook送信、sendは本番です。

## 設計と運用

- `configs/curriculum.yaml`: 12週・60テーマ。平日、未投稿の先頭テーマを順番に選択。情報源が取得できない日は状態を更新せず翌日に再試行。カリキュラムは自動ループしません。各回の `focus` で解説の焦点を指定できます。初回のIPルーティングは `illustration` で表紙と各場面を固定し、解説と問いは資料に基づいて生成します。ほかの回の図解はAIが構成します。
- `configs/sources.yaml`: 10の公式ブログ。RSSから7日以内の記事を候補化し、許可された公式ホストの本文を取得。Anthropicは非公式の発見フィードを使うが記事本文は公式ページを参照。
- 最大8件の本文を比較し、AIによる5軸評価で70点以上の最高点1記事だけ配信。宣伝記事・根拠不足は除外。URLの正規化と既存の配信状態で重複を防止。
- 3配信で同じJSON形式を使います。AIが図の見出し・ラベル・各場面の説明を作り、Pillowと日本語フォントで描画します。全体像を最初に示し、続く2〜4場面では1つずつ強調します。データが動く表現は順序がある処理だけに使います。
- GIFを自動再生しなくても、最初のフレームで結論が分かります。場面の説明は代替テキストにも入ります。関係図が適切でない場合は要点の静止画へ、描画できない場合は短いテキストへ切り替えます。
- Discordへは、先に出典リンク付きの短い画像Embedを送信します。添付IDを取得できたら同じ投稿を更新し、Media Galleryの下に開閉できる解説を追加します。更新できない場合、最初のEmbedを保持し重複投稿しません。仕様は [Webhook](https://docs.discord.com/developers/resources/webhook) と [Components](https://docs.discord.com/developers/components/reference) を参照してください。
- preview と dry-run の出力は `slides.gif`（動きがあるとき）、`diagram.png`（静止画）、`post.json`（全文）、`discord-payload.json`（初回の送信内容）、`discord-components.json`（画像付きの更新候補）です。Podcast は `python podcast_digest.py --dry-run` で確認できます。
- 投稿確認（wait=true + message ID）後のみstateへ保存。新しい送信処理は曖昧なネットワークエラーや5xx時に自動再試行しない。Discord送信とGit保存は原子的ではないので、push失敗・タイムアウト時は実際のチャンネルを確認し、同一日/記事を再送しないよう状態を調整してください。
- 定期実行はGitHub Actionsの混雑で遅延する可能性があります。2つの配信workflowは共通concurrency groupを使用。
- 現在の実装ではURLの一致で重複を防止するが、別URLで同一話題の記事の厳密な統合は今後の改善。ユーザーごとの追跡はしない。
- 生成内容の事実性は自動検証だけで完全には保証されません。初期運用で人間のレビューを推奨します。

詳細は [MVP実装計画と運用](docs/engineering-mvp.md) を参照してください。
