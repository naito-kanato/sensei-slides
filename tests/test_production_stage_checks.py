"""制作の段の検査：組んだその場で止める所（TODO・本文の手当て・原稿の流れ図の向き）と、標準の途中の回の出力を短くする所。

どれも、当たる例と当たらない例を1つずつ以上。描画は使わない（shapes.json は手で書き、pptx は python-pptx で作る）。
"""
import json

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches

import check_layout as cl
import check_notes as cn
import make_deck

W, H = 960, 540


def box(slide, name, left, top, width, height, text="", size=20, ph=None, type_=17):
    return {"slide": slide, "name": name, "type": type_, "left": left, "top": top, "width": width, "height": height,
            "ph": ph, "text": text, "tl": left + 5, "tt": top + 3, "tw": width - 10, "th": height - 6,
            "lines": max(1, text.count("\r") + 1), "paras": max(1, text.count("\r") + 1), "size": size}


def run(tmp_path, shapes, capsys):
    f = tmp_path / "shapes.json"
    f.write_text(json.dumps({"slideWidth": W, "slideHeight": H, "slides": 1, "shapes": shapes}, ensure_ascii=False), encoding="utf-8")
    code = cl.main(str(f))
    return code, capsys.readouterr().out


def title(text="部品の働き"):
    return box(1, "Title 1", 40, 20, 600, 60, text, size=44, ph=cl.PH_TITLE, type_=14)


# ---- 1. スライドに残った TODO（check_layout の ERROR）

def test_todo_left_on_the_slide_is_an_error(tmp_path, capsys):
    code, out = run(tmp_path, [title(), box(1, "TextBox 2", 72, 140, 400, 200, "前提の一言\r⇒ TODO 確かめた結果")], capsys)
    assert code == 1
    assert "[ERROR] TODO が残っている" in out and "build.py" in out


def test_todo_in_the_title_is_an_error(tmp_path, capsys):
    code, out = run(tmp_path, [title("TODO 題名"), box(1, "TextBox 2", 72, 140, 400, 200, "入力の量と出力の量")], capsys)
    assert code == 1 and "TODO が残っている" in out


def test_slide_without_todo_has_no_todo_error(tmp_path, capsys):
    code, out = run(tmp_path, [title(), box(1, "TextBox 2", 72, 140, 400, 200, "やることの一覧（ToDo）\rTODOS という名の表")], capsys)
    assert "TODO が残っている" not in out


def test_todo_in_figure_text():
    """図の中の文字（figkit が PNG に書いた FigTexts）に残った TODO も見る。直すのは figs.py。"""
    assert [w for w, _ in cl.todo_left([], "入力 | TODO 値")] == ["図の中の文字"]
    assert cl.todo_left([], "入力 | 出力") == []
    assert cl.todo_left([box(1, "TextBox 2", 72, 140, 400, 200, "入力の量")], "") == []


# ---- 2. 本文の側の手当て（check_notes の ✘。組んだあと、スライドの文字を渡されたときだけ）

MEMO = """## 9. 引っかかりへの手当て
- [2] 穴：比の向きが無い → 本文に「出力電圧を入力電圧で割った比率」、原稿で「割る順番に注意」
- [3] 穴：記号の意味 → 括弧で「単位時間あたりの変化量と測定誤差」
- [4] 穴：前提 → 要点に「温度」
- [5] 穴：読み方 → 原稿で「割る順番に注意して読む練習」
- [6] 穴：型番 → 原稿の※に括弧で「装置の型番と製造年と保証期間」
"""


def test_body_care_items_are_body_side_phrases_only():
    """本文・要点・括弧の言い回しだけを拾う。原稿の側（care_items が見る）と、中身の語が2つ以下の短い言い回しは拾わない。"""
    assert cn.body_care_items(MEMO) == [(2, "出力電圧を入力電圧で割った比率"), (3, "単位時間あたりの変化量と測定誤差")]


def test_body_care_missing_from_slide_and_notes_is_found():
    slides = {2: "出力電圧÷入力電圧＝比率", 3: "記号の一覧"}
    assert cn.missing_body_care(MEMO, {}, slides) == [(3, "単位時間あたりの変化量と測定誤差")]


def test_body_care_moved_to_notes_or_other_slide_passes():
    """言い方を変えて原稿に移した・ほかの枚に移したものは通す（_contains と同じゆるさ）。"""
    slides = {2: "出力電圧÷入力電圧＝比率", 3: "記号の一覧"}
    assert cn.missing_body_care(MEMO, {3: "単位時間あたりの変化量と、測定の誤差を比べます。"}, slides) == []
    assert cn.missing_body_care(MEMO, {}, {**slides, 5: "単位時間あたりの変化量と測定誤差"}) == []


