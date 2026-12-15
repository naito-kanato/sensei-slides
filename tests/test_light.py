"""担当2人（設計・制作）で作る流れ（講座・発表はいつもこれ。前の版の「軽さ：念入り」も標準として読む）。"""
from pathlib import Path

import brief
import budget
import next_step


def _course(tmp_path, light=True):
    (tmp_path / "X講座").mkdir()
    (tmp_path / "X講座" / "00_README.md").write_text(
        "# X講座\n\n## 学習者とゴール\n\n- 学習者：初学者\n" + ("- 軽さ：軽量\n" if light else "- 軽さ：念入り\n") + "\n## 地図\n\n| 回 | 題 |\n|---|---|\n| 1 | はじめに |\n",
        encoding="utf-8")
    w = tmp_path / "_work" / "X講座_01"
    w.mkdir(parents=True)
    return w


def test_light_is_read_from_the_course_readme(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    assert budget.light(_course(a)) and budget.careful_note(a / "_work" / "X講座_01") is None
    old = _course(b, light=False)   # 前の版の念入り：標準として読み、1行知らせる
    assert budget.light(old) and "念入りは無くなった" in budget.careful_note(old)
    (old / "answers.md").write_text("", encoding="utf-8")   # 質問回答のデッキだけは別の流れ
    assert not budget.light(old)


def test_next_step_sends_the_light_design_role_first(tmp_path):
    w = _course(tmp_path)
    _, nxt = next_step.steps_for(w)
    assert "軽量の設計の担当" in nxt and "数字を探す" not in nxt.split("：")[0]


def test_light_briefs_are_whole(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    w = _course(tmp_path)
    (w / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    d = brief.build("軽量の設計の担当", str(w), count=False)
    own = d.split("\n---\n# 手順書の節")[0]
    assert "{" not in own and "[講座]" not in own and "[節]" not in own
    assert "① **数字**" in d and "split --n" not in d
    assert "4a. 設計メモの中身" in d and "4c. 担当の順" not in d   # 設計メモの中身だけを写す（担当の順は写さない）
    assert "inference-distance.md" in d and "書くときから避ける" in d
    m = brief.build("軽量の制作の担当", str(w), count=False)
    assert "scaffold.py" in m and "--light" in m and "1回の応答で書く" in m and "3回まで" in m and "## 2. 描き方のルール" in m
    assert "## 5. 描画して確認する" not in m   # 「WARN も直す」が依頼文の頭の「止める」と逆なので写さない


def test_light_make_deck_cap(tmp_path):
    import make_deck
    w = _course(tmp_path)
    (w / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    assert make_deck.run_budget(w)[2] == budget.LIGHT_MAKE_DECK


def test_light_memo_stops_on_unchecked_facts(tmp_path):
    """裏取りの担当はいないので、確認がまだの事実を check_memo が ✘ にする（前の版の念入りの回も同じ）。"""
    import check_memo
    src = (Path(__file__).resolve().parents[1] / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md").read_text(encoding="utf-8")
    m = src.replace("| 175 billion、2020年 | Brown, T. et al.（2020）arXiv:2005.14165 Abstract | ○（計算：175 billion＝175×10⁹＝1750億） |",
                    "| 175 billion、2020年 |  | 未確認 |")
    assert m != src
    (tmp_path / "l").mkdir()
    lw = _course(tmp_path / "l")
    (lw / "memo.md").write_text(m, encoding="utf-8")
    items = {item: mk for mk, item, _ in check_memo.check(lw / "memo.md")}
    assert items.get("事実の確かめ") == "✘"
    (tmp_path / "s").mkdir()
    sw = _course(tmp_path / "s", light=False)
    (sw / "memo.md").write_text(m, encoding="utf-8")
    assert {item: mk for mk, item, _ in check_memo.check(sw / "memo.md")}.get("事実の確かめ") == "✘"


def test_scaffold_builds_more_from_the_memo():
    """設計メモから、比較・流れ図・判定の流れ図・図の置き方・データの出典を組む（担当が書き直す所を減らす）。"""
    import scaffold
    assert scaffold.compare_code("違い：比較：素朴な見方（棚から取り出す）と実際（確率で選ぶ）").startswith('s.compare(("素朴な見方"')
    assert scaffold.flow_code("流れ：流れ図：確かめ方（出典を開く → 原文と照らす → 自分で計算）").startswith('s.flow(["出典を開く", "原文と照らす", "自分で計算"]')
    d = scaffold.decision_code("判定：判定の流れ図：出典・数値を含む？→ はい：確かめる／いいえ：新しい事か？→ はい：確かめる／いいえ：下書きに使う")
    assert d and d.startswith("s.decision([") and "下書きに使う" in d
    assert scaffold.flow_code("流れ：流れ図：中身の無い案") is None
    assert scaffold.short_source("Walters, W. H. & Wilder, E. I.「Fabrication」Scientific Reports 13（2023）") == "（Walters ほか 2023）"
    rows = [{"#": 1, "役割": "表紙"}] + [{"#": n, "役割": "本文", "本文の要点": "a / b / c" if n % 2 else "a", "図で見せるもの": "仕組み：模式図：x"} for n in range(2, 12)]
    pl = scaffold.placements(rows)
    assert list(pl.values()).count("beside") <= 5 and "main" in pl.values()   # 左文右図は本文の半分まで


def test_design_content_hook_and_repeat():
    """設計の中身：本文の最初の2枚に問いか意外な事実が無い・同じデータを2枚で見せる、は ✘（別のレビューが無い）。"""
    import check_memo
    head = "## 2. 話の順番\n\n| # | ●見出し | 前の枚から | 青帯（結論） | 図で見せるもの | 本文の要点 | 役割 |\n|---|---|---|---|---|---|---|\n"
    weak = head + ("| 1 | 表紙 | — | — | — | — | 表紙 |\n| 2 | 仕組み | — | 文はトークンに分かれる | 仕組み：模式図：x | a | 本文 |\n"
                   "| 3 | 確率 | そして | 次の語を確率で選ぶ | 仕組み：模式図：y | b | 本文 |\n"
                   "| 4 | 意外 | しかし | 誤りは17〜33%だった | 比べる：棒グラフ：データ1 | c | 本文 |\n"
                   "| 5 | 限り | しかし | 検索しても17〜33%残る | 比べる：棒グラフ：データ1 | d | 本文 |\n")
    marks = {i: m for m, i, _ in check_memo.design_content(weak)}
    assert marks.get("冒頭の問い") == "✘" and marks.get("同じデータのくり返し") == "✘"
    good = weak.replace("| 2 | 仕組み | — | 文はトークンに分かれる |", "| 2 | 問い | — | AIは調べて答えている？ |").replace("| 5 | 限り | しかし | 検索しても17〜33%残る | 比べる：棒グラフ：データ1 |", "| 5 | 限り | しかし | 検索しても残る | 仕組み：模式図：z |")
    assert [m for m, _, _ in check_memo.design_content(good)] == ["✔"]


def test_light_presentation_shows_the_outline_first(tmp_path):
    """発表（担当2人）：構成案の検査が通ったら、組む前にユーザーに見せる（「構成案の確認：任せる」なら見せずに制作へ）。"""
    import shutil
    import check_outline
    root = Path(__file__).resolve().parents[1]
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    for f in ("outline.md", "data_1.md", "outline_review.md"):
        if (root / "examples" / "zemi" / f).exists():
            shutil.copy(root / "examples" / "zemi" / f, w / f)
    rv = w / "outline_review.md"   # 根の担当も済んだ回（見本の review は根の担当の前の版）
    rv.write_text(rv.read_text(encoding="utf-8") + "\n## 根\n- なし（試し）\n", encoding="utf-8")
    p = w / "outline.md"
    t = p.read_text(encoding="utf-8")
    assert "| 軽さ |" not in t and "| 構成案の確認 | 任せる |\n" in t   # 見本は標準（軽さの行は無くなった）・任せる
    p.write_text(t.replace("| 構成案の確認 | 任せる |\n", ""), encoding="utf-8")   # 確認の行を外す（既定は見せる）
    assert budget.light(w)
    assert not [r for r in check_outline.check(p) if r[0] == "✘"]
    _, nxt = next_step.steps_for(w)
    assert nxt.startswith("構成案をユーザーに見せる") and "軽量の制作の担当" in nxt
    p.write_text(p.read_text(encoding="utf-8").replace("| 丁寧さ | 0 |\n", "| 丁寧さ | 0 |\n| 構成案の確認 | 任せる |\n"), encoding="utf-8")
    assert next_step.steps_for(w)[1].startswith("軽量：制作の担当1人を起動")


def test_opening_mystery_points_to_the_surprise():
    """冒頭の謎：3b節に驚きがあれば、本文の最初の2枚でそのデータを指す（「しかし（壁）」だけでは通さない）。
    謎の枚の数字は、あとの枚でグラフを見せても くり返しに数えない。最後の枚が「？」で終わるなら △。"""
    import check_memo
    head = "## 2. 話の順番\n\n| # | ●見出し | 前の枚から | 青帯（結論） | 図で見せるもの | 本文の要点 | 役割 |\n|---|---|---|---|---|---|---|\n"
    tail = "\n## 3b. データ\n\n### データ1：P\n\n- 驚き：0.7 のはずが 0.55\n\n## 4. 次\n"
    rows = ("| 1 | 表紙 | — | — | — | — | 表紙 |\n| 2 | 背景 | — | 表面は金属 | 仕組み：模式図：x | a | 本文 |\n"
            "| 3 | 未検証 | しかし（壁） | 深さを分けた実験は無い | 違い：比較：x | 表面だけ弱いか？ | 本文 |\n"
            "| 4 | 結果 | だから | P は約55% | 比べる：棒グラフ：データ1 | c | 本文 |\n"
            "| 5 | まとめ | だから | 表面は弱まり P は TI より低い | 仕組み：模式図：z | d | 本文 |\n")
    marks = {i: m for m, i, _ in check_memo.design_content(head + rows + tail)}
    assert marks.get("冒頭の問い") == "△"                       # 問い（？）はあるが、驚きのデータを指していない（知らせるだけ）
    teaser = rows.replace("| 2 | 背景 | — | 表面は金属 | 仕組み：模式図：x | a |",
                          "| 2 | 謎 | — | TKI なら約70%のはずが約55%。なぜ？ | 仕組み：模式図：x | 謎（データ1） |")
    res = check_memo.design_content(head + teaser + tail)
    assert [m for m, _, _ in res] == ["✔"], res                # 謎の枚の約55%は、4枚目のグラフと くり返しに数えない
    ends = teaser.replace("| 表面は弱まり P は TI より低い |", "| 混成の抑制がトポロジーを抑える？ |")
    assert {i: m for m, i, _ in check_memo.design_content(head + ends + tail)}.get("結びの答え") == "△"


def test_quoted_speech_is_not_prose():
    """会話の例（かぎかっこの中）と、動詞の形の名前を＋で並べた行は、文章調・動詞止めに数えない。"""
    import check_layout as c
    c.LANG = "ja"
    assert not c.SENTENCE_END.search(c.unquoted("例：「趣味は？」「映画です」"))
    assert c.SENTENCE_END.search(c.unquoted("話が止まってしまいます"))
    assert c.unquoted("「すごい！」") == ""


def test_scaffold_lists_todos_and_fills_notes(tmp_path):
    """scaffold --light の準備：notes.md・figs.py の TODO を一覧にし、--fill-notes で原稿を TODO の所に入れる（※ の行は残す）。"""
    import scaffold
    w = tmp_path / "w"
    w.mkdir()
    (w / "notes.md").write_text("## 1\n<!-- 表紙の枚 -->\n\nTODO\n\n## 2\n<!-- 目安 400字前後（導入） ／ 前の枚から：そして（詳しく）（1文目でこの語のつながりを言う） -->\n\nTODO\n\n※ 出典：A\n\n## 3\n<!-- 目安 400字前後（導入） ／ 前の枚から：しかし（壁）（1文目でこの語のつながりを言う） -->\n\nもう書いた\n", encoding="utf-8")
    (w / "figs.py").write_text('def f_s02():\n    """TODO 図の案：仕組み：模式図：x\n    """\n    raise NotImplementedError\n', encoding="utf-8")
    todo = scaffold.notes_todo(w)
    assert todo[0].startswith("[1]") and todo[1].startswith("[2] 目安") and not any(t.startswith("[3]") for t in todo)
    assert "1文目でこの語" not in todo[1]
    assert scaffold.figs_todo(w)[0].startswith("f_s02（1行目）：図の案：仕組み")
    src = tmp_path / "n.md"
    src.write_text("## 2\n二枚目の原稿\n", encoding="utf-8")
    done, left = scaffold.fill_notes(w, src)
    t = (w / "notes.md").read_text(encoding="utf-8")
    assert done == [2] and left == [1] and "二枚目の原稿\n\n※ 出典：A" in t and "もう書いた" in t


def test_light_memo_shows_the_audit_is_pending(tmp_path):
    """担当2人の回はレビューが無いので、「推論距離の手当て：まだレビュー前」を出さない。"""
    import check_memo
    src = (Path(__file__).resolve().parents[1] / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md").read_text(encoding="utf-8")
    w = _course(tmp_path)
    (w / "memo.md").write_text(src, encoding="utf-8")
    got = {item: (mk, msg) for mk, item, msg in check_memo.check(w / "memo.md")}
    assert got["推論距離の手当て"][0] == "・" and "推論距離の担当" in got["推論距離の手当て"][1]   # ✘ にはしない（next_step が起動を案内する）


def test_scaffold_builds_parts_from_the_memo():
    """前後・カード・大きな数字・表・判定（見本の書き方）を図の案から組む。読めない図の案は unbuildable が拾う。"""
    import scaffold
    ba = scaffold.before_after_code("違い：前後：面接型（質問→回答→別の質問）→ 続く会話（受ける→掘る）")
    assert ba.startswith("s.cur_y = s.before_after((\"面接型\"") and "続く会話" in ba
    assert scaffold.cards_code("並び：カード：言い出し（同じ＝自分も〜で。／逆＝自分は逆に〜。）").startswith('s.cards([("同じ"')
    assert "①" in scaffold.cards_code("並び：カード：言い出し3つ（「自分も〜で。」「逆に〜。」「この前〜。」）")
    km = scaffold.key_message_code("印象：大きな数字：17%（手放した報酬）〔事実16〕（外す理由：一つの数字）")
    assert 's.key_message("17%", sub="手放した報酬"' in km
    t = scaffold.table_code("観点：表：話者×発言×型（相手＝行ってました｜—／自分＝どうでした？｜掘る）")
    assert t.startswith("s.table(") and '["話者", "発言", "型"]' in t
    assert scaffold.table_code("観点：表：掘る方向×キャンプの例") is None
    d = scaffold.decision_code("判定：判定の流れ図：確かめられない？→ 保留、禁止？→ 入れない、全部いいえ → 入力してよい")
    assert d and '"入力してよい"' in d
    rows = [{"#": 3, "図で見せるもの": "観点：表：掘る方向×キャンプの例"}, {"#": 4, "図で見せるもの": "違い：前後：A（a）→ B（b）"}]
    assert [n for n, _, _ in scaffold.unbuildable(rows)] == [3]


def test_red_mark_keeps_the_arrow_outside():
    """★の要点に「⇒ 帰結」があっても、赤字のかっこを ⇒ の前で閉じる（閉じないと組めなかった）。"""
    import scaffold
    assert scaffold.red("★謎：質問の多い人が好感 ⇒ なぜ面接に？") == "謎：{r:質問の多い人が好感}⇒ なぜ面接に？"
    code = scaffold.form_code("ラベル", ["例：a", "例：b", "目安：c"])
    assert code == ['s.block("例：", ["a", "b"])', 's.block("目安：", ["c"])']   # 見出しの同じ要点は1つの塊に


def test_memo_counts_text_blocks_like_the_layout_check(tmp_path):
    """1枚の塊（見出しの違う要点＋見出しの無い要点＋比較）が3つを超える枚と、比較の列が3つ未満の枚を ✘。"""
    import check_memo
    src = (Path(__file__).resolve().parents[1] / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md").read_text(encoding="utf-8")
    w = _course(tmp_path)
    (w / "memo.md").write_text(src, encoding="utf-8")
    assert "文の塊の数" not in {item for _, item, _ in check_memo.check(w / "memo.md")}
    lines = src.splitlines()
    head = next(l for l in lines if l.startswith("| #") and "本文の要点" in l)
    k = [c.strip() for c in head.split("|")].index("本文の要点")
    r2 = next(l for l in lines if l.startswith("| 2 |"))
    cells = r2.split("|")
    cells[k] = " 甲：a / 乙：b / 丙：c / 丁：d "
    (w / "memo.md").write_text(src.replace(r2, "|".join(cells), 1), encoding="utf-8")
    res = {item: (mk, msg) for mk, item, msg in check_memo.check(w / "memo.md")}
    assert res["文の塊の数"][0] == "✘" and "[2] 見出し4つ" in res["文の塊の数"][1]


def test_source_pdf_is_read_once_as_text(tmp_path, monkeypatch):
    """資料の PDF は brief.py が1回だけ頁ごとの文にし、読む担当の依頼文に場所を書く（制作の担当には書かない）。"""
    import fitz
    import brief
    import pdf_pages
    monkeypatch.chdir(tmp_path)
    w = _course(tmp_path)
    src = tmp_path / "X講座" / "資料"
    src.mkdir()
    doc = fitz.open()
    for t in ("Chapter 1 basics", "Chapter 2 types"):
        doc.new_page().insert_text((72, 72), t)
    doc.save(str(src / "book.pdf"))
    (w / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    d = brief.build("軽量の設計の担当", str(w), count=False)
    assert "資料の文" in d and "book_text/" in d and "PDF を Read で開かない" in d
    assert (src / "book_text" / "p02.txt").read_text(encoding="utf-8").startswith("Chapter 2")
    assert "資料の文" not in brief.build("軽量の制作の担当", str(w), count=False)
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        pdf_pages.text(src / "book.pdf")
    assert buf.getvalue().startswith("もうある")


def test_deepen_the_question():
    """問いの深め：筋の表の「対立」（2つの説明）と「それで」。発表は無ければ ✘、講座は △。「なし（理由：…）」は通る。"""
    import story
    base = {"状況": ("a", 2), "複雑化": ("b", 3), "問い": ("P はいくつか？", 3), "答え": ("約55%", 9)}
    assert story.deepen_check(base, "outline")[0] == "✘" and story.deepen_check(base, "memo")[0] == "△"
    ok = dict(base, 対立=("P が低いのは、手法のせいか、物理のせいか？", 8), それで=("手法の誤りではなかった。低いのは物理", 9))
    assert story.deepen_check(ok, "outline")[0] == "✔"
    assert story.deepen_check(dict(ok, 対立=("手法のせい", 8)), "outline")[0] == "✘"      # 2つになっていない
    assert story.deepen_check(dict(ok, それで=("—", None)), "outline")[0] == "✘"
    assert story.deepen_check(dict(base, 対立=("なし（理由：教科書の輪読で、結果を比べない）", None)), "outline")[0] == "✔"
    assert story.deepen_check(dict(base, 対立=("なし", None)), "outline")[0] == "✘"


def test_light_flow_runs_the_inference_audit(tmp_path):
    """標準（担当2人）でも推論距離は見る：設計の検査が通ったら推論距離の担当、穴が出たら設計の担当に手当てを頼む。"""
    import shutil
    root = Path(__file__).resolve().parents[1]
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    for f in ("outline.md", "data_1.md"):
        shutil.copy(root / "examples" / "zemi" / f, w / f)
    p = w / "outline.md"
    assert "| 軽さ |" not in p.read_text(encoding="utf-8")   # 見本は標準（軽さの行は無くなった）
    assert next_step.steps_for(w)[1].startswith("推論距離の担当1人を起動")
    # 見本の手当ての節に無い枚（9）の穴
    (w / "outline_review.md").write_text("## 推論距離\n\n- [9] 「A ⇒ B」｜用語｜語｜補う前提：x｜使う所：9｜架け方：括弧\n", encoding="utf-8")
    nxt = next_step.steps_for(w)[1]
    assert nxt.startswith("軽量：設計の担当に続けて頼む")   # 推論距離の担当をまだ起動していない（記録が無い）なら設計の担当へ
    d = brief.build("推論距離の担当", str(w), count=True)   # 起動を記録する
    assert "## 3. 監査" in d and "## 5. 手当て" in d and "outline_review.md" in d and "資料の文" not in d
    nxt = next_step.steps_for(w)[1]
    assert nxt.startswith("推論距離の担当に続けて頼む") and "推論距離の手当て" in nxt   # 手当ては推論距離の担当がそのまま入れる


def test_term_order_net():
    """用語の初出：説明より前の枚で使った語と、説明の無い英字の名前を △。"""
    import check_memo
    import scaffold
    text = "## 1. x\n\n- 聞き手の前提知識：知っている＝AI／知らない＝x\n\n## 4. 用語\n\n- トークン（語の一部）\n\n## 5. y\n"
    rows = [{"#": 2, "役割": "本文", "本文の要点": "文脈は2048トークン / BLOOM の結果"},
            {"#": 3, "役割": "本文", "本文の要点": "トークン：語・語の一部"}]
    res = {item: msg for _, item, msg in check_memo.term_order(text, rows, scaffold)}
    assert "トークン（2枚目で使い、3枚目で説明）" in res["用語の初出"] and "BLOOM（2枚目）" in res["説明の無い英字の名前"]


def test_copying_the_bundled_example_is_stopped(tmp_path, monkeypatch):
    """同梱の見本の設計メモ・構成案を写した物は ✘（見本そのものは通す）。"""
    import shutil
    import check_memo
    import check_outline
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    root = Path(__file__).resolve().parents[1]
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    shutil.copy(root / "examples" / "zemi" / "outline.md", w / "outline.md")
    assert "見本の写し" in {item for mk, item, _ in check_outline.check(w / "outline.md") if mk == "✘"}
    assert {(mk, item) for mk, item, _ in check_outline.check(root / "examples" / "zemi" / "outline.md") if item == "見本の写し"} == {("・", "見本の写し")}   # 見本そのものは見ずに、そう言う
    cw = _course(tmp_path / "c") if (tmp_path / "c").mkdir() is None else None
    shutil.copy(root / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md", cw / "memo.md")
    assert "見本の写し" in {item for mk, item, _ in check_memo.check(cw / "memo.md") if mk == "✘"}


def test_script_file_fills_the_notes(tmp_path, monkeypatch):
    """標準の回：設計の担当が書いた script.md の原稿を、scaffold が notes.md に入れる。原稿が無い・短い枚は check_memo が △。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)   # 見本を写して使うテストの切り替え（ここでは見る）
    import check_memo
    import scaffold
    src = (Path(__file__).resolve().parents[1] / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md").read_text(encoding="utf-8")
    w = _course(tmp_path)
    (w / "memo.md").write_text(src, encoding="utf-8")
    assert {i: m for m, i, _ in check_memo.check(w / "memo.md")}.get("原稿") == "△"   # script.md が無い
    body = "".join(f"## {n}\n" + "あ" * 200 + "\n\n" for n in range(1, 14))
    (w / "script.md").write_text(body, encoding="utf-8")
    assert "原稿" not in {i for _, i, _ in check_memo.check(w / "memo.md")}
    assert scaffold.main([str(w)]) == 0
    notes = (w / "notes.md").read_text(encoding="utf-8")
    assert "あ" * 200 in notes


def test_note_source_lines_drop_maker_notes():
    import scaffold
    # 出典の列の確かめのメモは、原稿の ※ の行に出さない（睡眠の比べで「作り手のメモが混ざる」と言われた）
    assert scaffold.clean_source("睡眠と免疫の総説・観察研究（強さは原稿で「関連の報告」と断る）") == "睡眠と免疫の総説・観察研究"
    assert scaffold.clean_source("検索で確かめた複数の解説（例：Simply Psychology https://x）。一次資料は未確認") == "複数の解説（例：Simply Psychology https://x）"
    assert scaffold.clean_source("厚生労働省 2020年 https://b 第3章 図37（p.27）") == "厚生労働省 2020年 https://b 第3章 図37（p.27）"
    assert scaffold.clean_source("Nofzinger et al. https://a（要旨）") == "Nofzinger et al. https://a（要旨）"


def test_scaffold_copies_memo_terms_into_the_readme(tmp_path):
    """設計メモの4節（用語・記号の決め事）を、組む前に README の決め事へ写す。標準の流れでは写す担当がおらず、
    比べの4本とも README が下書きのままだった。2回走らせても重ならず、CRLF の README は CRLF のまま。"""
    import scaffold
    course = tmp_path / "地震"
    course.mkdir()
    readme = course / "00_README.md"
    readme.write_bytes("# 地震\r\n\r\n## 決め事（全回共通）\r\n\r\n- 原稿は AI講義モード\r\n- 記号・図の向き・色：<回を作るたびに足す>\r\n\r\n## つまずき一覧\r\n".encode("utf-8"))
    work = tmp_path / "_work" / "地震_01"
    work.mkdir(parents=True)
    (work / "memo.md").write_text("## 4. 用語・記号の決め事（README の決め事に足すもの）\n\n- 予知＝日時を当てること\n- M＝マグニチュード\n\n## 5. 図の案\n", encoding="utf-8")
    assert "2行" in scaffold.terms_to_readme(work)
    scaffold.terms_to_readme(work)
    t = readme.read_bytes().decode("utf-8")
    assert t.count("- （第1回）予知＝日時を当てること") == 1 and "- （第1回）M＝マグニチュード\r\n" in t
    assert "<回を作るたびに足す>" not in t and "\r\n\r\n## つまずき一覧" in t and "\n\n" not in t.replace("\r\n", "")


def test_script_length_and_position_words(tmp_path, monkeypatch):
    """script.md の本文の枚が300〜400字から外れた枚と、部品の図の向きと合わない指し方（横棒の「右端」・縦の流れ図の「左から」）を check_memo が △。
    比べで、最大501字の枚があり、「右端の〜」が横棒の一番下を指していた。位置で指すこと自体（「上の棒」「上から見て」）は通す。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    import check_memo
    src = (Path(__file__).resolve().parents[1] / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md").read_text(encoding="utf-8")
    w = _course(tmp_path)
    (w / "memo.md").write_text(src, encoding="utf-8")
    ok = "あ" * 350 + "\n※（出典）" + "い" * 200 + "\n"   # ※ の行は数えない
    (w / "script.md").write_text("".join(f"## {n}\n{ok}\n" for n in range(1, 12)), encoding="utf-8")
    items = {i: m for m, i, _ in check_memo.check(w / "memo.md")}
    assert "原稿の字数" not in items and "原稿の図の指し方" not in items
    good = {3: "上の赤い棒が実在しない割合です。", 5: "流れ図を上から見てください。"}
    (w / "script.md").write_text("".join(f"## {n}\n{ok}{good.get(n, '')}\n" for n in range(1, 12)), encoding="utf-8")
    items = {i: m for m, i, _ in check_memo.check(w / "memo.md")}
    assert "原稿の図の指し方" not in items
    bad = {3: "棒グラフの右端が実在しない割合です。", 5: "流れ図を左から見てください。"}
    body = "".join(f"## {n}\n" + ("あ" * 500 if n == 4 else ok) + bad.get(n, "") + "\n\n" for n in range(1, 12))
    (w / "script.md").write_text(body, encoding="utf-8")
    out = {i: (m, t) for m, i, t in check_memo.check(w / "memo.md")}
    assert out["原稿の字数"][0] == "△" and "4（500字）" in out["原稿の字数"][1]
    assert out["原稿の図の指し方"][0] == "△" and "3「グラフの右」" in out["原稿の図の指し方"][1] and "5「左から見」" in out["原稿の図の指し方"][1]


def _zemi(tmp_path, lightness="標準"):
    """ゼミの見本の構成案を写した発表の作業フォルダ（軽さを替えられる）。"""
    import re
    src = (Path(__file__).resolve().parents[1] / "examples" / "zemi" / "outline.md").read_text(encoding="utf-8")
    src, n = re.subn(r"(\|\s*軽さ\s*\|\s*)[^|]*\|", rf"\g<1>{lightness} |", src, count=1)
    if n == 0:   # 見本の構成案には軽さの行が無い（オプションは無くなった）。前の版の構成案として行を足す
        src, n = re.subn(r"(\| オプション \| 値 \|\n\|---\|---\|\n)", rf"\g<1>| 軽さ | {lightness} |\n", src, count=1)
    assert n == 1
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    (w / "outline.md").write_text(src, encoding="utf-8")
    return w


def test_outline_script_fills_the_notes(tmp_path, monkeypatch):
    """発表の標準の回も、設計の担当が書いた script.md の原稿を scaffold が notes.md に入れる（読み上げる行の出どころ〔…〕は外し、※ の行には残す）。
    原稿が無い・短い枚は check_outline が △。前の版で念入りにした構成案も、同じく script.md を求める。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    import re
    import check_outline
    import scaffold
    w = _zemi(tmp_path)
    assert {i: m for m, i, _ in check_outline.check(w / "outline.md")}.get("原稿") == "△"   # script.md が無い
    say = "い" * 440 + "と書かれています〔Fig. 3〕。"
    body = "".join(f"## {n}\n{say}\n※（資料外の補足）根拠〔p.2〕\n\n" for n in range(1, 16))
    (w / "script.md").write_text(body, encoding="utf-8")
    items = {i: (m, x) for m, i, x in check_outline.check(w / "outline.md")}
    assert "原稿" not in items and "原稿の字数" not in items   # 目安 20分×300字÷本文11枚＝約545字（出どころは数えない。その0.8〜1.2倍）
    assert scaffold.main([str(w)]) == 0
    notes = re.sub(r"<!--.*?-->", "", (w / "notes.md").read_text(encoding="utf-8"), flags=re.S)   # 枚ごとのコメント（構成案の列）は見ない
    assert "い" * 440 + "と書かれています。" in notes and "〔Fig. 3〕" not in notes and "※（資料外の補足）根拠〔p.2〕" in notes
    careful = _zemi(tmp_path / "c", "念入り")
    assert "原稿" in {i for _, i, _ in check_outline.check(careful / "outline.md")}


def test_outline_script_checks(tmp_path, monkeypatch):
    """発表の script.md の字数は 発表時間×300字÷本文の枚数 の目安から（講座の300〜400字ではない）。横棒の「右端」は △、
    手当てで原稿に回した言い回しが script.md に無ければ ✘（check_memo と同じ検査）。「私の概算です」は発表者が言ってよい。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    import check_outline
    w = _zemi(tmp_path)
    o = w / "outline.md"
    s = o.read_text(encoding="utf-8").replace("## 引っかかりへの手当て\n", "## 引っかかりへの手当て\n- [5] 効きの意味 → 原稿で「同じ伸びを重ねて拾う」と言う\n", 1)
    o.write_text(s, encoding="utf-8")
    ok = "あ" * 350   # 講座なら目安に入るが、20分・本文11枚の発表では短い
    bad = {4: "あ" * 460 + "これは私の概算です。", 12: "あ" * 460 + "棒グラフの右端が型を使う探索です。"}
    (w / "script.md").write_text("".join(f"## {n}\n{bad.get(n, ok)}\n\n" for n in range(1, 16)), encoding="utf-8")
    out = {i: (m, x) for m, i, x in check_outline.check(o)}
    assert out["原稿の字数"][0] == "△" and "2（350字）" in out["原稿の字数"][1] and "545字前後" in out["原稿の字数"][1]
    assert "4（" not in out["原稿の字数"][1]
    assert out["原稿の図の指し方"][0] == "△" and "12「グラフの右」" in out["原稿の図の指し方"][1]
    assert "原稿の作業メモ" not in out
    assert out["原稿の手当て"][0] == "✘" and "[5]" in out["原稿の手当て"][1]
    import check_notes
    said = {}   # 手当てで原稿に回した言い回し（見本の手当ての節の分と、上で足した [5]）
    for n, say, terms, _ in check_notes.care_items(o.read_text(encoding="utf-8")):
        said[n] = said.get(n, "") + "".join(f"{x}。" for x in [*say, *terms])
    (w / "script.md").write_text("".join(f"## {n}\n" + "あ" * max(0, 545 - len(said.get(n, ""))) + said.get(n, "") + "\n\n"
                                         for n in range(1, 16)), encoding="utf-8")
    out = {i: m for m, i, _ in check_outline.check(o)}
    assert not {"原稿", "原稿の字数", "原稿の図の指し方", "原稿の手当て"} & set(out)
