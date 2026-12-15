"""文字を測る（描画の検査 render_check_py と同じ計算）・右の限りでの折り返し・箱に入る幅での折り返し（wrap_to など）。"""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

from PIL import ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Pt

from .dims import TEMPLATE
from .markup import Run, parse_markup


# ---- 文字の大きさの計算 ---------------------------------------------------------------------------
# 描画の検査（render_check_py.py：PowerPoint の文字の範囲・行数に合わせた計算。ラン・書体・太字の広がり・kern・禁則・ぶら下げ・
# 余白・1行の高さ）と同じ関数で測る。部品が置く瞬間に、検査と同じ幅・行数で入るかを見られる（前は PIL で字の幅を足すだけの
# 見積もりで、検査の幅と食い違い、はみ出しが描いてから見つかっていた）。render_check_py が使えない（fontTools が無い）ときは、
# 前の見積もり（_pil_width）で測る。書体が無い環境の代わりの書体は、render_check_py も下の _FONT_FILES を使う。
try:
    import render_check_py as _RC
except Exception:   # noqa: BLE001
    _RC = None
import sys as _sys
if str(Path(__file__).resolve().parents[1]) not in _sys.path:   # scripts/（linebreak.py の置き場）
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import linebreak as _LB   # noqa: E402  折り返しの決まり（scaffold・check_layout と同じ）

