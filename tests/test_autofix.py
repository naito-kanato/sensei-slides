"""組む段の自動の直し（zemi/autofix.py。Deck.save が保存の直前に呼ぶ）：描画の検査が ERROR にするもののうち、直し方が1つに決まるものを
止めずに直す。下付き（T_m）・本文の行末の「。」・原稿の図の向き・語の途中の改行。誤って直さないもの（ファイル名・URL・2文の行・です・ます調・
引用・英語・図が2つ・入らない改行）と、直したら検査に出ないことを見る。make_deck の notes.md の直しと、まとめの枚の赤字（scaffold）も。"""
from pptx import Presentation
from PIL import Image

import check_layout as cl
import make_deck
import render_check_py
from scaffold.write import red_answer, red_pair
from zemi import Deck, autofix


def paras(pptx, slide):
    """枚の本文の段落：[(図形の名前, 文, 下付きの文字)]。"""
    out = []
    for sh in Presentation(str(pptx)).slides[slide - 1].shapes:
        if sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                subs = "".join(r.text for r in p.runs if r._r.rPr is not None and r._r.rPr.get("baseline") == autofix.SUB_BASELINE)
                out.append((sh.name, "".join(r.text for r in p.runs), subs))
    return out


def notes_of(pptx, slide):
    return Presentation(str(pptx)).slides[slide - 1].notes_slide.notes_text_frame.text


def body_deck(tmp_path, items, lang=None, name="a.pptx", capsys=None):
    d = Deck(workdir=tmp_path / "build", lang=lang)
    d.title_slide(["題"], author="名前")
    s = d.slide("題", summary="結論の一文をここに書く")
    s.heading("見出し")
    s.at(1.0, 2.0)
    s.block("要点：", items)
    out = tmp_path / name
    d.save(out)
    return out


def fig(tmp_path):
    f = tmp_path / "fig.png"
    Image.new("RGB", (800, 600), (200, 100, 100)).save(f, dpi=(200, 200))
    return f


# ---- 下付き -----------------------------------------------------------------------------------------------------
def test_raw_subscript_is_set_as_subscript(tmp_path, capsys):
    pptx = body_deck(tmp_path, ["{r:融点} T_m で粘りが急変・V_IF と ν_J", "根拠の数値 42%"])
    rows = paras(pptx, 2)
    line = next(r for r in rows if "融点" in r[1])
    assert line[1] == "融点 Tm で粘りが急変・VIF と νJ" and line[2] == "mIFJ"   # 「_」が消え、後ろが下付き
    assert not cl.text_marks(pptx).get(2, {}).get("subs")   # 検査の型（RAW_SUB）にもう当たらない
    assert "自動で直した：下付き 3" in capsys.readouterr().out


def test_file_names_urls_and_code_words_are_not_subscripted(tmp_path, capsys):
    items = ["データ x_1.csv と run_all.py", "変数 my_var・max_size", "https://example.org/a_b の表"]
    pptx = body_deck(tmp_path, items)
    texts = [r[1] for r in paras(pptx, 2)]
    assert "データ x_1.csv と run_all.py" in texts and "変数 my_var・max_size" in texts and "https://example.org/a_b の表" in texts
    assert all(not r[2] for r in paras(pptx, 2) if "x_1" in r[1] or "my_var" in r[1] or "example" in r[1])
    assert "下付き" not in capsys.readouterr().out
    assert not cl.text_marks(pptx).get(2, {}).get("subs")   # 検査も当てない（同じ型）


# ---- 本文の行末の「。」 --------------------------------------------------------------------------------------------
def test_period_at_line_end_is_dropped_only_when_the_fix_is_clear(tmp_path, capsys):
    items = ["粘りが急に変化する。", "合っています。", "A は増える。B は減る", "答えは「はい。」", "（例：冷やすと固まる。）"]
    pptx = body_deck(tmp_path, items)
    texts = [r[1] for r in paras(pptx, 2)]
    assert "粘りが急に変化する" in texts            # 「。」だけ落とす
    assert "合っています。" in texts                # です・ます調は言い換えが要る（ERROR のまま）
    assert "A は増える。B は減る" in texts          # 2文の行は直さない（行末に「。」も無い）
    assert "答えは「はい。」" in texts              # かぎかっこの中は見ない
    assert "（例：冷やすと固まる）" in texts         # 閉じかっこの前の「。」も行末
    assert "「。」 2" in capsys.readouterr().out


def test_two_sentences_in_one_line_are_left_for_the_writer(tmp_path):
    pptx = body_deck(tmp_path, ["A は増える。B は減る。"])
    assert "A は増える。B は減る。" in [r[1] for r in paras(pptx, 2)]


