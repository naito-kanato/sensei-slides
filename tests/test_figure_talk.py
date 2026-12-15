"""scaffold.py --light の「原稿は図についてこう言う」：図を描く枚ごとに、その枚の原稿（script.md）のうち図を指す文だけを出す。

原稿は設計の担当が図より先に書くので、原稿の「図の左は…、右は…」「赤い棒」「2本の線」と、描いた図が食い違いやすい。
拾う文（位置・パネル・色・印・数・図の語）、拾わない文（言い回しの中の同じ字・ほかの枚の図・中身の無い「図を見て」）、
1枚3文・1文60字（全角に直して）・全部で40行の上限を確かめる。
"""
import shutil

import language as LG
import scaffold


def test_picks_sentences_that_point_at_the_figure():
    text = ("まず、前の時間の話をふり返ります。図の左は春の温度、右は秋の温度です。売上は去年より上がりました。"
            "赤い輪で囲んだ所が、温度の折れです。2本の線が交わる所を見てください。")
    assert scaffold.figure_sentences(text) == ["図の左は春の温度、右は秋の温度です", "赤い輪で囲んだ所が、温度の折れです",
                                               "2本の線が交わる所を見てください"]
    for s in ("パネル (b) は冬の記録です。", "差し込みは比です。", "画面は3コマで、箱が動く様子です。", "縦軸が圧力、横軸が時間です。",
              "黒い点が測った値です。", "点線は予想の値です。", "矢印は流れの向きです。", "グラフの山は2つあります。", "この曲線は右上がりです。",
              "図は、装置を横から見た断面です。", "On the left, the red curve is the warm run.", "The inset shows the ratio.",
              "Two peaks appear in the plot."):
        assert scaffold.figure_sentences(s), s


def test_does_not_pick_the_same_letters_in_other_words():
    """位置・色・図の字が、ほかの語の一部や言い回しのときは拾わない（左右される・表面・赤外線・面白い・意図・以上など）。"""
    for s in ("結果は条件に左右されます。", "表面の温度が上がります。", "発表の前に確かめます。", "赤外線で測ります。", "面白い結果です。",
              "その意図は明白です。", "10年以上の記録があります。", "その点で、2つは違います。", "心電図の記録とは別です。",
              "空白の欄は埋めません。", "値は下がり続けます。", "I want to figure out why.", "That is the right answer.",
              "We waited for the right time."):
        assert scaffold.figure_sentences(s) == [], s


def test_other_slides_and_empty_looks_are_not_picked():
    """ほかの枚の図を指す所（「3枚目の左の図」）は数えない。中身の無い「図を見てください」は出さない。"""
    assert scaffold.figure_sentences("3枚目の左の図を思い出してください。") == []
    assert scaffold.figure_sentences("図を見てください。では、このグラフを見てください。Let's look at the figure.") == []
    assert scaffold.figure_sentences("点線は3枚目の左の予想です。") == ["点線は3枚目の左の予想です"]   # 点線はこの枚の図


def test_three_sentences_at_most_and_long_ones_are_clipped():
    text = ("図は装置の全体です。" "左の箱が入口です。" "赤い矢印が流れです。" "2つの山の高さを比べます。" "右の図の点線が予想です。"
            "この結果は、何度も測ってたしかめた値で、ほかの方法でも同じ向きになり、条件を変えても大きくは変わらず、"
            "最後に青い丸印で示した所だけが外れています。")
    got = scaffold.figure_sentences(text)
    assert len(got) == scaffold.TALK_MAX == 3
    assert got == ["赤い矢印が流れです", "右の図の点線が予想です", got[2]]   # 重みの大きい文から選び、出てきた順に並べる
    assert got[2].startswith("…") and "青い丸印" in got[2]                   # 長い文は手がかりの語を残して切る
    assert all(LG.width(s) <= scaffold.TALK_WIDTH + 1 for s in got)
    assert all(LG.width(s) <= 61 for s in scaffold.figure_sentences("右の" + "とても長い説明の文で、" * 12 + "終わりです。"))


def test_notes_and_tags_are_not_read():
    text = ("<!-- 目安 400字前後 ／ 図の左は書き手のメモ -->\n\n図の右は夏の値です〔事実3〕。\n\n※ 出典：資料 p.2（図3 の左）\n")
    assert scaffold.figure_sentences(text) == ["図の右は夏の値です"]


def test_sentences_split_outside_quotes_and_abbreviations():
    assert scaffold.talk_sentences("図の右の「？」は、まだ分からない所です。次へ進みます。") == ["図の右の「？」は、まだ分からない所です。", "次へ進みます。"]
    assert scaffold.talk_sentences("Fig. 2 shows the data, e.g. the peak. Next, the inset.") == ["Fig. 2 shows the data, e.g. the peak.", "Next, the inset."]


