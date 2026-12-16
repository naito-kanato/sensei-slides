"""テンプレートの構造の検査：同梱のテンプレートと形を突き合わせ、本文の場所・飾り・見出しの領域・ページ番号の明暗差を見る。"""
import json
import re
from pathlib import Path

from .settings import MARGIN, MSO_PICTURE, PH_BODY, PH_CENTER_TITLE, PH_SLDNUM, PH_TITLE, PT
from .shapes import HEADER_SHAPES, inter, is_figure, label, rect_of, shape_rect
from .text import fit_hint
from .pptx_checks import visible_rect


# ---- テンプレートの形（構造）に合わせた検査 ------------------------------------------------------------
# テンプレートの寸法は、デッキの pptx のレイアウト・マスターから読む（飾りの図形＝名前に {main} などの役割の付いた図形の位置、
# タイトルの枠、ページ番号の枠、下の帯の枠）。shapes.json はスライドの図形しか持たないので、飾りとの重なりはここで初めて見える。
# 本文の場所（area：本文の左右・上下、図の x、柱の文の右端など）はレイアウトに無いので、テンプレートの .json から読む。
# デッキの pptx にはどのテンプレートから作ったかが残らない（保存の題名で上書きされる）ので、同梱のテンプレート
# （assets/templates/テンプレートN.pptx）のレイアウトと、飾りの名前・位置とタイトルの枠を突き合わせて見つける。
# 配色を変えても（recolor）形と位置は変わらないので当たる。自分で足したテンプレートは --template で渡す。
# どれにも当たらなければ、レイアウトから読める飾り・枠だけで検査する（本文の場所の検査は省き、その旨を出す）。
EMU_PT = 12700.0
TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "assets" / "templates"
EDGE_TOL = 0.1 * PT          # 本文の場所の左・下からの許し（部品の内側の余白・描画の誤差の分）
RIGHT_TOL = 0.03 * PT        # 右の許し（右はページの余白 0.4 in そのもので見るので、描画の誤差の分だけ）
PAGE_MARGIN = 0.4 * PT       # 四辺の余白の目安（make_templates.py の構造はこれに合わせてある）
TOUCH = 2.0                  # 飾り・見出しの領域との重なりを数える下限 (pt)。接しているだけは数えない
NUM_CONTRAST_MIN = 3.0       # ページ番号（12pt の灰色）と下の地の明暗差の下限
NAV_BOTTOM = 0.46 * PT       # 章のナビの行の下端（zemi/deck.py の _draw_nav：y 0.08 + 高さ 0.38 in）
try:
    from zemi import BOX_TOP as _BOX_TOP, MESSAGE_POS as _MESSAGE_POS
except ImportError:   # 単体で写して使うとき
    _BOX_TOP, _MESSAGE_POS = 6.25, (0.6, 0.62)
BOX_TOP_PT = _BOX_TOP * PT


def _emu_rect(sh):
    try:
        l, t, w, h = sh.left, sh.top, sh.width, sh.height
    except Exception:
        return None
    if None in (l, t, w, h):
        return None
    return (l / EMU_PT, t / EMU_PT, (l + w) / EMU_PT, (t + h) / EMU_PT)


def _fill_rgb(sh):
    try:
        if sh.fill.type == 1:   # MSO_FILL.SOLID
            return str(sh.fill.fore_color.rgb)
    except Exception:
        pass
    return None


def _decorations(part):
    """マスター・レイアウトの飾りの図形（プレースホルダ以外）。名前の {role} は外して、役割として持つ。"""
    out = []
    for sh in part.shapes:
        if sh.is_placeholder:
            continue
        r = _emu_rect(sh)
        if r is None:
            continue
        m = re.search(r"\{(\w+)\}", sh.name or "")
        out.append({"name": re.sub(r"\s*\{\w+\}", "", sh.name or "").strip() or "飾り",
                    "role": m.group(1) if m else None, "rect": r, "fill": _fill_rgb(sh)})
    return out


