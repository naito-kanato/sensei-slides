# 道具とコマンド（SKILL.md から分けた、担当と1人で回すとき向けの節）

今要る節だけを `python <skill>/scripts/guide.py tools <見出しの語>` で読む。

## 道具

検査の部品は、何を見るか・直し方を自分の出力（とファイル冒頭の説明）に書いてある。✘・ERROR・△ が出たら、その文を読んで直す（描画の検査の WARN は、ERROR 0 になった回に1回だけ判断する：steps.md 5節）。

| ファイル | いつ使うか |
|---|---|
| `scripts/next_step.py` | 今どこまで済み、次に何をするか。迷ったとき・再開するときに最初に。`--start 講座`（発表は `--start 発表`）は始めるときにメインが1回（道具の読み替え・最初の質問・設定の一覧・次の1手） |
| `scripts/guide.py` | 手順書・references の今要る節だけを出す |
| `scripts/check_env.py` | 初めて使うとき・「環境を確かめて」（手順0） |
| `scripts/materials.py` | 資料を発表フォルダの `資料/` に写し、足りないもの（研究発表の方針.md・図）を確かめる |
| `scripts/slide_profile.py` | 設定の一覧（手順0）。build.py からも `load_profile`・`author`・`deck_options` |
| `scripts/pdf_pages.py`・`glyphs.py` | PDF のページ画像化（`extract`）・頁ごとの文（`text`）と図の切り出し（`crop`）。文の数式の記号の字形の化け（¼ → = など）は glyphs.py が直し、直しきれない疑いを △字形 で出す |
| `scripts/check_outline.py`・`check_memo.py` | 構成案・講座の設計メモの確認（話の筋・前の枚から・要点の出どころ・推論距離の手当て・確認問題のひもづけまで。骨組みと同じ部品・幅で組んで、本文の場所に入らない枚を △「入りの見込み」で出す） |
| `scripts/scaffold.py`・`cards.py`・`excerpt.py` | 骨組みと枚ごとのカード、資料の抜き出し、書き手の parts を戻す `--merge` |
| `scripts/figkit.py`・`figlib.py`・`figschema.py`・`figgrid.py`・`catalog.py` | 図の共通設定と小道具・よく使う図の型・仕組みの模式図の型・図の一覧画像・これまでの図のカタログ |
| `scripts/figdraft.py` | 自分で描く図の下書きの雛形（模式図は実物・気づく・配置・ラベル、グラフは気づく）と、`--check` で下書きの抜け・箱と矢印だけの模式図 |
| `scripts/zemi/` | build.py で使う `Deck`・`Slide`・`Eq`（`from zemi import Deck`。部品の一覧は `zemi/__init__.py` の冒頭） |
| `scripts/make_deck.py` | 図→組む→描く→検査を1回で（render_check_py.py・render_check.ps1・check_layout.py・grid.py・check_notes.py・check_colors.py をまとめて呼ぶ） |
| `scripts/check_colors.py` | 原稿が言う色（「赤い棒」「blue line」）が、その枚の図・図形（画像の画素と図形の塗り・線。文字の色は数えない）にあるか。無ければ △「原稿と図の色」（make_deck.py・check_done.py が呼ぶ） |
| `scripts/render_check_py.py` | PowerPoint を使わない描画（pptx だけから render_check.ps1 と同じ形の shapes.json と画像を作る。make_deck.py がふだん使う） |
| `scripts/notes_html.py`・`set_notes.py` | 原稿HTML（ページの骨組み・CSS・JS は `assets/notes_page/`）・notes.md を発表者ノートに入れる |
| `scripts/budget.py` | 回数の予算：担当の起動と make_deck の回数、上限（オプション「回数の上限」「使用量の上限」） |
| `scripts/check_done.py` | 渡す前の確認（手順7）。最後に作った記録も残す（`build_log.py`：make_deck の回数と作り直した枚、`run_record.py`：会話ごとのモデル・思考の強さ・トークン → `<work>/run_record.md`） |
| `scripts/comments_read.py` | 原稿HTMLのコメントを読む（手順8） |
| `scripts/live_server.py`・`live_wait.py`・`livelib.py` | ライブ（コメントへの答えの既定）：原稿のページを開いたまま、コメントを置き場（`コメント/<ページの名前>/`）に保存し、答えをそのまま出す。サーバーは `--detach` で切り離して起動・`--stop` で止める・`--no-live` でファイルで書ける形にする（ライブが立たないとき）。待ち受けは知らせの来ない道具では `--timeout` でくり返す（`answer-deck.md`「ライブ」・`agents.md`「ライブの2通り」） |
| `scripts/jsfig_check.py`・`assets/jsfig.js` | 答えの動かせる図（`コメント/<ページの名前>/ans/名前.js`）を画面なしの Edge・Chrome で描いて確かめ、止まった図と確認用の一覧を作る／ページの描画部品（`references/jsfig.md`） |
| `scripts/make_template.py`・`analyze_template.py`・`analyze_structure.py` | テンプレートを作る（`references/templates.md`） |
| `references/steps.md` | 手順0〜8の中身 |
| `references/story.md`・`structures.md`・`figures.md`・`style-guide.md` | 話の筋／本文の形と図解の型／図の作り方／書式と文章 |
| `references/jsfig.md` | 答えの動かせる図の書き方（つまみ・描く道具・確かめ方） |
| `references/final-review.md` | 完成後のレビュー（質問回答デッキ。指摘の型） |
| `references/inference-distance.md` | 推論距離の決まり（前提知識と丁寧さ・書くときから避ける・監査・出力の形・手当て・検査・確かめた記録） |
| `references/course.md`・`answer-deck.md`・`series.md`・`templates.md`・`agents.md` | 講座／質問回答／続きもの／テンプレート／道具の対応表と許可リスト |

