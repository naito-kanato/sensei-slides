"""図形の部品：画像・矢印・四角・注記・表・流れ図・線・輪・吹き出しの矢印。"""
from __future__ import annotations

from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from ..dims import Box, C, SLIDE_W, TABLE_NAMES
from ..fit import INSET_X, INSET_Y, _rule, fold_jp, line_height_in, text_width_pt, wrap_to
from ..markup import parse_markup, split_lines


class ShapesMixin:
    # -- 図・図形
    def image(self, path, x: float, y: float, w: float | None = None, h: float | None = None,
              name: str | None = None) -> Box:
        with Image.open(path) as im:
            pw, ph = im.size
            dpi = (im.info.get("dpi") or (0, 0))[0]
        if w is None and h is None:
            # 幅を指定しなければ「描いた幅のまま」置く（figkit.save は 220 dpi で保存するので px/dpi が描いた幅）。
            # 幅を指定して拡大・縮小すると図の文字が本文と釣り合わなくなる（過去の質問回答デッキ、2026-10-21）
            w = pw / dpi if dpi and dpi >= 99 else 4.5
        if w is None:
            w = h * pw / ph
        if h is None:
            h = w * ph / pw
        pic = self.slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
        pic.name = name or "図"
        box = Box(x, y, w, h)
        self._reg("image", box, pic)
        self._fig_font(pic, path, w)
        return box

    def arrow(self, x: float, y: float, w: float = 0.6, h: float = 0.55, direction: str = "right") -> Box:
        """元デッキと同じ水色のブロック矢印（テーマ色 tx2 50%）。direction: right/down/left/up/both"""
        if w <= 0 or h <= 0:   # マイナスの大きさの図形があると、PowerPoint はファイルごと開けない
            raise ValueError(f"矢印の大きさが0以下（w={w:.2f}, h={h:.2f} in）。flow の gap は 0.35 in 以上にする")
        kind = {"right": MSO_SHAPE.RIGHT_ARROW, "down": MSO_SHAPE.DOWN_ARROW, "left": MSO_SHAPE.LEFT_ARROW,
                "up": MSO_SHAPE.UP_ARROW, "both": MSO_SHAPE.LEFT_RIGHT_ARROW}[direction]
        sh = self.slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.name = "矢印"
        sh.fill.solid()
        sh.fill.fore_color.theme_color = MSO_THEME_COLOR.TEXT_2
        sh.fill.fore_color.brightness = 0.5
        sh.line.fill.background()
        style = sh._element.find(qn("p:style"))
        if style is not None:
            sh._element.remove(style)
        box = Box(x, y, w, h)
        self._reg("arrow", box, sh)
        return box

    def rect(self, x, y, w, h, fill: str | None = "F2F2F2", line: str | None = None, rounded=True,
             text: str | None = None, size: float = 18, color: str | None = None,
             align: str = "c", bold: bool = False, name: str | None = None, anchor: str = "m") -> Box:
        """囲み（比較表のセルや定義のまとめなどに）。装飾目的の帯や縦線には使わない。
        濃い青（C.BAND）で塗ると下部の青帯と同じ重みになって結論の帯と競合するので、塗りは C.PALE / C.LIGHT にする。
        塗りと線の両方に色を付けない（どちらか一方。研究発表のデザインの手引き）。anchor は文字の縦の寄せ（t／m）。"""
        sh = self.slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
                                         Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            sh.name = name
        if rounded:
            sh.adjustments[0] = 0.08
        if fill:
            sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor.from_string(fill)
        else:
            sh.fill.background()
        if line:
            sh.line.color.rgb = RGBColor.from_string(line); sh.line.width = Pt(1.25)
        else:
            sh.line.fill.background()
        style = sh._element.find(qn("p:style"))
        if style is not None:
            sh._element.remove(style)
        if text:
            folded = fold_jp(text, w - 0.24 - 0.08, size, bold)
            if folded != text:   # 行が増えるなら折らない（箱の高さは折る前の行数で決めてある）
                m = self.deck.meter
                try:
                    before = m.nlines(split_lines(parse_markup(text)), size, bold, max(0.3, w - 0.29)) if m is not None else None
                except Exception:   # noqa: BLE001
                    before = None
                if before is None or len(folded.split("\n")) <= before:
                    text = folded
            tf = sh.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = Inches(0.12)
            if anchor == "t":
                from pptx.enum.text import MSO_ANCHOR
                tf.vertical_anchor = MSO_ANCHOR.TOP
                tf.margin_top = Inches(0.12)
            for j, line_runs in enumerate(split_lines(parse_markup(text))):
                p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
                self._add_runs(p, line_runs, size, color or C.TEXT, bold)
        box = Box(x, y, w, h)
        self._reg("shape", box, sh)
        return box

    def caption(self, box: Box, text: str, right: bool = True, size: float = 14) -> Box:
        """図のすぐ下に小さな灰色の注記（「（概略）」「温度は代表値」などの断り書き）。box は image() の戻り値。
        図より長い注記が図の左へ伸びて、そこに本文があるときは、図の左端から置く（左文右図で、右寄せの出典が左の本文にかぶっていた）。
        図の左端から右の余白までに入らなければ2行に折り、それでも入らなければ12ptにする。"""
        def width(t, sz):
            return max(text_width_pt(l, sz) for l in split_lines(parse_markup(t))) / 72.0 + 2 * INSET_X + 0.05
        y = box.bottom + 0.02
        w = width(text, size)
        x = box.right - w if right else box.x
        h = line_height_in(size) + 2 * INSET_Y
        if x < box.x - 0.01 and any(kind in ("text", "eq", "shape") and b.x < box.x and x < b.right and b.y < y + h and y < b.bottom
                                    for kind, b in self.boxes):
            area = getattr(self.deck, "area", None) or {}
            room = max(box.w, area.get("right", SLIDE_W - 0.5) - box.x)
            if w > room:
                text = wrap_to(text, room, size)
                if width(text, size) > room:
                    size = 12
            x = box.x
        return self.text(x, y, text, size=size, color=C.GRAY, fit=False)

    def table(self, x: float, y: float, col_w, row_h: float, header: list[str], rows: list,
              label_w: float = 0.0, size: float = 16) -> float:
        """薄青の見出し行（青字）＋薄灰のセルの比較表。rows = [(行ラベル, [セル, ...]), ...]。
        label_w>0 で左端に行ラベル列（薄青）を付ける。セル内は \\n で改行。戻り値は表の下端y。
        col_w は全列共通の幅、または列ごとの幅のリスト（例: [1.45, 2.95]）。
        header はセルの列の見出し。行ラベル列があって header が1つ多いときは、最初の1つを行ラベル列の上に置く（例 ["年齢", "推奨時間"]）。"""
        header = list(header)
        ncols = max((len(cells) for _, cells in rows), default=len(header))
        corner = None
        if label_w and len(header) == ncols + 1:
            corner, header = header[0], header[1:]
        if len(header) != ncols or any(len(cells) != ncols for _, cells in rows):
            raise ValueError(f"s.table：見出し {len(header) + (corner is not None)} 個とセルの列 {ncols} 個が合わない"
                             f"（各行のセル数 {[len(c) for _, c in rows]}）。header はセルの列の数だけ"
                             "（行ラベル列 label_w があるときは、その見出しを先頭に1つ足してもよい）。各行のセルの数もそろえる")
        ws = list(col_w) if isinstance(col_w, (list, tuple)) else [col_w] * ncols
        if len(ws) != ncols:
            raise ValueError(f"s.table：col_w の幅 {len(ws)} 個とセルの列 {ncols} 個が合わない（行ラベル列の幅は label_w で渡す）")
        # 右の限りを越える幅なら、列の幅を同じ割合で縮める（手で決めた表の幅が右にはみ出す、が1回目の ERROR にあった）
        room = self._right_limit(x, y, y + 1) - x - label_w - 0.08 * (ncols - 1)
        if sum(ws) > room + 0.01 and room > 0.5 * sum(ws):
            ws = [w_ * room / sum(ws) for w_ in ws]
        lim = self._bottom_limit()
        gap = 0.08
        for sz, gp in ((size, 0.08), (size, 0.04), (min(size, 15), 0.04), (min(size, _rule("TABLE_FONT_MIN")), 0.04)):
            # 行の高さは、その行のいちばん行の多いセルに合わせる（折り返した行も数える。足りないとセルの文字が下の行に重なった）
            hs = [max([row_h] + [self._box_text_h(c, w_, sz) for c, w_ in zip(cells, ws)]
                      + ([self._box_text_h(lab, label_w - 0.08, sz, bold=True)] if label_w else [])) for lab, cells in rows]
            size, gap = sz, gp
            if y + 0.5 + gp + sum(hs) + gp * (len(hs) - 1) <= lim:
                break
        xs = [x + label_w + sum(ws[:j]) + 0.08 * j for j in range(len(ws))]
        if corner is not None:
            self.rect(x, y, label_w - 0.08, 0.5, fill=C.PALE, text=corner, size=17, color=C.BAND, bold=True, name=TABLE_NAMES[0])
        for j, h in enumerate(header):
            self.rect(xs[j], y, ws[j], 0.5, fill=C.PALE, text=h, size=17, color=C.BAND, bold=True, name=TABLE_NAMES[0])
        yy = y + 0.5 + gap
        for (lab, cells), rh in zip(rows, hs):
            if label_w:
                self.rect(x, yy, label_w - 0.08, rh, fill=C.PALE, text=lab, size=size, color=C.BAND, bold=True, name=TABLE_NAMES[1])
            for j, cell in enumerate(cells):
                self.rect(xs[j], yy, ws[j], rh, fill=C.LIGHT, text=cell, size=size, align="l", name=TABLE_NAMES[2])
            yy += rh + gap
        return yy

    def _box_text_h(self, text: str, w: float, size: float, bold: bool = False) -> float:
        """箱（rect。左右の余白 0.12 in・上下 0.05 in・角丸）の中の文字の高さ（in）：箱の幅で折り返した行数 × 1行の高さ＋余白。"""
        lines = split_lines(parse_markup(text or ""))
        m = self.deck.meter
        inner = max(0.3, w - 0.24 - 0.05)
        try:
            n = m.nlines(lines, size, bold, inner) if m is not None else len(lines)
        except Exception:   # noqa: BLE001
            n = len(lines)
        return n * line_height_in(size) + 0.1 + 0.06

    def flow(self, items: list, x: float, y: float, w: float, h: float = 0.9, gap: float = 0.75,
             direction: str = "down", size: float = 18, arrow_labels: list | None = None,
             last_fill: str | None = None) -> Box:
        """箱と水色のブロック矢印でつないだ流れ図（PowerPointの図形なので後で編集できる）。
        items = ["資料を読む\\n（PDF・講義メモ）", "構成案", "スライド"]。
        direction="down" は縦に、"right" は横に並べる。arrow_labels で矢印の横に注記（例 ["較正", None]）。
        最後の箱だけ薄灰（結果・行き先）、ほかは薄青。"""
        n = len(items)
        lim_b, lim_r = self._bottom_limit(), self._right_limit(x, y, y + h)
        need = lambda w_: max(self._box_text_h(tx, w_, size) for tx in items)   # noqa: E731  箱の文字が入る高さ
        if direction == "right" and x + n * w + (n - 1) * gap > lim_r + 0.01:   # 右に入らなければ、間 → 箱の幅の順に詰める
            gap = max(0.35, min(gap, (lim_r - x - n * w) / max(1, n - 1)))
            w = min(w, (lim_r - x - (n - 1) * gap) / n)
        h = max(h, need(w))   # 箱の文字が箱より高ければ、箱を高く（文字が箱の外に出ていた）
        if direction == "down" and y + n * h + (n - 1) * gap > lim_b:   # 下に入らなければ、間 → 箱の高さの順に詰める
            gap = max(0.35, min(gap, (lim_b - y - n * h) / max(1, n - 1)))
            h = max(need(w), min(h, (lim_b - y - (n - 1) * gap) / n))
        aw, ah = (0.6, gap - 0.15) if direction == "down" else (gap - 0.15, 0.6)
        for k, text in enumerate(items):
            if direction == "down":
                bx, by = x, y + k * (h + gap)
            else:
                bx, by = x + k * (w + gap), y
            self.rect(bx, by, w, h, fill=(last_fill or C.LIGHT) if k == n - 1 else C.PALE, text=text, size=size)
            if k < n - 1:
                if direction == "down":
                    ax_, ay_ = bx + w / 2 - aw / 2, by + h + 0.075
                    self.arrow(ax_, ay_, w=aw, h=ah, direction="down")
                    lab_xy = (ax_ + aw + 0.1, ay_ + ah / 2 - 0.2)
                else:
                    ax_, ay_ = bx + w + 0.075, by + h / 2 - ah / 2
                    self.arrow(ax_, ay_, w=aw, h=ah, direction="right")
                    lab_xy = (ax_ - 0.05, ay_ - 0.45)
                if arrow_labels and k < len(arrow_labels) and arrow_labels[k]:
                    self.text(lab_xy[0], lab_xy[1], arrow_labels[k], size=16)
        if direction == "down":
            return Box(x, y, w, n * h + (n - 1) * gap)
        return Box(x, y, n * w + (n - 1) * gap, h)

    def line(self, x1, y1, x2, y2, color: str = C.TEXT, width: float = 1.5, dash: bool = False):
        ln = self.slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        ln.line.color.rgb = RGBColor.from_string(color)
        ln.line.width = Pt(width)
        if dash:
            ln.line.dash_style = 4
        self._reg("line", Box(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)), ln)
        return ln

    def oval(self, x: float, y: float, w: float, h: float, color: str = C.RED, width: float = 2.75) -> Box:
        """塗りなしの輪。教科書の図の注目点（はい上がりの縁など）に重ねて「ここ」を示す。
        過去の輪読のデッキの形（赤 FF0000、0.57×0.49 in、線 2.75pt）。図の上に重ねるものなので、
        名前を「注目の輪」にして check_layout の重なり検査から外している。"""
        sh = self.slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.name = "注目の輪"
        sh.fill.background()
        sh.line.color.rgb = RGBColor.from_string(color)
        sh.line.width = Pt(width)
        style = sh._element.find(qn("p:style"))
        if style is not None:
            sh._element.remove(style)
        box = Box(x, y, w, h)
        self._reg("ring", box, sh)
        return box

    def note(self, x: float, y: float, text: str, size: float = 16, color: str | None = None,
             align: str = "l", bg: bool = True) -> Box:
        """論文・教科書の図の上に重ねる注記（読み方のラベル「立方晶の位置」「[012]：増加」など）。
        bg=True で白く塗って下の図から浮かせる。名前を「注目の注記」にして重なり検査・本文の字数から外す。
        ラベルは名詞だけ、16pt 前後、赤は結論に関わる1〜2か所（figures.md 2節）。"""
        b = self.text(x, y, text, size=size, color=color, align=align, name="注目の注記")
        if bg:
            sh = self.slide.shapes[-1]
            sh.fill.solid()
            sh.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        return b

    def pointer(self, x1, y1, x2, y2, color: str = C.RED, width: float = 2.0, head: bool = True, dash: bool = False):
        """図の注目点を指す線（(x2, y2) の側に矢じり）。補助線は head=False, dash=True。
        名前を「注目の矢印」にして重なり検査から外す。"""
        ln = self.line(x1, y1, x2, y2, color=color, width=width, dash=dash)
        ln.name = "注目の矢印"
        if head:
            from pptx.oxml.ns import qn as _qn
            from lxml import etree
            a_ln = ln.line._get_or_add_ln()
            tail = etree.SubElement(a_ln, _qn("a:tailEnd"))
            tail.set("type", "triangle")
            tail.set("w", "med")
            tail.set("len", "med")
        return ln

    def defs(self, x: float, y: float, items: list, size: float = 18, sep: str | None = None) -> Box:
        """数式の右に変数の定義を縦に並べる（過去の輪読のデッキの「γ：表面張力」「ρ：液体の密度」）。
        items = [("γ", "表面張力"), ("ρ", "液体の密度")]。記号は自動でイタリック（{i:}）、全角「：」で区切る。
        記号に上下付きを含めてよい（("m_{4}", "^{4}Heの質量")）。元デッキは20pt。18pt は「定義の補足」として許される下限。
        置き方: e = s.peq(...) のあと s.defs(e.right + 0.4, e.y, [...]) のように数式の右・同じ高さに。"""
        sep = sep if sep is not None else "：" if self.deck.lang == "日本語" else ": "   # 日本語でないデッキは半角の「: 」
        text = "\n".join(f"{{i:{sym}}}{sep}{desc}" for sym, desc in items)
        return self.text(x, y, text, size=size, name="定義")

    def thin_arrow(self, x1, y1, x2, y2, color: str | None = None, width: float = 2.25, head: bool = True):
        """細い矢印（線＋矢じり）。カードの順序・循環に。矢印は主役ではないので、太いブロック矢印より目立たせない。"""
        ln = self.line(x1, y1, x2, y2, color=color or C.ARROW, width=width)
        ln.name = "矢印"
        if not head:
            return ln
        from lxml import etree
        tail = etree.SubElement(ln.line._get_or_add_ln(), qn("a:tailEnd"))
        tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")
        return ln

    def _flow_arrow(self, x, y, w, h, direction):
        """塊をつなぐ矢印。テンプレートの .json で "arrow": "thin" なら細い矢印、既定はブロック矢印。"""
        if self.deck.style.get("arrow") == "thin":
            if direction == "down":
                self.thin_arrow(x + w / 2, y, x + w / 2, y + h)
            else:
                self.thin_arrow(x, y + h / 2, x + w, y + h / 2)
            return Box(x, y, w, h)
        return self.arrow(x, y, w=w, h=h, direction=direction)
