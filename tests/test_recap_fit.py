"""まとめの枚（s.recap 問い→答え）の箱は、中の文が全部入る高さにする。12-07 の講座で、手で入れた改行の2行目と、2つに分けた答えの行が
箱より広く、部品は2行と数えて箱を低くし、3行目（「か？」「む」）が箱の下からはみ出した。"""
import tempfile
from pathlib import Path


def _recap():
    from zemi import Deck
    d = Deck(workdir=Path(tempfile.mkdtemp()))
    s = d.slide("t", summary="3役はどれも、高周波で変わる I-V を直流で読む")
    s.heading("まとめ")
    s.recap("なぜ1つの接合が、検出・混合・\n電圧標準の3役をこなせるのか？",
            "高周波で I-V が変わり、3役はどれもその変わり方を直流で読む",
            ["3役は別々の量子効果 → I-V の変わり方を読む", "2次の項は捨てる誤差 → 検波と混合の信号"])
    return s


def test_recap_boxes_hold_every_line():
    from zemi import parse_markup, split_lines, text_width_pt, line_height_in
    s = _recap()
    for sh in s.slide.shapes:
        if sh.name not in ("まとめの問い", "まとめの答え"):
            continue
        lines = sh.text_frame.text.split("\n")
        inner = sh.width / 914400 - 2 * 0.12
        for ln in lines[1:]:                                   # 1行目は見出し（最初の問い・答え）
            assert text_width_pt(parse_markup(ln), 26) / 72.0 <= inner, ln
        assert sh.height / 914400 >= len(lines) * line_height_in(26), sh.name


def test_wrap_fit_keeps_kinsoku_and_markup():
    from zemi import wrap_fit
    out = wrap_fit("なぜ1つの接合が、検出・混合・電圧標準の3役をこなせるのか？", 4.0, 26)
    assert all(not ln.startswith(("、", "・", "？")) for ln in out.split("\n"))
    out = wrap_fit("{r:高周波で I-V が変わり}、3役はどれもその変わり方を直流で読む", 4.0, 26)
    assert "{r:高周波で I-V が変わり}" in out.replace("\n", "") and out.count("{") == out.count("}")
    assert all(ln.count("{") == ln.count("}") for ln in out.split("\n"))