def test_body_care_is_checked_only_after_building(tmp_path):
    """check は、スライドの文字を渡されたときだけ本文の手当てを見る（設計の段の原稿の検査は本文がまだ無い）。"""
    (tmp_path / "notes.md").write_text("## 2\n比率を見ます。\n\n## 3\n記号を見ます。\n", encoding="utf-8")
    rows = cn.check(tmp_path, plan_text=MEMO, slide_texts={2: "出力電圧÷入力電圧＝比率", 3: "記号の一覧"})
    assert [(m, i) for m, i, _ in rows if i == "本文の手当て"] == [("✘", "本文の手当て")]
    assert not [r for r in cn.check(tmp_path, plan_text=MEMO) if r[1] == "本文の手当て"]


# ---- 3. 原稿が流れ図を画面と逆の向きで読む（make_deck の ✘）

def flow_deck(tmp_path, notes, arrows=("down", "down"), picture=False):
    """箱3つをブロック矢印でつないだ流れ図の1枚（arrows は矢印ごとの向き）。"""
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    vertical = all(a == "down" for a in arrows)
    for k in range(3):
        x, y = (Inches(6), Inches(0.5 + 1.6 * k)) if vertical else (Inches(0.3 + 3.2 * k), Inches(3))
        s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, Inches(2.5), Inches(0.9))
    for k, a in enumerate(arrows):
        kind = MSO_SHAPE.DOWN_ARROW if a == "down" else MSO_SHAPE.RIGHT_ARROW
        s.shapes.add_shape(kind, Inches(1 + k), Inches(6), Inches(0.5), Inches(0.5))
    if picture:
        png = tmp_path / "fig.png"
        Image.new("RGB", (300, 200), "white").save(png)
        s.shapes.add_picture(str(png), Inches(0.5), Inches(1), Inches(3), Inches(2))
    s.notes_slide.notes_text_frame.text = notes
    p = tmp_path / "deck.pptx"
    prs.save(p)
    return p


def test_left_to_right_on_a_vertical_flow_is_found(tmp_path):
    p = flow_deck(tmp_path, "まず結論を言います。流れ図を左から見てください。")
    assert cl.flow_reading(p) == [(1, "流れ図を左から見てください。", "縦")]
    rows = make_deck.flow_rows(p)
    assert [(m, i) for m, i, _ in rows] == [("✘", "原稿の流れ図の向き")]
    assert "図は描き直さない" in rows[0][2] and "上から" in rows[0][2]


def test_top_to_bottom_on_a_horizontal_flow_is_found(tmp_path):
    p = flow_deck(tmp_path, "Read the flow chart from top to bottom.", arrows=("right", "right"))
    assert cl.flow_reading(p) == [(1, "Read the flow chart from top to bottom.", "横")]


def test_reading_in_the_drawn_direction_passes(tmp_path):
    assert cl.flow_reading(flow_deck(tmp_path, "流れ図を上から見てください。")) == []
    assert cl.flow_reading(flow_deck(tmp_path, "Read the flow chart from left to right.", arrows=("right", "right"))) == []
    assert make_deck.flow_rows(flow_deck(tmp_path, "流れ図を上から見てください。")) == []


def test_flow_reading_skips_unclear_slides(tmp_path):
    """図を読む語の無い文・ほかの枚を言う文・画像のある枚・矢印の向きが混ざる枚は見ない（「左から」が別の物を指せる）。"""
    assert cl.flow_reading(flow_deck(tmp_path, "左から順に3つ挙げます。")) == []
    assert cl.flow_reading(flow_deck(tmp_path, "3枚目の図を左から見てください。")) == []
    assert cl.flow_reading(flow_deck(tmp_path, "図を左から見てください。", picture=True)) == []
    assert cl.flow_reading(flow_deck(tmp_path, "図を左から見てください。", arrows=("down", "right"))) == []


def test_flow_reading_can_check_given_notes(tmp_path):
    """notes を渡すと、pptx の原稿の代わりにそれを見る（組む前の原稿を、組んだ図と照らすとき）。"""
    p = flow_deck(tmp_path, "流れ図を上から見てください。")
    assert cl.flow_reading(p, notes={1: "図を左から読んでください。"}) == [(1, "図を左から読んでください。", "縦")]


# ---- 4. 途中の回の出力（直す所の中身と、あとで見る所の数だけ）

LAY = """--- slide 2
  [ERROR] 重なり: A × B → 直す
  [WARN] 1行が長い → 削る
--- slide 3
  [WARN] 本文が少ない → 足す
目安から外れた枚（直す）：
  [3] 40字・2行・最長20字 ← 文字が少ない
  [4] 150字・8行・最長22字 ← 文字量・行長
5 slides: 1 errors, 2 warnings"""
NOTES = [("✘", "原稿の作業メモ", "残ったメモ"), ("△", "原稿と図の色", "色の食い違い"), ("△", "原稿の1文の長さ", "長い文の中身")]