def test_english_sentence_keeps_its_period(tmp_path):
    """英語の箇条は「.」を落としても文のまま（検査が求めるのは句にすること）。直さず ERROR のまま。"""
    pptx = body_deck(tmp_path, ["The model cannot see the source.", "Key number 42%"], lang="English")
    assert "The model cannot see the source." in [r[1] for r in paras(pptx, 2)]


def test_notes_and_title_are_not_touched_by_the_period_fix(tmp_path):
    d = Deck(workdir=tmp_path / "build")
    s = d.slide("題", summary="結論はこうなる。")
    s.heading("見出し")
    s.at(1.0, 2.0)
    s.p("本文の行")
    s.notes("原稿は文で話す。")
    out = tmp_path / "n.pptx"
    d.save(out)
    assert notes_of(out, 1) == "原稿は文で話す。"
    assert any(t == "結論はこうなる。" for _, t, _ in paras(out, 1))   # 結論の一文（本文ではない）は見ない


# ---- 原稿の図の向き -----------------------------------------------------------------------------------------------
def fig_deck(tmp_path, note, figs, name="f.pptx", lang=None):
    f = fig(tmp_path)
    d = Deck(workdir=tmp_path / "build", lang=lang)
    s = d.slide("題", summary="結論の一文をここに書く")
    s.heading("見出し")
    s.at(6.5, 2.0)
    s.block("要点：", ["{r:融点} が急に変化", "根拠の数値 42%"])
    for x in figs:
        s.image(f, x=x, y=1.9, w=3.0)
    s.notes(note)
    out = tmp_path / name
    d.save(out)
    return out


def test_notes_direction_follows_the_only_figure(tmp_path, capsys):
    pptx = fig_deck(tmp_path, "右の図を見てください。右の図の山が大事。", [0.6])
    assert notes_of(pptx, 1) == "左の図を見てください。左の図の山が大事。"
    out = capsys.readouterr().out
    assert "図の向き 1" in out and "原稿の図の向き [1] 右→左" in out


def test_notes_direction_in_english(tmp_path):
    pptx = fig_deck(tmp_path, "The figure on the right shows the peak.", [0.6], lang="English")
    assert notes_of(pptx, 1) == "The figure on the left shows the peak."


def test_two_figures_leave_the_notes_as_they_are(tmp_path):
    pptx = fig_deck(tmp_path, "下の図を見てください。", [0.6, 3.8])
    assert notes_of(pptx, 1) == "下の図を見てください。"   # 図が2つ：どちらを指すか決まらない（ERROR のまま）


def test_notes_reading_panels_of_one_figure_are_left(tmp_path):
    """図が1つでも、原稿が向きを2つ言う・図の中の一部を言うなら、パネルを読んでいる見込みが高いので直さない。"""
    for k, note in enumerate(["左の図は 14 T の地図です。右の図が、その読み方です。",   # 図の中の左右のパネル
                              "図の右側のグラフで、折れが動きます。",
                              "下の図の印が3か所です。上のグラフが測定です。"]):
        pptx = fig_deck(tmp_path, note, [0.6], name=f"p{k}.pptx")
        assert notes_of(pptx, 1) == note


def test_compound_direction_is_a_panel_and_is_not_checked():
    """「左下の図」「右上の図」は図の中のパネル。検査（と直し）の「下の図」「上の図」に当てない。"""
    fig_right_top = [{"left": 600, "top": 140, "width": 300, "height": 200, "type": cl.MSO_PICTURE, "name": "図", "ph": None}]
    assert cl.notes_where_mismatch("次に左下の図です。", fig_right_top, 960) is None
    assert cl.notes_where_mismatch("次に下の図です。", fig_right_top, 960) == "下"


def test_make_deck_puts_the_same_fix_into_notes_md(tmp_path):
    (tmp_path / "notes.md").write_bytes("## 1\r\n表紙\r\n\r\n## 2\r\n右の図を見る。※ 右の図は資料から\r\n\r\n## 3\r\n右の図\r\n".encode("utf-8"))
    text = "自動で直した：図の向き 1（止めずに直した。直し方が1つに決まるものだけ）\n  原稿の図の向き [2] 右→左\nsaved x.pptx (3 slides)\n"
    lines = make_deck.autofixed(tmp_path, text)
    assert lines[0].startswith("自動で直した：") and "notes.md も直した：[2] 右→左" in lines[1]
    assert (tmp_path / "notes.md").read_bytes().decode("utf-8") == "## 1\r\n表紙\r\n\r\n## 2\r\n左の図を見る。※ 左の図は資料から\r\n\r\n## 3\r\n右の図\r\n"
    assert make_deck.autofixed(tmp_path, "saved x.pptx (3 slides)\n") == []


