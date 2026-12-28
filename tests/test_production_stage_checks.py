"""制作の段の検査：組んだその場で止める所（TODO・本文の手当て・原稿の流れ図の向き）と、標準の途中の回の出力を短くする所。

どれも、当たる例と当たらない例を1つずつ以上。描画は使わない（shapes.json は手で書き、pptx は python-pptx で作る）。
"""
import json

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches

import check_layout as cl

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


def test_top_to_bottom_on_a_horizontal_flow_is_found(tmp_path):
    p = flow_deck(tmp_path, "Read the flow chart from top to bottom.", arrows=("right", "right"))
    assert cl.flow_reading(p) == [(1, "Read the flow chart from top to bottom.", "横")]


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


# ---- 5. WARN は ERROR・✘ が0になった最初の回に、1回だけ判断させる


def _one_slide(path, text):
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text_frame.text = text
    prs.save(path)
    return path