def _srgb(el, path):
    try:
        v = el.xpath(path)
    except Exception:
        return None
    return str(v[0]) if v else None


def layout_geometry(layout, slide_h):
    """レイアウト（と、表示するならマスター）の形：飾り・タイトルの枠・ページ番号の枠と文字色・下の帯の枠・表紙かどうか（pt）。"""
    decos = _decorations(layout)
    if layout._element.get("showMasterSp") != "0":
        decos = _decorations(layout.slide_master) + decos
    g = {"decos": decos, "title": None, "title_size": None, "sldnum": None, "sldnum_color": None, "band": None, "cover": False}
    color_path = "./p:txBody/a:lstStyle/a:lvl1pPr/a:defRPr/a:solidFill/a:srgbClr/@val"
    for ph in layout.placeholders:
        t = int(ph.placeholder_format.type)
        r = _emu_rect(ph)
        if t == PH_TITLE:
            g["title"] = r
        elif t == PH_CENTER_TITLE:
            g["cover"] = True
        elif t == PH_SLDNUM:
            g["sldnum"] = r
            g["sldnum_color"] = _srgb(ph._element, color_path)
        elif t == PH_BODY and r and r[1] * EMU_PT > 0.8 * slide_h:
            g["band"] = r
    if g["sldnum"] and not g["sldnum_color"]:   # レイアウトで色を決めていなければマスターの枠から
        for ph in layout.slide_master.placeholders:
            if int(ph.placeholder_format.type) == PH_SLDNUM:
                g["sldnum_color"] = _srgb(ph._element, color_path)
    sz = _srgb(layout.slide_master._element, "./p:txStyles/p:titleStyle/a:lvl1pPr/a:defRPr/@sz")
    g["title_size"] = int(sz) / 100 if sz and sz.isdigit() else None
    return g


def _signature(g):
    """テンプレートを見分ける指紋：飾りの名前と位置、タイトルの枠（pt に丸める）。色は入れない（配色を変えても当たるように）。"""
    rr = lambda r: tuple(round(v) for v in r) if r else None  # noqa: E731
    return (tuple(sorted((d["name"], rr(d["rect"])) for d in g["decos"])), rr(g["title"]))


_SIGNATURES = {}


def _template_signatures():
    out = []
    for p in sorted(TEMPLATE_DIR.glob("テンプレート*.pptx")):
        if p not in _SIGNATURES:
            try:
                from pptx import Presentation
                prs = Presentation(str(p))
                _SIGNATURES[p] = [_signature(layout_geometry(l, prs.slide_height)) for l in prs.slide_layouts]
            except Exception:
                _SIGNATURES[p] = []
        out.append((p, _SIGNATURES[p]))
    return out


def area_pt(style):
    """テンプレートの .json の本文の場所（in）を pt に。既定の補い方は zemi.body_area と同じ。"""
    try:
        from zemi import body_area
        a = body_area(style)
    except ImportError:
        a = dict(style.get("area", {}))
    out = {}
    for k, v in a.items():
        out[k] = tuple(x * PT for x in v) if isinstance(v, (list, tuple)) else v * PT
    return out


def template_geometry(pptx_path, template=None):
    """デッキの形。{"slides": {番号: レイアウトの形}, "style": テンプレートの .json か None, "name": テンプレートの名前か None,
    "area": 本文の場所 (pt) か None, "content": 本文のレイアウトの形}。pptx が読めなければ None。"""
    try:
        from pptx import Presentation
        prs = Presentation(pptx_path)
    except Exception:
        return None
    geoms, by_layout = {}, {}
    for i, sl in enumerate(prs.slides, 1):
        lay = sl.slide_layout
        key = str(lay.part.partname)
        if key not in by_layout:
            by_layout[key] = layout_geometry(lay, prs.slide_height)
        geoms[i] = by_layout[key]
    content = next((g for g in geoms.values() if g["title"] and not g["cover"]), None)
    style = name = None
    if template:
        side = Path(template).with_suffix(".json")
        name = Path(template).stem
        style = json.loads(side.read_text(encoding="utf-8")) if side.exists() else None
    elif content:
        sig = _signature(content)
        for p, sigs in _template_signatures():
            if sig in sigs and p.with_suffix(".json").exists():
                style, name = json.loads(p.with_suffix(".json").read_text(encoding="utf-8")), p.stem
                break
    return {"slides": geoms, "style": style, "name": name, "content": content,
            "area": area_pt(style) if style is not None else None}


