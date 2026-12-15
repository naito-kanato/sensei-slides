"""図の下書き（figdraft.py）：描く前に「何に気づかせる図か」を決め、模式図が箱と矢印だけにならないようにする。"""
import shutil

import figdraft

FIGS = '''
def f_next():
    """気づく：上位1つの候補が大半"""
    f, ax = fig()
    ax.barh([0, 1], [0.6, 0.1])
    save(f, OUT / "s03.png")


def f_tokens():
    """実物：トークンの箱の列
    気づく：候補ごとに確からしさが違う
    配置：左から右へ
    ラベル：トークン"""
    f, ax = blank()
    box(ax, 0, 0, 1, 1, "明日")
    save(f, OUT / "s04.png")


def f_temp():
    """温度ごとの確率"""
    f, ax = fig()
    ax.bar([0, 1], [1, 2])
    save(f, OUT / "s09.png")
'''


def _work(tmp_path, root):
    w = tmp_path / "_work" / "AI活用講座_01"
    w.mkdir(parents=True)
    shutil.copy(root / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md", w / "memo.md")
    return w


def test_template_per_drawn_figure(tmp_path, root, capsys):
    w = _work(tmp_path, root)
    assert figdraft.main([str(w)]) == 0
    out = capsys.readouterr().out
    assert "### 4枚目" in out and "実物：" in out and "配置：" in out      # 模式図は4行
    assert "### 3枚目" in out and "気づく：" in out                        # グラフは「気づく」
    assert "### 5枚目" not in out                                         # 流れ図（PowerPoint の部品）は描かないので出さない


def test_graph_draft_takes_the_data_surprise():
    text = ("## 3b. データ\n\n### データ1：自己評価と中間結果\n- 驚き：自己評価は8割が S・A、中間は半分が B・C\n"
            "- 単位：％\n| 項目 | 値 |\n|---|---|\n| a | 1 |\n| b | 2 |\n\n## 4. 決め事\n")
    t = figdraft.template(5, "棒グラフ", "比べる：棒グラフ：データ1", text)
    assert "気づく：自己評価は8割が S・A" in t


def test_check_drafts_and_box_only_schematics(tmp_path, root):
    w = _work(tmp_path, root)
    assert figdraft.check(w)[0][0] == "・"                                 # figs.py がまだ無い
    (w / "figs.py").write_text(FIGS, encoding="utf-8")
    res = figdraft.check(w)
    msgs = {m: [x for mm, _, x in res if mm == m] for m in ("✘", "△", "✔")}
    assert any("9枚目" in x and "気づく" in x for x in msgs["✘"])          # グラフに「気づく」が無い
    assert any("10枚目" in x for x in msgs["△"])                          # 描く関数が無い
    assert "3枚目" in msgs["✔"][0] and "4枚目" in msgs["✔"][0]            # トークンの箱は箱そのものが実物
    (w / "figs.py").write_text(FIGS.replace("実物：トークンの箱の列", "実物：原子の並び"), encoding="utf-8")
    assert any("4枚目" in x and "箱と矢印" in x for _, _, x in figdraft.check(w))


def test_check_reads_f_string_names_and_unnumbered_functions(tmp_path, root):
    w = _work(tmp_path, root)
    (w / "figs.py").write_text('def f_a():\n    """気づく：差"""\n    save(f, OUT / f"s{3:02d}.png")\n\n'
                               'def f_b():\n    """温度"""\n    for n in (6, 7):\n        save(f, OUT / f"s{n:02d}.png")\n', encoding="utf-8")
    res = figdraft.check(w)
    assert any(m == "✔" and "3枚目" in x for m, _, x in res)               # f"s{3:02d}.png" も 3枚目と読む
    assert any(m == "✘" and "f_b" in x for m, _, x in res)                  # 番号の読めない関数も「気づく」は見る


def test_fig_cells_reads_both_tables(root):
    import figplan
    text = (root / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md").read_text(encoding="utf-8")
    assert not any("データ1" in c for c in figplan.fig_cells(text, "memo")[7])
    table = ("| スライド | テーマか難所か | 何をどう描くか | 値の出どころ |\n|---|---|---|---|\n"
             "| 7 | 難所 | 頼みたいことと次の語の予測の違い（データ1の割合を添える） | Ouyang et al. (2022) |\n")
    text = text.replace("## 5. 図の案（任意）\n", "## 5. 図の案（任意）\n\n" + table, 1)   # 見本の5節は空なので表を足す
    assert any("データ1" in c for c in figplan.fig_cells(text, "memo")[7])   # 図の案の表に書いた指し先も拾う


def test_panel_count_counts_only_the_panels_placed_side_by_side():
    """図の案の欄から、1枚に並べる資料の図の数：図の番号の直後の字だけを数える。"""
    import figdraft
    cases = [("Fig. 1(c) と Fig. 2(a) を左右に", 2), ("Fig.4(a)(b) を並べて切り出す", 2), ("Fig. 2(b)(c)(d)・左文右図", 3),
             ("Fig. 4(a) と (b)〜(g) の切り出し", 7), ("資料 p.26 の3パネル（元の値・差し引いた後・合わせた線）", 3),
             ("ED Fig.10a,b の2パネルを並べる", 2), ("Fig.1e–g を左から順に", 3), ("Fig.3a・3b（左文右図）", 2),
             ("左＝手持ちの図 ans/x.png、右＝Fig. 3c", 2), ("序・Fig. 1a,b", 2),
             ("Fig.2c（左文右図）", 1), ("実物：資料の図：Fig. 2(b)（(c) と (d) は注記と原稿で）", 1),
             ("実物：資料の図：Fig.2(a) c 軸の向きの値（p.3）。3倍に拡大した", 1), ("教科書 図8.10（p.264。左に曲線）", 1),
             ("仕組み：資料の図：Fig. 1（2つの場合を並べた図） ／ Fig. 1 をそのまま", 1), ("模式図：箱と矢印", 0)]
    for cell, want in cases:
        assert figdraft.panel_count(cell) == want, cell


def test_font_marks_warns_only_when_panels_are_side_by_side(tmp_path):
    """資料の図を2つ以上1枚に並べる枚だけ △「図の字の見込み」。1パネルの枚・自分で描く図の枚には出さない。"""
    import figdraft
    w = tmp_path / "_work" / "ためし"
    w.mkdir(parents=True)
    (w / "outline.md").write_text("""# 構成案

## 構成

| # | ●見出し | 青帯（結論） | 図で見せるもの | 本文の要点 | 役割 |
|---|---|---|---|---|---|
| 1 | 表紙 | — | — | — | 表紙 |
| 2 | 実物 | A になる | 実物：資料の図：Fig. 1(c) と Fig. 2(a)（p.2） | a | 本文 |
| 3 | 結果 | B になる | 結果：資料の図：Fig. 3(a)（p.4） | b | 本文 |
| 4 | 仕組み | C になる | 仕組み：模式図：箱と矢印（読み方：矢印＝向き） | c | 本文 |
""", encoding="utf-8")
    marks = figdraft.font_marks(w)
    assert len(marks) == 1 and marks[0][:2] == ("△", "図の字の見込み") and "[2] 2つ" in marks[0][2] and "[3]" not in marks[0][2]
    assert "残す△：図の字の見込み" in marks[0][2]
    (w / "outline.md").write_text((w / "outline.md").read_text(encoding="utf-8").replace("Fig. 1(c) と Fig. 2(a)", "Fig. 1(c)"), encoding="utf-8")
    assert figdraft.font_marks(w) == []
