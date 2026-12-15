"""テンプレートのレイアウトの選び方と、まとめの帯・結論の置き場の見分け。"""
from __future__ import annotations

from pptx.enum.shapes import PP_PLACEHOLDER

from .dims import BOX_TOP


def slide_texts(slide):
    return [sh.text_frame.text for sh in slide.shapes if getattr(sh, "has_text_frame", False) and sh.has_text_frame]


def has_conclusion(slide, slide_height) -> bool:
    """この枚に結論の一文があるか：下の帯の枠・帯・結論の囲み・柱の結論の一文、上の結論の一文（●■で始まらない「見出し」）。
    帯なしの枚（summary の無い枚）には結論の置き場が無い（見出しに●が付かないので、上の結論の一文と取り違えない）。"""
    if getattr(slide, "name", "") == PLAIN_MARK or slide.slide_layout.name == PLAIN_LAYOUT_NAME:
        return False
    idx = band_placeholder_idx(slide.slide_layout, slide_height)
    for sh in slide.shapes:
        if not getattr(sh, "has_text_frame", False) or not sh.has_text_frame or not sh.text_frame.text.strip():
            continue
        if sh.is_placeholder and idx is not None and sh.placeholder_format.idx == idx:
            return True
        if sh.name in ("青帯", "結論の一文"):
            return True
        if sh.name == "結論の囲み" and sh.top is not None and sh.top / 914400 >= BOX_TOP - 0.1:   # 下の結論の置き場の囲み（本文の中の s.lead_down の囲みは数えない）
            return True
        if sh.name == "見出し" and not sh.text_frame.text.lstrip().startswith(("●", "■")):
            return True
    return False


CONTENT_LAYOUT_NAMES = ("本文", "タイトルのみ", "Title Only")
TITLE_LAYOUT_NAMES = ("表紙", "1_タイトルのみ", "タイトル スライド", "Title Slide")
PLAIN_LAYOUT_NAME = "本文（帯なし）"   # 帯も●も無い枚のレイアウト（同梱のテンプレートにある。無ければ本文のレイアウトで帯を消す）
PLAIN_MARK = "帯なし"                  # その枚の名前（slide.name）。結論の一文の決まりの例外の印
_PH_MINOR = (PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER)


def band_placeholder_idx(layout, slide_h):
    """レイアウトの下部の青帯のまとめ文の枠（下 2割にある本文プレースホルダ）の idx。無ければ None。"""
    for ph in layout.placeholders:
        if ph.placeholder_format.type == PP_PLACEHOLDER.BODY and ph.top > 0.8 * slide_h:
            return ph.placeholder_format.idx
    return None


def pick_layouts(prs, content=None, title=None):
    """本文用と表紙用のレイアウトを選ぶ。名前の指定（テンプレート一覧の「本文のレイアウト」など）が最優先、
    次に既定の名前（同梱テンプレートの「タイトルのみ」「1_タイトルのみ」、英語版の Title Only / Title Slide）、
    無ければ形で選ぶ：本文用＝タイトル枠があり他の枠が一番少ないもの、表紙用＝中央タイトル枠のあるもの。
    ユーザーが自分のデッキから作ったテンプレート（make_template.py）でも動くように。"""
    layouts = list(prs.slide_layouts)

    def by_name(names):
        for n in names:
            for l in layouts:
                if l.name == n:
                    return l
        return None

    def n_main(l):
        h = prs.slide_height
        return sum(ph.placeholder_format.type not in _PH_MINOR + (PP_PLACEHOLDER.TITLE,)
                   and ph.placeholder_format.idx != band_placeholder_idx(l, h) for ph in l.placeholders)

    if content:
        lc = by_name([content])
        if lc is None:
            raise KeyError(f"レイアウト {content!r} がテンプレートにありません: {[l.name for l in layouts]}")
    else:
        lc = by_name(CONTENT_LAYOUT_NAMES) or min(
            (l for l in layouts if any(p.placeholder_format.type == PP_PLACEHOLDER.TITLE for p in l.placeholders)),
            key=n_main, default=layouts[0])
    if title:
        lt = by_name([title])
        if lt is None:
            raise KeyError(f"レイアウト {title!r} がテンプレートにありません: {[l.name for l in layouts]}")
    else:
        lt = by_name(TITLE_LAYOUT_NAMES) or next(
            (l for l in layouts if any(p.placeholder_format.type == PP_PLACEHOLDER.CENTER_TITLE for p in l.placeholders)), lc)
    return lc, lt
