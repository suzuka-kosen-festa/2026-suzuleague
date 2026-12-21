# 2026-suzuleague

鈴鹿高専 高専祭2026 ステージイベント「スズリーグ」の進行システム。

テレビ番組「ネプリーグ」の「パーセントバルーン」をベースにしたクイズイベント。
司会と観客は自分のスマホ、出演者は手元の iPad のステージ画面（Scratch）で見る。**同じステージ画面を、入力なしで壇上の電子黒板にも映す**（2026-10-13〜。スタッフの Windows PC をつなぐ）。
進行の中心は裏方PCで動く Python で、どの画面とも Render 上の cloud サーバを介してやり取りする。裏方PCはふだん Jetson Orin Nano で、Jetson が使えないときは Mac に移す（2026-10-24〜）。

> **2026-11-30 時点**：高専祭本番は 11/1 に終わった（優勝はスシタベタイ）。次は **12/3 の高専祭振り返り会**で、アイスブレイクとして**部門対抗モード**を行う。最大10部門が同じ7問に同時に答え、プロジェクターの大画面に全部門の予想と残りバルーンを並べる。計画と作りは [docs/furikaeri/](docs/furikaeri/)。

### 部門対抗モード（振り返り会）の画面

| 画面 | URL | 使う人 |
|---|---|---|
| 大画面 | <https://suzuleague-cloud.onrender.com/board.html> | 会場の全員（プロジェクターに映す。入力なし） |
| 部門の回答ページ | <https://suzuleague-cloud.onrender.com/furikaeri.html> | 各部門の入力係（部門はボタンで選ぶ。待機中の大画面に QR が出る） |
| 司会者画面 | <https://suzuleague-cloud.onrender.com/host.html> | 司会（部門対抗モードのときは自動で部門対抗用の画面に移る） |

### 高専祭本番（1チームずつ5問）の画面

```
司会のスマホ（司会者画面）     ─操作─┐
ステージの端末（ステージ画面） ─回答─┼─▶ cloud サーバ（Render）◀─▶ 裏方PC（Python：進行・採点。ふだんは Jetson）
観客のスマホ（観客ページ）     ─成績─┘     │
   大画面（ステージ画面）◀──── 進行の配信（クラウド変数）──┘
```

| 画面 | URL | 使う人 |
|---|---|---|
| 観客ページ | <https://suzuleague-cloud.onrender.com/suzuleague.html>（QR: [docs/qr/](docs/qr/)） | 観客 |
| ステージ画面（大画面用） | <https://suzuleague-cloud.onrender.com/stage/view/> | 会場の全員（入力なし。壇上の電子黒板につなぐ Windows PC で開く） |
| ステージ画面（出演者用） | <https://suzuleague-cloud.onrender.com/stage/play/> | ステージの出演者（数字キーで回答） |
| 出演者の回答画面（予備） | <https://suzuleague-cloud.onrender.com/player.html> | Scratch が使えないときの出演者（4桁の合言葉が要る） |
| 司会者画面 | <https://suzuleague-cloud.onrender.com/host.html> | 司会（合言葉が要る） |

## ドキュメント

初見の人は上から順に読むのがおすすめ。