def test_brief_round_shows_what_to_fix_and_counts_the_rest():
    out = "\n".join(make_deck.check_lines_brief(LAY, NOTES, 1, 2))
    assert "--- slide 2" in out and "[ERROR] 重なり" in out and "5 slides" in out
    assert "[WARN]" not in out and "--- slide 3" not in out and "← 文字量" not in out
    assert "✘ 原稿の作業メモ：残ったメモ" in out and "△ 原稿と図の色：色の食い違い" in out   # 標準でも直す所は中身を出す
    assert "長い文の中身" not in out
    assert "あとで見る所：WARN 2・△ 1" in out and "←" not in out.split("あとで見る所")[1]


def test_brief_round_without_error_prints_no_layout_lines():
    lay = "--- slide 3\n  [WARN] 本文が少ない → 足す\n4 slides: 0 errors, 1 warnings"
    assert make_deck.check_lines_brief(lay, [], 0, 1) == ["あとで見る所：WARN 1（まだ直さない。中身は ERROR・✘ が0になった回にまとめて出し、WARN はそこで1回だけ判断する）"]
    assert make_deck.check_lines_brief("4 slides: 0 errors, 0 warnings", [], 0, 0) == []


def test_last_round_and_answer_runs_show_everything():
    """最後の回（渡す前の確認を出す回）と質問回答の回は、今までどおり全部を出す。"""
    out = make_deck.check_lines(LAY, NOTES, 1, 2)
    assert out[0] == LAY and "△ 原稿の1文の長さ：長い文の中身" in out


# ---- 5. WARN は ERROR・✘ が0になった最初の回に、1回だけ判断させる

def _round(work, pptx, used, n_err=0, n_warn=0, lay="1 slides: 0 errors, 0 warnings"):
    return make_deck.Round(work=work, argv=[], stage="仕上げ", used=used, cap=3, final=False, pptx=pptx, lay=lay,
                           n_err=n_err, n_warn=n_warn, tool="test")


def _one_slide(path, text):
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text_frame.text = text
    prs.save(path)
    return path


def test_warn_is_judged_once_after_errors_are_gone(tmp_path, capsys, monkeypatch):
    """ERROR の回は WARN を直させない。ERROR・✘ が0になった最初の回だけ、WARN の出た枚の画像を見て「直す／残す（理由）」を決めさせ、
    次の回からは判断し直させない（並べるだけだと手付かずで渡り、追わせると組み直しが重なって新しい ERROR を生んだ）。"""
    import build_log
    monkeypatch.setattr(make_deck, "run", lambda cmd, cwd: (1, ""))   # 原稿HTMLは作らない（ここでは次の一手の文だけを見る）
    w = tmp_path / "w"
    w.mkdir()
    lay = "--- slide 3\n  [WARN] 1行が長い → 削る\n--- slide 5\n  [WARN] 箱が多い・広い → まとめる\n5 slides: 0 errors, 2 warnings"
    # 1回目：ERROR がある → ERROR だけ直す
    r = _round(w, _one_slide(tmp_path / "a.pptx", "1"), 0, n_err=1, n_warn=2, lay="--- slide 2\n  [ERROR] 重なり → 直す\n" + lay)
    make_deck.report(r)
    make_deck.finish(r)
    out = capsys.readouterr().out
    assert not r.judge and "WARN はまだ直さない" in out and "[WARN]" not in out
    # 2回目：ERROR・✘ が0 → WARN を1回だけ判断する（WARN の出た枚の画像を出す）
    r = _round(w, _one_slide(tmp_path / "b.pptx", "2"), 1, n_warn=2, lay=lay)
    make_deck.report(r)
    make_deck.finish(r)
    out = capsys.readouterr().out
    assert r.judge and r.last and "WARN を1回だけ判断する" in out and "render/slide-03.png・render/slide-05.png" in out
    assert "[WARN] 1行が長い" in out and "残した WARN：枚・種類・理由" in out
    assert build_log.load(w)[-1].get("judge") is True
    # 3回目：直した回。WARN が残っても判断し直させない
    r = _round(w, _one_slide(tmp_path / "c.pptx", "3"), 2, n_warn=1, lay=lay)
    make_deck.report(r)
    make_deck.finish(r)
    out = capsys.readouterr().out
    assert not r.judge and "できあがり" in out and "判断し直さない" in out and "WARN を1回だけ判断する" not in out


def test_answer_deck_judges_warn_once_then_goes_to_review(tmp_path, capsys, monkeypatch):
    """質問回答のデッキも同じ：WARN を0まで直させず、1回だけ判断させてから完成後のレビューへ。"""
    monkeypatch.setattr(make_deck, "run", lambda cmd, cwd: (1, ""))
    w = tmp_path / "w"
    w.mkdir()
    (w / "answers.md").write_text("# 回答\n", encoding="utf-8")
    lay = "--- slide 2\n  [WARN] 1行が長い → 削る\n3 slides: 0 errors, 1 warnings"
    r = _round(w, _one_slide(tmp_path / "a.pptx", "1"), 0, n_warn=1, lay=lay)
    make_deck.report(r)
    make_deck.finish(r)
    out = capsys.readouterr().out
    assert r.judge and r.last and not r.todo and "そのあと完成後のレビュー" in out