def is_region(d, W, H):
    """中に文を置く大きな地（左の柱）。中に置くのはよく、縁をまたぐのがいけない。"""
    w, h = d["rect"][2] - d["rect"][0], d["rect"][3] - d["rect"][1]
    return "柱" in d["name"] or (h >= 0.9 * H and w >= 0.2 * W)


def deco_kinds(g, area, W, H):
    """飾りを 柱（region）・横の帯（side：全高の細い帯）・上（top：本文の上端より上）・下（bottom）に分ける。"""
    top_lim = area["top"] if area else 0.3 * H
    regions, sides, tops, bottoms = [], [], [], []
    for d in g["decos"]:
        r = d["rect"]
        if is_region(d, W, H):
            regions.append(d)
        elif r[3] - r[1] >= 0.5 * H:
            sides.append(d)
        elif r[3] <= top_lim + TOUCH:
            tops.append(d)
        else:
            bottoms.append(d)
    return regions, sides, tops, bottoms


def frame_of(g, area, W):
    """本文の場所の左右 (pt)。左は本文・見出し・結論の左端の一番左。右は本文の右端・タイトルの枠や横に長い線の右端・
    ページの右の余白 0.4 in（研究発表のデザインの手引き）の一番右。同梱の構造は、図を fig_x から描いた幅のまま置くと
    本文の右端 area.right を少し越え、タイトルの枠・線の右端（12.75〜12.9 in）のあたりで終わる作りなので、右は余白で見る。"""
    left = min([area["x"], area["heading"][0]] + [area[k][0] for k in ("message", "lead", "column") if k in area])
    rights = [area["right"], W - PAGE_MARGIN]
    if g["title"] and g["title"][0] < W / 2:
        rights.append(g["title"][2])
    rights += [d["rect"][2] for d in g["decos"] if d["rect"][2] - d["rect"][0] > W / 2 and d["rect"][2] < W - 1]
    return left, max(rights)


