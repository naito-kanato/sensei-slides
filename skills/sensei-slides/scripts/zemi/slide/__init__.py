"""1枚（Slide）。deck.slide(...) が返す。部品は役ごとの mixin に分けてあり、Slide はそれを1つにまとめたもの。"""
from __future__ import annotations

from .base import SlideBase
from .shapes import ShapesMixin
from .figures import FiguresMixin
from .forms import FormsMixin
from .diagrams import DiagramsMixin
from .fitcheck import FitCheckMixin
from .figures import BESIDE_MAX_W, need_width_hint, readable_width, source_font  # noqa: F401


class Slide(SlideBase, ShapesMixin, FiguresMixin, FormsMixin, DiagramsMixin, FitCheckMixin):
    """1枚のスライド。base（文字の枠・流し込み）・shapes（図形・表・流れ図）・figures（図の置き方）・
    forms（本文の形）・diagrams（図解の型）・fitcheck（組む時点の検査）の部品を持つ。"""
