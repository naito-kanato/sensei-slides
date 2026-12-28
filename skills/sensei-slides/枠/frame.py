"""スライドの枠：題・段の名前・ページ番号だけ。中の置き方は決めない（使い方は 枠.md）。"""
import copy
import math
import re
from pathlib import Path
from types import SimpleNamespace

from pptx import Presentation
from pptx.oxml.ns import qn

BASE = Path(__file__).resolve().parent / "枠.pptx"
SUB = dict(zip("₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₓᵢⱼₖₙₜᵤ", "0123456789+−aexijkntu"))   # この書体に無い字
SUP = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ", "0123456789+−n"))
SMALL = re.compile(f"([{''.join(SUB)}]+|[{''.join(SUP)}]+)")

LINE = 30.9   # 28pt の題が1行に入る幅（全角いくつ分か）


def width(text):
    return sum(0.34 if c in " ilj.,;:'!|" else 0.55 if c in "、。「」・（）：‘’“”" else 0.95 if c in "mwMW" else 0.67 if c.isascii() else 0.97 for c in text)


def wrap(title):
    """1行に入らない題を、まん中に近い「、」「。」（英語などは空白）で2行に分ける（2行目が「る」だけになるのを防ぐ）。"""
    if "\n" in title or width(title) <= LINE:
        return title
    marks = " " if sum(map(str.isascii, title)) > len(title) * 0.8 else "、。"
    cuts = [i for i, c in enumerate(title[:-1], 1) if c in marks and max(width(title[:i]), width(title[i:])) <= LINE]
    if not cuts:
        return title
    i = min(cuts, key=lambda i: abs(width(title[:i]) - width(title[i:])))
    return title[:i].rstrip() + "\n" + title[i:]


class Frame:
    def __init__(self, template=None, color=None, lang="ja-JP"):
        """template：ほかの .pptx を枠に使うときだけ、その場所。color：主な色を変えるときだけ、6桁の色。"""
        self.prs = Presentation(template if str(template).endswith(".pptx") else BASE)
        self.prs.core_properties.language = lang or "ja-JP"
        self.color = SimpleNamespace(main=color or "2F55A4", accent="2F7F86", text="222222",
                                     emphasis="B4500F", pale="E6ECF7", light="F3F4F6")

    def _add(self, layout, texts):
        lay = next(x for x in self.prs.slide_layouts if x.name == layout)
        s = self.prs.slides.add_slide(lay)
        for ph in list(s.placeholders):
            t = texts.get(ph.placeholder_format.idx)
            if t:
                ph.text_frame.text = t.replace("\n", "\v")
            else:
                ph._element.getparent().remove(ph._element)
        return s, lay

    def cover(self, lines, subtitle=None, author=None, roadmap=None):
        """roadmap は、前の枠と同じ呼び方で動くように受け取るだけで、描かない。"""
        self.prs.core_properties.title = (" " if "".join(lines).isascii() else "").join(lines)
        return self._add("表紙", {0: "\n".join(lines), 1: "\n".join(filter(None, [subtitle, author]))})[0]

    def slide(self, section, conclusion=None):
        """conclusion を省くと、section が題になる（確認問題など）。"""
        title = wrap(conclusion or section)
        s, lay = self._add("本文", {0: title, 13: section if conclusion else None})
        s.shapes._spTree.append(copy.deepcopy(next(p for p in lay.placeholders if p.placeholder_format.idx == 12)._element))
        t, inch = s.shapes.title, 914400
        x, y, w, h = (v / inch for v in (t.left, t.top, t.width, t.height))
        rows = sum(math.ceil(width(r) / LINE) for r in title.split("\n"))
        down = max(rows - 1, 0) * 0.45                  # 題が2行になった分だけ、中を下げる
        if down:
            t.left, t.top, t.width, t.height = (int(v * inch) for v in (x, y, w, h + down))
        return s, SimpleNamespace(x=x, y=1.3 + down, w=w, h=5.5 - down)

    @staticmethod
    def notes(slide, text):
        slide.notes_slide.notes_text_frame.text = text

    def save(self, path):
        for s in self.prs.slides:
            for t in s._element.iter(qn("a:t")):         # 英字のあとの ’ は、この書体だと後ろが広くあく
                t.text = re.sub("(?<=[A-Za-z])’", "'", t.text or "")
            for r in list(s._element.iter(qn("a:r"))):   # ₂ や ⁻ を、本物の下付き・上付きに直す
                parts = [p for p in SMALL.split(r.find(qn("a:t")).text or "") if p]
                if not any(map(SMALL.match, parts)):
                    continue
                for p in parts:
                    n = copy.deepcopy(r)
                    if SMALL.match(p):
                        n.get_or_add_rPr().set("baseline", "-25000" if p[0] in SUB else "30000")
                    n.find(qn("a:t")).text = "".join(SUB.get(c) or SUP.get(c) or c for c in p)
                    r.addprevious(n)
                r.getparent().remove(r)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.prs.save(str(path))
