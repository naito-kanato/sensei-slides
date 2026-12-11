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


def test_wrap_fit_uses_fewest_lines_and_avoids_bad_breaks():
    """前の版は真ん中で2つに分けるのをくり返し、3行で入る答えを4行にし、括弧の中（「（I₀ の／下がり」）で折った（12-08 の輪読版）。"""
    from zemi import wrap_fit, text_width_pt, parse_markup, INSET_X
    t = "高周波が直流特性に残す3つの跡（I₀ の下がり・直流のずれ・段の電圧）を、直流で読む"
    for width in (4.9, 5.3, 6.5):
        out = wrap_fit(t, width, 24).split("\n")
        assert "".join(out).replace(" ", "") == t.replace(" ", "")
        room = width - 2 * INSET_X
        assert all(text_width_pt(parse_markup(ln), 24) / 72.0 <= room for ln in out)
        # 字で詰めて折ったときの行数（いちばん少ない行数）と同じ
        n, cur = 1, ""
        for ch in t:
            if text_width_pt(parse_markup(cur + ch), 24) / 72.0 > room:
                n, cur = n + 1, ch
            else:
                cur += ch
        assert n <= len(out) <= n + 1, out   # 語の途中で折るより1行増やすことはある
        assert not any(ln.startswith(("を", "の", "が", "、", "・", "）")) for ln in out), out
    q = wrap_fit("直流の特性で読む接合で、どうやって高周波を測り・混ぜ・電圧を決めるのか？", 4.9, 24).split("\n")
    assert q[0].endswith("、"), q            # 「、」の後ろで折る
    if text_width_pt(parse_markup("測り・混ぜ・電圧を決めるのか？"), 24) / 72.0 <= 4.9 - 2 * INSET_X:
        assert any("測り・混ぜ・電圧" in ln for ln in q), q   # 「・」の並びは1行に（3行で入るとき。MS PGothic より広い書体では入らない）


def test_recap_reflows_manual_break_and_keeps_words():
    """12-08：手で入れた改行の2行目が入らず「電圧標準の／3役を…」と短い行ができ、答えは「3役はど／れも」と語の途中で折れた。"""
    s = _recap()
    texts = {sh.name: sh.text_frame.text.split("\n")[1:] for sh in s.slide.shapes if sh.name in ("まとめの問い", "まとめの答え")}
    assert not any(ln.endswith("ど") or ln.startswith("れも") for ln in texts["まとめの答え"]), texts
    assert "電圧標準の" not in texts["まとめの問い"], texts