def contrast(c1, c2):
    """2色（"RRGGBB"）の明暗差（WCAG の比）。"""
    def lum(c):
        vals = []
        for k in (0, 2, 4):
            v = int(c[k:k + 2], 16) / 255
            vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]
    a, b = sorted((lum(c1), lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _is_mark_heading(s):
    return s.get("name") == "見出し" and (s.get("text") or "").lstrip().startswith(("●", "■"))


def is_message(s):
    """結論の一文（結論ヘッダー・結論タイトル・副題の「見出し」、柱の「結論の一文」）。●見出しは含めない。"""
    return s.get("name") == "結論の一文" or (s.get("name") == "見出し" and not _is_mark_heading(s))


def template_problems(g, style, area, W, H):
    """テンプレートそのものの寸法の食い違い（どの枚にも出るので、描画の前に分かる）。文字の一覧で返す。"""
    out = []
    if not g or not g["title"]:
        return out
    t = g["title"]
    size = g.get("title_size") or 32
    need = size * 1.2 + 0.1 * PT
    if t[3] - t[1] < need - 1:
        out.append(f"タイトルの枠の高さ {(t[3] - t[1]) / PT:.2f} in が {size:.0f}pt の1行（{need / PT:.2f} in）より低い"
                   " → make_templates.py の title の h を上げるか sz を下げる")
    regions, sides, tops, bottoms = deco_kinds(g, area, W, H)
    for d in regions:
        if t[0] < d["rect"][2] - TOUCH < t[2] - TOUCH:
            out.append(f"タイトルの枠が「{d['name']}」の縁をまたぐ → 枠の幅を柱の中に収める")
    for d in sides:
        w, h = inter(t, d["rect"])
        if w > TOUCH and h > TOUCH:
            out.append(f"タイトルの枠が「{d['name']}」に重なる → 枠の x を飾りの右へ")
    if not area:
        return out
    conc = style.get("conclusion", "band")
    top = area["top"]
    slot = {"header": ("message", 28), "title": ("message", 28), "lead": ("lead", 24)}.get(conc)
    if slot:
        pos = area.get(slot[0]) or tuple(v * PT for v in _MESSAGE_POS)
        mb = pos[1] + slot[1] * 1.2 + 0.1 * PT
        below = [d for d in tops if d["rect"][1] >= pos[1] + slot[1] * 0.6 and d["rect"][2] > pos[0]]
        nxt = min([d["rect"][1] for d in below] + [top])
        if mb > nxt + 1:
            what = f"「{min(below, key=lambda d: d['rect'][1])['name']}」" if below and nxt < top else "本文の上端"
            out.append(f"結論の一文の行（y {pos[1] / PT:.2f} in・{slot[1]}pt）の下端 {mb / PT:.2f} in が{what}（{nxt / PT:.2f} in）を超える"
                       " → area の message／lead の y か top を直す")
        if pos[1] < t[3] - 1:
            out.append(f"タイトルの枠（下端 {t[3] / PT:.2f} in）と結論の一文の行（y {pos[1] / PT:.2f} in）が重なる → 枠を低くするか、行を下げる")
    else:
        hb = area["heading"][1] + 24 * 1.2 + 0.1 * PT
        if hb > top + 1:
            out.append(f"●見出しの行の下端 {hb / PT:.2f} in が本文の上端 {top / PT:.2f} in を超える → area の heading の y か top を直す")
        if conc != "column" and area["heading"][1] < t[3] - 1:
            out.append(f"●見出しの行（y {area['heading'][1] / PT:.2f} in）がタイトルの枠（下端 {t[3] / PT:.2f} in）に重なる → heading の y を下げる")
    if conc == "column" and "column" in area:
        cx, cy, cw = area["column"]
        cb = cy + 2 * 20 * 1.2 + 0.1 * PT + 0.1 * PT   # 柱の結論は2行まで（wrap_to）、その下に差し色の線
        if cb > area["heading"][1] + 1:
            out.append(f"柱の結論（2行）と下の線の下端 {cb / PT:.2f} in が●見出しの行（y {area['heading'][1] / PT:.2f} in）を超える"
                       " → area の heading の y を下げる")
    if g["band"]:
        if area["bottom"] > g["band"][1] - 0.05 * PT:
            out.append(f"本文の下端 {area['bottom'] / PT:.2f} in が下の帯（{g['band'][1] / PT:.2f} in）に近すぎる → area の bottom を上げる")
    elif conc == "box":
        if area["bottom"] > BOX_TOP_PT - 0.1 * PT:
            out.append(f"本文の下端 {area['bottom'] / PT:.2f} in が結論の囲み（{BOX_TOP_PT / PT:.2f} in）に近すぎる")
    elif g["sldnum"] and area["bottom"] > g["sldnum"][1] + 1 and area["right"] > g["sldnum"][0]:
        out.append(f"本文の場所（下端 {area['bottom'] / PT:.2f} in・右端 {area['right'] / PT:.2f} in）がページ番号の枠にかかる → bottom を上げる")
    for d in sides:
        if d["rect"][0] < W / 2 and area["x"] < d["rect"][2] + 0.3 * PT:
            out.append(f"本文の左端 {area['x'] / PT:.2f} in が「{d['name']}」（右端 {d['rect'][2] / PT:.2f} in）に近すぎる → area の x を右へ")
    if area["x"] < PAGE_MARGIN or area["right"] > W - PAGE_MARGIN:
        out.append("本文の場所がページの端から 0.4 in の余白に入る（研究発表のデザインの手引き） → area の x・right を内側へ")
    low = max([d["rect"][3] for d in tops] + [0])
    if low > top - 0.1 * PT:
        out.append(f"上の飾りの下端 {low / PT:.2f} in が本文の上端 {top / PT:.2f} in に近すぎる → area の top を下げる")
    if style.get("nav") and t[1] < NAV_BOTTOM:
        out.append(f"タイトルの枠（上端 {t[1] / PT:.2f} in）が章のナビの行（下端 {NAV_BOTTOM / PT:.2f} in）に重なる")
    return out


def template_checks(items, g, area, conclusion, W, H, band_top, inks=(), right_tol=RIGHT_TOL):
    """1枚を、テンプレートの形（飾り・枠・本文の場所）と突き合わせる。(msgs, 左右の ERROR を出した図形の id) を返す。"""
    msgs, edge = [], set()
    if g is None or any(s["name"] == "区切りの地" for s in items):   # 区切りの枚は全面の地なので見ない
        return msgs, edge
    content = bool(g["title"]) and not g["cover"]
    regions, sides, tops, bottoms = deco_kinds(g, area if content else None, W, H)
    shapes = [s for s in items if s.get("ph") is None]
    header = [s for s in shapes if s["name"] in HEADER_SHAPES]
    body = [s for s in shapes if s["name"] not in HEADER_SHAPES and s["name"] != "青帯"
            and not (s["name"] == "結論の囲み" and conclusion == "box" and s["top"] >= BOX_TOP_PT - 4)]   # 下の結論の囲みは結論の置き場
    frame = frame_of(g, area, W) if content and area else None
    title = next((s for s in items if s.get("ph") == PH_TITLE), None)

    def hit(a, b):
        w, h = inter(a, b)
        # 細い飾り（見出しの下の線は 0.02 in = 1.4pt）は、少しでも縦に重なれば数える（2pt の下限では線にかからなかった）
        thin = min(b[2] - b[0], b[3] - b[1]) < 2 * TOUCH
        return w > TOUCH and (h > 0 if thin else h > TOUCH)

    # 1. 本文の場所（左右・下）
    if frame:
        left, right = frame
        for s in body:
            r = visible_rect(s, inks)
            if r[0] < left - EDGE_TOL:
                msgs.append(("ERROR", f"本文の場所より左にはみ出す（左端 {r[0] / PT:.2f} in < {left / PT:.2f} in）: {label(s)}"
                                      f" → 左端を本文の x（{area['x'] / PT:.2f} in。deck.area['x']）にそろえる"))
                edge.add(id(s))
            if r[2] > right + right_tol:
                msgs.append(("ERROR", f"本文の場所より右にはみ出す（右端 {r[2] / PT:.2f} in > {right / PT:.2f} in）: {label(s)}"
                                      f" → 図は x = fig_x（{area['fig_x'] / PT:.2f} in）から描いた幅のまま置き、入らなければ図の幅を描き直す"
                                      "（右の余白 0.4 in を残す）"))
                edge.add(id(s))
            if area["bottom"] + EDGE_TOL < r[3] <= band_top - 2:   # 帯・ページ番号にかかるものは下の検査が出す
                small = s.get("text") and (s.get("size") or 20) < 17.5
                msgs.append(("ERROR", f"本文の場所の下端を超える（下端 {r[3] / PT:.2f} in > {area['bottom'] / PT:.2f} in"
                                      f"{'。結論の囲みの上' if conclusion == 'box' else ''}）: {label(s)}"
                                      + (" → 図の注記なら、図を縦に縮めて注記の分（0.35 in）を空ける（figure_below・full_figure・pair は caption を渡せば空ける）"
                                         if small else " → 行を削るか図を縮める（本文・図の下端は deck.content_bottom）")))

    # 2. 上の見出しの領域：タイトルの枠・上の飾り（線・帯・縦棒）・結論の一文の行に、本文がかからない
    if content:
        zones = []
        if g["title"] and area:   # 構造の分からないテンプレートでは、短いタイトルの右に図を上詰めで置く使い方（title_right_edge）があるので見ない
            zones.append(("タイトルの枠", g["title"], rect_of(title) if title else None))
        zones += [(f"「{d['name']}」", d["rect"], None) for d in tops]
        for s in header:
            if is_message(s) and conclusion in ("title", "header", "lead"):
                r = rect_of(s)
                zones.append(("結論の一文の行", (r[0], r[1], frame[1] if frame else W - MARGIN, r[3]), r))
        for s in body:
            r = visible_rect(s, inks)
            for zname, z, own in zones:
                if hit(r, z) and not (own and hit(r, own)):   # 文字そのものとの重なりは「重なり」の検査が出す
                    low = max(zz[3] for _, zz, _ in zones if zz[2] > r[0] and zz[0] < r[2])
                    msgs.append(("ERROR", f"上の見出しの領域（{zname}）にかかる: {label(s)}"
                                          f" → 上端を {low / PT:.2f} in より下へ（図を上げるのは deck.header_bottom まで）"))
                    break

    # 3. 飾り（左の細い帯・下の帯の線や地）に重ならない。柱は縁をまたがない
    for s in shapes:
        r = rect_of(s)
        for d in sides + bottoms + (tops if s in header else []):
            if hit(r, d["rect"]) and not (d in bottoms and r[3] > band_top - 2):   # 帯にかかるものは下の検査が出す
                what = ("結論の一文が2行になったか大きすぎる → 1行に収まるよう短くする" if is_message(s)
                        else "飾りの外へ移す（本文の場所は deck.area）")
                msgs.append(("ERROR", f"テンプレートの飾り「{d['name']}」に重なる: {label(s)} → {what}"))
                break
    for d in regions if content else []:   # 表紙は下でまとめて見る
        if d["rect"][0] > 1:       # 左端から始まる柱だけ（右の柱の構造は無い）
            continue
        edge_x = d["rect"][2]
        tr = area["text_right"] if content and area and "text_right" in area else edge_x - 0.3 * PT
        fx = area["fig_x"] if content and area else edge_x + 0.45 * PT
        for s in shapes + [s for s in items if s.get("ph") == PH_BODY]:
            r = rect_of(s)
            if r[2] - r[0] <= 0 or r[0] >= edge_x - TOUCH:
                continue
            textual = (bool(s.get("text")) and not is_figure(s)) or (s["type"] == MSO_PICTURE and not is_figure(s))
            if textual:
                if r[2] > tr + 0.05 * PT and r[0] < fx:
                    msgs.append(("ERROR", f"柱からはみ出す文（右端 {r[2] / PT:.2f} in > 柱の文の右端 {tr / PT:.2f} in）: {label(s)}"
                                          f" → 柱の中は1行14字前後（20pt）までに \\n で折るか、文を右の白い所（x {fx / PT:.2f} in から）に置く"))
                    edge.add(id(s))
            elif is_figure(s) or s["type"] == MSO_PICTURE:
                if r[2] > edge_x + TOUCH:
                    msgs.append(("ERROR", f"図が柱の縁（{edge_x / PT:.2f} in）をまたぐ: {label(s)}"
                                          f" → 図は柱の外、x {fx / PT:.2f} in（fig_x）から置く"))
                    edge.add(id(s))
                else:
                    msgs.append(("WARN", f"図が柱の中にある: {label(s)}"
                                         f" → 柱はタイトル・結論・短い要点の場所。図は右の白い所（x {fx / PT:.2f} in から）に大きく"))
    if not content:   # 表紙：題・著者が柱をまたがない（柱の構造の表紙で、中央に置いた題が柱の縁にかかっていた）
        for d in regions:
            if d["rect"][0] > 1:
                continue
            for s in shapes:
                r = rect_of(s)
                if s.get("text") and r[0] < d["rect"][2] - TOUCH < r[2] - TOUCH:
                    msgs.append(("ERROR", f"表紙の文が「{d['name']}」の縁をまたぐ: {label(s)}"
                                          " → 題は柱の右の白い所の中央に（zemi/deck.py の title_slide は柱を避けて置く）"))

    # 4. 高さ：タイトル・結論の一文がそれぞれの場所に収まり、上の見出しの領域が本文の上端より上で終わる
    if content and title and g["title"] and title.get("text") and title["lines"] <= title["paras"]:   # 折り返しは上の検査が出す
        r, slot = rect_of(title), g["title"]
        if r[3] > slot[3] + TOUCH or r[1] < slot[1] - TOUCH:
            msgs.append(("ERROR", f"タイトルが枠（高さ {(slot[3] - slot[1]) / PT:.2f} in）に収まらない（{title['paras']}段落・"
                                  f"{title.get('size') or 0:.0f}pt）: {label(title)} → タイトルを1行に短くする（詳しい内容は結論・見出しへ）"))
    if content:
        for s in header:
            if not is_message(s) or not s.get("text"):
                continue
            r = rect_of(s)
            size = s.get("size") or 28
            if conclusion in ("title", "header", "lead"):
                limit = frame[1] if frame else W - MARGIN
                n = int((limit - r[0]) / size)
                if s["lines"] > 1 or s["paras"] > 1:
                    msgs.append(("ERROR", f"結論の一文が {max(s['lines'], s['paras'])} 行になっている（1行の場所）: {label(s)}"
                                          f" → {fit_hint(n)}（{size:.0f}pt）に削る。言い足りない分は本文・ノートへ"))
                elif r[2] > limit + EDGE_TOL:
                    msgs.append(("ERROR", f"結論の一文が右にはみ出す（右端 {r[2] / PT:.2f} in > {limit / PT:.2f} in）: {label(s)}"
                                          f" → {fit_hint(n)}（{size:.0f}pt）に削る"))
        heads = [s for s in header if _is_mark_heading(s)]
        lines_ = [s for s in header if s["name"] == "結論の線"]
        for ln in lines_:
            for h in heads:
                if ln["top"] > h["top"] - TOUCH and ln["left"] < h["left"] + h["width"]:
                    msgs.append(("ERROR", f"柱の結論が長く、下の線が●見出しにかかる: {label(h)}"
                                          " → 結論を柱の幅で2行以内（1行14字前後×2行、20pt）に削る"))
        if area:
            stack = [rect_of(s)[3] for s in header if s["name"] != "章のナビ" and s["top"] < area["top"]]
            if title and title.get("text"):
                stack.append(rect_of(title)[3])
            if stack and max(stack) > area["top"] + TOUCH:
                msgs.append(("ERROR", f"上の見出しの領域が本文の上端を超える（下端 {max(stack) / PT:.2f} in > {area['top'] / PT:.2f} in）"
                                      " → タイトル・結論の一文・見出しを1行ずつに。構造の高さは変えない（本文が下に押される）"))

    # 5. ページ番号：本文・図が重ならない。下の地（帯）の上でも読める色か
    num = next((s for s in items if s.get("ph") == PH_SLDNUM), None)
    if num:
        nr = shape_rect(num)
        for s in shapes + [s for s in items if s.get("ph") == PH_BODY]:
            if hit(rect_of(s), nr):
                msgs.append(("ERROR", f"ページ番号に重なる: {label(s)} → 右下（x {nr[0] / PT:.1f} in・y {nr[1] / PT:.1f} in より先）を空ける"))
        col = g.get("sldnum_color")
        under = [d for d in g["decos"] if d.get("fill") and hit(d["rect"], nr)]
        if col and under:
            d = under[-1]   # 後ろに置いた（上に描かれる）飾り
            c = contrast(col, d["fill"])
            if c < NUM_CONTRAST_MIN:
                msgs.append(("WARN", f"ページ番号の文字（#{col}）が下の「{d['name']}」（#{d['fill']}）に埋もれる（明暗差 {c:.1f}:1）"
                                     " → テンプレートのページ番号の色を地に合わせる（make_templates.py の sldnum_style・zemi/dims.py の recolor）"))
    return msgs, edge
