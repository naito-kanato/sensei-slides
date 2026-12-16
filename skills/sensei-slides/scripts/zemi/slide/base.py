"""1枚の部品の土台：文字の枠を置く・置く瞬間に測る・流し込み（s.at・s.p）。"""
from __future__ import annotations

from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.enum.text import MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches

from ..dims import BODY_PT, BODY_X, Box, C, SLIDE_W
from ..eq import EQ_SCALE, Eq, render_eq
from ..fit import INSET_X, INSET_Y, _cont_indent, _pil_width, _rule, fill_runs, line_extent_pt, line_height_in, text_width_pt, wrap_runs
from ..layouts import band_placeholder_idx
from ..markup import FLAG_STYLES, Run, parse_markup, split_lines


class SlideBase:
    def __init__(self, deck: "Deck", slide):
        self.deck = deck
        self.slide = slide
        self.cur_x = deck.area["x"] if hasattr(deck, "area") else BODY_X
        self.cur_y = deck.area["top"] if hasattr(deck, "area") else 1.9
        self.boxes: list[tuple[str, Box]] = []
        self._texts: list[dict] = []   # 置いた文字の枠（折り返し直し・ずらしに使う）：{shape, box, lines, size, bold, color, align, name, fit}
        self._shape_box: dict = {}     # 図形の要素 → その Box（ずらすとき、記録の位置も合わせる）

    def _forms(self, items, what: str, steps: bool = False):
        """並べる項目の形がそろっているか（英語だけ。style-guide 7節）。組んだ pptx では折り返しと次の項目が区別できないので、ここで見る。"""
        if not isinstance(items, (list, tuple)):
            return
        import language
        bad = language.mixed_forms(items, self.deck.lang, steps)
        if bad:
            main, odd = bad
            n = self.deck.prs.slides.index(self.slide) + 1
            print(f"[WARN] {n}枚目の{what}：並べる項目の形がそろっていない（多いのは{main}）："
                  + " / ".join(f"「{t[:30]}」（{f}）" for f, t in odd[:3])
                  + f" → 全部を{main}にそろえる（名詞句・命令形・-ing・文を混ぜない。style-guide 7節）")

    # -- 低レベル: テキストボックス
    def _add_runs(self, paragraph, runs: list[Run], size: float, color: str | None, bold: bool):
        fill_runs(paragraph, runs, size, color, bold, self.deck.lang_code, self.deck.alt_code)

    # -- 置く瞬間に測る：本文の場所の右端・下端、図の左端（描画の検査と同じ値。check_layout から1か所で読む）
    FIT_NAMES = ("塊の見出し", "塊の本文", "帰結", "展開の左", "展開の右", "問い", "答え", "手順", "想定質問", "回答",
                 "漸進表示", "定義")   # 右の限りを超えたら折り返す本文の文字の枠（名前の無い本文 s.p も）

    def _no(self) -> int:
        return self.deck.prs.slides.index(self.slide) + 1

    def _reg(self, kind: str, box: Box, sh=None):
        self.boxes.append((kind, box))
        if sh is not None:
            self._shape_box[id(sh._element)] = (sh._element, box, kind)   # 要素も持つ（持たないと id が使い回される）

    def _right_limit(self, x: float, y0: float, y1: float) -> float:
        """x から始まる文の右の限り（in）：本文の場所の右（描画の検査の本文の場所の右と同じ。柱の中の文は柱の右）、
        右に図・表・箱が縦に重なって置いてあれば、その左端から図との間隔（0.4 in）を引いた所。"""
        a = self.deck.area
        lim = max(a["right"], SLIDE_W - _rule("PAGE_MARGIN") / 72.0) + _rule("RIGHT_TOL") / 72.0
        if "text_right" in a and x < a["text_right"]:
            lim = a["text_right"]
        for kind, b in self.boxes:
            if kind in ("image", "shape") and b.x - x >= 1.0 and b.y < y1 - 0.02 and y0 + 0.02 < b.bottom:
                lim = min(lim, b.x - _rule("FIG_GAP_MIN") / 72.0)
        return lim

    def _bottom_limit(self) -> float:
        """本文・図の下端の限り（in）：本文の場所の下端（deck.content_bottom）＋描画の検査の許し（EDGE_TOL）と、
        帯の上端（帯の無い枚はページ番号の上）から描画の誤差 2pt を引いた所の、上の方（描画の検査と同じ値）。"""
        if getattr(self, "_blim", None) is None:
            banded = (band_placeholder_idx(self.slide.slide_layout, self.deck.prs.slide_height) is not None
                      or any(sh.name == "青帯" for sh in self.slide.shapes))
            band = (_rule("BAND_TOP") if banded else _rule("NOBAND_BOTTOM")) - 2.0
            self._blim = min(self.deck.content_bottom + _rule("EDGE_TOL") / 72.0, band / 72.0) - 0.01   # 0.01 in は丸めの分（ちょうど限りで ERROR になった）
        return self._blim

    def _fits(self, name, size) -> bool:
        return hasattr(self, "section") and (name in self.FIT_NAMES or (name is None and size >= 17.5))

    def _wrap_to_limit(self, lines, x, y, size, bold, width=None):
        """右の限り（width を渡せばその幅）を超える行だけ折る。(新しい行, 折ったか)。"""
        out, changed = lines, False
        for _ in range(2):   # 折ると高さが増え、下にある図にかかることがあるので、もう1回見る
            h = len(out) * line_height_in(size) + 2 * INSET_Y
            lim_pt = (width * 72.0) if width is not None else (self._right_limit(x, y, y + h) - x - INSET_X) * 72.0
            if lim_pt < 6 * size:   # 6字も入らない所では折らない（細切れになる。右のはみ出しとして知らせる）
                break
            new = []
            for line in out:
                if line and line_extent_pt(line, size, bold) > lim_pt:
                    text = "".join(r.text for r in line)
                    new += wrap_runs(line, lim_pt, size, bold, _cont_indent(text, self.deck.sp))
                else:
                    new.append(line)
            if len(new) == len(out):
                break
            out, changed = new, True
        return out, changed

    def _fill_frame(self, tf, lines, size, color, bold, align):
        for j, line in enumerate(lines):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
            if line:
                self._add_runs(p, line, size, color, bold)
            else:
                p.add_run().text = ""

    def _text_size(self, lines, size, bold):
        """文字の枠の幅・高さ（in）：一番長い行の字の幅＋余白、行数 × 1行の高さ＋余白（描画の検査と同じ計算）。"""
        m = self.deck.meter
        tw = None
        if m is not None:
            try:
                tw = max((w for w, _ in m.widths(lines, size, bold)), default=0) / 72.0
            except Exception:   # noqa: BLE001
                tw = None
        if tw is None:
            tw = max((_pil_width(l, size, bold) for l in lines), default=0) / 72.0
        return tw + 2 * INSET_X + 0.05, len(lines) * line_height_in(size) + 2 * INSET_Y

    def text(self, x: float, y: float, text: str, size: float = BODY_PT, color: str | None = None,
             align: str = "l", bold: bool = False, w: float | None = None, name: str | None = None,
             fit: bool | None = None, wrap_w: float | None = None) -> Box:
        """本文テキストを置く。改行は \\n で明示。本文の文字の枠（FIT_NAMES・名前の無い本文）は、行が右の限り（本文の場所の右・
        右にある図の左端から 0.4 in）を超えるときだけ、その幅で折る（fit=False で折らない。wrap_w（in）でその幅に）。戻り値は外枠。"""
        lines = split_lines(parse_markup(text))
        fit = self._fits(name, size) if fit is None else fit
        if (fit or wrap_w) and align == "l":
            before = lines
            lines, changed = self._wrap_to_limit(lines, x, y, size, bold, wrap_w)
            if changed:
                self._wrapped(before, lines, size, name)
        tw, bh = self._text_size(lines, size, bold)
        bw = tw if w is None else max(w, tw) if wrap_w is not None else w
        tb = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(bw), Inches(bh))
        if name:
            tb.name = name
        tf = tb.text_frame
        tf.word_wrap = False
        tf.auto_size = MSO_AUTO_SIZE.SHAPE_TO_FIT_TEXT
        self._fill_frame(tf, lines, size, color, bold, align)
        box = Box(x, y, bw, bh)
        self._reg("text", box, tb)
        self._texts.append(dict(shape=tb, box=box, lines=lines, size=size, bold=bold, color=color, align=align,
                                name=name, fit=fit, w=w))
        tr = self.deck.area.get("text_right") if hasattr(self.deck, "area") else None
        if tr and hasattr(self, "section") and box.x < tr < box.right - 0.05 and box.x < self.deck.area["fig_x"]:   # 本文の枚だけ
            print(f"[WARN] 柱からはみ出す文（右端 {box.right:.2f} in > 柱の右 {tr:.2f} in）：「{text[:16]}」"
                  " → 柱の中は1行14字前後（20pt）までに \\n で折るか、文を右の白い所に置く")
        return box

    def heading(self, text: str, x: float | None = None, y: float | None = None, size: float = 24) -> Box:
        """「● 見出し」（●は青 005AFF、文字は24pt）。1スライド1つが基本。
        結論の一文・副題が上にある構造（conclusion: title・lead）でその枚に結論があるときは、見出しを別の行にせず、
        タイトルの行の後ろに「／ 見出し」と足す（上が3段に重ならないように）。結論の無い枚では、結論の一文の場所に置く。"""
        if getattr(self, "_message", False) and x is None and y is None:
            for ph in self.slide.placeholders:
                if ph.placeholder_format.type == PP_PLACEHOLDER.TITLE:
                    add = ("　／　" if self.deck.lang == "日本語" else "  /  ") + text
                    d = self.deck
                    # タイトルの大きい構造（細い左帯と副題は 32pt）では、足した見出しでタイトルの枠を越えて折り返し、
                    # 下の副題の行に重なっていた（check_layout の構造の検査で見つけた）。入らなければ足す部分だけ小さく（14pt まで）。
                    # 文字幅の見積もりは MS PGothic で、描画のメイリオより 1 割ほど狭いので 1.1 倍で見る
                    base = text_width_pt(parse_markup(ph.text_frame.text), d.title_size) * 1.1 / 72.0
                    unit = text_width_pt(parse_markup(add), 1.0) * 1.1 / 72.0
                    room = d.title_w - 2 * INSET_X - 0.1 - base
                    size = None if base + unit * d.title_size <= d.title_w - 2 * INSET_X - 0.1 else max(14, min(d.title_size, int(room / unit)))
                    self.deck._set_placeholder_text(ph, add, append=True, size=size)
                    return Box(0.6, 0.12, 0, 0)
        hx, hy = self.deck.area["heading"]
        x = hx if x is None else x
        y = hy if y is None else y
        lines = [([] if getattr(self, "_plain", False) else [Run(self.deck.style.get("heading_mark", "●"), C.BULLET), Run(" ")])
                 + parse_markup(text)]   # 帯なしの枚は●を付けない
        tr = self.deck.area.get("text_right")
        if tr and x < tr:   # 柱の中の見出しは、柱の文の右端に入るまで小さく（20pt まで）。見積もりは描画より狭いので 1.1 倍で
            # 柱では 22pt から（24pt の●見出しが、その上の 20pt の結論より大きく見え、上下が逆だった）
            size = min(size, 22)
            while size > 20 and x + text_width_pt(lines[0], size) * 1.1 / 72.0 + 2 * INSET_X > tr:
                size -= 1
        tw = text_width_pt(lines[0], size) / 72.0
        bw, bh = tw + 2 * INSET_X + 0.05, line_height_in(size) + 2 * INSET_Y
        tb = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(bw), Inches(bh))
        tb.name = "見出し"
        tf = tb.text_frame
        tf.word_wrap = False
        tf.auto_size = MSO_AUTO_SIZE.SHAPE_TO_FIT_TEXT
        self._add_runs(tf.paragraphs[0], lines[0], size, None, False)
        box = Box(x, y, bw, bh)
        self._reg("text", box, tb)
        return box

    # -- 数式
    def eq(self, latex: str, x: float, y: float, size: float = BODY_PT, color: str | None = None,
           h: float | None = None, center_y: float | None = None) -> Box:
        """LaTeX(mathtext)の数式をPNGにして置く。size は本文のpt（自動で少し拡大）。
        center_y を与えると数式の上下中心をそこに合わせる。"""
        path, w_in, h_in = render_eq(latex, size * EQ_SCALE, color or C.TEXT, self.deck.workdir / "eq")
        if h is not None:
            w_in, h_in = w_in * h / h_in, h
        if center_y is not None:
            y = center_y - h_in / 2
        pic = self.slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w_in), Inches(h_in))
        pic.name = "数式"                     # 図と見分ける（figplan.py が図の種類を数えるとき）
        box = Box(x, y, w_in, h_in)
        self._reg("eq", box, pic)
        return box

    def row(self, x: float, y: float, parts: list, size: float = BODY_PT, gap: float = 0.07) -> Box:
        """文章と数式を1行に並べる: s.row(1, 3, ["巨視的波動関数から", Eq(r"v_s=\\frac{\\hbar}{m}\\nabla S"), "を用いて"])"""
        line_h = line_height_in(size) + 2 * INSET_Y
        eq_items = []
        for part in parts:
            if isinstance(part, Eq):
                p, w_in, h_in = render_eq(part.latex, (part.size or size) * EQ_SCALE,
                                          part.color or C.TEXT, self.deck.workdir / "eq")
                eq_items.append(h_in)
        row_h = max([line_h] + eq_items)
        cy = y + row_h / 2
        cx = x + INSET_X  # 文字（グリフ）の左端を追うカーソル
        for part in parts:
            if isinstance(part, Eq):
                b = self.eq(part.latex, cx + gap, 0, size=part.size or size, color=part.color, center_y=cy)
                cx = b.right + gap
            else:
                b = self.text(cx - INSET_X, cy - line_h / 2, part, size=size, fit=False)   # 数式と並ぶ1行は折らない
                cx = b.right - INSET_X - 0.05
        return Box(x, y, cx - x + INSET_X, row_h)

    def notes(self, text: str):
        """発表者ノート（話す内容のメモ）。スライド上には出ない。"""
        self.slide.notes_slide.notes_text_frame.text = text

    # -- 本文の形（文字の塊の組み方。scripts/structures.py・references/structures.md）
    # 位置 x, y を省くとカーソル（s.at）から置く。置いたあとはカーソルを塊の下へ進める（続けて s.p や次の塊を置ける）。
    # 図形の名前（塊の見出し・帰結・展開の左…）で、渡す前の確認が構成案の「本文の形」と突き合わせる
    def _xy(self, x, y):
        return (self.cur_x if x is None else x), (self.cur_y if y is None else y)

    def _label(self, head: str) -> str:
        """ラベル（小見出し）と問いの書き方。テンプレートの .json の label_style（b＝太字〔既定〕／u＝下線／r＝赤／a＝主色／plain）。
        既定は太字：下線を付けると1枚に3〜4か所並び、指してほしい語の下線が埋もれた（下線は1枚2か所まで。check_layout）。"""
        st = self.deck.style.get("label_style", "b")
        return head if st == "plain" else "{%s:%s}" % (st if st in FLAG_STYLES else "b", head)

    @staticmethod
    def _lines(lines) -> str:
        return lines if isinstance(lines, str) else "\n".join(lines)

    def _text_w(self, text: str, size: float) -> float:
        return max((text_width_pt(l, size) for l in split_lines(parse_markup(text))), default=0) / 72.0 + 2 * INSET_X + 0.05

    # -- 流し込みレイアウト（上から順に置く）
    def at(self, x: float, y: float):
        self.cur_x, self.cur_y = x, y
        return self

    def skip(self, dy: float):
        self.cur_y += dy
        return self

    def p(self, text: str, dx: float = 0.0, gap: float = 0.3, size: float = BODY_PT, **kw) -> Box:
        """カーソル位置にテキストを置き、下へ進める。dx はカーソルxからの字下げ。"""
        b = self.text(self.cur_x + dx, self.cur_y, text, size=size, **kw)
        self.cur_y = b.bottom + gap
        return b

    def peq(self, latex: str, dx: float = 0.4, gap: float = 0.3, size: float = BODY_PT, color: str | None = None) -> Box:
        b = self.eq(latex, self.cur_x + dx + INSET_X, self.cur_y + 0.03, size=size, color=color)
        self.cur_y = b.bottom + gap
        return b

    def prow(self, parts: list, dx: float = 0.0, gap: float = 0.3, size: float = BODY_PT) -> Box:
        b = self.row(self.cur_x + dx, self.cur_y, parts, size=size)
        self.cur_y = b.bottom + gap
        return b