| ドキュメント | 内容 | 対象読者 |
|---|---|---|
| [**しくみの図解**](https://htmlpreview.github.io/?https://github.com/suzuka-kosen-festa/2026-suzuleague/blob/main/docs/explainer.html) | システムの仕組みを図で説明（専門用語なし） | **全員（プログラム未経験でも読める）** |
| [docs/status.md](docs/status.md) | 進捗状況・残タスク・高専祭本番の結果・これまでの記録 | 全員（現状把握） |
| [docs/furikaeri/plan.md](docs/furikaeri/plan.md) / [design.md](docs/furikaeri/design.md) | 振り返り会（12/3）の部門対抗モードの計画書と設計書 | 振り返り会の準備をする人 |
| [docs/users.md](docs/users.md) | 使う人（司会・出演者・観客など）と、それぞれが見る画面 | 全員（画面や機能を足す前に読む） |
| [docs/demo/README.md](docs/demo/README.md) | デモ・リハーサルの段取り（端末・準備・本編・困ったとき） | デモやリハーサルをする人 |
| [docs/scratch/README.md](docs/scratch/README.md) | Scratch担当に渡すもの（ステージ画面の作り直しで頼っている名前・問題文リスト・これまでの依頼の経緯） | Scratch担当 |
| [docs/architecture.md](docs/architecture.md) | 全体構成・設計判断の理由・レイヤー構造・データフロー | 全員（まず読む） |
| [docs/game-rules.md](docs/game-rules.md) | ゲームルール・進行ステートの遷移図・採点仕様 | 全員 |
| [docs/protocol.md](docs/protocol.md) | クラウド変数の通信仕様と、スマホ画面が使う HTTPS API | Scratch担当・開発者 |
| [docs/development.md](docs/development.md) | セットアップ・動作確認・既知の落とし穴・本番チェックリスト | 開発者 |
| [docs/messages.md](docs/messages.md) | 相手のある調整の連絡文（Scratch担当・イベント担当へ、Discord にそのまま貼る） | 連絡する人 |
| [docs/day-checklist.html](docs/day-checklist.html) | 当日チェックリスト（印刷用のA4・1枚） | 当日の裏方・司会 |
| [**司会・進行マニュアル**](docs/manual/スズリーグ_司会・進行マニュアル.pdf)（PDF） | 司会者画面の使い方・開演前の準備・本番の進め方・困ったとき（実際の画面の写真つき） | イベント責任者・司会 |
| [**出演者マニュアル**](docs/manual/スズリーグ_出演者マニュアル.pdf)（PDF） | ルールと、ステージの iPad で答える方法（予備のスマホ画面も） | 出演者 |
| [docs/イベント責任者作成の企画書.md](docs/イベント責任者作成の企画書.md) | イベントの企画書（ルール・タイムテーブル・台本） | 全員 |

「しくみの図解」の実体は [docs/explainer.html](docs/explainer.html)。
GitHub上でクリックするとHTMLのソースが表示されてしまうので、
表のリンク（htmlpreview経由）から開くか、クローン後に
`open docs/explainer.html`（Windowsは `start docs\explainer.html`）で開く。

## クイックスタート

[uv](https://docs.astral.sh/uv/) が入っていればすぐ動く。

```bash
uv sync
uv run pytest        # テスト実行

# ネットにつながずに進行だけ試す。ブラウザで http://localhost:8000/host を開くと司会者画面で操作できる
uv run suzuleague --offline --web
```

ダッシュボードで `n`（next）を打つか、司会者画面の「次へ」を押すとゲームが1段階ずつ進む。

本番の cloud サーバにつなぐときは、Mac で `launcher/スズリーグ.app` を開き、動かす場所（ふだんは「Jetson」）と「デモ」か「本番」を選べば、
ターミナルを使わずに起動できる（操作はすべて司会者画面で行う）。Jetson で動かす手順は
[docs/development.md の「Jetson で動かす」](docs/development.md#jetson-で動かす)。
スマホから操作する手順（合言葉の設定など）は
[docs/development.md の「司会者画面」](docs/development.md#司会者画面スマホで進行を操作する)、
デモの段取りは [docs/demo/README.md](docs/demo/README.md) を参照。

## ソース構成

| ファイル | 役割 |
|---|---|
| `src/suzuleague/models.py` | ドメインモデル (Question/Team/RoundResult) |
| `src/suzuleague/questions.py` | 問題セット管理（コード内管理）・Scratch貼り付け用エクスポート |
| `src/suzuleague/engine.py` | ゲーム進行ステートマシン・採点（通信非依存の純ロジック） |
| `src/suzuleague/protocol.py` | クラウド変数プロトコルのエンコード/デコード |
| `src/suzuleague/cloud.py` | クラウド変数の接続ブリッジ（送信・受信・resync・ping応答） |
| `src/suzuleague/controller.py` | 進行操作の窓口（CLI・司会者画面・Scratch・出演者の回答を直列化） |
| `src/suzuleague/host.py` | 司会者画面・回答画面の中継（Render 経由）・出演者の合言葉・予備サーバ |
| `src/suzuleague/host.html` / `player.html` | 司会者画面・出演者の回答画面 |
| `src/suzuleague/publish.py` | スマホ向けの画面と大画面（6ページ）の `server/public/` への書き出しと本番との照合 |
| `src/suzuleague/stage.py` | ステージ画面（大画面用・出演者用）を Scratch のプロジェクトから作り、書き出す・本番と照合する |
| `src/suzuleague/stage_result.py` | ステージ画面の全体結果（残りバルーン・順位・優勝）とチーム名の札。絵も SVG でここから作る |
| `src/suzuleague/sb3.py` | Scratch のプロジェクトのブロックを組み立てる道具（`stage.py` が使う） |
| `tools/stage-packager/` | ステージ画面を HTML に書き出す TurboWarp Packager（Node.js。`stage.py` が呼ぶ） |
| `tools/stage_check.py` | 書き出したステージ画面を、手元のサーバと自動操作のブラウザで通しに動かして確かめる（Playwright） |
| `tools/system_check.py` | 全部の画面（司会者画面・観客ページ・予備の回答画面・ステージ画面）を開き、4チーム20問を通して確かめる |
| `src/suzuleague/battle.py` | 部門対抗モードの進行・採点・順位（全部門が同じ問題に同時に答える） |
| `src/suzuleague/battle_host.py` | 部門対抗モードの、画面に渡す状態と操作の実行 |
| `src/suzuleague/battle_app.py` | 部門対抗モードの起動（`uv run suzuleague --battle`） |
| `src/suzuleague/board.html` / `furikaeri.html` / `furikaeri-host.html` | 部門対抗モードの大画面・部門の回答ページ・司会者画面 |
| `src/suzuleague/savefile.py` | 進行の保存と、裏方PCを起動し直したときの途中からの再開 |
| `src/suzuleague/labels.py` | ステートの表示名（CLIと画面で共通） |
| `src/suzuleague/dashboard.py` | 起動とCLIダッシュボード（中継・予備サーバも立ち上げる） |
| `src/suzuleague/sim_scratch.py` | Scratch側シミュレータ（開発用） |
| `src/suzuleague/teams.py` | チーム構成の読み込み（名前・メンバー・登場順） |
| `src/suzuleague/audience.py` | 観客ページの生成（問題文を埋め込む） |
| `src/suzuleague/audience_template.html` | 観客ページ（自己採点・観客ランキング・全体結果） |
| `src/suzuleague/loadtest.py` | 同時接続数・観客ランキングの一斉送信の負荷テスト（開発用） |
| `server/` | cloud サーバ（Node.js）。クラウド変数の中継・司会者画面と回答のAPI・画面の配信。Render で稼働 |
| `tests/` | ユニットテスト（ネットワーク不要。342件） |
| `launcher/` | ダッシュボードの起動アプリ（`スズリーグ.app`）とターミナル版（`*.command`）。`jetson.sh` は Jetson の遠隔操作 |
| `docs/scratch/` | Scratch担当に渡すもの（ステージ画面の作り直しで頼っている名前・問題文リスト） |
| `docs/qr/` | QRコードと印刷用ページ |

## 開発体制

- このリポジトリ: Python / scratchattach / uv と、スマホの画面（HTML）
- cloud サーバ: [`server/`](server/README.md)（TurboWarp の cloud-server を直したもの。Node.js。Render で稼働。
  2026-12-21 に [inouekoshi/cloud-server](https://github.com/inouekoshi/cloud-server) から移した。それより前の履歴は元のリポジトリにある）
- Scratch側: 別担当者が開発（本番プロジェクト [`1364239598`](https://scratch.mit.edu/projects/1364239598/)）。絵・音・演出はそのまま使い、裏方PCとやり取りする部分だけを入れ替えて Render から配る（`uv run python -m suzuleague.stage`）
- 作業は main に直接コミットして push する（`src/suzuleague/` か `server/` が変わる push は、そのまま本番にデプロイされる）
- 連絡・相談はDiscordで随時
