import subprocess
import sys
from pathlib import Path

import check_layout
from paths import SKILL

ROOT = SKILL


def test_thin_body_is_flagged():
    W, H = 960, 540
    items = [{"slide": 1, "name": "TextBox 3", "text": "表面加熱 → 中心加熱に遅れ", "size": 20, "ph": None}]
    assert check_layout.content_chars(items) < check_layout.TEXT_MIN_CHARS
    items.append({"slide": 1, "name": "場合分け", "text": "熱板 120〜220℃：表面の焼き色。中心 55〜85℃：硬さと厚さ。厚さ 20 mm の牛肉で比べた研究。焼き色は約 140℃ から", "size": 18, "ph": None})
    assert check_layout.content_chars(items) >= check_layout.TEXT_MIN_CHARS   # 囲みの中の文字も数える


def test_ask_does_not_double_arrow():
    from zemi import Deck
    d = Deck()
    s = d.slide("T", summary="S")
    s.ask("本当か？", "⇒ 名前だけでは不十分")
    texts = [sh.text_frame.text for sh in s.slide.shapes if sh.has_text_frame and sh.name == "答え"]
    assert texts == ["⇒ 名前だけでは不十分"]


def test_arrow_with_negative_size_is_refused():
    """大きさがマイナスの矢印があると PowerPoint がファイルごと開けない（LibreOffice に代わり、検査の数値が変わる）。"""
    import pytest
    from zemi import Deck
    s = Deck().slide("T", summary="S")
    with pytest.raises(ValueError):
        s.flow(["A", "B", "C"], x=0.7, y=2, w=2.4, h=1.2, gap=0.12, direction="right")


def test_libreoffice_gap_shift():
    import check_layout
    assert check_layout.LO_GAP_SHIFT >= 3.9   # 2つのデッキで実測した PowerPoint との差の最小


