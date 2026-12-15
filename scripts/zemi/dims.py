"""寸法（インチ）・色（C）・テンプレートの見た目の設定と配色の差し替え・本文の場所・Box。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from pptx.dml.color import RGBColor
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.oxml.ns import qn


SKILL_DIR = Path(__file__).resolve().parents[2]
TEMPLATE = SKILL_DIR / "assets" / "templates" / "テンプレート1.pptx"   # 名前を言わないときのテンプレート

# ---- 寸法（インチ）: 元デッキから実測 -------------------------------------------
SLIDE_W, SLIDE_H = 13.333, 7.5
BAND_TOP = 6.76            # 下部の青帯の上端
CONTENT_BOTTOM = 6.62      # 本文・図はここより上に収める
HEADING_POS = (0.55, 1.14) # ●見出しの位置
BODY_X = 1.0               # 本文ブロックの標準x
BOX_TOP = 6.25             # 帯の無い骨格（conclusion: box）の、結論の囲みの上端（6.05 では囲みの下に 0.8 in 空き、本文が狭かった）
MESSAGE_POS = (0.6, 0.62)  # 結論タイトルの骨格（conclusion: title）の、結論の一文の位置（上の小さな話題の下）

TABLE_NAMES = ("表の見出し", "表の行ラベル", "表のセル")   # s.table の図形の名前（check_layout が本文の字数から外す）

# ---- 色 -----------------------------------------------------------------------
class C:
    TEXT = "545455"    # テーマ tx1（本文の灰色）
    RED = "FF0000"     # 強調
    BULLET = "005AFF"  # 見出しの●
    BLUE = "213CFF"    # 補助の青字（まれに使用）
    BAND = "215F99"    # 青帯・タイトル左の縦棒（tx2 75%）。この濃い青の「面」は青帯専用で、表や箱の塗りには使わない
    ARROW = "4E95D9"   # ブロック矢印（tx2 50%）
    GRAY = "8C8C8C"
    PALE = "DCE9F7"    # 薄い青の塗り（表の見出し・流れ図の箱）
    LIGHT = "F2F2F2"   # 薄い灰の塗り（表の本文セル）
    CONCLUDE = "FBE3D6"  # 結論の囲みの塗り（淡い橙。帯の無い骨格で、下の帯の代わり）
    ACCENT = "215F99"    # 差し色（章のナビの今の章・線）
    TINT = "EAF1FA"      # 淡い地（柱・上の帯）


_C_DEFAULTS = {k: v for k, v in vars(C).items() if k.isupper()}


def template_style(template) -> dict:
    """テンプレートの横の同じ名前の .json（例 assets/templates/テンプレート2.json）。無ければ {}。
    {"colors": {"BULLET": "E8772E", ...}, "band_align": "l"} の形で、色（C の名前）とまとめの帯の寄せ（c／l）を変える。"""
    side = Path(template).with_suffix(".json")
    return json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}


PALETTE_FILE = SKILL_DIR / "assets" / "templates" / "配色.json"


def palettes() -> dict:
    """同梱の配色 {名前: {役割: 色, colors: {C の名前: 色}}}（assets/templates/配色.json）。"""
    return json.loads(PALETTE_FILE.read_text(encoding="utf-8")) if PALETTE_FILE.exists() else {}


def recolor(prs, style: dict, pal: dict):
    """テンプレートの飾りの図形（名前に {main} などの役割）・タイトルの文字・まとめの帯の文字・テーマの色を、配色 pal に差し替える。
    構造（形と位置）はそのまま、色だけが変わる。"""
    import re
    from lxml import etree
    master = prs.slide_master
    parts = [master] + list(master.slide_layouts)
    for part in parts:
        for sh in part.shapes:
            m = re.search(r"\{(\w+)\}", sh.name or "")
            if m and m.group(1) in pal:
                sh.fill.solid()
                sh.fill.fore_color.rgb = RGBColor.from_string(pal[m.group(1)])
                if "札" in sh.name:   # 札の文字は、白と主色のうち差し色の地で明暗差の大きいほう（make_templates.tag_text と同じ）
                    tc = max(("FFFFFF", pal["main"]), key=lambda c: contrast(c, pal[m.group(1)]))
                    for r in sh._element.iter(qn("a:rPr")):
                        for f in r.findall(qn("a:solidFill")):
                            r.remove(f)
                        fill = etree.Element(qn("a:solidFill"))
                        etree.SubElement(fill, qn("a:srgbClr"), val=tc)
                        r.insert(0, fill)
            if sh.name == "まとめの帯":
                for d in sh._element.iter(qn("a:defRPr")):
                    for f in d.findall(qn("a:solidFill")):
                        d.remove(f)
                    fill = etree.SubElement(d, qn("a:solidFill"))
                    etree.SubElement(fill, qn("a:srgbClr"), val=pal["ink"] if style.get("band_rules") else pal["band_text"])
                    d.insert(0, fill)
    for lay in master.slide_layouts:   # ページ番号の色を、下にある飾りの色に合わせる（配色を変えると帯の濃淡が逆になる）
        _recolor_slide_number(lay, pal)
    role = style.get("title_color", "ink")
    tcol = {"white": "FFFFFF", "gray": "6B6B6B"}.get(role) or pal.get(role, pal["ink"])
    title = master._element.find(qn("p:txStyles")).find(qn("p:titleStyle")).find(qn("a:lvl1pPr"))
    rpr = title.find(qn("a:defRPr"))
    for f in rpr.findall(qn("a:solidFill")):
        rpr.remove(f)
    fill = etree.SubElement(rpr, qn("a:solidFill"))
    etree.SubElement(fill, qn("a:srgbClr"), val=tcol)
    rpr.insert(0, fill)
    theme_part = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
    theme = etree.fromstring(theme_part.blob)
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    for key, val in (("dk1", pal["ink"]), ("dk2", pal["main"]), ("accent1", pal["accent"]), ("accent2", pal["emph"])):
        el = theme.find(f".//{a}clrScheme/{a}{key}")
        if el is not None:
            for c in list(el):
                el.remove(c)
            etree.SubElement(el, a + "srgbClr", val=val)
    theme_part._blob = etree.tostring(theme, xml_declaration=True, encoding="UTF-8", standalone=True)


def contrast(c1: str, c2: str) -> float:
    """2色（"RRGGBB"）の明暗差（WCAG の比）。"""
    def lum(c):
        v = [int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = sorted((lum(c1), lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _recolor_slide_number(layout, pal: dict):
    """レイアウトのページ番号の文字色を、その下の飾りの役割で決め直す：下の帯の地（band_bg）なら帯の文字の色、主色の帯（main）なら白。
    飾りが下に無ければそのまま（灰色）。例：下の帯の構造（濃い青の帯に白い番号）を淡い帯の配色にすると、白い番号が見えなくなっていた。"""
    import re
    from lxml import etree
    num = next((ph for ph in layout.placeholders if ph.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER), None)
    if num is None or num.left is None or num.width is None:
        return
    parts = ([] if layout._element.get("showMasterSp") == "0" else [layout.slide_master]) + [layout]
    under = None
    for part in parts:   # マスターが下、レイアウトが上に描かれるので、後に見つかったものが番号のすぐ下
        for sh in part.shapes:
            m = re.search(r"\{(\w+)\}", sh.name or "")
            if (m and not sh.is_placeholder and sh.left is not None and sh.left < num.left + num.width
                    and sh.left + sh.width > num.left and sh.top < num.top + num.height and sh.top + sh.height > num.top):
                under = m.group(1)
    color = {"band_bg": pal.get("band_text"), "main": "FFFFFF"}.get(under)
    if not color:
        return
    txBody = num._element.find(qn("p:txBody"))
    lst = txBody.find(qn("a:lstStyle"))
    if lst is None:
        lst = etree.SubElement(txBody, qn("a:lstStyle"))
        txBody.insert(1, lst)
    lvl = lst.find(qn("a:lvl1pPr"))
    if lvl is None:
        lvl = etree.SubElement(lst, qn("a:lvl1pPr"), algn="r")
    rpr = lvl.find(qn("a:defRPr"))
    if rpr is None:
        rpr = etree.SubElement(lvl, qn("a:defRPr"), sz="1200")
    for f in rpr.findall(qn("a:solidFill")):
        rpr.remove(f)
    fill = etree.Element(qn("a:solidFill"))
    etree.SubElement(fill, qn("a:srgbClr"), val=color)
    rpr.insert(0, fill)


def body_area(style: dict) -> dict:
    """構造の本文の場所（in）：テンプレートの .json の area に既定を補ったもの。結論の囲みの構造（box）では囲みの上で切る。
    Deck と check_layout.py（構造に合わせた検査）が同じ値を使うように、ここで1か所にまとめる。"""
    area = {"x": BODY_X, "top": 1.9, "right": SLIDE_W - BODY_X, "bottom": CONTENT_BOTTOM,
            "heading": HEADING_POS, "fig_x": 7.6, **style.get("area", {})}
    if style.get("conclusion", "band") == "box":
        area["bottom"] = min(area["bottom"], BOX_TOP - 0.15)
    return area


def apply_template_colors(style: dict):
    """C の色を既定に戻してから、テンプレートの色で上書きする（1つのプロセスで別のテンプレートのデッキを続けて作っても混ざらない）。"""
    for k, v in _C_DEFAULTS.items():
        setattr(C, k, v)
    for k, v in style.get("colors", {}).items():
        if k in _C_DEFAULTS:
            setattr(C, k, v)


BODY_PT = 22   # 本文の字の大きさ（2026-11-13 に 20 → 22。本文の目安を 80〜120字に狭めたのに合わせ、少し大きく）


@dataclass
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self): return self.x + self.w
    @property
    def bottom(self): return self.y + self.h
    @property
    def cy(self): return self.y + self.h / 2
