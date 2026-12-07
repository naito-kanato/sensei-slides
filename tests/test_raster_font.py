"""figkit の図に貼った資料の図（論文の図の切り出し）の文字の大きさを、save が RasterFontPt に書き、組む時点と描画の検査が置いた大きさで見る。
見本のゼミで、論文の図を figkit の図に貼って大きな注記を足したため、MinFontPt（注記の 14pt）だけが記録され、論文の図の 7pt ほどの字が
どの検査にもかからず、採点者2人が「投影で読めない」と減点した。"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "examples" / "zemi" / "src" / "p04.png"


def _paper_fig(tmp_path, w_in, name):
    from figkit import blank, save
    im = np.asarray(Image.open(PAGE).convert("RGB"))
    h, w = im.shape[:2]
    a = im[int(h * 0.08):int(h * 0.55), int(w * 0.08):int(w * 0.80)]      # Fig. 3 のあたり（軸・目盛りの文字を含む）
    f, ax = blank(w_in, w_in * a.shape[0] / a.shape[1])
    ax.imshow(a, extent=(0, 1, 0, 1), aspect="auto")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.text(0.5, 0.5, "注記", fontsize=16)
    p = tmp_path / name
    save(f, p)
    return p


def test_pasted_paper_figure_records_its_text_size(tmp_path):
    small = _paper_fig(tmp_path, 3.0, "small.png")
    big = _paper_fig(tmp_path, 8.0, "big.png")
    rs = float(Image.open(small).text["RasterFontPt"])
    rb = float(Image.open(big).text["RasterFontPt"])
    assert Image.open(small).text.get("MinFontPt")     # 注記の記録はあるが、貼った図の字は別に測る
    assert rs < 12                           # 小さく貼ると 12pt を切る
    assert rb / rs > 2


def test_build_warns_when_the_pasted_paper_text_is_small(tmp_path):
    from zemi import Deck
    small = _paper_fig(tmp_path, 3.0, "small.png")
    deck = Deck(workdir=tmp_path / "build")
    s = deck.slide("t", summary="論文の図")
    s.heading("論文の図")
    s.figure_beside(small)
    notes = " ".join(t for _, t in deck._notes)
    assert "資料の図の文字が小さい" in notes


# ---- 資料の図を置く幅（KZ の講座で、要る幅が分からず dpi を 135→100→85→72 と変えて4回組み直した）

def _crop(tmp_path, frac, name, dpi=None):
    im = Image.open(PAGE).convert("RGB")
    w, h = im.size
    a = im.crop((int(w * frac[0]), int(h * frac[1]), int(w * frac[2]), int(h * frac[3])))
    p = tmp_path / name
    a.save(p, dpi=(dpi, dpi)) if dpi else a.save(p)
    return p


def test_need_width_hint_names_the_width_and_the_layout():
    from zemi import need_width_hint
    assert "w=4.9" in need_width_hint(4.5, 11.0, 12.0) and "figure_beside" in need_width_hint(4.5, 11.0, 12.0)
    assert "figure_main" in need_width_hint(4.5, 8.0, 12.0)        # 6.8 in：右の列には入らない
    assert "切り出し直す" in need_width_hint(4.5, 5.0, 12.0)        # 10.8 in：1枚に入らない


def test_figure_beside_widens_a_small_source_figure_until_it_reads(tmp_path):
    from zemi import Deck, source_font, BESIDE_MAX_W
    p = _crop(tmp_path, (0.08, 0.08, 0.375, 0.30), "c.png", dpi=150)   # 12pt には約 4.6 in
    with Image.open(p) as im:
        drawn = im.size[0] / 150
    deck = Deck(workdir=tmp_path / "build")
    s = deck.slide("t", summary="論文の図")
    s.heading("論文の図")
    s.block("見る所：", ["左の軸と右の軸"])
    b = s.figure_beside(p, caption="（出典）")
    pt_drawn = source_font(p, drawn)
    assert pt_drawn < 12                                   # 描いた幅のままでは読めない大きさ
    assert drawn < b.w <= BESIDE_MAX_W + 1e-6
    assert source_font(p, b.w) >= 12
    assert not [t for _, t in deck._notes if "資料の図の文字が小さい" in t]


def test_small_source_figure_notice_says_the_width_needed(tmp_path):
    from zemi import Deck
    p = _crop(tmp_path, (0.08, 0.08, 0.45, 0.30), "c.png")
    deck = Deck(workdir=tmp_path / "build")
    s = deck.slide("t", summary="論文の図")
    s.heading("論文の図")
    s.image(p, 7.0, 2.0, w=2.5)
    notes = " ".join(t for _, t in deck._notes)
    assert "資料の図の文字が小さい" in notes and "12pt にするには幅 約" in notes


def test_png_saved_at_100_dpi_keeps_its_drawn_width(tmp_path):
    from zemi import Deck
    p = tmp_path / "plain.png"
    Image.new("RGB", (300, 200), "white").save(p, dpi=(100, 100))   # 読み戻すと 99.9998
    deck = Deck(workdir=tmp_path / "build")
    s = deck.slide("t", summary="図")
    s.heading("図")
    assert abs(s.image(p, 1.0, 2.0).w - 3.0) < 1e-3


def test_crop_reports_the_width_needed(tmp_path):
    import pdf_pages
    out = tmp_path / "c.png"
    w, h = Image.open(PAGE).size
    pdf_pages.crop(PAGE, out, [w * 0.08, h * 0.08, w * 0.45, h * 0.30])
    note = pdf_pages.width_note(out)
    assert note.startswith("字の大きさ：") and "幅 約" in note
