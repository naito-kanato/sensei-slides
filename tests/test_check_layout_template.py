"""テンプレートの形（構造）に合わせた描画の検査（check_layout.py の template_*）。

PowerPoint の代わりに、作ったデッキの pptx から図形の位置を写した shapes.json（fake_render）を渡す。
文字の範囲は枠から内側の余白を引き、高さは段落の数×文字の大きさ×1.2 で見積もる（実描画に近い値）。
"""
import json

import pytest
from PIL import Image
from pptx import Presentation

import check_layout as cl
from zemi import Deck

EMU_PT = 12700


def fake_render(pptx, tmp_path):
    """pptx の図形を shapes.json の形に写す（render_check.ps1 の代わり）。"""
    prs = Presentation(str(pptx))
    shapes = []
    for i, sl in enumerate(prs.slides, 1):
        for sh in sl.shapes:
            l, t, w, h = (v / EMU_PT for v in (sh.left, sh.top, sh.width, sh.height))
            d = {"slide": i, "name": sh.name, "type": int(sh.shape_type), "left": l, "top": t, "width": w, "height": h,
                 "ph": int(sh.placeholder_format.type) if sh.is_placeholder else None, "text": "",
                 "tl": None, "tt": None, "tw": None, "th": None, "lines": 0, "paras": 0, "size": None}
            if sh.has_text_frame and sh.text_frame.text.strip():
                paras = sh.text_frame.paragraphs
                size = next((r.font.size.pt for p in paras for r in p.runs if r.font.size), None)
                n = len(paras)
                d.update(text="\r".join(p.text for p in paras), tl=l + 7, tt=t + 3.6, tw=max(w - 14, 1.0),
                         th=n * (size or 20) * 1.2, lines=n, paras=n, size=size)
            shapes.append(d)
    f = tmp_path / "shapes.json"
    f.write_text(json.dumps({"pptx": str(pptx), "slideWidth": prs.slide_width / EMU_PT, "slideHeight": prs.slide_height / EMU_PT,
                             "slides": len(prs.slides), "shapes": shapes}, ensure_ascii=False), encoding="utf-8")
    return f


@pytest.fixture
def png(tmp_path):
    """全面が描いてある図（描いてある範囲＝枠）。"""
    p = tmp_path / "fig.png"
    Image.new("RGB", (660, 440), (40, 40, 40)).save(p, dpi=(220, 220))
    return p


def check(deck, tmp_path, capsys):
    out = tmp_path / "deck.pptx"
    deck.save(out)
    capsys.readouterr()
    code = cl.main(str(fake_render(out, tmp_path)))
    return code, capsys.readouterr().out


def test_slide_number_contrast_on_a_pale_band():
    """灰色のページ番号を淡い帯の上に置くと読みにくい（上の帯の構造で 2.9:1 だった）"""
    g = {"decos": [{"name": "まとめの地", "role": "band_bg", "rect": (0, 487, 960, 540), "fill": "F5EFE6"}],
         "title": None, "title_size": None, "sldnum": (878, 502, 947, 528), "sldnum_color": "8C8C8C", "band": None, "cover": True}
    num = {"slide": 1, "name": "Slide Number", "type": 14, "left": 878, "top": 502, "width": 69, "height": 26, "ph": cl.PH_SLDNUM,
           "text": "2", "tl": 930, "tt": 508, "tw": 10, "th": 14, "lines": 1, "paras": 1, "size": 12}
    msgs, _ = cl.template_checks([num], g, None, None, 960, 540, 507.6)
    assert any("ページ番号の文字" in m for _, m in msgs)
    assert cl.contrast("FFFFFF", "000000") == pytest.approx(21.0)


