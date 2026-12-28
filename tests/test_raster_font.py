"""figkit の図に貼った資料の図（論文の図の切り出し）の文字の大きさを、save が RasterFontPt に書き、組む時点と描画の検査が置いた大きさで見る。
見本のゼミで、論文の図を figkit の図に貼って大きな注記を足したため、MinFontPt（注記の 14pt）だけが記録され、論文の図の 7pt ほどの字が
どの検査にもかからず、採点者2人が「投影で読めない」と減点した。"""
from pathlib import Path

import numpy as np
from PIL import Image
from paths import SKILL

ROOT = SKILL


# ---- 資料の図を置く幅（KZ の講座で、要る幅が分からず dpi を 135→100→85→72 と変えて4回組み直した）


def test_need_width_hint_names_the_width_and_the_layout():
    from zemi import need_width_hint
    assert "w=4.9" in need_width_hint(4.5, 11.0, 12.0) and "figure_beside" in need_width_hint(4.5, 11.0, 12.0)
    assert "figure_main" in need_width_hint(4.5, 8.0, 12.0)        # 6.8 in：右の列には入らない
    assert "切り出し直す" in need_width_hint(4.5, 5.0, 12.0)        # 10.8 in：1枚に入らない


def test_png_saved_at_100_dpi_keeps_its_drawn_width(tmp_path):
    from zemi import Deck
    p = tmp_path / "plain.png"
    Image.new("RGB", (300, 200), "white").save(p, dpi=(100, 100))   # 読み戻すと 99.9998
    deck = Deck(workdir=tmp_path / "build")
    s = deck.slide("t", summary="図")
    s.heading("図")
    assert abs(s.image(p, 1.0, 2.0).w - 3.0) < 1e-3