_FONTS: dict = {}
_WIN = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
# 文字幅を見積もるフォントの候補（上から順に、あるものを使う）。Windows のテーマのフォントに近いものを、Mac・Linux でも探す。
# (ファイル, ttc の番号)。どれも無ければ、和文 1.0・欧文 0.55 文字分の幅で見積もる（最終確認は PowerPoint の実描画）
_FONT_FILES = {
    "latin": [(_WIN / "arial.ttf", 0), (Path("/System/Library/Fonts/Supplemental/Arial.ttf"), 0),
              (Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"), 0)],
    "latin_b": [(_WIN / "arialbd.ttf", 0), (Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"), 0),
                (Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"), 0)],
    "latin_i": [(_WIN / "timesi.ttf", 0), (Path("/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"), 0),
                (Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"), 0)],
    "ea": [(_WIN / "msgothic.ttc", 2),          # MS PGothic（テーマの和文フォント）
           (Path("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"), 0),
           (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"), 0),
           (Path("/usr/share/fonts/opentype/ipaexfont-gothic/ipaexg.ttf"), 0)],
}


def _font(kind: str):
    if kind not in _FONTS:
        _FONTS[kind] = None
        for path, index in _FONT_FILES["ea" if kind not in _FONT_FILES else kind]:
            try:
                # 幅を測るだけなので、文字の配置は簡単な方式で（Linux の Pillow の raqm は文字によって raqm_layout() で止まる）
                _FONTS[kind] = ImageFont.truetype(str(path), 100, index=index, layout_engine=ImageFont.Layout.BASIC)
                break
            except OSError:
                continue
    return _FONTS[kind]


def _is_ea(ch: str) -> bool:
    o = ord(ch)
    return o >= 0x2E80 or 0x2190 <= o <= 0x2BFF or 0x0370 <= o <= 0x03FF or 0x2010 <= o <= 0x2027


def _pil_width(runs: list[Run], size: float, bold: bool = False) -> float:
    """前の見積もり（render_check_py が使えないときだけ）：字の送り幅を PIL で足す。"""
    w = 0.0
    for r in runs:
        scale = 0.7 if r.baseline else 1.0
        for ch in r.text:
            kind = "ea" if _is_ea(ch) else ("latin_i" if r.i else ("latin_b" if (r.b or bold) else "latin"))
            f = _font(kind)
            try:
                cw = f.getlength(ch) / 100.0 if f else (1.0 if kind == "ea" else 0.55)
            except (RuntimeError, OSError):     # 測れない文字は、全角 1・半角 0.55 の目安で
                cw = 1.0 if kind == "ea" else 0.55
            w += cw * size * scale
    return w


INSET_X, INSET_Y = ((_RC.DEFAULT_INS[0] / 914400, _RC.DEFAULT_INS[1] / 914400) if _RC else (0.1, 0.05))   # 文字の枠の余白（in）
LINE_FACTOR = _RC.LINE_FACTOR if _RC else 1.2   # 1行の高さ ＝ 字の大きさ × 1.2（行間 100%）


def line_height_in(size: float) -> float:
    return size * LINE_FACTOR / 72.0


def fill_runs(paragraph, runs: list[Run], size: float, color: str | None, bold: bool, lang: str, alt: str):
    """段落にランを入れる（スライドの文字の枠と、測るための枠が同じ書式になるように1か所で）。"""
    for r in runs:
        run = paragraph.add_run()
        run.text = r.text
        f = run.font
        f.size = Pt(size)
        c = r.color or color
        if c:
            f.color.rgb = RGBColor.from_string(c)
        if r.u:
            f.underline = True
        if r.b or bold:
            f.bold = True
        if r.i:
            f.italic = True
            f.name = "Times New Roman"
        rPr = run._r.get_or_add_rPr()
        rPr.set("lang", lang)
        rPr.set("altLang", alt)
        if r.baseline:
            rPr.set("baseline", str(r.baseline))


class Meter:
    """文字を測る。render_check_py.layout_text（描画の検査と同じ計算）を、スライドに置かない文字の枠で呼ぶ。
    Deck ごとに1つ（そのテンプレートのテーマの書体・デッキの言語で測る）。"""

    def __init__(self, prs, lang: str = "ja-JP", alt: str = "en-US"):
        self.rd = _RC.Deck(prs)
        self.master = prs.slide_masters[0]
        self.lang, self.alt = lang, alt
        self._cache: dict = {}

    @staticmethod
    def _key(lines):
        return tuple(tuple((r.text, r.b, r.i, r.baseline) for r in l) for l in lines)

    def layout(self, lines: list, size: float, bold: bool = False, wrap_w: float | None = None):
        """lines（段落ごとのラン）を置いたときの配置（render_check_py.layout_text の戻り値）。wrap_w（in）を渡すと、その幅で折り返す。"""
        key = (self._key(lines), size, bool(bold), wrap_w)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        from pptx.oxml.shapes.autoshape import CT_Shape
        from pptx.shapes.autoshape import Shape
        w_emu = int((wrap_w + 2 * INSET_X if wrap_w else 40.0) * 914400)
        sh = Shape(CT_Shape.new_textbox_sp(1, "measure", 0, 0, w_emu, 914400), None)
        tf = sh.text_frame
        tf.word_wrap = bool(wrap_w)
        for j, line in enumerate(lines or [[]]):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            if line:
                fill_runs(p, line, size, None, bold, self.lang, self.alt)
            else:
                p.add_run().text = ""
        lay = _RC.layout_text(_RC.TextCtx(self.rd, sh, self.master), (0.0, 0.0, w_emu / 12700.0, 100000.0))
        if len(self._cache) > 20000:
            self._cache.clear()
        self._cache[key] = lay
        return lay

    def widths(self, lines, size, bold=False) -> list:
        """段落ごとの [(字の幅, 行末の分)]（pt。折り返さない）。字の幅は描画の検査の行の幅、行末の分は検査の範囲に入る段落記号の幅。"""
        lay = self.layout(lines, size, bold)
        out = [(0.0, 0.0)] * len(lines)
        for ln in lay["lines"]:
            if ln.para < len(out):
                out[ln.para] = (ln.width, ln.end_extra)
        return out

    def chars(self, line: list, size, bold=False) -> list:
        """1行の字ごとの (字, 幅 pt)。"""
        lay = self.layout([line], size, bold)
        return [(c.c, c.w) for ln in lay["lines"] for c in ln.chars if c.c != "\v"]

    def nlines(self, lines, size, bold=False, wrap_w: float | None = None) -> int:
        return self.layout(lines, size, bold, wrap_w)["nlines"] if lines else 0


_METER = None        # いま組んでいるデッキの Meter（Deck が作る。部品の外の text_width_pt・wrap_to も同じ計算で測る）
_METER_DEFAULT = []  # デッキを作る前に測るとき（scaffold.py の折り返し）の、既定のテンプレートの Meter


def _meter():
    if _RC is None:
        return None
    if _METER is not None:
        return _METER
    if not _METER_DEFAULT:
        try:
            _METER_DEFAULT.append(Meter(Presentation(str(TEMPLATE))))
        except Exception:   # noqa: BLE001
            _METER_DEFAULT.append(None)
    return _METER_DEFAULT[0]


def text_width_pt(runs: list[Run], size: float, bold: bool = False) -> float:
    """1行の字の幅（pt）。描画の検査（render_check_py）と同じ計算。"""
    m = _meter()
    if m is not None and runs:
        try:
            return m.widths([runs], size, bold)[0][0]
        except Exception:   # noqa: BLE001  測れない字の並び（壊れたフォントなど）は前の見積もりで
            pass
    return _pil_width(runs, size, bold)


def line_extent_pt(runs: list[Run], size: float, bold: bool = False) -> float:
    """1行の文字の範囲の幅（pt）：字の幅＋行末の段落記号の幅。描画の検査が本文の右端・図との間隔に使う幅。"""
    m = _meter()
    if m is not None and runs:
        try:
            w, extra = m.widths([runs], size, bold)[0]
            return w + extra
        except Exception:   # noqa: BLE001
            pass
    return _pil_width(runs, size, bold) + 0.27 * size


# ---- 折り返し（右の限りを超える行だけ。描画の検査と同じ字の幅で） -----------------------------------------------
_BREAK_AFTER = set("、。，,・）」』】：:；;!！?？")
_PARTICLES = ("では", "には", "とは", "から", "まで", "より", "ので", "のに", "が", "を", "に", "は", "で", "と", "も", "へ", "や")
_NO_START = set(_RC.NO_START) if _RC else set("、。，．,.・：；？！?!:;)）]］}｝」』】ー")
_NO_END = set(_RC.NO_END) if _RC else set("([｛〔〈《「『【（［{")
_MARKS = ("⇒", "→", "・", "□", "☐", "•")


def _split_runs(line: list, k: int):
    """ランの並びを、字の位置 k で2つに分ける。"""
    a, b, pos = [], [], 0
    for r in line:
        n = len(r.text)
        if pos + n <= k:
            a.append(r)
        elif pos >= k:
            b.append(r)
        else:
            cut = k - pos
            a.append(Run(r.text[:cut], r.color, r.u, r.b, r.i, r.baseline))
            b.append(Run(r.text[cut:], r.color, r.u, r.b, r.i, r.baseline))
        pos += n
    return a, b


def _strip_runs(line: list, left: bool = False, right: bool = False):
    out = [Run(r.text, r.color, r.u, r.b, r.i, r.baseline) for r in line]
    if left:
        while out and not out[0].text.lstrip(" "):
            out.pop(0)
        if out:
            out[0].text = out[0].text.lstrip(" ")
    if right:
        while out and not out[-1].text.rstrip(" "):
            out.pop()
        if out:
            out[-1].text = out[-1].text.rstrip(" ")
    return out


def _latin(ch: str) -> bool:
    return ch.isascii() and (ch.isalnum() or ch in ".,'%+-_/()^")


def wrap_runs(line: list, width_pt: float, size: float, bold: bool = False, indent: str = "") -> list:
    """1行（ラン）を幅 width_pt（字の幅＋行末の分）に入るように折る。折る所は「、」「。」・空白・助詞の後ろ（禁則と英単語の途中は避ける）。
    2行目からは indent を頭に付ける（字下げ・「⇒」「・」の後ろにそろえる）。入る行はそのまま [line]。"""
    m = _meter()
    out, cur = [], line
    for _ in range(8):
        text = "".join(r.text for r in cur)
        ext = line_extent_pt(cur, size, bold) if text else 0.0
        if not text or ext <= width_pt:
            break
        cw = []
        if m is not None:
            try:
                cw = m.chars(cur, size, bold)
            except Exception:   # noqa: BLE001
                cw = []
        if len(cw) != len(text):
            cw = [(c, text_width_pt([Run(c)], size, bold)) for c in text]
        extra = max(0.0, ext - sum(w for _, w in cw))
        acc, imax = 0.0, 0
        for i, (_, w) in enumerate(cw):
            if acc + w + extra > width_pt and i > 0:
                break
            acc += w
            imax = i + 1
        if imax >= len(text):
            break
        # 折る所は linebreak の決まり（文節の切れ目。語の途中・助詞の前・数と単位の間では折らない）。短すぎる行は避ける
        best, key_best = None, None
        for i in range(max(1, int(imax * 0.4)), imax + 1):
            prev, nxt = text[i - 1], text[i] if i < len(text) else ""
            if nxt in _NO_START or prev in _NO_END or not text[i:].strip():
                continue
            rank = _LB.break_rank(text, i)
            if rank < 0:
                continue
            key = (rank if i >= imax * 0.55 else rank - 2, i)
            if key_best is None or key > key_best:
                best, key_best = i, key
        if best is None:   # 折れる所が無い（長い英単語など）：入る所で切る
            best = max(1, imax)
        a, b = _split_runs(cur, best)
        out.append(_strip_runs(a, right=True))
        b = _strip_runs(b, left=True)
        cur = ([Run(indent)] if indent else []) + b
    out.append(cur)
    return out


def _cont_indent(text: str, sp: str) -> str:
    """折った2行目の頭に付ける字下げ：元の行の頭の空白、行が「⇒」「・」「1.」などで始まるならその後ろ、
    「見出し：」で始まるなら「：」の後ろにそろえる分（linebreak.hang）。"""
    return _LB.hang(text, sp)


_RULES: dict = {}


def _rule(name: str):
    """描画の検査（check_layout.py）の基準の値（下端の許し・図との間隔・箱の決まりなど）。二重に持たないように、検査のものを読む。"""
    if name not in _RULES:
        import check_layout
        _RULES[name] = getattr(check_layout, name)
    return _RULES[name]


FOLD_CUT = "、・，,がはをにでの"


def fold_jp(text: str, inner: float, size: float, bold: bool = False) -> str:
    """箱の中の幅 inner (in) に入らない日本語の行を、入る所までのうち、いちばん後ろの助詞・区切り・語の切れ目の後ろで折る。
    最後の行が1字だけにならないように。印（{r:…} など）を含む文・日本語の無い文はそのまま返す。"""
    if not text or "{" in text or not re.search(r"[ぁ-んァ-ヶ一-龥]", text):
        return text

    def fits(s):
        return text_width_pt(parse_markup(s), size, bold) / 72.0 <= inner

    out = []
    for line in text.split("\n"):
        t = line.strip()
        while t and not fits(t):
            n = len(t)
            while n > 1 and not fits(t[:n]):
                n -= 1
            cut = [i + 1 for i in range(1, n) if t[i + 1:i + 2] not in FOLD_CUT and (
                t[i] in FOLD_CUT or t[i - 1:i + 1] in ("から", "まで", "より", "ので", "ため", "のに")
                or (re.match(r"[ぁ-ん]", t[i]) and re.match(r"[一-龥ァ-ヶーA-Za-z0-9]", t[i + 1:i + 2] or " ")))]
            k = max([c for c in cut if c >= max(2, n // 2)], default=0) or max([c for c in cut if c >= 2], default=n)
            if len(t) - k < 2:
                k = max(1, len(t) - 2)
            out.append(t[:k].strip())
            t = t[k:].strip()
        out.append(t)
    return "\n".join(out)


def wrap_fit(text: str, width: float, size: float, _depth: int = 0, reflow: bool = False) -> str:
    """どの行も幅 width (in) に入るまで折る（wrap_to は改行のある文をそのまま返し、2つに分けた行も入るか確かめない）。
    行ごとに、いちばん少ない行数で、折る所の良さ（「、」の後ろ＞助詞の後ろ＞かなと漢字の境＞語の途中）と行の長さのそろいで選ぶ。
    {r:…} の中・英数字の並びの中・括弧の中（なるべく）では折らない。行の頭と終わりの禁則を守る。
    まとめの枚で、手で入れた改行の2行目と2つに分けた答えの行が箱より広く、部品は2行と数えて箱を低くし、3行目が箱からはみ出した（12-07 の講座）。
    前の版は真ん中で2つに分けるのをくり返し、1行で入る長さを4行に折り、括弧の中（「（I₀ の／下がり」）で折った（12-08 の輪読版）。
    行数は少ないほど良いが、語の途中（「3役はど／れも」）で折るよりは1行増やす。
    reflow=True：手で入れた改行のどこかが入らないときは、改行を外して全体を折り直す（「電圧標準の／3役を…」のような短い行を作らない）。"""
    room = width - 2 * INSET_X
    if "\n" in text:
        parts = text.split("\n")
        if reflow and "{" not in text and any(text_width_pt(parse_markup(p), size) / 72.0 > room for p in parts):
            spaced = not any(unicodedata.east_asian_width(c) in "WF" for c in text)
            return wrap_fit((" " if spaced else "").join(p.strip() for p in parts), width, size)
        return "\n".join(wrap_fit(ln, width, size) for ln in parts)
    cache: dict = {}

    def w(s):
        if s not in cache:
            cache[s] = text_width_pt(parse_markup(s), size) / 72.0
        return cache[s]

    if len(text) < 4 or w(text) <= room:
        return text
    n = len(text)
    words = " " in text.strip() and not any(unicodedata.east_asian_width(c) in "WF" for c in text)
    head_ng, tail_ng = "、。，,．.・）」』】？！?!ー々ゃゅょっャュョッ", "（「『【"   # 行の頭・終わりに来てはいけない字（禁則）
    alnum = re.compile(r"[A-Za-z0-9.\-+/^′″'_₀-₉⁰-⁹µ×]")
    brace = paren = 0
    cost: dict[int, float] = {}   # k：text[k] の前で折れる所 → 折る悪さ
    for k in range(1, n):
        ch = text[k - 1]
        brace += (ch == "{") - (ch == "}")
        paren += (ch in "（(") - (ch in "）)")
        if brace > 0:
            continue
        a, b = text[k - 1], text[k]
        if words:
            if b == " ":
                cost[k] = 0.0
            continue
        if b in head_ng or a in tail_ng or (alnum.match(a) and alnum.match(b)) or b == " ":
            continue
        if a in "、，,":
            c = 0.0
        elif b in "（「『(" and paren == 0:
            c = 1.0
        elif text[max(0, k - 2):k] in ("から", "まで", "ので", "ため", "より") or (a == " " and not re.match(r"[ぁ-ん]", b)):
            c = 0.5   # 空白の後ろでも、かな（「I₀ の下がり」の の）から行を始めない：助詞が行の頭に来る（Noto Sans CJK の幅で出た）
        elif a == "・":
            c = 2.5   # 「測り・混ぜ・電圧」のような並びは、なるべく1行に
        elif a in "でとがはをにもへや" and not re.match(r"[ぁ-ん]", b):
            c = 1.0
        elif a == "の" and not re.match(r"[ぁ-ん]", b):
            c = 2.0   # 「3つの／跡」のように、の の後ろは語の結びつきが強い
        elif re.match(r"[ぁ-ん]", a) and re.match(r"[一-龥ァ-ヶA-Za-z0-9]", b):
            c = 2.5
        else:
            c = 6.0
        cost[k] = c + (4.0 if paren > 0 else 0.0)
    ends = sorted(cost) + [n]
    best: dict[int, tuple] = {0: (0, 0.0, None)}   # 折る所 → (行数, 悪さ, 前の折る所)
    for i in [0] + sorted(cost):
        if i not in best:
            continue
        lines_i, bad_i, _ = best[i]
        first = min(e for e in ends if e > i)
        for j in ends:
            if j <= i:
                continue
            seg = text[i:j].strip()
            sw = w(seg)
            if sw > room and j != first:
                break   # 入らない（次の折る所までは、入らなくても1行にする）
            slack = max(0.0, room - sw) / room
            bad = bad_i + cost.get(j, 0.0) + (3.0 * slack ** 2 if j < n else (2.0 if slack > 0.75 else 0.0))
            cand = (lines_i + 1, bad, i)
            if j not in best or 4.0 * cand[0] + cand[1] < 4.0 * best[j][0] + best[j][1]:   # 1行増やす＝悪さ4（語の途中で折るのは6）
                best[j] = cand
            if sw > room:
                break
    if n not in best:
        return text
    cuts, j = [], n
    while j:
        cuts.append(j)
        j = best[j][2]
    cuts.reverse()
    out, i = [], 0
    for j in cuts:
        out.append(text[i:j].strip())
        i = j
    return "\n".join(out)


def wrap_to(text: str, width: float, size: float) -> str:
    """幅 width (in) に入らない1行を、真ん中に近い「、」か助詞の後ろで2行に分ける（柱の中の結論など、幅の決まった所に）。"""
    if "\n" in text or text_width_pt(parse_markup(text), size) / 72.0 + 2 * INSET_X <= width:
        return text
    mid = len(text) / 2
    if " " in text.strip() and not any(unicodedata.east_asian_width(c) in "WF" for c in text):   # 空白で語を区切る言語：真ん中に近い空白で
        cands = [i for i, ch in enumerate(text) if ch == " " and 0 < i < len(text) - 1]
        k = min(cands, key=lambda i: abs(i - mid))
        return text[:k].rstrip() + "\n" + text[k:].lstrip()
    cands = [i + 1 for i, ch in enumerate(text[:-1]) if ch in "、，,・" or text[i:i + 1] in "でとがはをにの"]
    k = min(cands, key=lambda i: abs(i - mid)) if cands else int(mid)
    return text[:k] + "\n" + text[k:]
