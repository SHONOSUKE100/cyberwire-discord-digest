# Mac mini で Claude Code または Codex を使う

通常配信は GitHub Actions と Gemini Hydrogen で動きます。この手順は、同じ編集ルールと描画処理を使い、原稿を手元の CLI で作りたい場合に使います。CLI 経由でも公開資料は各社のサービスに送られ、契約に応じて利用枠を消費します。

## 投稿せずに見比べる

Python 3.12 と、ログイン済みの Claude Code（2.1.248 以降）または新しい Codex CLI が必要です。リポジトリのルートで実行します。比較には Webhook も Gemini キーも使いません。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# 同じ未配信テーマで、使える方だけ実行してもよい
python -m engineering_digest learning --provider claude --mode dry-run --output out/claude
python -m engineering_digest learning --provider codex --mode dry-run --output out/codex
open out/claude out/codex
```

`slides.gif` で1枚目の分かりやすさ、`post.json` で原文にない断定がないかを確認します。図解が成立しない場合は `diagram.png` または短文になります。Mac ではヒラギノ角ゴシックを自動検出します。必要なら `DIGEST_FONT_PATH` と `DIGEST_BOLD_FONT_PATH` に日本語フォントファイルのパスを指定できます。

```bash
python -m engineering_digest tech --provider claude --mode dry-run --output out/tech
python podcast_digest.py --provider codex --dry-run
```

技術記事では選定と編集の両方に指定した CLI を使います。対象になる記事がない日は生成しません。Podcast のローカル版は番組ごとに最新の公式 Transcript を使い、取得できないときは公式 Show Notes に切り替えます。どちらも利用できなければ投稿しません。Gemini 版は従来どおり音声にも対応します。

## 配信を移す場合

既存の Actions による配信が必要な間は、Mac 側を dry-run にしてください。GitHub Actions のシークレットはローカルに同期されません。

1. GitHub の Settings → Secrets and variables → Actions → Variables で、リポジトリ変数 `DIGEST_RUNNER` を `mac` にすると、2本の定期ワークフローがスキップされます。手動実行は残ります。実行中の処理が完了してから `git pull --ff-only` で最新の配信状態を取得します。
2. 投稿プロセスだけに必要な Webhook の環境変数を渡します。学習は `DISCORD_LEARNING_WEBHOOK_URL`、技術記事は `DISCORD_TECH_WEBHOOK_URL`、Podcast は `DISCORD_WEBHOOK_URL` です。Keychain などを使い、URL をリポジトリ、プロンプト、コマンド履歴、ログに書かないでください。
3. 以下は**実際に投稿する**コマンドです。定期化する場合は launchd で作業ディレクトリ、仮想環境の Python の絶対パス、CLI の PATH を明示します。CLI には一時作業ディレクトリと必要最小限の環境変数を渡し、Discord への送信は Python が行います。

```bash
.venv/bin/python -m engineering_digest learning --provider claude --mode send
.venv/bin/python -m engineering_digest tech --provider codex --mode send
.venv/bin/python podcast_digest.py --provider claude
```

同時に2つの配信処理を走らせないでください。Mac から GitHub Actions に戻すときは、最初に Mac の定期実行を止め、ローカルの `state/` の変更のみを確認して main に反映し、その後で `DIGEST_RUNNER` を解除します。送信結果が不明なときは、再実行前にチャンネルの最新の投稿を確認します。

CLI 仕様は [Claude Code のコマンド一覧](https://code.claude.com/docs/en/cli-reference) と [Codex の非対話実行](https://developers.openai.com/codex/noninteractive/) にあります。
