"""資料の図（論文・教科書の図の切り出し）と、言語に合わせたファイルの名前。英語の見本の作り直しで見つけた所。"""
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import check_layout as cl
import language as LG


def text_image(px: int, w=1000, h=600) -> bytes:
    """数字の行を何行か書いた画像（文字の高さ px）。"""
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.load_default(size=px)
    except TypeError:   # 古い Pillow
        font = ImageFont.load_default()
    for k in range(4):
        d.text((40, 40 + k * int(px * 2.2)), "10 20 30 40 50 60 70 80", fill="black", font=font)
    b = io.BytesIO()
    im.save(b, format="PNG")
    return b.getvalue()


def test_text_size_is_measured_from_the_image():
    """記録の無い図（資料の図）の文字の大きさを画像から測る。置く高さ 6 in・画像 600px なら 1px＝0.72pt。"""
    big = cl.glyph_pt(text_image(34), 6.0)     # 字の大きさ 34px ≒ 24pt
    small = cl.glyph_pt(text_image(14), 6.0)   # 14px ≒ 10pt
    assert big is not None and 17 <= big <= 30
    assert small is not None and small < cl.RASTER_FONT_MIN


def test_presenter_notes_in_english_are_caught():
    for t in ("ΔL ≈ 1/400 of a proton (my estimate)", "≈ 71 (our rough calculation)", "(not in the paper)",
              "about 3 km per M⊙ (back-of-the-envelope estimate)", "(estimated by the presenter)"):
        assert cl.SOURCE_NOTE.search(t), t
    assert not cl.SOURCE_NOTE.search("(presenter's interpretation)") and not cl.SOURCE_NOTE.search("(schematic)")