依存：`<skill>/requirements.txt`。`No module named 'pptx'` などと出たら、`.venv` の Python でなく `python` のまま動かした可能性が高い。
`.venv` が無く部品が足りなければ、手順0のとおり聞いてから `.venv` を作って入れる（配布の一式なら、ユーザーが `.setup/準備.bat`・`.setup/準備.sh` を走らせても入る）。

## PowerPoint の決まり

- 描画の検査は、ふだんは PowerPoint を使わない描画（`render_check_py.py`。`make_deck.py` が呼ぶ）で行う。PowerPoint がある PC では、
  それで ERROR 0 になった回にだけ `make_deck.py` が PowerPoint で1回描いて確かめ、PowerPoint の検査の結果を使う（食い違った所を出す）。
  PowerPoint が無い PC（Mac・Linux など）は、新しい描画だけで最後まで進む（LibreOffice は要らない。最後は画像を目で見る）
- Windows 版 PowerPoint を使うのは `render_check.ps1`・`export_pdf.ps1`（と内部でそれを使う `make_deck.py`・`notes_html.py`）だけ。画面に出さずに裏で使う。画面操作で開かない
- **PowerPoint が開けない（アクセス拒否 0x80070005 など）ときに、描画の検査や原稿HTMLをスキルの部品以外の方法（自作の HTML・PIL の画像）で代えない。**
  `make_deck.py` は、PowerPoint で確かめられなければ新しい描画の結果のまま進む（そう出る。止まらない）。原稿HTML（`notes_html.py`）は PowerPoint が要るので、
  サンドボックスで止められているなら、ユーザーの許可を得てサンドボックスの外で同じスクリプトを動かす（`references/agents.md`）。動かせないなら止めて伝える
- PowerPoint が無いとき（Mac・Linux など）は、原稿のページの画像を `notes_html.py` が自動で LibreOffice（あれば）か新しい描画で作る

## コマンドの書き方

エージェントの許可リストに当たるように、いつもこの形にそろえる（`references/agents.md`「許可リスト」）。
- スキルの部品は、作業ディレクトリ（スライドを作るフォルダの一番上）から `python <skill>/scripts/<名前>.py ...` で呼ぶ。
  `<skill>` は作業ディレクトリからの相対パス（例 `.agents/skills/sensei-slides`）で、区切りは `/`。フルパスにしない
