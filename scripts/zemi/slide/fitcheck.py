"""組む時点の検査（Deck.save が枚ごとに呼ぶ）：本文の場所に入るか。小さな超えは塊の間を詰めて直す。"""
from __future__ import annotations

from pptx.oxml.ns import qn
from pptx.util import Inches

from ..dims import BODY_PT, BOX_TOP, SLIDE_W
from ..fit import INSET_X, INSET_Y, _rule, line_extent_pt, line_height_in


class FitCheckMixin:
    # -- 組む時点の検査（Deck.save が枚ごとに呼ぶ）：本文の場所に入るか。小さな超え（SQUEEZE_MAX まで）は、塊の間を詰めて直す
    SQUEEZE_MAX = 0.3      # in。これまでの超えは、塊・部品の間を詰めて直す（見た目を大きく変えないように、これより大きい超えは知らせるだけ）
    GAP_MIN = 0.15         # 詰めたあとの文の塊どうしの間（in）
    PART_HINTS = (         # 下にはみ出した図形の名前 → (部品, 直し方)。箱の決まり（箱が小さい）を破らない直し方を先に書く
        ("比較の", "比較", "上の塊を1つ減らすか、比較の各列の字を短く（各列は{cmp}行以上のまま：{cmp}行より削ると描画の検査の「箱が小さい」）"),
        ("カード", "カード", "上の文を1つ減らすか、カードの説明を短く（カードの数と大きさはそのまま：小さくすると「箱が小さい」）"),
        ("表の", "表", "表の行を減らすか、セルの言葉を短く（字は {tab:g}pt まで小さくしてある）"),
        ("判定の", "判定の流れ図", "問いを1つ減らすか、上の文を減らす"),
        ("前後_", "前後", "上の文を減らすか、前後の行を短く"),
        ("ツリー", "ツリー", "上の文を減らすか、小分類を減らす"),
        ("まとめの", "まとめ", "持ち帰ることを1つ減らすか、短く"),
    )

    def _body(self):
        from ..deck import Deck   # deck が slide を import するので、使う所で
        """本文の図形：[(要素, Box, 種類, 名前)]。上の見出しの領域・結論の置き場・図に重ねる注目の印は除く。"""
        top = self.deck.area["top"] - 0.3
        out = []
        for el, b, kind in self._shape_box.values():
            nm = el.find(".//" + qn("p:cNvPr")).get("name", "")
            if (b.y < top or nm in Deck.HEADER_NAMES or nm == "青帯" or nm.startswith("注目の") or kind == "ring"
                    or (nm == "結論の囲み" and b.y >= BOX_TOP - 0.1)):
                continue
            out.append((el, b, kind, nm))
        return out

    @staticmethod
    def _vis_bottom(b, kind):
        return b.bottom - INSET_Y if kind == "text" else b.bottom   # 文字の枠は、文字の範囲（描画の検査が測る所）

    def _squeeze(self, need: float, items) -> bool:
        """縦に並ぶ塊（縦に重なる図形のまとまり）の間を詰めて、下端を need（in）上げる。入れば True（図形を動かす）。
        間は文どうし GAP_MIN、下が図・表・箱なら描画の検査の「本文の直下の図・表との間隔」（0.3 in）まで。"""
        items = sorted(items, key=lambda it: it[1].y)
        groups = []
        for it in items:
            if groups and it[1].y < max(self._vis_bottom(g[1], g[2]) for g in groups[-1]) - 0.01:
                groups[-1].append(it)
            else:
                groups.append([it])
        if len(groups) < 2:
            return False
        below_min = _rule("FIG_GAP_BELOW_MIN") / 72.0
        red = []
        for a_, b_ in zip(groups, groups[1:]):
            gap = min(it[1].y for it in b_) - max(self._vis_bottom(it[1], it[2]) for it in a_)
            boxy = any(k in ("image", "shape") for _, _, k, _ in b_)
            red.append(max(0.0, gap - (below_min if boxy else self.GAP_MIN)))
        if sum(red) + 1e-6 < need:
            return False
        shapes = {id(s._element): s for s in self.slide.shapes}
        shift = 0.0
        for k, g in enumerate(groups[1:]):
            shift += need * red[k] / sum(red)
            for el, b, _, _ in g:
                b.y -= shift
                sh = shapes.get(id(el))
                if sh is not None:
                    sh.top = Inches(b.y)
        return True

    def _fit_check(self, squeeze: bool = True) -> list:
        """[(枚, 文)]：本文の場所の下端・右端と、図との間隔。小さな下の超えは詰めて直す（直せたものは出さない）。"""
        if not hasattr(self, "section"):
            return []
        n, out = self._no(), []
        full = self._body()
        if not full:
            return out
        lim = self._bottom_limit()
        body = [it for it in full if it[2] != "line"] or full   # 線（比較の区切り線など）は部品の文字に合わせて動くので、部品の名前で言う
        low = max(body, key=lambda it: self._vis_bottom(it[1], it[2]))
        over = self._vis_bottom(low[1], low[2]) - lim
        if over > 0.005 and squeeze and over <= self.SQUEEZE_MAX:
            moved = self._squeeze(over, full)
            if not moved:   # 右に図が縦いっぱいにある枚：左の列だけを詰める
                figs = [it for it in body if it[2] == "image" and it[1].x > self.deck.area["x"] + 1.0]
                if figs:
                    fx = min(it[1].x for it in figs)
                    left = [it for it in full if it[1].right <= fx + 0.05]
                    if low in left:
                        moved = self._squeeze(over, left)
            if moved:
                low = max(body, key=lambda it: self._vis_bottom(it[1], it[2]))
                over = self._vis_bottom(low[1], low[2]) - lim
        if over > 0.005:
            part, hint = "文", None
            for pre, nm, h in self.PART_HINTS:
                if low[3].startswith(pre):
                    part, hint = nm, h.format(cmp=_rule("COMPARE_MIN_LINES"), tab=_rule("TABLE_FONT_MIN"))
                    break
            if hint is None and low[2] == "image":
                part, hint = "図", "図を低く描き直す（描いた大きさのまま置くので、fig() の高さを本文の場所に合わせる）か、図の上の文を減らす"
            if hint is None:
                t_ = next((t for t in self._texts if t["box"] is low[1]), None)
                sz = t_["size"] if t_ else BODY_PT
                cut = max(1, -(-over // line_height_in(sz)))
                hint = f"要点を1つ減らすか短く（あと {int(cut)} 行ほど減らす）"
            out.append((n, f"{part}の下端 {self._vis_bottom(low[1], low[2]):.2f} in、限り {lim:.2f} in（{over:.2f} in 超え"
                           + ("。小さな超えは間を詰めて直すが、それでも入らない" if over <= self.SQUEEZE_MAX else "") + f"）→ {hint}"))
        # 右の限り（本文の場所の右）・図との間隔
        a = self.deck.area
        rlim = max(a["right"], SLIDE_W - _rule("PAGE_MARGIN") / 72.0) + _rule("RIGHT_TOL") / 72.0
        ext = {}
        for t_ in self._texts:
            if t_["lines"]:
                ext[id(t_["box"])] = t_["box"].x + INSET_X + max(line_extent_pt(l, t_["size"], t_["bold"]) for l in t_["lines"]) / 72.0
        wide = [(it, ext.get(id(it[1]), it[1].right)) for it in body if it[2] != "line"]
        wide = [(it, r) for it, r in wide if r > rlim + 0.01]
        if wide:
            it, r = max(wide, key=lambda x: x[1])
            out.append((n, f"{it[3] or '図形'}の右端 {r:.2f} in、限り {rlim:.2f} in（{r - rlim:.2f} in 超え）→ 幅を狭く（図は fig_x から描いた幅のまま。"
                           "箱・表は幅を減らす）"))
        gap_min = _rule("FIG_GAP_MIN") / 72.0
        figs = [it for it in body if it[2] == "image"]
        for t_ in self._texts:   # 本文が図に重なる（図の左端の近くから始まる文は、折り返しでは直らない）
            b = t_["box"]
            if not t_["fit"] or id(b) not in ext:
                continue
            for el, f, kind, nm in figs:
                ox = min(ext[id(b)], f.right) - max(b.x + INSET_X, f.x)
                oy = min(b.bottom - INSET_Y, f.bottom) - max(b.y + INSET_Y, f.y)
                if ox > 0.03 and oy > 0.03 and f.x > b.x:
                    out.append((n, f"文「{''.join(r.text for r in t_['lines'][0])[:12]}」が{nm or '図'}に重なる（文の右端 {ext[id(b)]:.2f} in、"
                                   f"図の左端 {f.x:.2f} in）→ 文を図の左に収める（展開の左右を短く・図を小さく描き直す）か、図を下に置く型（figure_below）に"))
                    break
            else:
                continue
            break
        for t_ in self._texts:
            b = t_["box"]
            if not t_["fit"] or id(b) not in ext:
                continue
            for el, f, kind, nm in body:
                if kind in ("image", "shape") and f.x - b.x >= 1.0 and f.y < b.bottom - INSET_Y and b.y + INSET_Y < f.bottom:
                    g = f.x - ext[id(b)]
                    if g < gap_min - 0.005 and not (kind == "image" and g < 0):   # 図に重なるものは上で出した
                        cpl = int((f.x - gap_min - b.x - INSET_X) * 72 / t_["size"])
                        head = f"文「{''.join(r.text for r in t_['lines'][0])[:12]}」と{nm or '図'}の間 {g:.2f} in < {gap_min:.1f} in"
                        out.append((n, head + (f" → 文の行を短く（ここは1行 {cpl}字まで）" if cpl >= 6 else
                                               f"（文の左端 {b.x:.2f} in、図の左端 {f.x:.2f} in）→ 文を図の左に収める"
                                               "（展開の左右を短く・図を小さく描き直す）か、図を下に置く型（figure_below）に")))
                        break
        return out
