"""glyphs.py：論文 PDF の数式の記号の字形の化け（¼ → = など）を見つけ、安全なものだけを直す。pdf_pages.py text・excerpt.py・カードでの出方も。"""
import io
from contextlib import redirect_stdout

import glyphs
import excerpt

APS = [
    "the total mass M ¼ m1 þ m2 and ρðtÞ is 2GM=c2\nz ¼ 0.09 with η ¼ 2E=ð1 þ E=FÞ",
    "[31] Report, 1989, https://tds.example.org/ql/? c=11247.\nsee www.example.org/x?a=b&c=d\npffiffiffiffiffiffi η and ˆρ\nabout ¼ of them, Þórsson and Guðmundsson",
]


def test_fixed_in_aps_paper():
    pages, info = glyphs.fix_pages(APS)
    assert info["aps"] and info["enabled"]
    p1 = pages[0].splitlines()
    assert p1[0] == "the total mass M = m1 + m2 and ρ(t) is 2GM/c2"
    assert p1[1] == "z = 0.09 with η = 2E/(1 + E/F)"
    assert info["fixed"]["¼→="] == 3 and info["fixed"]["þ→+"] == 2 and info["fixed"]["=→/"] == 3
    assert len(pages[0]) == len(APS[0])                       # 1字を1字に（行・位置は変わらない）


def test_not_fixed_url_quarter_and_word():
    pages, _ = glyphs.fix_pages(APS)
    p2 = pages[1]
    assert "? c=11247" in p2 and "x?a=b&c=d" in p2         # URL の = は残す
    assert "about ¼ of them" in p2                          # 「¼ of」は4分の1かもしれない
    assert "Þórsson" in p2 and "Guðmundsson" in p2          # 語の中の þ ð Þ は残す


def test_suspects_reported_with_page_and_line():
    pages, info = glyphs.fix_pages(APS)
    found = glyphs.scan(pages, info["aps"])
    where = {(p, k) for p, k, _, _ in found}
    assert (2, 3) in where and (2, 4) in where and not any(p == 1 for p, _ in where)
    labels = next(s for p, k, s, _ in found if (p, k) == (2, 3))
    assert any("根号" in x for x in labels) and any("ハット" in x for x in labels)
    out = "\n".join(glyphs.report(pages, info))
    assert "直した" in out and "¼→= 3" in out and "△字形 p2・3行" in out and "--no-glyph-fix" in out


def test_plain_paper_left_alone():
    plain = ["About ¼ of the samples were cut at x=2 by Guðmundsson and Þórsson.\nWe set a = b and c=d."]
    pages, info = glyphs.fix_pages(plain)
    assert not info["aps"] and not info["fixed"] and pages == plain
    assert glyphs.scan(pages, info["aps"]) == [] and glyphs.report(pages, info) == []
    # APS 型でなくても、根号の化けは疑いとして出す
    assert glyphs.scan(["x\npffiffiffi 2"], False)[0][:2] == (1, 2)


def test_off_detects_only():
    pages, info = glyphs.fix_pages(APS, enabled=False)
    assert pages == APS and info["aps"] and not info["fixed"]
    out = "\n".join(glyphs.report(pages, info))
    assert "直さずにいる" in out and "△字形 p1・1行" in out


def _pdf(path, pages):
    import fitz
    doc = fitz.open()
    for t in pages:
        page = doc.new_page()
        y = 72
        for line in t.splitlines():
            page.insert_text((72, y), line, fontname="helv", fontsize=10)
            y += 14
    doc.save(str(path))


def test_pdf_pages_text_fixes_and_marks(tmp_path):
    import pdf_pages
    src = tmp_path / "paper.pdf"
    _pdf(src, ["I. INTRODUCTION\nthe mass M ¼ m1 þ m2 and rðtÞ", "II. MODEL\npffiffiffiffiffiffi n here\nwe use x ¼ y"])
    buf = io.StringIO()
    with redirect_stdout(buf):
        pdf_pages.text(src)
    d = tmp_path / "paper_text"
    assert "M = m1 + m2 and r(t)" in (d / "p01.txt").read_text(encoding="utf-8")
    index = (d / "index.md").read_text(encoding="utf-8")
    assert "字形の直し：する（APS 型の化け：あり）" in index and "△字形 p2・2行" in index and "¼→=" in index
    buf = io.StringIO()
    with redirect_stdout(buf):
        pdf_pages.text(src, pages="2")
    assert "△字形 p2・2行" in buf.getvalue()
    # 止める：直さずに作り直し、次の呼び出し（brief.py から、引数なし）でもそのまま
    with redirect_stdout(io.StringIO()):
        pdf_pages.text(src, glyph_fix=False)
    assert "¼" in (d / "p01.txt").read_text(encoding="utf-8")
    buf = io.StringIO()
    with redirect_stdout(buf):
        pdf_pages.text(src)
    assert buf.getvalue().startswith("もうある") and "字形の直し：しない" in buf.getvalue()
    # excerpt も、目次が「しない」なら直さない
    assert "¼" in excerpt.load(src)


def test_excerpt_and_card_show_glyph_lines(tmp_path):
    src = tmp_path / "paper.pdf"
    _pdf(src, ["Title\nI. INTRODUCTION\nthe mass M ¼ m1 þ m2\nII. MODEL\nwe set r ¼ pffiffiffiffiffiffi n\nIII. END\nend."])
    info = {}
    text = excerpt.load(src, info)
    assert info["aps"] and "M = m1 + m2" in text
    piece = excerpt.one(text, "II. Model")
    assert excerpt.glyph_notes(piece, text, info)[0].startswith("△字形 p1・5行")
    buf = io.StringIO()
    with redirect_stdout(buf):
        excerpt.main([str(src), "II. Model"])
    out = buf.getvalue()
    assert "直した" in out and "△字形 p1・5行" in out and "頁の画像" in out
    buf = io.StringIO()
    with redirect_stdout(buf):
        excerpt.main([str(src), "II. Model", "--no-glyph-fix"])
    assert "直さずにいる" in buf.getvalue() and "r ¼" in buf.getvalue()


def test_card_excerpt_gets_glyph_tail():
    """カードの抜き出し（cards/資料N.md）の末尾に、直しきれない疑いの行が付く。無ければ何も足さない。"""
    import cards
    info = {}
    text = "\f".join(glyphs.fix_pages(APS)[0])
    info.update(glyphs.fix_pages(APS)[1])
    tail = cards.glyph_tail(excerpt, text.split("\f")[1], text, info)
    assert "直した" in tail and "- △字形 p2・3行" in tail and "頁の画像" in tail
    assert cards.glyph_tail(excerpt, "no glyphs here", text, info) == ""