- デッキごとの `figs.py`・`build.py` は、その作業フォルダ（`_work/<資料名>/`）に移ってから `python figs.py`・`python build.py` で動かす
- PowerShell の部品は `powershell -ExecutionPolicy Bypass -File <skill>/scripts/render_check.ps1 ...`（`export_pdf.ps1` も同じ形。ふだんは `make_deck.py` が呼ぶ）
- **作業ディレクトリに `.venv` があれば、いつもその Python をパスで書く**（仮想環境が有効かどうかは確かめない）：Windows は `.venv/Scripts/python <skill>/scripts/<名前>.py ...`、
  Mac・Linux は `.venv/bin/python ...`。デッキの作業フォルダに移ったときは `../../.venv/Scripts/python figs.py`（Mac・Linux は `../../.venv/bin/python`）。`.venv` が無ければ `python` のまま
- 日本語を含む使い捨てのスクリプトは、ファイルに書いて `python -X utf8 <ファイル>` で動かす。ヒアドキュメント（`python - <<EOF`）で流さない
  （Windows では標準入力が cp932 で読まれて文字化けし、`\\n` も改行に化けて置換が当たらない）。改行や `\` を含む置換は【ファイルを書き換える】で行う

## 上限

使いすぎを防ぐ上限が3つある（budget.py。道具・モデルによらない）。止まったら、続ける前にユーザーに【質問】（続ける・ここで止める）。
**依頼に「質問はせず」「既定値で」とあっても越えない**（止まるのは正しい動き。残った所を報告して終える。越えるのはユーザーが上限を越えてよいと言ったときだけ）。
- **回数**（オプション「回数の上限」：標準・多め・なし）：担当の起動は役ごとに上限（brief.py が止める。続けるなら --over）。make_deck は制作の担当が3回（質問回答デッキは仕上げ4回・完成後のレビューのあとの直し2回）。そのあとメインの仕上げ直しが2回（`--main`。許可は要らない。担当は使わない）（中身が前と同じ回は数えない。上限のあとの確かめ1回は `--final`）
- **トークン**（オプション「トークンの上限」：既定 Codex 250万・Antigravity 200万・Claude Code 700万。キャッシュの読みは1/10で数える）：brief.py・make_deck.py が止める。続けるなら `budget.py <work> --allow-tokens`（上限が同じ量だけ増える）。ユーザーが最初から上限を言ったら `budget.py <work> --set-tokens "Codex 600万"` ですぐ記録する（設計メモ・構成案のオプションより先に使う。作業フォルダが無ければ作る）。
  担当1人ごとにも上限（オプション「担当ごとのトークンの上限」：大30%＝設計の担当・制作の担当（質問回答デッキは仕上げ役・制作役）、中25%＝図・仕上げの直し・完成後のレビュー（質問回答デッキ）、小10%＝地図・推論距離）。超えると brief.py と、担当が走らせる make_deck・`scaffold.py --try all`・`data.py check` が止める。担当は止めて返し、続けるなら `budget.py <work> --allow-role <会話のID>`
- **使用量の枠**（オプション「使用量の上限」：既定 月20%・週40%）：next_step が「この回で使った枠」を出す。超えたら同じく聞く（道具が記録に残す枠だけ。今は Codex）

数えるのは、この回の会話だけ：スキルが起動した担当（brief.py の依頼文で動いた）と、それを起動した・その作業フォルダで brief.py を走らせたメイン。作業フォルダを読んだだけの会話は数えず、`run_record.py <work>` の表の下に「数えていない会話」として出る。
**コメントへの答え（回答の担当）は上限の外**：回数・トークンの上限で止めない（上限は作る段の暴走止め）。使った量は `budget.py <work>` に「コメントへの答え（上限の外）」の行で別に出る。

## 依頼の大きさで読む量を変える

| 依頼 | 読むもの | 省けるもの |
|---|---|---|
| **小さな依頼**：本文5枚以下、既存デッキの一部修正、図を1枚描き直すだけ | style-guide.md の 2・3節、figures.md の 1・2節だけ | 話の筋の表・見本（手順2のチェックリストは自分で当てる） |
| **大きな依頼**：節1つ分、論文1本分、それ以上 | 手順0〜8のそれぞれの節 | なし |

小さな依頼でも、**描画確認（手順5）、原稿HTML（手順6）は省略しない**（質問回答デッキなら完成後のレビュー（手順5b）も）。