MEMO = """# 設計メモ：第1回 ためし

## 2. 話の順番

| # | ●見出し | 青帯（結論） | 図で見せるもの | 本文の要点 | 役割 |
|---|---|---|---|---|---|
| 1 | 表紙 | — | — | — | 表紙 |
| 2 | 実物 | A になる | 実物：資料の図：Fig. 2(a)（p.3） | a | 本文 |
| 3 | 比べ | B になる | 違い：比較：A（a）と B（b） | b | 本文 |
| 4 | 仕組み | C になる | 仕組み：模式図：箱と矢印（読み方：矢印＝向き） | c | 本文 |
| 5 | 結果 | D になる | 比べる：棒グラフ：データ1 | d | 本文 |
"""
FIGS = ('def f_s04():\n    """TODO 図の案：仕組み：模式図：箱と矢印"""\n    raise NotImplementedError\n\n\n'
        'def f_s05():\n    """棒グラフ（scaffold.py が3b節の表から描いた）"""\n    pass\n')


def _work(tmp_path, script: str):
    w = tmp_path / "_work" / "ためし_01"
    w.mkdir(parents=True)
    (w / "memo.md").write_text(MEMO, encoding="utf-8")
    (w / "figs.py").write_text(FIGS, encoding="utf-8")
    (w / "script.md").write_text(script, encoding="utf-8")
    return w


def test_drawn_slides_are_todo_figures_and_source_figures(tmp_path):
    """図を描く枚：figs.py の TODO の関数の枚と、資料の図を貼る枚。描き上げた棒グラフの枚は入れない。"""
    w = _work(tmp_path, "")
    assert scaffold.drawn_slides(w) == [2, 4]


def test_drawn_slides_include_powerpoint_parts(tmp_path):
    """PowerPoint の部品（流れ図・表・比べ）の枚も入れる：TODO の部品は制作の担当が組み、scaffold が組んだ部品も言い方を確かめる。"""
    w = _work(tmp_path, "")
    bar = "# " + "-" * 64 + " {}"
    (w / "build.py").write_text("\n".join([
        bar.format(3), 's.p("b")', "# TODO 違い：比較：A（a）と B（b）（画像ではなく s.compare で組む）",
        bar.format(5), 's.p("d")', 'if (FIG / "s05.png").exists(): s.figure_beside(FIG / "s05.png")   # 図：比べる：棒グラフ：データ1',
        bar.format(6), 's.p("e")', 's.flow(["x", "y"])   # 図の案から scaffold.py が組んだ（言い方を確かめる）',
        'NOTES = load_notes(HERE / "notes.md")']) + "\n", encoding="utf-8")
    assert scaffold.drawn_slides(w) == [2, 3, 4, 6]


def test_figure_talk_lists_only_drawn_slides_with_figure_sentences(tmp_path):
    w = _work(tmp_path, "## 2\n図の左は (a) の断面です。値は大きくなります。\n\n## 3\n画面の左が A、右が B です。\n\n"
                        "## 4\nここで仕組みを考えます。\n\n## 5\n青い棒が大きい値です。\n")
    lines = scaffold.figure_talk(w)
    assert lines[0] == "[2] 『図の左は (a) の断面です』"
    assert len(lines) == 2 and lines[1].startswith("→ 描いた図と合わない文は、notes.md") and "plan_changes.md" in lines[1]
    (w / "script.md").unlink()
    assert scaffold.figure_talk(w) == []


def test_figure_talk_stays_within_the_line_limit(tmp_path):
    """全部で40行を超えるなら、枚の番号だけ（出力が長くなりすぎない）。"""
    w = tmp_path / "w"
    w.mkdir()
    n = scaffold.TALK_LINES + 5
    (w / "figs.py").write_text("".join(f'def f_s{k:02d}():\n    """TODO 図の案：模式図"""\n\n' for k in range(2, n + 2)), encoding="utf-8")
    (w / "script.md").write_text("".join(f"## {k}\n図の左は A、右は B です。\n\n" for k in range(2, n + 2)), encoding="utf-8")
    lines = scaffold.figure_talk(w)
    assert len(lines) == 2 and lines[0].startswith("図を指す文がある枚：2・3・4") and "番号だけ" in lines[0]


def test_light_prints_the_figure_talk_next_to_the_figure_todos(root, tmp_path, capsys):
    """--light の出力：figs.py の TODO の図のすぐあとに、図を描く枚の原稿の言葉（40行まで）。依頼文と同じ見出しの言葉。"""
    src = root / "examples" / "course" / "_work" / "AI活用講座_01"
    w = tmp_path / "_work" / "AI活用講座_01"
    w.mkdir(parents=True)
    for f in ("memo.md", "memo_review.md", "script.md", "data_1.md"):
        shutil.copy2(src / f, w / f)
    assert scaffold.main([str(w), "--light"]) == 0
    out = capsys.readouterr().out
    head = "===== 図を描く前に：原稿は図についてこう言う"
    assert out.index("===== figs.py の TODO の図") < out.index(head)
    sec = out[out.index(head):].split("\n\n=====")[0].strip().splitlines()
    assert 3 <= len(sec) <= scaffold.TALK_LINES and sec[-1].startswith("→ ")
    drawn = scaffold.drawn_slides(w)
    for line in sec[1:-1]:
        assert line.startswith("[") and "] 『" in line and int(line[1:line.index("]")]) in drawn
    brief = (root / "assets" / "briefs" / "軽量の制作の担当.md").read_text(encoding="utf-8")
    assert "原稿は図についてこう言う" in brief
