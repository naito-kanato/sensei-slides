"""本文の形の部品（references/structures.md）：前提⇒帰結・ラベル＋説明・展開・問いと答え・場合分け・手順・まとめの枚。"""
from __future__ import annotations

import re

from PIL import Image
from pptx.util import Emu

from ..dims import BODY_PT, Box, C, SLIDE_W
from ..fit import INSET_X, INSET_Y, _LB, line_height_in, text_width_pt, wrap_fit, wrap_to
from ..markup import parse_markup, split_lines


class FormsMixin:
    RECAP_KINDS = ("問い→答え", "前と後", "筋", "次の一歩", "選び方")

    def recap(self, opening: str | None = None, answer: str = "", points=(), kind: str = "問い→答え", pairs=None,
              steps=None, actions=None, labels=None, size: float = 22, big: float = 26, panel: bool = False) -> Box:
        """まとめの枚（役割「まとめ」）。kind で5つの形（references/story.md 3節。話の型から既定が決まる）：
          問い→答え：左「最初の問い」（灰の箱）→ 右「答え」（薄い主色の箱）、下に持ち帰ること（余白をあけて、白い地の文字）
          前と後　　：pairs=[(聞く前の見方, 今わかったこと), …]（2〜3組）。左の列は灰、右の列は薄い主色の地1つずつ。行は白い線で区切る
          筋　　　　：steps=[状況, しかし, だから, 答え]（3〜4個）を1段ずつ小さな箱（灰、答えだけ薄い主色）にして細い矢印でつなぐ。答えは赤の太字。
                    panel=True で流れ全体を1つの地にまとめる。下に持ち帰ること
          次の一歩　：上に答え（薄い主色の箱）、下に actions=[明日からやること, …]（余白をあけて文字、□の印）
          選び方　　：pairs=[(こんなとき, 選ぶもの), …]（2〜3組）。前と後と同じ並べ方
        決まり：箱（地）は1枚に2つまで。同じ段の中は作りをそろえる（左右とも箱か、全部文字）。箱の外の文字は、箱の中の文字と左端・高さをそろえる。
        どの形も、新しい事実は入れない（前の枚の言い直しだけ）。要の語は {r:…} で赤に。1行は日本語12〜14字・英語25字ほどまでに \n を入れる。"""
        if kind not in self.RECAP_KINDS:
            raise ValueError(f"まとめの形は {'・'.join(self.RECAP_KINDS)} から（今は {kind}）")
        ja = self.deck.lang == "日本語"
        a = self.deck.area
        x0, x1 = self.deck.wide
        W = x1 - x0
        y = max(self.cur_y, a["top"])
        lh = line_height_in
        n0 = len(self.slide.shapes)
        PAD = 0.12          # 箱の中の文字の余白（rect の margin）。箱の外の文字も、これに合わせて置く
        DX = PAD - INSET_X  # 文字の箱（text）の余白との差

        def nlines(t):
            return len(split_lines(parse_markup(t)))

        def label(x, yy, t, sz=size):
            return self.text(x + DX, yy, "{b:" + t + "}", size=sz, color=C.BAND, name="まとめの見出し")

        def words(x, yy, t, sz, name):
            return self.text(x + DX, yy, t, size=sz, name=name)

        def take_home(yy, items, head=None, mark="・"):
            items = [p for p in list(items)[:3] if p]
            if not items:
                return yy
            head = head or ("持ち帰ること" if ja else "Take home")   # 線も箱も無い、白い地の文字の塊（区切りは余白）
            hb = label(x0, yy + 0.15, head)
            b = words(x0, hb.bottom + 0.02, "\n".join(mark + wrap_fit(p, W - 1.0, size) for p in items), size, "まとめの要点")
            return b.bottom

        def two_boxes(lt, rt, sz, names):
            gap = 0.9
            bw = (W - gap) / 2
            bh = max(1.8, max(nlines(lt), nlines(rt)) * lh(sz) + 0.55)
            for k, (t, fill) in enumerate(((lt, C.LIGHT), (rt, C.PALE))):
                self.rect(x0 + k * (bw + gap), y, bw, bh, fill=fill, text=t, size=sz, color=C.TEXT, align="l", anchor="t", name=names[k])
            self.thin_arrow(x0 + bw + 0.12, y + bh / 2, x0 + bw + gap - 0.12, y + bh / 2)
            return y + bh

        def paired(rows, la, lb):
            gap = 0.9
            bw = (W - gap) / 2
            rx = x0 + bw + gap
            label(x0, y, la)
            label(rx, y, lb)
            top = y + lh(size) + 0.35   # 見出しと地の間（0.25 だと描画の検査の「縦の間隔が狭い」0.30 in を割った）
            cells, yy = [], top
            for left, right in list(rows)[:3]:
                lt, rt = wrap_fit(left, bw - 0.4, size), wrap_fit(right, bw - 0.4, size)
                h = max(1.0, max(nlines(lt), nlines(rt)) * lh(size) + 0.45)
                cells.append((yy, h, lt, rt))
                yy += h
            self.rect(x0, top, bw, yy - top, fill=C.LIGHT, name="まとめの地")   # 左右とも1つの地（作りをそろえる。箱は2つ）
            self.rect(rx, top, bw, yy - top, fill=C.PALE, name="まとめの地")
            for k, (cy, h, lt, rt) in enumerate(cells):
                if k:
                    for xx in (x0, rx):
                        self.line(xx + 0.15, cy, xx + bw - 0.15, cy, color="FFFFFF", width=1.5)
                mid = cy + h / 2
                words(x0 + 0.13, mid - nlines(lt) * lh(size) / 2 - INSET_Y, lt, size, "まとめの前")
                words(rx + 0.13, mid - nlines(rt) * lh(size) / 2 - INSET_Y, rt, size, "まとめの後")
                self.thin_arrow(x0 + bw + 0.12, mid, rx - 0.12, mid)
            return yy

        if kind == "問い→答え":
            la, lb = labels or (("最初の問い", "答え") if ja else ("We asked", "Answer"))
            bw = (W - 0.9) / 2
            inner = bw - 2 * PAD + 2 * INSET_X - 0.15   # 箱の中の文字の幅（rect の余白 PAD）に少しゆとり。wrap_fit は INSET_X を引いて比べる
            bottom = two_boxes("{ab:" + la + "}\n" + wrap_fit(opening or "", inner, big, reflow=True),
                               "{ab:" + lb + "}\n" + wrap_fit(answer, inner, big, reflow=True), big, ("まとめの問い", "まとめの答え"))
            if points:
                bottom = take_home(bottom + 0.55, points)
        elif kind in ("前と後", "選び方"):
            if not pairs:
                raise ValueError(f"まとめ（{kind}）は pairs=[(左, 右), …] を2〜3組")
            la, lb = labels or ({"前と後": ("聞く前", "今わかったこと"), "選び方": ("こんなとき", "選ぶもの")}[kind] if ja else
                                {"前と後": ("Before", "Now we know"), "選び方": ("When", "Choose")}[kind])
            bottom = paired(pairs, la, lb)
            if points:
                bottom = take_home(bottom + 0.55, points)
        elif kind == "筋":
            st = list(steps or [])[:4]
            if len(st) < 3:
                raise ValueError("まとめ（筋）は steps に3〜4個（状況・しかし・だから・答え）")
            heads = labels or ((("状況", "しかし", "答え") if ja else ("Setting", "But", "Answer")) if len(st) == 3
                               else (("状況", "しかし", "だから", "答え") if ja else ("Setting", "But", "So", "Answer")))
            fs = size
            pad = 0.35                       # 流れ全体を1つの地にまとめる（1つの流れとして見える。箱は1つだけ）
            gap = 0.6 if panel else 0.85   # 箱を分けるときは、箱と箱の間に矢印が入る幅を
            px = pad if panel else 0.15    # 文字の左右の余白（地の内側。箱を分けるときは箱の内側）
            bw = (W - 2 * px - gap * (len(st) - 1)) / len(st)
            texts = ["\n".join(wrap_fit(ln, bw + 0.15, fs) for ln in t.split("\n")) for t in st]   # 行ごとに箱の幅で折る（英語は1行が長く、矢印にかかった）
            last = texts[-1]
            texts[-1] = "{b:" + last + "}" if "{r:" in last else "{r:{b:" + last + "}}"   # 答えは赤の太字
            hh = lh(fs)
            th = max(nlines(t) for t in texts) * lh(fs)
            ph = hh + 0.05 + th + pad + pad * 1.4   # 下の余白を少し広めに（文字の下が詰まって見えた）
            if panel:   # 流れ全体を1つの地に
                self.rect(x0, y, W, ph, fill=C.PALE, name="まとめの地")
            ty = y + pad
            for k, (h, t) in enumerate(zip(heads, texts)):
                xx = x0 + px + k * (bw + gap)
                if not panel:   # 1段ずつ小さな箱（答えだけ薄い主色）。矢印でつながった小さな段は5個まで
                    self.rect(xx - px, y, bw + 2 * px, ph, fill=C.PALE if k == len(texts) - 1 else C.LIGHT, name="まとめの地")
                label(xx, ty, h, fs)
                words(xx, ty + hh + 0.05, t, fs, "まとめの答え" if k == len(texts) - 1 else "まとめの筋")
                if k < len(texts) - 1:
                    ax0 = xx + bw + (px if not panel else -0.1)
                    ax1 = xx + bw + gap - (px if not panel else 0.15)
                    self.thin_arrow(ax0 + 0.05, ty + hh + 0.05 + th / 2, ax1 - 0.05, ty + hh + 0.05 + th / 2)
            bottom = y + ph
            if points:
                bottom = take_home(bottom + 0.55, points)
        else:   # 次の一歩
            t = wrap_fit(answer, W - 0.8, big, reflow=True)
            bh = max(1.4, nlines(t) * lh(big) + 0.55)
            self.rect(x0, y, W, bh, fill=C.PALE, text=t, size=big, color=C.TEXT, align="l", anchor="m", name="まとめの答え")
            bottom = take_home(y + bh + 0.55, actions or points, head=(labels[0] if labels else ("明日からやること" if ja else "Next steps")),
                               mark="□ " if ja else "☐ ")
        # まとめの塊を、本文の場所の上下の真ん中へ（上寄せの構造で、下が大きく空いた）
        dy = (self.deck.content_bottom - bottom - (y - a["top"])) / 2
        if dy > 0.15:
            for sh in list(self.slide.shapes)[n0:]:
                sh.top = sh.top + Emu(int(dy * 914400))
            y, bottom = y + dy, bottom + dy
        self.cur_x, self.cur_y = x0, bottom + 0.35
        return Box(x0, y, W, bottom - y)

    def block(self, head: str | None, lines=(), then: str | None = None, x: float | None = None, y: float | None = None,
              size: float = BODY_PT, indent: float = 0.35, gap: float = 0.35, name: str | None = None) -> Box:
        """ラベル＋説明の塊：小見出し（下線）の下に、説明を字下げして1〜3行。then で最後に「⇒ 赤字の帰結」。
        head=None なら字下げせずに説明だけ（= s.lead）。"""
        x, y = self._xy(x, y)
        self._forms(lines, "塊" + (f"「{head}」" if head else ""))
        parts, yy = [], y
        dx = indent if head else 0.0
        if head:
            b = self.text(x, yy, self._label(head), size=size, name=name or "塊の見出し")
            parts.append(b); yy = b.bottom
        if lines:
            b = self.text(x + dx, yy, self._lines(lines), size=size, name=name or "塊の本文")
            parts.append(b); yy = b.bottom
        if then:
            b = self.text(x + dx, yy + 0.05, self._then(then), size=size, name=name or "帰結")
            parts.append(b); yy = b.bottom
        box = Box(x, y, max(p.right for p in parts) - x, yy - y)
        self.cur_x, self.cur_y = x, yy + gap
        return box

    THEN_RED_MAX = 22   # 「⇒ 帰結」を丸ごと赤字にするのは、この字数（全角に直して）まで。長い帰結の赤は印 {r:…} の所だけ

    def _then(self, then: str) -> str:
        """「⇒ 帰結」の文字列：短ければ丸ごと赤字、長ければ書き手が {r:…} で印を付けた所だけ赤字（3行が全部赤だと強調が効かない）。
        2行目以降は「⇒」の後ろにそろえる（ぶら下げ字下げ）。"""
        vis = re.sub(r"\{[a-z]+:|\}", "", then)
        if "{" not in then and _LB._width(vis.replace("\n", "")) <= self.THEN_RED_MAX:
            then = "{r:" + then + "}"
        return "⇒ " + re.sub(r"\n[ 　]*", "\n" + self.deck.sp + " ", then)   # 「⇒ 」の幅（全角1＋半角の空白）

    def lead(self, lines, then: str, **kw) -> Box:
        """前提 ⇒ 帰結：2〜3行の説明のあと「⇒ 赤字の一言」（その塊の結論）。"""
        return self.block(None, lines, then=then, **kw)

    def ask(self, question: str, answer: str, x: float | None = None, y: float | None = None,
            size: float = BODY_PT, indent: float = 0.35, gap: float = 0.35) -> Box:
        """問い → 答え：「〜ではないのか？」（ラベルと同じ太字）の下に「⇒ 確かめた結果」。別の説明を1つずつ確かめる検証の筋に。"""
        x, y = self._xy(x, y)
        q = self.text(x, y, self._label(question), size=size, name="問い")
        a = self.text(x + indent, q.bottom + 0.05, "⇒ " + re.sub(r"^\s*[⇒→]+\s*", "", answer), size=size, name="答え")   # 書き手が ⇒ を付けても二重にしない
        self.cur_x, self.cur_y = x, a.bottom + gap
        return Box(x, y, max(q.right, a.right) - x, a.bottom - y)

    def qa_pairs(self, pairs, x: float | None = None, y: float | None = None, size: float = BODY_PT,
                 indent: float = 0.35, gap: float = 0.7) -> Box:
        """想定質問の枚：1枚に質問と回答を2組。pairs = [(番号, 質問, 回答), …]（2組まで。改行は文字列の中の \\n）。
        質問は太字のラベル（「Q1　…」）、回答はその下に字下げして「⇒ …」。2組の間は gap（in）あけて細い線を引く（帯なしの枚は、全体を上下の中ほどに寄せる）。
        答えが前の枚の図につながる組は、4つ目に図を添える：(番号, 質問, 回答, (図のパス, 注記))。図は話す所だけを切り出したもの
        （pdf_pages.py crop・PIL の crop。描き足さない）。質問と回答は左の列に、図はその組の高さから右に置き、注記の頭に番号が付く
        （「Q1: Slide 9, Fig. 1 …」。どの質問の図か・何枚目の図かが分かる）。図の無い組は文字だけ。
        戻るとよい枚はスライドに書かず、原稿に書く（図を添えた組は、注記に枚の番号を書く）。"""
        x, y = self._xy(x, y)
        pairs = list(pairs)[:2]
        sep = "：" if self.deck.lang == "日本語" else ": "
        top, bottom, rows = y, y, []
        for j, pr in enumerate(pairs):
            k, q, a = pr[:3]
            yy = top if j == 0 else bottom + gap
            qb = self.text(x, yy, self._label(f"{k}{self.deck.sp}{q}"), size=size, name="想定質問")
            head, *rest = a.split("\n")
            head = re.sub(r"^\s*[⇒→]+\s*", "", head)
            ab = self.text(x + indent, qb.bottom + 0.05, "⇒ " + head + "".join("\n" + self.deck.sp + " " + t for t in rest),
                           size=size, name="回答")   # 2行目からは矢印の後ろにそろえる
            rows.append((k, yy, max(qb.right, ab.right), pr[3] if len(pr) > 3 else None))
            bottom = ab.bottom
        figs = [r for r in rows if r[3]]
        a_ = self.deck.area
        fx = max(r[2] for r in rows) + 0.5 if figs else None   # 図の左端：一番長い文の右から 0.5 in（本文との間隔 0.4 in 以上）
        line_r = (fx - 0.3) if figs else SLIDE_W - x
        if len(rows) > 1:
            self.line(x, rows[1][1] - gap / 2, line_r, rows[1][1] - gap / 2, color="BFBFBF", width=0.75)
        low = 0.0   # 前の図の下端（2つの組の両方に図があれば、2つ目は1つ目の下から）
        for k, yy, _, fig in figs:
            path, cap = fig if isinstance(fig, tuple) else (fig, None)
            fw = a_["right"] - fx
            with Image.open(path) as im:
                ratio = im.height / im.width
            fy = max(yy + 0.05, low + 0.2)
            room = self.deck.content_bottom - fy - (0.4 if cap else 0)
            if fw * ratio > room:            # 縦に入らなければ高さに合わせる（文字が小さくなるので WARN が出る）
                fw = room / ratio
            b = self.image(path, fx, fy, w=fw, name="想定質問の図")
            c = self.caption(b, f"{k}{sep}{cap}" if cap else k)
            low = max(low, c.bottom)
        self.cur_x, self.cur_y = x, bottom + 0.35
        return Box(x, top, SLIDE_W - 2 * x, max(bottom, low) - top)

    def develop(self, left, right, x: float | None = None, y: float | None = None, size: float = BODY_PT,
                gap: float = 0.35, arrow_w: float = 0.6, after: float = 0.35) -> Box:
        """横の矢印で展開：左に条件・前の状態、右に結果・次の状態。left/right は文字列か (ラベル, [行])。
        右を赤字にするなら "{r:…}" で。左右の塊の高さの中ほどに矢印を置く。"""
        x, y = self._xy(x, y)

        def put(item, xx, nm):
            if isinstance(item, tuple):
                return self.block(item[0], item[1], x=xx, y=y, size=size, name=nm, gap=0)
            return self.text(xx, y, self._lines(item), size=size, name=nm)

        L = put(left, x, "展開の左")
        ax = L.right + gap
        R = put(right, ax + arrow_w + gap, "展開の右")
        bottom = max(L.bottom, R.bottom)
        self._flow_arrow(ax, (y + bottom) / 2 - 0.27, arrow_w, 0.55, "right")
        self.cur_x, self.cur_y = x, bottom + after
        return Box(x, y, R.right - x, bottom - y)

    def conclude_box(self, text: str, x: float | None = None, y: float | None = None, w: float | None = None,
                     cx: float | None = None, size: float = 22, name: str = "結論の囲み", outline: bool = False) -> Box:
        """結論の囲み：淡い橙（C.CONCLUDE）の塗りだけの箱に1〜2行。帯の無い骨格では、下の帯の代わりにスライドの結論を入れる。
        outline=True なら塗らずに細い濃い色（C.BAND）の線だけ（本文の中の結論。s.lead_down が使う）。
        塗りの囲みはスライドの結論の置き場（下の囲み）だけにして、本文の囲みと見分けられるようにする。"""
        lines = split_lines(parse_markup(text))
        w = w or (max(text_width_pt(l, size) for l in lines) / 72.0 + 0.7)
        h = len(lines) * line_height_in(size) + 0.3
        x, y = self._xy(x, y)
        if cx is not None:
            x = cx - w / 2
        if outline:
            b = self.rect(x, y, w, h, fill=None, line=C.BAND, text=text, size=size, color=C.TEXT, bold=True, name=name)
        else:
            b = self.rect(x, y, w, h, fill=C.CONCLUDE, text=text, size=size, color=C.TEXT, bold=True, name=name)
        self.cur_y = b.bottom + 0.35
        return b

    def lead_down(self, premise, conclusion: str, boxed: bool = True, x: float | None = None, y: float | None = None,
                  w: float | None = None, size: float = BODY_PT, gap: float = 0.2) -> Box:
        """縦の矢印で結論へ：前提の段（中央ぞろえ）↓ 結論（線だけの囲み。boxed=False なら赤字）。
        囲みは塗らない（塗りの囲みは結論の囲みの構造でスライドの結論の置き場なので、それと見分けるため）。
        学会発表の導入（背景 → 目的）やまとめに。w は中央ぞろえにする幅（既定は x からスライドの右の余白まで）。"""
        x, y = self._xy(x, y)
        w = w or (self.deck.x1 - x)
        cx = x + w / 2
        pt = self._lines(premise)
        tw = self._text_w(pt, size)
        p = self.text(cx - tw / 2, y, pt, size=size, align="c", w=tw, name="縦の前提")
        a = self._flow_arrow(cx - 0.3, p.bottom + gap, 0.6, 0.45, "down")
        if boxed:
            c = self.conclude_box(wrap_to(conclusion, w - 0.7, size + 2), y=a.bottom + gap, cx=cx, size=size + 2,
                                  outline=True)   # 幅 w に入るように。線だけ（下の結論の囲みと見分ける）
        else:
            ct = "{r:" + conclusion + "}"
            cw = self._text_w(ct, size + 2)
            c = self.text(cx - cw / 2, a.bottom + gap, ct, size=size + 2, align="c", w=cw, bold=True, name="縦の結論")
        self.cur_x, self.cur_y = x, c.bottom + 0.35
        return Box(x, y, w, c.bottom - y)

    def cases(self, items: list, x: float | None = None, y: float | None = None, w: float | None = None,
              size: float = BODY_PT, boxed: bool = True) -> Box:
        """条件の場合分け：items = [("T > T_λ", "純粋液体の ^{4}He と同様"), ...]。条件は太字、説明は字下げ。
        boxed=True で全体を薄い灰の囲みに（灰色の角丸箱。過去の輪読のデッキの形）。"""
        x, y = self._xy(x, y)
        self._forms([c for c, _ in items], "場合分けの条件")
        rows = []
        for k, (cond, desc) in enumerate(items):
            if k:
                rows.append("")
            rows.append("{b:" + cond + "}")
            rows += [self.deck.sp + l for l in self._lines(desc).split("\n")]
        text = "\n".join(rows)
        w = w or (self._text_w(text, size) + 0.4)
        h = len(rows) * line_height_in(size) + 0.35
        if boxed:
            b = self.rect(x, y, w, h, fill=C.LIGHT, text=text, size=size, color=C.TEXT, align="l", anchor="t", name="場合分け")
        else:
            b = self.text(x, y, text, size=size, name="場合分け")
        self.cur_x, self.cur_y = x, b.bottom + 0.35
        return b

    def numbered(self, items: list, x: float | None = None, y: float | None = None, size: float = BODY_PT,
                 gap: float = 0.35) -> Box:
        """番号の手順：1. 2. 3.（項目の2行目は字下げ）。解析・試料作成・測定の手順に。"""
        x, y = self._xy(x, y)
        self._forms(items, "手順", steps=True)
        rows = []
        for k, it in enumerate(items, 1):
            first, *rest = self._lines(it).split("\n")
            rows.append(f"{k}. {first}")
            rows += [self.deck.sp + " " + r for r in rest]
        b = self.text(x, y, "\n".join(rows), size=size, name="手順")
        self.cur_x, self.cur_y = x, b.bottom + gap
        return b
