"""図の注記が図の左へ伸びないこと、表紙の長い題が幅に入るまで小さくなること（zemi/）。"""
from pptx import Presentation

from zemi import Deck, SLIDE_W


def test_long_cover_title_shrinks(tmp_path, capsys):
    d = Deck(workdir=tmp_path / "build")
    d.title_slide(["第1回 長い題の講座はなぜ冷やすと損失が変わるのか"])
    out = tmp_path / "cover.pptx"
    d.save(out)
    prs = Presentation(out)
    tb = next(sh for sh in prs.slides[0].shapes if sh.has_text_frame and "長い題" in sh.text_frame.text)
    assert tb.left >= 0 and tb.left + tb.width <= prs.slide_width
    size = tb.text_frame.paragraphs[0].runs[0].font.size.pt
    assert size < 44
