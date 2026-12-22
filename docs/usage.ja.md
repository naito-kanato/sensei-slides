# 使い方・フォルダ構成・テスト

[README に戻る](../README.ja.md)

画面つきの説明は [how_to_use.html](../how_to_use.html) にあります（ダウンロードしてブラウザで開く）。

## 使い方

必要なもの：Python 3.10 以上と、AI エージェント（Codex・Claude Code・Antigravity・GitHub Copilot のどれか）。描画検査は PowerPoint を使わない描画（pptx から文字の配置を計算する）で行うので、PowerPoint が無くても検査まで進みます。
**Windows 版 PowerPoint** があれば、仕上がった回に PowerPoint でも描いて確かめ、原稿のページの画像も PowerPoint で作ります（無ければ、LibreOffice があればそれで、無ければ同じ描画で作ります。最後は画像を目で確かめます。Mac・Linux ではまだ試していません）。図の日本語フォントは Meiryo / Yu Gothic を第一に、無ければヒラギノ・Noto Sans CJK を使います。

### 1. 一式をダウンロードして解凍する

スキルを入れ終わった作業フォルダの一式 **`sensei-slides.zip`** を解凍します。**[最新版をダウンロード](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip)**（[Releases](https://github.com/naito-kanato/sensei-slides/releases) の一覧から、前の版も選べます。リポジトリからは `python tools/make_starter.py` で作れます）。
フォルダの名前は変えてかまいません（「発表」「講座」など）。中身はこうです。

解凍すると `sensei-slides` フォルダができ、その中にそのまま入っています（解凍ツールで「ここに展開」を選ぶと、いまのフォルダに広がるので、先にフォルダを作ってから）。

```
sensei-slides/
  how_to_use.html                    使い方のページ（ダブルクリックでブラウザが開く。右上で日本語・英語）
  .agents/skills/sensei-slides/      スキル（Codex・Antigravity・VS Code の Copilot が読む）
  .claude/skills/sensei-slides/      同じスキル（Claude Code が読む）
  .codex/rules/sensei-slides.rules   Codex で PowerPoint を使う3つの作業だけを、確認なしで動かす決まり
  .setup/準備.bat / 準備.sh          自分で準備するときのスクリプト（AI に任せるなら使わない）
```

### 2. 準備は AI に任せてよい

頼むと最初に、部品と PowerPoint・フォントがそろっているかを確かめ、足りない部品は、入れてよいかを聞いてから作業フォルダの仮想環境（`.venv`）に入れます（数分、最初の1回だけ）。
自分で先に済ませるなら `.setup/準備.bat` をダブルクリックします（Mac / Linux は `sh .setup/準備.sh`）。仮想環境にするのは、ほかの作業の Python の部品と版がぶつからないようにするためです。

### 3. フォルダをエージェントで開いて頼む

Codex・Claude Code・Antigravity・VS Code の Copilot でこのフォルダを開き、「〇〇の講座を作って」「〇〇.pdf のスライドを作って」と頼みます。
仮想環境を「有効」にしてから起動しなくてかまいません。スキルが、そのフォルダの `.venv` の Python を使います。
Codex では、そのフォルダを「信頼する」にします（`.codex/rules/` の決まりが読まれ、描画の検査・PDF の書き出し・原稿のページ作りと、コメントへの答えのライブ（この PC の中だけのサーバー）だけがサンドボックスの外で動きます）。
GitHub Copilot の CLI で使うときは、`.agents/skills/sensei-slides` を `.github/skills/sensei-slides` に写します。
スキルを新しくするときは、新しい一式の `.agents`・`.claude`・`.codex` と `how_to_use.html` で置き換えます（`_work/`・作ったスライドはそのまま）。

手順書は、特定のエージェントに頼らない中立の言葉（【質問】【別のエージェント】など）で書いてあります。
ツールごとに何に当たるかは、`references/agents.md` の**対応表**にまとめてあり、エージェントは最初にそれを読みます。
モデルは、あなたが選んだメインのモデルで全部を進めます（別のエージェントにも、勝手に重いモデルを選びません）。ほかのモデルを使いたいときは、頼むときに言ってください。
Codex・Claude Code・Antigravity・GitHub Copilot CLI で、短いデッキ（講義メモから）や講座の1回（テーマだけから）を、手順書どおり最後まで（描画の検査・レビューの記録・原稿のページ・渡す前の確認まで）作れることを確かめています。
軽量のモデルは非推奨です。最後まで作れはしましたが、図の中身が薄く、資料にない仕組みを簡単にしすぎる所がありました。使うときは、図と事実を自分で確かめてください。

<details>
<summary>自分のフォルダにスキルだけ入れるとき</summary>

今あるフォルダで使うなら、そのフォルダで次の1行を走らせます（Node.js が要ります）。使うツール（Codex・Claude Code など）を聞かれるので選びます。

```bash
npx skills add naito-kanato/sensei-slides
```

入るのはスキル（`skills/sensei-slides/` の中身）だけで、README・docs の画像・テストは入りません。新しい版にするときは `npx skills update sensei-slides` です。

Node.js が無いときは、一式の zip を解凍し、中の `.agents/skills/sensei-slides/` を、使うツールの場所に **`sensei-slides` という名前のまま**写します。フォルダ名を変えると読み込まないツールがあります。

| ツール | 置く場所（プロジェクトの中） |
|---|---|
| Codex | `.agents/skills/sensei-slides/` |
| Claude Code | `.claude/skills/sensei-slides/` |
| Antigravity | `.agents/skills/sensei-slides/` |
| GitHub Copilot | `.github/skills/sensei-slides/`（VS Code なら `.agents/skills/` でも可） |

そのあと、スライドを作るフォルダで仮想環境を作って部品を入れます（`requirements.txt` の場所は、置いた場所に合わせる）。

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r .agents\skills\sensei-slides\requirements.txt
```

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r .agents/skills/sensei-slides/requirements.txt
```

スキルの中の `assets/starter/準備.bat` をそのフォルダの `.setup/` に写してダブルクリックしても同じです。Codex で使うなら、`assets/codex/sensei-slides.rules` をそのフォルダの `.codex/rules/` に写します（全部のフォルダで使うなら `~/.codex/rules/`）。
仮想環境を使わずに、ふだんの Python に `pip install -r requirements.txt` で入れても動きます（`.venv` が無ければ、ふだんの Python を使います）。
</details>

エージェントがコマンドのたびに許可を求めてくるのが手間なら、`references/agents.md` の「許可リスト」にある行を、エージェントの設定の許可リストに登録します（`python` だけ、のような広い登録はしません）。

見本のスライドを自分で組むとき（スライドを作るフォルダで。組んだ物は、そのフォルダの `sensei-slides-example/` にでき、スキルのフォルダには何も足しません）：

```bat
.venv\Scripts\python .agents\skills\sensei-slides\scripts\build_example.py zemi
```

```bash
.venv/bin/python .agents/skills/sensei-slides/scripts/build_example.py zemi
```

`zemi` は発表の見本、`course` は講座の見本（英語の見本は `zemi_en`・`course_en`）。最後に、できたスライド（.pptx）の場所が出ます。スキルを別の場所に置いたときは、`.agents/skills/sensei-slides` をその場所に変えます（このリポジトリからなら `skills/sensei-slides`）。

## 原稿のページとコメント

原稿のページで疑問点にコメントして「コメントに答えて」と言うと、答えが同じページの右のサイドバーに、コメントと1組で入ります（「スライドで答えて」と頼めば答えのデッキにもできます）。渡されるときのアドレス（URL。この PC の中だけの `http://localhost:…`）でページを開いておけば、開いたまま答えが出ます（ライブ）。コメントと答えは講座フォルダ（資料フォルダ）の中の `コメント/` に保存され、ページのファイルにも写しが入るので、ファイルで開いても全部読めます（ファイルで開いたページは読むだけ）。

**見本で試す**（ライブ。リポジトリを落として、その一番上のフォルダで。Python 3.10 以上だけで動きます）：

```bash
python tools/try_sample.py   # 見本を一時のフォルダに写して、ライブで開く（ブラウザが開く）
```

止めるのは、その画面で Ctrl+C です。

## トークンの使い方（費用の目安）

このスキルは、1デッキを作るあいだに、資料の読み込み・構成案・事実の確かめ・図の描き直し・描画の検査のやり直しを行うので、**トークンをまあまあ使います**。
目安は次のくらいです。

| 作業 | 使ったトークン |
|---|---|
| 約50頁の論文をまるごと読ませたとき | 約18万 |

自分の使い方で何本作れるかは、ツールと時期で変わります。1デッキ作ったあとに、ツールの使用量の画面で割合を見て判断してください。下の工夫で使用量を減らせます。

- **メインのモデルは、標準くらいのものにする**。別のエージェントもメインと同じモデルで動くので、いちばん重いモデルにすると全部が重くなる
- **1回のデッキは本文10〜15枚くらいに収める**。長い資料は節や章で分けて、何回かに分ける
- **資料は使う章だけ読ませる**。教科書や論文をまるごと渡さない
- **講座の次の回と、コメントへの答えは、新しい会話で頼む**。前の回の長い会話を読み直さずに済む（途中の状態は講座フォルダに残る。ライブのページは会話を閉じても開いたまま使える）
- **発表の続きもの（教科書の次の節など）は、同じ会話で作ってよい**
- **1回で使ってよいトークンには上限がある**（オプション「トークンの上限」。超えると止まって、続けてよいかを聞く）
- **構成案の確認は「任せる」にしない**。できたあとで構成から作り直すのが、いちばん高くつく
- **上限に近づいたら区切る**。作業フォルダ（`_work/`）に途中の状態が残るので、上限が戻ってから「続きを作って」と頼めば続けられる

## フォルダ構成

スキル（入れる人に届く物）は `skills/sensei-slides/` の中だけです。この説明で `scripts/…`・`references/…` のように書いたスキルの中の場所は、そこからの場所です。

| 場所 | 中身 |
|---|---|
| `skills/sensei-slides/` | スキル。下の `SKILL.md`〜`examples/` と `requirements.txt`・`LICENSE`（`npx skills add` や一式の zip で入るのは、この中だけ） |
| `SKILL.md` | スキル本体（AI が読む手順書）。入口の「発表か講座か」と、スライドを作る手順 |
| `references/course.md` | 講座の手順（ヒアリング・地図・設計メモ・レビュー・コメントから次の回へ） |
| `references/` | ほかに、書式ガイド・図のガイド・レビューの手順と雛形・構成案と図の実例と、ときどき使う流れ（コメントへの答えとスライドの回答デッキ `answer-deck.md`・続きもの `series.md`・テンプレートを作る `templates.md`） |
| `assets/` | スライドのテンプレート、講座の README と設計メモの雛形、配布の一式の準備のスクリプト 準備.bat・.sh（`assets/starter/`）、Codex の決まり（`assets/codex/`） |
| `scripts/` | `zemi/`（スライドの部品）、`figkit.py`・`figlib.py`（図）、`check_layout.py`・`render_check_py.py`・`render_check.ps1`（描画検査）、`notes_html.py`（原稿のページ）、`comments_read.py`（コメントの読み込み）・`answers_add.py`（答えを原稿のページのサイドバーに入れる）・`live_server.py`・`live_wait.py`（ページを開いたまま答える）ほか |
| `examples/course/` | 講座の見本（AI活用講座：講座フォルダの README と、第1回の設計メモ・図・ビルド・原稿） |
| `examples/zemi/` | 発表の見本（論文紹介。構成案 → 図 → ビルド → 原稿） |
| `examples/zemi_en/`・`examples/course_en/` | 2つの見本と同じテーマを、英語で頼んで作ったもの（英語の README と使い方のページの英語版の画像） |
| `samples/` | 見本の原稿のページ（完成品の HTML。ブラウザで開けば読める。スキルには入らない） |
| `docs/`・`how_to_use.html` | README と使い方のページの画像・説明（スキルには入らない。一式の zip には使い方のページだけが、画像を埋めこんで入る） |
| `tests/` | テスト（文字の装飾の読み取り、設定の一覧と原稿の読み込み、レイアウト検査の判定、図の文字の検査、見本2つのビルドと原稿ページ、構成案と設計メモの確認、渡す前の確認） |
| `tools/` | 見本をライブで試す `try_sample.py` と、配る側の道具（配布の一式の zip を作る `make_starter.py`、見本の原稿のページを作り直す `make_samples.py`、説明の画像を撮る `make_docs_images.py`・`make_guide_shots.py`。一式には入らない） |

## テスト

PowerPoint を使わない部分（100件。LibreOffice があれば、その描画も）は pytest で確かめられます。GitHub に push すると、GitHub Actions が Ubuntu と Windows で自動で走らせます。

```bash
pip install pytest
python -m pytest -q
```

PowerPoint で実際に描いて検査する部分（`render_check.ps1`）と、原稿ページの画像づくりはテストに含みません。見本を組んで描画検査を通すことで確かめています。

スキルの `scripts/` と `assets/` を直したら、`python tests/update_manifest.py` で部品の指紋（`scripts/MANIFEST.txt`）を作り直します。渡す前の確認が、エージェントが部品を書き換えていないかをこの指紋で見るためです（作り直し忘れはテストが見つけます）。
