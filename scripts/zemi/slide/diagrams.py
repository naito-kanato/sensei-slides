"""図解の型の部品（references/structures.md）：比べる・大きな数字・カード・ツリー・判定の流れ図・前後・2つ並べた図・吹き出し。"""
from __future__ import annotations

from PIL import Image

from ..dims import BODY_PT, Box, C
from ..fit import INSET_X, INSET_Y, line_height_in, text_width_pt
from ..markup import parse_markup, split_lines


class DiagramsMixin:
    def compare(self, left: tuple, right: tuple, y: float | None = None, size: float = BODY_PT, gap: float = 0.6) -> list:
        """2つを並べて比べる型（手法の比較・前と後・長所と短所）。left/right = ("小見出し", ["要点", ...])。
        左右同じ幅で、上に小見出しの帯、間に縦の区切り線。戻り値は左右の下端。置いたあと、カーソルを下端（の大きい方）の下へ進める
        （続けて s.block・s.p を置ける）。y を省くと、上に置いた塊の下（無ければ本文の上端）。渡した y が上の塊に重なるなら、塊の下へずらす。
        要点は列の幅で折り返す。"""
        wx0, wx1 = self.deck.wide
        col_w = (wx1 - wx0 - gap) / 2
        top0 = self.deck.area["top"] + 0.1
        above = self._body_above(wx0, wx1)   # 先に置いた本文の図形の下端（横に重なるもの）
        if y is None:
            y = max(top0, above + 0.3) if above else top0
        elif above > y - 0.05:   # 先に置いた塊に重なる（手で決めた y が上の文と重なる、が1回目の ERROR に多かった）
            y = above + 0.3
        # 下に入りきらないときは、行の間を詰め、それでも入らなければ字を 18pt まで小さく
        # （ベンチプレス講座の試しで、塊2つ＋3行ずつの比較がページ番号にかかり、制作の担当の直しが上限を越えた）。
        # 行は減らさない（各列の行を削ると、描画の検査の「箱が小さい（比較の列が短い）」になる）
        inner = col_w - 0.3 - 2 * INSET_X
        lim = self._bottom_limit()
        lh = line_height_in

        def nl(tx, sz):
            return len(self._wrap_to_limit(split_lines(parse_markup(tx)), 0, 0, sz, False, inner)[0])

        def low(sz, sp, to):
            return y + to + max(sum(nl(tx, sz) * lh(sz) + 2 * INSET_Y for tx in its) + sp * max(0, len(its) - 1)
                                for its in (left[1], right[1])) - INSET_Y
        top_off, step = 0.8, 0.2
        for sz, sp, to in ((size, 0.2, 0.8), (size, 0.08, 0.7), (min(size, 20), 0.08, 0.7), (min(size, 18), 0.06, 0.68)):
            size, step, top_off = sz, sp, to
            if low(sz, sp, to) <= lim:
                break
        bottoms, lows = [], []
        for k, (head, items) in enumerate((left, right)):
            x = wx0 + k * (col_w + gap)
            self.rect(x, y, col_w, 0.55, fill=C.PALE, text=head, size=20, color=C.BAND, bold=True)
            yy, b = y + top_off, None
            for it in items:
                # 列の幅いっぱいの枠に（列が1つの箱に見える。渡す前の検査は、箱の大きさを各列の行数で見る）
                b = self.text(x + 0.15, yy, it, size=size, w=col_w - 0.3, wrap_w=inner,
                              name="比較の" + ("左" if k == 0 else "右"))
                yy = b.bottom + step
            bottoms.append(yy)
            lows.append(b.bottom if b else y + 0.55)
        self.line(wx0 + col_w + gap / 2, y, wx0 + col_w + gap / 2, max(lows) - INSET_Y, color=C.GRAY, width=1.0)
        self.cur_y = max(lows) + 0.35
        return bottoms

    def key_message(self, big: str, sub: str | None = None, size: float = 54, y: float = 2.5, short: str | None = None) -> Box:
        """大きな数字・結論を1つだけ見せる型（一番伝えたい値・結論）。中央に大きく、下に短い説明。1回のデッキで1〜2枚まで。
        short：big（「60〜90%程度以上」のような範囲・限定つき）が横の場所に入らないときに大きく出す、数字＋単位だけの形（「60〜90%」）。
        そのときは big の全体を説明の頭に回す（限定を落とさない）。"""
        if short and short != big:
            wide = self.deck.wide[1] - self.deck.wide[0] - 0.2
            if max(text_width_pt(l, size, bold=True) for l in split_lines(parse_markup(big))) / 72.0 + 2 * INSET_X + 0.1 > wide:
                sub = f"{big}：{sub}" if sub else big
                big = short
        lines = split_lines(parse_markup(big))
        tw = max(text_width_pt(l, size) for l in lines) / 72.0 + 2 * INSET_X + 0.1
        cx = sum(self.deck.wide) / 2
        b = self.text(cx - tw / 2, y, big, size=size, bold=True, align="c", w=tw, color=C.BAND, name="大きな数字")
        if sub:
            sl = split_lines(parse_markup(sub))
            sw = max(text_width_pt(l, 22) for l in sl) / 72.0 + 2 * INSET_X + 0.1
            b = self.text(cx - sw / 2, b.bottom + 0.35, sub, size=22, align="c", w=sw, name="大きな数字の説明")
        return b

    # -- 図解の型（references/structures.md）。カードは薄い灰の塗りだけ（線なし）、見出しは主色の太字
    VALUE_SIZE = 28   # カードの値（3つ目）の文字の大きさ

    def _card_h(self, items, size, pad=0.45, cw=None):
        """カードの中身（見出し1行＋説明の行数、値があればその1行）の一番多いものに合わせた高さ。
        cw（カードの幅）を渡すと、カードの幅で折り返した行も数える（描画の検査と同じ計算）。"""
        def nl(it):
            if cw is not None:
                return round((self._box_text_h(self._card_text(it), cw, size) - 0.16) / line_height_in(size))
            return 1 + (len(self._lines(it[1]).split("\n")) if isinstance(it, tuple) and len(it) > 1 and it[1] else 0)
        n = max(nl(it) for it in items)
        val = any(isinstance(it, tuple) and len(it) > 2 and it[2] for it in items)
        return n * line_height_in(size) + pad + (line_height_in(self.VALUE_SIZE) + 0.1 if val else 0)

    def _card_text(self, item) -> str:
        item = item if isinstance(item, tuple) else (item,)
        head, body = (tuple(item) + ("", ""))[:2]
        return "{ab:" + head + "}" + ("\n" + "\n".join(self.deck.sp + l for l in self._lines(body).split("\n")) if body else "")

    def _card(self, x, y, w, h, item, kind, size):
        item = item if isinstance(item, tuple) else (item,)
        value = (tuple(item) + ("", ""))[2]   # 説明は全角1字下げ（見出しとの階層の差。場合分けの部品と同じ）
        text = self._card_text(item)
        b = self.rect(x, y, w, h, fill=C.LIGHT, text=text, size=size, color=C.TEXT, align="l", anchor="t", name=f"カード_{kind}")
        if value:   # 値（大きな赤い数字）はカードの下に。並べるだけの箱が小さく寂しく見えるのを、言いたい値で埋める
            vh = line_height_in(self.VALUE_SIZE) + 0.1
            self.text(x + 0.12, y + h - vh - 0.08, "{r:" + value + "}", size=self.VALUE_SIZE, bold=True, name=f"カードの値_{kind}")
        return b

    def cards(self, items: list, layout: str = "row", x: float | None = None, y: float | None = None,
              w: float | None = None, h: float | None = None, size: float = BODY_PT, gap: float = 0.3) -> Box:
        """カードの図解。items = [("見出し", "説明1行\\n説明2行"), ...]。3つ目に値を書くと、カードの下に大きな赤い数字で
        （("質量", "合体の前と後", "36+29 → 62")。並べるだけでは箱が小さく寂しいときに、言いたい値で埋める）。layout:
        row＝横に並べる並列（2〜4枚）、grid＝2列の格子（4〜6枚）、steps＝段違いの順序（3〜4枚、細い矢印）、
        cycle＝循環（4枚を2×2に、時計回りの細い矢印）。"""
        kind = {"row": "並列", "grid": "格子", "steps": "段違い", "cycle": "循環"}[layout]
        x = self.deck.wide[0] if x is None else x
        y = self.cur_y if y is None else y
        w = w or (self.deck.x1 - x)
        n = len(items)
        bottom = self.deck.content_bottom
        if layout == "row":
            cw = (w - gap * (n - 1)) / n
            ch = h or max(1.3, self._card_h(items, size, pad=0.6, cw=cw))
            if not h and y + ch > self._bottom_limit():   # 下に入らなければ、余白を詰める（文字が入る高さまで）
                ch = max(self._card_h(items, size, pad=0.3, cw=cw), self._bottom_limit() - y)
            for k, it in enumerate(items):
                self._card(x + k * (cw + gap), y, cw, ch, it, kind, size)
            box = Box(x, y, w, ch)
        elif layout == "grid":
            cols = 2 if n <= 4 else 3
            nrow = (n + cols - 1) // cols
            cw = (w - gap * (cols - 1)) / cols
            ch = h or max(self._card_h(items, size, pad=0.3, cw=cw),
                          min(max(1.1, self._card_h(items, size, cw=cw)), (bottom - y - gap * (nrow - 1)) / nrow))
            for k, it in enumerate(items):
                r, c = divmod(k, cols)
                self._card(x + c * (cw + gap), y + r * (ch + gap), cw, ch, it, kind, size)
            box = Box(x, y, w, nrow * ch + (nrow - 1) * gap)
        elif layout == "steps":
            cw = w * (0.46 if n <= 3 else 0.4)
            ch = h or self._card_h(items, size, pad=0.35, cw=cw)
            dx = (w - cw) / (n - 1)
            dy = min(ch + 0.3, (bottom - y - ch) / (n - 1))
            for k, it in enumerate(items):
                self._card(x + k * dx, y + k * dy, cw, ch, it, kind, size)
                if k < n - 1:   # 前のカードの下から、次のカードの左へ折れる細い矢印
                    ax = x + k * dx + min(0.45, dx * 0.3)
                    ny = y + (k + 1) * dy + ch / 2
                    self.thin_arrow(ax, y + k * dy + ch + 0.04, ax, ny, head=False)
                    self.thin_arrow(ax, ny, x + (k + 1) * dx - 0.06, ny)
            box = Box(x, y, w, (n - 1) * dy + ch)
        else:   # cycle
            if n != 4:
                raise ValueError("cycle は4枚（2×2）で使う")
            g2 = 0.7
            cw = (w - g2) / 2
            ch = h or max(self._card_h(items, size, pad=0.3, cw=cw), min(max(1.1, self._card_h(items, size, cw=cw)), (bottom - y - g2) / 2))
            pos = [(x, y), (x + cw + g2, y), (x + cw + g2, y + ch + g2), (x, y + ch + g2)]
            for k, (px, py) in enumerate(pos):
                self._card(px, py, cw, ch, items[k], kind, size)
            m = 0.1
            self.thin_arrow(x + cw + m, y + ch / 2, x + cw + g2 - m, y + ch / 2)
            self.thin_arrow(x + cw + g2 + cw / 2, y + ch + m, x + cw + g2 + cw / 2, y + ch + g2 - m)
            self.thin_arrow(x + cw + g2 - m, y + ch + g2 + ch / 2, x + cw + m, y + ch + g2 + ch / 2)
            self.thin_arrow(x + cw / 2, y + ch + g2 - m, x + cw / 2, y + ch + m)
            box = Box(x, y, w, 2 * ch + g2)
        self.cur_x, self.cur_y = x, box.bottom + 0.35
        return box

    def tree(self, root: str, children: list, x: float | None = None, y: float | None = None,
             root_w: float = 2.6, child_w: float = 4.2, h: float = 0.62, gap: float = 0.22, size: float = 18) -> Box:
        """ツリー：左に大分類、右に小分類を縦に並べ、折れ線でつなぐ（分類・階層）。children は文字列か (見出し, 説明)。"""
        x = self.deck.wide[0] if x is None else x
        y = self.cur_y if y is None else y
        n = len(children)
        total = n * h + (n - 1) * gap
        ry = y + total / 2 - h / 2
        self.rect(x, ry, root_w, h, fill=C.PALE, text="{b:" + root + "}", size=size, color=C.TEXT, name="ツリー")
        cx = x + root_w + 0.9
        jx = x + root_w + 0.45
        self.line(x + root_w, ry + h / 2, jx, ry + h / 2, color=C.GRAY, width=1.5)
        self.line(jx, y + h / 2, jx, y + total - h / 2, color=C.GRAY, width=1.5)
        for k, ch in enumerate(children):
            cy = y + k * (h + gap)
            text = ch if isinstance(ch, str) else "{b:" + ch[0] + "}" + self.deck.sp + ch[1]
            self.rect(cx, cy, child_w, h, fill=C.LIGHT, text=text, size=size, color=C.TEXT, align="l", name="ツリー")
            self.line(jx, cy + h / 2, cx, cy + h / 2, color=C.GRAY, width=1.5)
        self.cur_x, self.cur_y = x, y + total + 0.35
        return Box(x, y, cx + child_w - x, total)

    def decision(self, steps: list, last: str, x: float | None = None, y: float | None = None,
                 q_w: float = 4.8, out_w: float = 3.8, h: float = 0.7, gap: float = 0.5, size: float = 18,
                 yes: str | None = None, no: str | None = None) -> Box:
        """判定の流れ図：問いを上から順に確かめ、「はい」なら右の結論へ、「いいえ」なら下の次の問いへ。全部「いいえ」なら last。
        steps = [("享受が目的か？", "許諾が要る"), ("権利者の利益を不当に害するか？", "許諾が要る")]、last = "許諾なしで使える"。
        要件・例外・場合分けのように、条件で結論が分かれる所に（表に並べるより、どの順に何を確かめるかが見える）。
        問いは2〜3つまで（4つ以上は縦に入らない。2枚に分けるか、問いをまとめる）。
        yes・no を省くと、デッキの言語の「はい／いいえ」（英語は Yes／No。language.YES_NO）。"""
        import language
        dy, dn = language.YES_NO.get(self.deck.lang, ("Yes", "No"))
        yes, no = yes or dy, no or dn
        if not steps or len(steps) > 3:
            raise ValueError(f"判定の流れ図の問いは1〜3つ（今は {len(steps)} つ）。多ければ2枚に分ける")
        x = self.deck.wide[0] if x is None else x
        y = self.cur_y if y is None else y
        n = len(steps)
        lim_r = self._right_limit(x, y, y + 1)
        if x + q_w + 1.3 + out_w > lim_r + 0.01:   # 右に入らなければ、問いと結論の箱の幅を同じ割合で（手で決めた幅が右にはみ出していた）
            k_ = max(0.6, (lim_r - x - 1.3) / (q_w + out_w))
            q_w, out_w = q_w * k_, out_w * k_
        h = max([h, self._box_text_h(last, q_w, size)]
                + [self._box_text_h(tx, w_, size) for (q_, o_) in steps for tx, w_ in ((q_, q_w), (o_, out_w))])
        total = n * (h + gap) + h
        lim = self._bottom_limit()
        if y + total > lim:   # 下に入らなければ、間を詰める（それでも入らなければ Deck.save が知らせる）
            gap = max(0.36, min(gap, (lim - y - (n + 1) * h) / n))
            total = n * (h + gap) + h
        ox = x + q_w + 1.3
        for k, (q, out) in enumerate(steps):
            qy = y + k * (h + gap)
            self.rect(x, qy, q_w, h, fill=C.PALE, text=q, size=size, name="判定の問い")
            self.arrow(x + q_w + 0.15, qy + h / 2 - 0.2, w=1.0, h=0.4, direction="right")
            self.text(x + q_w + 0.32, qy + h / 2 - 0.62, yes, size=16, color=C.BAND, bold=True, name="判定の枝")   # 問いの箱から 0.4 in（描画の検査の図との間隔）
            self.rect(ox, qy, out_w, h, fill=C.LIGHT, text=out, size=size, name="判定の結論")
            self.arrow(x + q_w / 2 - 0.2, qy + h + 0.06, w=0.4, h=gap - 0.12, direction="down")
            self.text(x + q_w / 2 + 0.3, qy + h + 0.02, no, size=16, color=C.BAND, bold=True, name="判定の枝")
        self.rect(x, y + n * (h + gap), q_w, h, fill=C.LIGHT, text=last, size=size, name="判定の結論")
        self.cur_x, self.cur_y = x, y + total + 0.35
        return Box(x, y, ox + out_w - x, total)

    def before_after(self, before: tuple, after: tuple, value: str | None = None, y: float | None = None,
                     h: float | None = None, size: float = BODY_PT) -> Box:
        """前後（ビフォーアフター）：左に従来（灰）、右にこの研究・改善（薄い主色）、間に矢印、右の下に差を赤い数値1つで。
        before/after = ("見出し", ["要点", ...])。"""
        y = self.cur_y if y is None else y
        gap = 1.0
        wx0, wx1 = self.deck.wide
        cw = (wx1 - wx0 - gap) / 2
        nl = max(1 + len(self._lines(side[1]).split("\n")) for side in (before, after))
        h = h or min(max(1.6, nl * line_height_in(size) + 0.6), self.deck.content_bottom - y - (0.7 if value else 0))
        for k, (head, lines) in enumerate((before, after)):
            px = wx0 + k * (cw + gap)
            text = "{ab:" + head + "}\n" + self._lines(lines)
            self.rect(px, y, cw, h, fill=C.LIGHT if k == 0 else C.PALE, text=text, size=size, color=C.TEXT,
                      align="l", anchor="t", name="前後_" + ("前" if k == 0 else "後"))
        self._flow_arrow(wx0 + cw + 0.2, y + h / 2 - 0.27, gap - 0.4, 0.55, "right")
        bottom = y + h
        if value:
            vt = "{r:" + value + "}"
            vw = self._text_w(vt, 26)
            b = self.text(wx0 + cw + gap + (cw - vw) / 2, y + h + 0.1, vt, size=26, bold=True, align="c", w=vw, name="前後の値")
            bottom = b.bottom
        self.cur_y = bottom + 0.35
        return Box(wx0, y, wx1 - wx0, bottom - y)

    def pair(self, left, right, labels: list | None = None, values: list | None = None, y: float | None = None,
             caption: str | None = None, gap: float = 0.6) -> Box:
        """2つ並べた図：条件の違う2つの図を左右に（描いた幅のまま。入らなければ縮める）、上にラベル、下に赤い数値。
        条件の違う2つの図を並べ、下に比べる数値を置く形。"""
        y = self.cur_y if y is None else y
        top = y + (0.5 if labels else 0)
        sizes = []
        for p in (left, right):
            with Image.open(p) as im:
                pw, ph_ = im.size
                dpi = (im.info.get("dpi") or (0, 0))[0]
            w = pw / dpi if dpi and dpi >= 99 else 5.0
            sizes.append((w, w * ph_ / pw))
        wx0, wx1 = self.deck.wide
        room_w = (wx1 - wx0 - gap) / 2
        room_h = self.deck.content_bottom - top - (0.55 if values else 0) - (0.35 if caption else 0)
        out = []
        for k, (p, (w, h)) in enumerate(zip((left, right), sizes)):
            s = min(1.0, room_w / w, room_h / h)
            w, h = w * s, h * s
            px = wx0 + k * (room_w + gap) + (room_w - w) / 2
            b = self.image(p, px, top, w=w, h=h, name="並べた図")
            out.append(b)
            if labels and labels[k]:
                lw = self._text_w(labels[k], 20)
                self.text(b.x + (w - lw) / 2, y, labels[k], size=20, align="c", w=lw, name="並べた図のラベル")
            if values and values[k]:
                vt = "{r:" + values[k] + "}"
                vw = self._text_w(vt, 20)
                self.text(b.x + (w - vw) / 2, b.bottom + 0.08, vt, size=20, bold=True, align="c", w=vw, name="並べた図の値")
        bottom = max(b.bottom for b in out) + (0.55 if values else 0)
        if caption:   # 数値の行の下、右の図の右端にそろえる
            cw_ = self._text_w(caption, 14)
            cb = self.text(out[-1].right - cw_, bottom, caption, size=14, color=C.GRAY, fit=False)
            bottom = cb.bottom
        self.cur_y = bottom + 0.3
        return Box(wx0, y, wx1 - wx0, bottom - y)

    def callout(self, target: tuple, at: tuple, text: str, size: float = 18) -> Box:
        """図の注目点への吹き出し：at=(x, y) に薄い主色の箱で解釈を書き、target=(x, y)（図の中の点）へ細い線を引く。
        図に重ねてよい部品なので、名前を「注目の吹き出し」「注目の矢印」にして重なり検査から外す。1枚に1〜2個まで。"""
        w = self._text_w(text, size) + 0.2
        h = len(split_lines(parse_markup(text))) * line_height_in(size) + 0.22
        b = self.rect(at[0], at[1], w, h, fill=C.PALE, text=text, size=size, color=C.TEXT, align="l", name="注目の吹き出し")
        ex = b.x if target[0] < b.x else b.right
        self.pointer(ex, b.cy, target[0], target[1], color=C.BAND, width=1.5)
        return b
