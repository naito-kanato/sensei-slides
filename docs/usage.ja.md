# 使い方・フォルダ構成・テスト

[README に戻る](../README.ja.md)

## 準備

[最新版の zip](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip) を解凍し、できた `sensei-slides` フォルダを AI エージェント（Codex・Claude Code・Antigravity・VS Code の Copilot）で開きます。フォルダの名前は変えてかまいません。

```
sensei-slides/
  how_to_use.html                    使い方のページ
  .agents/skills/sensei-slides/      スキル（Codex・Antigravity・VS Code の Copilot が読む）
  .claude/skills/sensei-slides/      同じスキル（Claude Code が読む）
  .codex/rules/sensei-slides.rules   Codex で、描画とページのサーバーだけを確認なしで動かす決まり
  .setup/準備.bat / 準備.sh          部品を自分で入れるときのスクリプト（AI に任せるなら使わない）
```

- 要るのは Python 3.10 以上です。足りない部品は、AI が聞いてから入れます
- Codex では、フォルダを「信頼する」にします
- PowerPoint があれば、描いて確かめるのに使います。無ければ、pptx から文字の配置を計算して描きます（文字の幅が少し違うことがあります）
- 見直しと確かめは、別の AI（サブエージェント）を起動して行います。起動できない道具では、新しい会話で頼むための1行を渡します

<details>
<summary>今あるフォルダにスキルだけ入れるとき</summary>

```bash
npx skills add naito-kanato/sensei-slides
```

新しい版にするときは `npx skills update sensei-slides`。Node.js が無いときは、zip の中の `.agents/skills/sensei-slides/` を、名前を変えずに写します。

| ツール | 置く場所（プロジェクトの中） |
|---|---|
| Codex・Antigravity | `.agents/skills/sensei-slides/` |
| Claude Code | `.claude/skills/sensei-slides/` |
| GitHub Copilot | `.github/skills/sensei-slides/`（VS Code なら `.agents/skills/` でも可） |

部品は `python -m pip install -r <置いた場所>/requirements.txt` で入ります。Codex で使うなら、`assets/codex/sensei-slides.rules` をそのフォルダの `.codex/rules/` に写します。
</details>

## 頼み方

| したいこと | 言い方の例 |
|---|---|
| 資料から | 「先生スライドでこの PDF をスライドにして」 |
| テーマから | 「先生スライドで〇〇の講座を作って」 |
| 発表用に | 「先生スライドで、20分のゼミ発表のスライドにして」 |
| 次の回 | 「次の回を作って」 |
| 見た目を変える | 「テンプレート4で」「見た目は自由に」（[枠とテンプレート](templates.ja.md)） |
| コメントに答えてもらう | 「コメントに答えて」 |
| ページをもう一度開く | 「ライブで開いて」 |

何も言わなければ、一人でスライドを見ながら原稿を読んで学ぶ講座になります。

## できる物

題の名前のフォルダの中に、次の物ができます。

| 物 | 中身 |
|---|---|
| `<題>.pptx` | スライド。ノート欄に読み上げ原稿と出典 |
| `<題>_原稿.html` | スライドと原稿を並べて読むページ |
| `依頼文.md` | 見る人・話せるようになりたいこと。直してから「これで作り直して」と頼めます |
| `見直し.md`・`確かめ.md` | 2人目・3人目の AI が見つけた所 |
| `下書き/`・`見直し後/` | 直す前の版 |
| `コメント/` | あなたのコメントと、その答え |

## コメントする

渡された番地（この PC の中だけの `http://localhost:…`）をブラウザで開きます。上の「コメント」（または C キー）を押してから、文を選ぶか、図をドラッグで囲むと、コメントを書けます。「コメントに答えて」と言うと、答えが右の一覧に、図も付いて出ます。答えにコメントを重ねることもできます。

ファイルをじかに開いたページは読むだけです（答えは見られます）。

見本で試すとき（リポジトリを落として、その一番上で。AI はつながっていないので、答えは付きません）：

```bash
python tools/try_sample.py            # 日本語の見本
python tools/try_sample.py --lang en  # 英語の見本
```

## 時間とトークン

1回分を作るのに、3人の AI が画像を見ながら働くので、数十分かかり、トークンも多く使います。1回作ったあとに、使っているツールの使用量の画面で割合を見てください。

- 長い資料は、使う章だけを渡す
- 講座の次の回は、新しい会話で頼む（途中の状態はフォルダに残っています）

## フォルダ構成

| 場所 | 中身 |
|---|---|
| `skills/sensei-slides/` | スキル。`npx skills add` や zip で入るのは、この中だけ |
| 　`SKILL.md` | 全体の手順 |
| 　`見直す.md`・`確かめる.md`・`答える.md` | 別の AI への頼みごと（見直し・確かめ・コメントへの答え） |
| 　`枠.md`・`枠/`・`frame.py`・`assets/templates/` | 標準の枠と、番号で選ぶテンプレート |
| 　`check.py` | 描いて、壊れた所（はみ出し・重なり・原稿の抜け）を出す |
| 　`動く図.md`・`assets/jsfig.js` | 答えに付ける、動かせる図 |
| 　`scripts/`・`assets/notes_page/` | 描画、原稿のページ、コメントの受け渡し |
| `samples/` | 見本の原稿のページ（日本語の発表・英語の講座） |
| `docs/`・`how_to_use.html` | 説明 |
| `tests/`・`tools/` | テストと、配る側の道具 |

## テスト

```bash
pip install -r skills/sensei-slides/requirements.txt pytest
python -m pytest -q
```

PowerPoint は使いません。push すると、GitHub Actions が Ubuntu と Windows で走らせます。
