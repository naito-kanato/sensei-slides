"""図の置き方の部品（下・右・主役・全面）と、図の字の大きさの見積もり。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx.util import Inches

from ..dims import Box, SLIDE_W
from ..fit import INSET_X, _cont_indent, _rule, line_extent_pt, wrap_runs


BESIDE_MAX_W = 5.5   # 右に置く資料の図を、字が読める大きさまで広げる上限（in）。figdraft.BESIDE_W と同じ。これより広くは図が主役の型で


def need_width_hint(w: float, pt: float, lim: float) -> str:
    """置いた幅 w で字が pt のとき、lim にするのに要る幅と、それが入る型（KZ の講座で、要る幅が分からず dpi を変えて4回組み直した）。"""
    need = w * lim / pt
    head = f"{lim:g}pt にするには幅 約 {need:.1f} in 以上（今 {w:.1f} in）"
    if need <= BESIDE_MAX_W + 0.05:
        return head + f"。右に置くなら s.figure_beside(…, w={need:.1f})"
    if need <= 8.0:
        return head + f"。右の列には入らないので、図が主役の型 s.figure_main(…, w={need:.1f})（補足は右の細い列に）"
    return head + "。1枚に入らないので、話すパネル・部分だけを切り出し直すか、その部分を figkit で描き直す（元の図の出典は残す）"


def source_font(path, w: float):
    """字の大きさの記録が無い画像（資料の図の切り出し・写真）を幅 w で置いたときの字の大きさ（pt）。記録のある図（figkit）・測れないときは None。"""
    try:
        with Image.open(path) as im:
            meta = {**getattr(im, "text", {}), **{k: v for k, v in im.info.items() if isinstance(v, str)}}
            px, py = im.size
        if meta.get("MinFontPt") or meta.get("RasterFontPt"):
            return None
        from check_layout import glyph_pt
        return glyph_pt(Path(path).read_bytes(), w * py / px)
    except Exception:   # noqa: BLE001
        return None


def readable_width(path, w: float, cap: float) -> float:
    """資料の図を、字が描画の検査の下限（12pt）に届く幅まで広げる（cap まで。もともと届いていれば w のまま）。"""
    pt = source_font(path, w)
    lim = _rule("RASTER_FONT_MIN")
    if not pt or pt >= lim:
        return w
    return max(w, min(w * lim / pt * 1.03, cap))   # 測りの丸めで 12pt をわずかに切らないよう 3% 足す


class FiguresMixin:
    # -- スライドの型（references/figures.md「スライドの型」）。「左に文・右に図」だけが続かないように、内容で選ぶ
    def figure_below(self, path, gap: float = 0.35, caption: str | None = None, name: str = "下の図") -> Box:
        """上に文・下に横長の図の型（横長のグラフ・時系列・2枚並べた図）。本文のカーソルの下に、図を中央に置く（描いた幅のまま）。"""
        with Image.open(path) as im:
            pw, ph_ = im.size
            dpi = (im.info.get("dpi") or (0, 0))[0]
        w = pw / dpi if dpi and dpi >= 99 else 8.0
        wx0, wx1 = self.deck.wide
        # 柱のある構造では、本文は柱の中にあるので、図は右の白い所の上（本文の上端）から置く。カーソルの下に置くと、
        # 柱の文の下まで図が下がって右の上が空き、幅 8 in の図は柱にかかっていた（check_layout の構造の検査で見つけた）
        col = "text_right" in self.deck.area and self.cur_x < self.deck.area["text_right"]
        top = self.deck.area["top"] if col else self.cur_y + gap
        w = min(w, wx1 - wx0)                          # 横いっぱいの範囲（deck.wide）に収める
        h = w * ph_ / pw
        room = self.deck.content_bottom - top - (0.35 if caption else 0)
        if h > room:                                   # 入らなければ高さに合わせて縮める（文字が小さくなるので WARN が出る）
            w, h = w * room / h, room
        b = self.image(path, (wx0 + wx1 - w) / 2, top, w=w, h=h, name=name)
        if caption:
            self.caption(b, caption)
        if not col:
            self.cur_y = b.bottom
        return b

    def figure_main(self, path, caption: str | None = None, w: float | None = None, gap: float = 0.5,
                    name: str = "左の図") -> Box:
        """図が主役の型：左に図を大きく、右の細い列（幅 4 in 前後）に補足の文。図そのものを読ませたい枚に
        （結果のグラフ・装置の写真・構造の図）。呼んだあと、s.block・s.lead・s.ask などは右の列に置かれる。
        右の列は1行が短い（20pt で全角13字・英語で28字前後）。補足は図の説明として2〜3塊・6〜8行（日本語で60〜100字、英語で35〜50語）：
        何の図か（軸・何と何）、どこを見るか、そこから言えること（赤字1か所）。短すぎると図の読み方が伝わらない。言うことの残りは原稿へ。
        w を省けば、図の描いた幅（8 in まで）。右の列が 4.2 in より狭くなるなら縮める。
        柱のある構造（本文が左の柱）では、図を右の白い所いっぱいに置き、文は柱のまま。"""
        with Image.open(path) as im:
            pw, ph_ = im.size
            dpi = (im.info.get("dpi") or (0, 0))[0]
        a = self.deck.area
        top = a["top"]
        if "text_right" in a:                       # 柱のある構造：図は右の白い所に、文は柱に
            fx = a["fig_x"]
            fw = a["right"] - fx
        else:
            fx = a["x"]
            fw = w or (pw / dpi if dpi and dpi >= 99 else 7.6)
            fw = min(fw, 8.0, a["right"] - fx - gap - 4.2)
            if w is None:   # 資料の図は、字が 12pt に届く幅まで広げる（右の列 4.2 in を残す幅まで）
                fw = readable_width(path, fw, min(8.0, a["right"] - fx - gap - 4.2))
        room = self.deck.content_bottom - top - (0.4 if caption else 0)
        fh = fw * ph_ / pw
        if fh > room:                                # 縦に入らなければ高さに合わせる
            fw, fh = room * pw / ph_, room
        b = self.image(path, fx, top, w=fw, h=fh, name=name)
        if caption:
            self.caption(b, caption, right=False)
        if "text_right" not in a:
            self.cur_x, self.cur_y = b.right + gap, top
        return b

    def figure_beside(self, path, y: float | None = None, caption: str | None = None, gap: float = 0.75,
                      name: str = "右の図", w: float | None = None) -> Box:
        """左に文・右に図の型。図は描いた幅のまま、本文の右に置く（本文の右端から gap 以上空け、空きが大きければ
        本文と図の間と図の右を半分ずつに）。柱のある構造では右の白い所（fig_x）から。y を省けば本文の上端。
        資料の図（字の大きさの記録が無い切り出し）は、字が 12pt に届く幅まで自動で広げる（5.5 in まで）。w を渡せばその幅。"""
        with Image.open(path) as im:
            pw, ph_ = im.size
            dpi = (im.info.get("dpi") or (0, 0))[0]
        a = self.deck.area
        right = a["right"]
        fy = a["top"] if y is None else y
        if w is None:
            # 描いた幅（px/dpi）。dpi の記録が無い画像は image() と同じ 4.5 in（前はここだけ 5.0 で、置く所と大きさを別の幅で決めていた）。
            # PNG の dpi は読み戻すと 99.9998 のようにわずかに減るので、境は 99（100 だと dpi=100 で保存した切り出しが記録なし扱いになっていた）
            w = pw / dpi if dpi and dpi >= 99 else 4.5
            room = self.deck.content_bottom - fy - (0.4 if caption else 0)
            w = readable_width(path, w, min(BESIDE_MAX_W, max(w, room * pw / ph_)))
        fh = w * ph_ / pw

        def place_x():
            texts = [b for kind, b in self.boxes if kind in ("text", "eq", "shape", "arrow") and b.y > a["top"] - 0.3]
            tr = max((b.right for b in texts), default=a.get("fig_x", right - w) - gap)
            x = min(tr + max(gap, (right - w - tr) / 2), right - w)
            return max(x, a["fig_x"]) if "text_right" in a else x
        x = place_x()
        # 図の左に入らない文（右端＋図との間隔 0.4 in が図の左端を越える行）は、図の左端までの幅で折り直す
        # （1行が長くて図に重なる・図との間隔が狭い、が1回目の ERROR の2割近くあった）
        if self._reflow_left_of(x, fy, fy + fh):
            x = place_x()
        b = self.image(path, x, fy, w=w, name=name)
        if caption:
            self.caption(b, caption)
        return b

    def _reflow_left_of(self, fx: float, y0: float, y1: float) -> bool:
        """図の左端 fx の左にあり、縦に重なる本文の文字の枠のうち、図との間隔（0.4 in）に入らない行を折り直す。折ったら True。"""
        lim = fx - _rule("FIG_GAP_MIN") / 72.0 - 0.01   # 描画の検査は 0.40 in ちょうどでも小数の切り捨てで ERROR にするので、少し内側に
        done = False
        for t in list(self._texts):
            b = t["box"]
            if not t["fit"] or t["align"] != "l" or fx - b.x < 1.0 or not (b.y < y1 and y0 < b.bottom):
                continue
            width = (lim - b.x - INSET_X) * 72.0
            if width < 6 * t["size"]:   # 6字も入らない所は折らない（細切れになる。図を小さく描き直すほうがよい。組む時点に知らせる）
                continue
            new = []
            for line in t["lines"]:
                if line and line_extent_pt(line, t["size"], t["bold"]) > width:
                    new += wrap_runs(line, width, t["size"], t["bold"], _cont_indent("".join(r.text for r in line), self.deck.sp))
                else:
                    new.append(line)
            if len(new) != len(t["lines"]):
                self._wrapped(t["lines"], new, t["size"], "図の横の文")
                self._retext(t, new)
                done = True
        return done

    def _wrapped(self, before, after, size, name):
        """折り返した行の記録（設計メモの確認 check_memo.py の見積もりが、列に入らない要点として出す）：(枚, 元の行, 1行の字数, 部品)。"""
        n = self._no()
        cpl = max((len("".join(r.text for r in l).strip()) for l in after), default=0)
        for l in before:
            tx = "".join(r.text for r in l).strip()
            if tx and not any("".join(r.text for r in a).strip() == tx for a in after):
                self.deck._wraps.append((n, tx, cpl, name or "本文"))

    def _retext(self, t: dict, lines):
        """置いた文字の枠の行を入れ替え、大きさを合わせる。高くなった分、その下に後から置いた図形を下へずらす（重ならない分だけ）。"""
        sh, b = t["shape"], t["box"]
        old_bottom = b.bottom
        tf = sh.text_frame
        tf.clear()
        self._fill_frame(tf, lines, t["size"], t["color"], t["bold"], t["align"])
        tw, th = self._text_size(lines, t["size"], t["bold"])
        b.w = tw if t["w"] is None else max(t["w"], tw)
        b.h = th
        sh.width, sh.height = Inches(b.w), Inches(b.h)
        t["lines"] = lines
        self._push_below(sh, old_bottom, b.bottom)

    def _push_below(self, sh, old_bottom: float, new_bottom: float):
        """sh より後に置いた、old_bottom より下の図形を、new_bottom に重ならない分だけ下へ。カーソルも。"""
        els = list(self.slide.shapes._spTree.iterchildren())
        k = els.index(sh._element)
        sb = self._shape_box
        after = [e for e in els[k + 1:] if id(e) in sb and sb[id(e)][1].y >= old_bottom - 0.02]
        if not after:
            return
        skip = {id(sh._element)} | {id(x) for x in after}
        others = [bx for key, (_, bx, _k) in sb.items() if key not in skip and bx.y < old_bottom and bx.y > self.deck.area["top"] - 0.3]
        floor = max([old_bottom] + [bx.bottom for bx in others if bx.bottom > old_bottom - 0.02])
        dy = new_bottom - floor
        if dy <= 0.005:
            return
        for e in after:
            bx = sb[id(e)][1]
            bx.y += dy
            e_sh = next(s for s in self.slide.shapes if s._element is e)
            e_sh.top = Inches(bx.y)
        if self.cur_y >= old_bottom - 0.02:
            self.cur_y += dy

    def _body_above(self, x0: float, x1: float) -> float:
        """先に置いた、x0〜x1 に横に重なる本文の図形の下端の一番下（無ければ 0）。上の見出しの領域の図形は数えない。"""
        top = self.deck.area["top"] - 0.3
        return max([0.0] + [b.bottom for kind, b in self.boxes if kind in ("text", "eq", "shape", "arrow", "image")
                            and b.y > top and b.x < x1 and x0 < b.right])

    def full_figure(self, path, caption: str | None = None, top: float | None = None, name: str = "全面の図") -> Box:
        """全面の図の型（図そのものが主張のとき）。見出しの下いっぱいに、図を中央に置く。本文は書かず、言うことはノートに。"""
        top = self.deck.area["top"] - 0.15 if top is None else top
        with Image.open(path) as im:
            pw, ph_ = im.size
        room_h = self.deck.content_bottom - top - (0.35 if caption else 0)
        wx0, wx1 = self.deck.wide
        room_w = min(wx1 - wx0, SLIDE_W - 2 * 0.8)
        w = min(room_w, room_h * pw / ph_)
        h = w * ph_ / pw
        b = self.image(path, (wx0 + wx1 - w) / 2, top, w=w, h=h, name=name)
        if caption:
            self.caption(b, caption)
        return b

    def _fig_font(self, pic, path, w):
        """置いた図の中のいちばん小さい字（figkit.save が画像に書いた MinFontPt × 縮尺）が、描画の検査の下限より小さければ知らせる。"""
        try:
            with Image.open(path) as im:
                meta = {**getattr(im, "text", {}), **{k: v for k, v in im.info.items() if isinstance(v, str)}}
                px, py, dpi = im.size[0], im.size[1], (im.info.get("dpi") or (0, 0))[0]
        except Exception:   # noqa: BLE001
            return
        self._raster_font(pic, path, w, meta, px, py, dpi)
        try:
            mf = float(meta.get("MinFontPt"))
        except Exception:   # noqa: BLE001  記録の無い画像（資料の切り出し・写真）は上で画像から測った
            return
        drawn = px / dpi if dpi and dpi >= 99 else None
        eff = mf * (w / drawn if drawn else 1.0)
        lim = _rule("FIG_FONT_MIN")
        if eff < lim - 0.25:
            self.deck._notes.append((self._no(), f"図の文字が小さい（{pic.name}：いちばん小さい字が置いた大きさで {eff:.1f}pt < {lim:g}pt）"
                                                  " → 置く幅で描き直す（fig() の幅を置く幅に、目盛り・注記は 14pt 以上）"))

    def _raster_font(self, pic, path, w, meta, px, py, dpi):
        """資料の図（切り出しの画像、または figkit の図に貼った切り出し）の文字が、置いた大きさで描画の検査の下限（12pt）より小さければ知らせる。
        figkit の図に貼ったものは save が書いた RasterFontPt × 縮尺、記録の無い画像は画像から測る。"""
        lim = _rule("RASTER_FONT_MIN")
        try:
            if meta.get("RasterFontPt"):
                drawn = px / dpi if dpi and dpi >= 99 else None
                pt = float(meta["RasterFontPt"]) * (w / drawn if drawn else 1.0)
            elif not meta.get("MinFontPt"):
                from check_layout import glyph_pt
                pt = glyph_pt(Path(path).read_bytes(), w * py / px)
            else:
                return
        except Exception:   # noqa: BLE001
            return
        if pt is not None and pt < lim:
            self.deck._notes.append((self._no(), f"資料の図の文字が小さい（{pic.name}：置いた大きさで約 {pt:.0f}pt < {lim:g}pt）"
                                                  " → " + need_width_hint(w, pt, lim)))