# ---- 語の途中の改行 ----------------------------------------------------------------------------------------------
def test_break_before_a_particle_moves_to_a_phrase_boundary(tmp_path, capsys):
    d = Deck(workdir=tmp_path / "build")
    s = d.slide("題", summary="結論の一文をここに書く")
    s.heading("見出し")
    s.at(1.0, 2.0)
    s.lead(["SNS 接合・転移端・半導体\nとも、1 Hz で約10⁻¹⁵ W"], "{r:差の成分}を取り出す")
    out = tmp_path / "b.pptx"
    d.save(out)
    texts = [t for _, t, _ in paras(out, 1)]
    assert "SNS 接合・転移端・" in texts and "半導体とも、1 Hz で約10⁻¹⁵ W" in texts
    assert "語の途中の改行 1" in capsys.readouterr().out


def test_break_that_cannot_move_without_widening_is_left(tmp_path):
    """動かすと行が枠より広がる（右の限りで折らない枠）なら、動かさない（ERROR のまま）。"""
    d = Deck(workdir=tmp_path / "build")
    s = d.slide("題", summary="結論の一文をここに書く")
    s.heading("見出し")
    s.text(1.0, 2.0, "電流電圧電荷電場電位\nで決まる", fit=False)
    out = tmp_path / "c.pptx"
    d.save(out)
    texts = [t for _, t, _ in paras(out, 1)]
    assert "電流電圧電荷電場電位" in texts and "で決まる" in texts


# ---- 直したら検査に出ない（描いて、描画の検査を通す） ------------------------------------------------------------------
def test_fixed_deck_has_no_such_errors(tmp_path):
    f = fig(tmp_path)
    d = Deck(workdir=tmp_path / "build")
    d.title_slide(["題"], author="名前")
    s = d.slide("題", summary="結論の一文をここに書く")
    s.heading("見出し")
    s.at(6.5, 2.0)
    s.block("要点：", ["{r:融点} T_m で粘りが急変する。", "根拠の数値は V_D の 42%"])
    s.lead(["SNS 接合・転移端\nとも、1 Hz で"], "{r:差}を取る")
    s.image(f, x=0.6, y=1.9, w=3.0)
    s.notes("右の図を見てください。")
    pptx = tmp_path / "all.pptx"
    d.save(pptx)
    render_check_py.render(pptx, tmp_path / "render")
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cl.main(str(tmp_path / "render" / "shapes.json"), str(pptx), brief=True)
    out = buf.getvalue()
    for kind in ("下付きになっていない文字", "文章調の行", "原稿が「", "語の途中で改行"):
        assert kind not in out, kind


# ---- まとめの枚の赤字（scaffold） ---------------------------------------------------------------------------------------
def test_recap_pair_that_carries_the_conclusion_is_red():
    pairs = [("相転移で固まった固体", "並び直しが止まった液体"), ("Tg は物質の定数", "冷やし方で動く値")]
    assert red_pair(pairs, "ガラスは並び直しが観測時間内に終わらなくなった液体")[0][1] == "{r:並び直しが止まった液体}"
    assert red_pair(pairs, "まったく別の話")[0][1] == "並び直しが止まった液体"   # 重なる語が無い：付けない（AI が選ぶ）
    already = [("前", "{r:後}"), ("前2", "並び直しが止まった液体")]
    assert red_pair(already, "並び直し") == already                     # もう赤がある
    assert red_pair([("TODO 前", "TODO 並び直し")], "並び直し") == [("TODO 前", "TODO 並び直し")]


def test_recap_answer_gets_one_short_clause_in_red():
    ans = "言える。地上で数えた20 kHz の圧力のリズムが宇宙でも出て、比推力も理想どおり"
    assert red_answer(ans, "同じリズムと理想どおりの推力で確認") == "言える。地上で数えた20 kHz の圧力のリズムが宇宙でも出て、{r:比推力も理想どおり}"
    long_only = "地上で数えた二十キロヘルツの圧力のリズムが宇宙でも同じように出てきた"   # 20字を超える句しか無い
    assert red_answer(long_only, "圧力のリズム") == long_only
    assert red_answer("{r:もう赤}、ほか", "もう赤") == "{r:もう赤}、ほか"


def test_scaffold_puts_the_recap_key_word_in_red(root, tmp_path):
    """scaffold が組むまとめの枚（前と後）に、結論と重なる答えの側の1か所の赤字が入る（設計メモで★を付けていなくても）。"""
    import shutil
    import scaffold
    src = root / "examples" / "course" / "_work" / "AI活用講座_01"
    work = tmp_path / "AI活用講座_01"
    work.mkdir()
    for f in ("memo.md", "memo_review.md"):
        shutil.copy2(src / f, work / f)
    assert scaffold.main([str(work)]) == 0
    recap = next(l for l in (work / "build.py").read_text(encoding="utf-8").splitlines() if l.startswith("s.recap("))
    assert recap.count("{r:") == 1 and "{r:次の言葉を選び足す}" in recap
