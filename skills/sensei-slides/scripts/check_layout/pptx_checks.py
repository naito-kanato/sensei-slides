"""pptx を読む付け足しの検査：図の縮尺と字の大きさ・原稿・流れ図の読み方・TODO・印の書き方・下線・確認問題・赤・帯・描画との食い違い。"""
import re
from pathlib import Path

import language as LG

from .settings import FIG_MIN_H, INK_WHITE, MSO_AUTOSHAPE, MSO_GROUP, MSO_PICTURE, MSO_TABLE, PT, TABLE_NAMES
from .shapes import label, rect_of, shape_rect
from .text import WHERE_WORDS


def picture_scales(pptx_path, shapes):
    """スライド番号 → {図形名: (置いた幅in, 描いた幅in, 縮尺)}。python-pptx か pptx が無ければ空。"""
    out = {}
    try:
        from pptx import Presentation
        from pptx.util import Emu
    except ImportError:
        return out
    if not pptx_path or not Path(pptx_path).exists():
        return out
    try:
        prs = Presentation(pptx_path)
    except Exception:
        return out
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.shape_type != MSO_PICTURE or not hasattr(sh, "image"):
                continue
            try:
                px_w = sh.image.size[0]
                dpi = (sh.image.dpi or (72, 72))[0]
            except Exception:
                continue
            if not dpi or dpi < 100:      # 教科書の切り出しなど、描いた大きさの決まっていない画像は比べない
                continue
            placed = Emu(sh.width).inches
            drawn = px_w / dpi
            out.setdefault(i, {})[sh.name] = (placed, drawn, placed / drawn if drawn else 1.0)
    return out


def picture_fonts(pptx_path):
    """スライド番号 → [(図形名, 図の中のいちばん小さい文字 pt, 縮尺)]。figkit.save が PNG に書いた MinFontPt を読む
    （書いていない画像・資料の切り出しは見ない）。python-pptx・Pillow か pptx が無ければ空。"""
    out = {}
    try:
        import io
        from PIL import Image
        from pptx import Presentation
        from pptx.util import Emu
    except ImportError:
        return out
    if not pptx_path or not Path(pptx_path).exists():
        return out
    try:
        prs = Presentation(pptx_path)
    except Exception:
        return out
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.shape_type != MSO_PICTURE or not hasattr(sh, "image"):
                continue
            try:
                with Image.open(io.BytesIO(sh.image.blob)) as im:
                    mf = float(im.info.get("MinFontPt") or im.text.get("MinFontPt"))
                px_w = sh.image.size[0]
                dpi = (sh.image.dpi or (72, 72))[0]
            except Exception:
                continue
            drawn = px_w / dpi if dpi and dpi >= 99 else None
            sc = Emu(sh.width).inches / drawn if drawn else 1.0
            out.setdefault(i, []).append((sh.name, mf, sc))
    return out


def figure_texts(pptx_path):
    """スライド番号 → 図の中の文字（figkit.save が PNG に書いた FigTexts）。記録の無い図は見ない。"""
    out = {}
    try:
        import io
        from PIL import Image
        from pptx import Presentation
        prs = Presentation(pptx_path)
    except Exception:
        return out
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.shape_type != MSO_PICTURE or not hasattr(sh, "image"):
                continue
            try:
                with Image.open(io.BytesIO(sh.image.blob)) as im:
                    t = im.info.get("FigTexts") or getattr(im, "text", {}).get("FigTexts")
            except Exception:
                t = None
            if t:
                out[i] = out.get(i, "") + " " + t
    return out


def glyph_pt(blob: bytes, placed_h_in: float, maxw: int = 800):
    """画像の中の文字の大きさ（pt、置いた大きさで）を測る。文字らしい塊が少なければ None。
    濃い画素のつながった塊のうち、字の形（高さが画像の8%まで・幅が高さの0.25〜1.3倍）で、同じ高さの塊が横に並ぶものを文字とみなし、
    高さの上から4分の1の値（数字・大文字の高さ ≒ 字の大きさの0.72）から字の大きさにする。"""
    import io
    from collections import deque
    import numpy as np
    from PIL import Image
    with Image.open(io.BytesIO(blob)) as im:
        g = im.convert("L")
    s = min(1.0, maxw / g.width)
    if s < 1:
        g = g.resize((max(1, int(g.width * s)), max(1, int(g.height * s))))
    a = np.asarray(g) < 110
    H, W = a.shape
    seen = np.zeros_like(a)
    boxes = []
    ys, xs = np.nonzero(a)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if seen[y0, x0]:
            continue
        q = deque([(y0, x0)])
        seen[y0, x0] = True
        y1 = y2 = y0
        x1 = x2 = x0
        n = 0
        while q:
            y, x = q.popleft()
            n += 1
            if y < y1: y1 = y
            if y > y2: y2 = y
            if x < x1: x1 = x
            if x > x2: x2 = x
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < H and 0 <= xx < W and a[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    q.append((yy, xx))
        h, w = y2 - y1 + 1, x2 - x1 + 1
        if 4 <= h <= 0.08 * H and 0.25 * h <= w <= 1.3 * h and n >= 0.15 * h * w:
            boxes.append((h, y2, x1, x2))
    rows = [h for h, yb, xa, xb in boxes
            if any(b != (h, yb, xa, xb) and abs(b[1] - yb) <= 0.35 * h and 0.6 * h <= b[0] <= 1.6 * h
                   and min(abs(b[2] - xb), abs(xa - b[3])) <= 1.2 * h for b in boxes)]
    if len(rows) < 8:
        return None
    return float(np.percentile(rows, 75)) / s / (H / s) * placed_h_in * 72 / 0.72


def notes_texts(pptx_path):
    """スライド番号 → 発表者ノートの文（原稿）。無ければ空。"""
    try:
        from pptx import Presentation
        prs = Presentation(pptx_path)
    except Exception:
        return {}
    out = {}
    for i, sl in enumerate(prs.slides, 1):
        if sl.has_notes_slide:
            out[i] = sl.notes_slide.notes_text_frame.text if sl.notes_slide.notes_text_frame else ""
    return out


def notes_where_mismatch(text, figs, W):
    """原稿が言う図の位置（右・左・下・上）に、図が1つも無ければ、その言葉を返す。位置は図の中心がスライドのどちら側か。"""
    if not figs or not text:
        return None
    for word, pat in WHERE_WORDS:
        if not pat.search(text):
            continue
        cx = [(shape_rect(f)[0] + shape_rect(f)[2]) / 2 for f in figs]
        top = min(shape_rect(f)[1] for f in figs)
        ok = {"右": any(c > W * 0.5 for c in cx), "左": any(c < W * 0.5 for c in cx),
              "下": top > 2.6 * PT or any(shape_rect(f)[1] > 3.2 * PT for f in figs), "上": True}[word]
        if not ok:
            return word
    return None


# 原稿が流れ図を読む向き：画面の流れ図（ブロック矢印）が縦なのに「左から見て」、横なのに「from top to bottom」（make_deck が ✘ にする）。
# 過去のデッキで、組んだあとの原稿と図を照らした：縦の流れ図に「左から」が最終の原稿で8件（7本）、英語の横の流れ図に「from top to bottom」が
# 直す前の原稿で2件。どれも図と逆の向きだった。「右の箱」「下の図」のような置き場所の言い方は見ない（本文の横・下に置いた流れ図を指せる）
FLOW_READ = {"縦": re.compile(r"(?:左|右)から(?:見|読|順|右|左)|右へ(?:進|たど|読)|\bleft to right\b|\bfrom (?:the )?left\b", re.I),
             "横": re.compile(r"上から(?:見|読|順|下)|下へ(?:進|たど|読)|\btop to bottom\b|\bfrom (?:the )?top\b", re.I)}
FLOW_FIG_WORD = re.compile(r"図|箱|矢印|\b(?:figure|diagram|flow ?chart|chart|box(?:es)?|arrows?)\b", re.I)   # 図を読む文だけ（本文の行を読む「上から」は見ない）
OTHER_SLIDE = re.compile(r"\d+\s*枚目|(?:前|次|あと)の(?:枚|図|スライド)|\bslide \d+|\b(?:previous|next) slide\b", re.I)
# 箱・文・行の中を読む文（「左の箱を上から読んで」「本文を左から読んだら」）は、流れ図を読む向きではないので見ない（見直しで誤って ✘ になった）
INNER_READ = re.compile(r"(?:本文|箱|枠|文|行|条件|項目|箇条書き)(?:の中)?を[^。]{0,8}(?:上|左|右)から|(?:の中|内)を(?:上|左)から")
FLOW_MIN_ARROWS = 2   # 矢印1本の部品（展開・前後・縦の結論）は流れ図ではない（s.flow は3段で矢印2本）


def flow_reading(pptx_path, notes: dict | None = None) -> list:
    """[(枚, 原稿の文, 画面の流れ図の向き「縦」「横」)]：原稿が流れ図を、画面の流れ図と逆の向きで読む枚。
    向きはブロック矢印で見る（全部が縦か、全部が横の枚だけ）。画像・グループ・表・比較の列がある枚は、「左から」が
    別の物を指せるので見ない。直すのは原稿の文（図は描き直さない）。notes を渡すと、pptx の原稿の代わりにそれを見る。"""
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE
        prs = Presentation(str(pptx_path))
    except Exception:
        return []
    down = (MSO_SHAPE.DOWN_ARROW, MSO_SHAPE.UP_ARROW, MSO_SHAPE.UP_DOWN_ARROW)
    side = (MSO_SHAPE.RIGHT_ARROW, MSO_SHAPE.LEFT_ARROW, MSO_SHAPE.LEFT_RIGHT_ARROW)
    out = []
    for i, slide in enumerate(prs.slides, 1):
        if notes is not None:
            text = notes.get(i, "")
        else:
            text = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide and slide.notes_slide.notes_text_frame else ""
        if not text.strip():
            continue
        v = h = 0
        other = False
        for sh in slide.shapes:
            t = sh.shape_type
            if sh.name in TABLE_NAMES or sh.name.startswith("比較の") or t in (MSO_GROUP, MSO_TABLE) \
                    or getattr(sh, "has_table", False) and sh.has_table \
                    or (t == MSO_PICTURE and (sh.height or 0) / 12700 >= FIG_MIN_H and sh.name != "数式"):
                other = True
                break
            if t == MSO_AUTOSHAPE:
                try:
                    kind = sh.auto_shape_type
                except Exception:
                    continue
                v += kind in down
                h += kind in side
        if other or bool(v) == bool(h) or v + h < FLOW_MIN_ARROWS:
            continue
        flow = "縦" if v else "横"
        for line in text.splitlines():
            if line.lstrip().startswith("※"):
                continue
            for s in re.split(r"(?<=[。！？])|(?<=[.!?])\s+", line):
                if FLOW_READ[flow].search(s) and FLOW_FIG_WORD.search(s) and not OTHER_SLIDE.search(s) and not INNER_READ.search(s):
                    out.append((i, s.strip(), flow))
    return out


# 組んだスライドに残った TODO（scaffold が本文・図の所に置いた印）。文字の枠・表・図の中の文字（FigTexts）だけを見る。
# build.py・figs.py のコメントや説明の文は見ない。過去の完成したデッキ 83本には1つも残っていなかった
TODO_MARK = re.compile(r"(?m)(?:^|[⇒→|｜？?])[ \t　]*TODO(?=[ \t　]|$)")   # scaffold の印は行頭・「⇒ 」・図の文字の区切り「| 」の後の「TODO」「TODO 〜」（「TODOリスト」「コードの TODO」は見ない）


def todo_left(items, fig_text: str = "") -> list:
    """[(どこ, 直し方)]：その枚に残った TODO。"""
    out = []
    shapes_ = [label(s) for s in items if TODO_MARK.search(s.get("text") or "")]
    if shapes_:
        out.append((" / ".join(shapes_[:4]) + (" ほか" if len(shapes_) > 4 else ""),
                    "build.py のその所を、構成案・設計メモのその枚の中身に書き換える"))
    if TODO_MARK.search(fig_text or ""):
        out.append(("図の中の文字", "figs.py のその文字を中身に書き換える"))
    return out


def raster_fonts(pptx_path):
    """スライド番号 → [(図形名, 測った文字の大きさ pt, 置いた幅 in)]：figkit の記録（MinFontPt）が無い、高さ1in以上の画像（資料の図・写真）と、
    figkit の図に貼った資料の図（RasterFontPt）。"""
    out = {}
    try:
        from PIL import Image
        from pptx import Presentation
        from pptx.util import Emu
        import io
        prs = Presentation(str(pptx_path))
    except Exception:
        return out
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.shape_type != MSO_PICTURE or not hasattr(sh, "image") or sh.name == "数式":
                continue
            try:
                h_in = Emu(sh.height).inches
                if h_in < FIG_MIN_H / PT:
                    continue
                with Image.open(io.BytesIO(sh.image.blob)) as im:
                    meta = {**getattr(im, "text", {}), **{k: v for k, v in im.info.items() if isinstance(v, str)}}
                    px_w, dpi = im.size[0], (im.info.get("dpi") or (0, 0))[0]
                if meta.get("RasterFontPt"):   # figkit の図に貼った資料の図（save が図を描いた大きさで測った）× 縮尺
                    drawn = px_w / dpi if dpi and dpi >= 99 else None
                    pt = float(meta["RasterFontPt"]) * (Emu(sh.width).inches / drawn if drawn else 1.0)
                elif meta.get("MinFontPt"):
                    continue
                else:
                    pt = glyph_pt(sh.image.blob, h_in)
            except Exception:
                continue
            if pt is not None:
                out.setdefault(i, []).append((sh.name, pt, Emu(sh.width).inches))
    return out


# 出どころの断り（作る側のメモ）。スライドに出してよいのは図の「（概略）」と解釈の行の「（講師の解釈）」「（発表者の解釈）」だけで、
# 資料外・自分の計算の断りは原稿の ※ 行に書く。論文から作った講座の試しで、「（資料外・概算）」「（発表者の計算）」のような断りが本文と注記に出ていた
SOURCE_NOTE = re.compile(r"資料外|(?:発表者|講師)の(?:計算|概算|読み|推定|補足|見積)"
                         r"|not (?:from|in|stated in|given in) the (?:paper|source|materials?|textbook)|outside the (?:paper|source|materials?|textbook)"
                         r"|beyond the (?:paper|source)|(?:presenter|lecturer|speaker|author)'s (?:calculation|estimate|reading|supplement|guess|approximation)"
                         r"|\b(?:my|our) (?:own )?(?:estimate|calculation|reading|guess|approximation|supplement|note)s?\b"
                         r"|\b(?:rough|back-of-(?:the-)?envelope) (?:estimate|calculation)\b|\bestimated by (?:me|us|the presenter|the lecturer)\b", re.I)
SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺"


# 下付きにならず「_」のまま残った添字（「T_m」「V_IF」「ν_J」）。組む段の自動の直し（zemi/autofix.py）も、この型で見つけて下付きに組む。
# 前は英数・「_」「/」「.」「\」「-」でない字（snake_case の語・パスの中は当てない）、後ろは英数・「_」でなく、「.」＋英数でもない
# （「x_1.csv」のようなファイル名を当てない。文末の「T_m.」は当てる）
RAW_SUB = re.compile(r"(?<![A-Za-z0-9_/.\\-])[A-Za-zα-ωΑ-ΩΔµ][₀-₉⁰-⁹²³]?_[A-Za-z0-9]{1,3}(?![A-Za-z0-9_]|\.[A-Za-z0-9])")
URL_IN_TEXT = re.compile(r"\S*(?:://|www\.)\S*")


def raw_subs(t: str) -> list:
    """段落の文 t の中の、下付きにならず「_」のまま残った添字（RAW_SUB の当たり。位置は t のまま）。URL の中の「_」は数えない
    （同じ長さの空白に置き換えてから探すので、位置がずれない）。検査（text_marks）と組む段の自動の直しが、この1つで見つける。"""
    bare = URL_IN_TEXT.sub(lambda m: " " * len(m.group(0)), t)
    return list(RAW_SUB.finditer(bare))


def text_marks(pptx_path):
    """スライド番号 → {"notes": [出どころの断りのある行], "subs": [下付きになっていない文字（x²n の n）]}。pptx が読めなければ空。
    subs は、文字の右肩（⁻¹ や ^{…}）のすぐ後ろに、下付きでない小文字1字が続く所（前は英字。10⁻⁵m のような単位と、p(θ) のような関数は数えない）。
    試しの講座で、右肩のある量の添え字を並べて書き、下付きにならないまま何枚もに出ていた。"""
    out = {}
    try:
        from pptx import Presentation
        prs = Presentation(str(pptx_path))
    except Exception:
        return out
    for i, sl in enumerate(prs.slides, 1):
        notes, subs = [], []
        for sh in sl.shapes:
            if not getattr(sh, "has_text_frame", False) or not sh.has_text_frame:
                continue
            for para in sh.text_frame.paragraphs:
                t = "".join(r.text for r in para.runs)
                mo = SOURCE_NOTE.search(t)
                if mo:   # 断りの前後だけ（行の頭の出典名で切れて、断りが見えなかった）
                    notes.append(("…" if mo.start() > 10 else "") + t[max(0, mo.start() - 10):mo.end() + 4].strip())
                subs += [m.group(0) for m in raw_subs(t)]   # 「I_b」「V_D」「ν_J」：下付きの書き方（_{…}）を使わず「_」のまま出た（12-09 の輪読版）
                chars = []   # (文字, 右肩か, 下付きか)
                for r in para.runs:
                    bl = int(r._r.rPr.get("baseline", "0")) if r._r.rPr is not None else 0
                    chars += [(c, bl > 0 or c in SUP, bl < 0) for c in r.text]
                for j in range(2, len(chars)):
                    c, up, down = chars[j]
                    if not ("a" <= c <= "z") or up or down or not chars[j - 1][1]:
                        continue
                    k = j - 1
                    while k >= 0 and chars[k][1]:
                        k -= 1
                    nxt = chars[j + 1] if j + 1 < len(chars) else (" ", False, False)
                    if k >= 0 and chars[k][0].isascii() and chars[k][0].isalpha() and not (nxt[0].isalpha() or nxt[1] or nxt[0] in "(（"):   # p(θ) は関数
                        subs.append("".join(x[0] for x in chars[k:j + 1]))
        if notes or subs:
            out[i] = {"notes": notes, "subs": subs}
    return out


def underlines(pptx_path):
    """スライド番号 → [下線の付いた文字（続いている下線の文字はまとめて1か所）]。pptx が読めなければ空。"""
    out = {}
    try:
        from pptx import Presentation
        prs = Presentation(str(pptx_path))
    except Exception:
        return out
    for i, sl in enumerate(prs.slides, 1):
        found = []
        for sh in sl.shapes:
            if not getattr(sh, "has_text_frame", False) or not sh.has_text_frame:
                continue
            for para in sh.text_frame.paragraphs:
                cur = ""
                for r in para.runs:
                    if r.font.underline:
                        cur += r.text
                    elif cur.strip():
                        found.append(cur.strip())
                        cur = ""
                if cur.strip():
                    found.append(cur.strip())
        if found:
            out[i] = found
    return out


def quiz_problems(shapes, n_slides):
    """確認問題・解答の枚の決まり（講座：6問を3問ずつ、確認問題2枚・解答2枚）から外れた所。確認問題の枚が無いデッキ（発表）は見ない。"""
    try:
        from structures import QUIZ_PER_SLIDE, QUIZ_SLIDES, QUIZ_TOTAL, quiz_ids
    except ImportError:
        return []
    q, a = {}, {}
    for i in range(1, n_slides + 1):
        items = [s for s in shapes if s["slide"] == i]
        head = " ".join((s.get("text") or "") for s in items if s.get("name") == "見出し" or (s.get("text") or "").strip().startswith("●"))
        kind = LG.quiz_kind(head)
        if not kind:
            continue
        lines = [t for s in items if s.get("ph") is None and s.get("name") != "見出し" and s.get("text")
                 for t in s["text"].replace("\n", "\r").split("\r")]
        (q if kind == "確認問題" else a)[i] = quiz_ids(lines)
    if not q:
        return []
    out = []
    for what, d in (("確認問題", q), ("解答", a)):
        if len(d) != QUIZ_SLIDES:
            out.append(f"{what}の枚が {len(d)}枚（{'・'.join(map(str, d)) or 'なし'}枚目）。{QUIZ_TOTAL}問を {QUIZ_PER_SLIDE}問ずつ、{what} {QUIZ_SLIDES}枚にまとめる")
        bad = [f"{i}枚目 {len(ids)}問" for i, ids in d.items() if len(ids) != QUIZ_PER_SLIDE]
        if bad:
            out.append(f"{what}の枚の問題の数が {QUIZ_PER_SLIDE}問でない：{'・'.join(bad)}（番号「N-1」を行の頭に置いて1枚に {QUIZ_PER_SLIDE}問）")
        n = len({x for ids in d.values() for x in ids})
        if n != QUIZ_TOTAL:
            out.append(f"{what}の問題が合計 {n}問（{QUIZ_TOTAL}問ちょうどにする）")
    return out


def is_red(hexs: str) -> bool:
    """赤字の色か（同梱の配色の強調色 FF0000・C00000・C8102E・B23A48 などはどれも当たる。青・灰・本文の色は当たらない）。"""
    try:
        r, g, b = int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16)
    except (TypeError, ValueError):
        return False
    return r >= 0x90 and r - max(g, b) >= 0x60


def red_counts(pptx_path):
    """スライド番号 → 赤字の箇所の数（文字のある赤い run。グループの中も数える）。pptx が読めなければ None。"""
    try:
        from pptx import Presentation
        prs = Presentation(str(pptx_path))
    except Exception:
        return None

    def shapes_of(shs):
        for sh in shs:
            yield sh
            if getattr(sh, "shape_type", None) == 6:   # グループ
                yield from shapes_of(sh.shapes)

    out = {}
    for i, sl in enumerate(prs.slides, 1):
        n = 0
        for sh in shapes_of(sl.shapes):
            if not getattr(sh, "has_text_frame", False) or not sh.has_text_frame:
                continue
            for para in sh.text_frame.paragraphs:
                for r in para.runs:
                    try:
                        rgb = r.font.color.rgb if r.font.color and r.font.color.type is not None else None
                    except AttributeError:
                        rgb = None
                    n += bool(rgb is not None and r.text.strip() and is_red(str(rgb)))
        out[i] = n
    return out


def plain_slides(pptx_path):
    """帯も●も無い枚（結論の無い役割の枚：確認問題・解答・目次など）の番号。本文の量の目安を当てない。"""
    try:
        from pptx import Presentation
        from zemi import PLAIN_LAYOUT_NAME, PLAIN_MARK
        prs = Presentation(str(pptx_path))
    except Exception:
        return set()
    return {i for i, sl in enumerate(prs.slides, 1) if sl.name == PLAIN_MARK or sl.slide_layout.name == PLAIN_LAYOUT_NAME}


def picture_ink(pptx_path):
    """スライド番号 → [(図形名, 左pt, 上pt, 描いてある範囲の上pt, 下pt, 面積pt², 左pt, 右pt)]。画像の白でない画素の外枠を、置いた大きさで測る。
    python-pptx・Pillow・pptx が無ければ空（そのときは枠の大きさで測る）。"""
    out = {}
    try:
        import io
        from PIL import Image
        from pptx import Presentation
    except ImportError:
        return out
    if not pptx_path or not Path(pptx_path).exists():
        return out
    try:
        prs = Presentation(pptx_path)
    except Exception:
        return out
    emu = 12700.0   # 1pt
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.shape_type != MSO_PICTURE or not hasattr(sh, "image") or sh.height / emu < FIG_MIN_H:
                continue
            try:
                im = Image.open(io.BytesIO(sh.image.blob))
                if im.mode in ("RGBA", "LA", "P"):
                    im = im.convert("RGBA")
                    bg = Image.new("RGBA", im.size, "white")
                    bg.alpha_composite(im)
                    im = bg
                im = im.convert("L")
                bb = im.point(lambda v: 255 if v < INK_WHITE else 0).getbbox()
            except Exception:
                continue
            w, h = im.size
            left, top, pw, ph = sh.left / emu, sh.top / emu, sh.width / emu, sh.height / emu
            if not bb:
                out.setdefault(i, []).append((sh.name, left, top, top, top, 0.0, left, left))
                continue
            it, ib = top + bb[1] / h * ph, top + bb[3] / h * ph
            il, ir = left + bb[0] / w * pw, left + bb[2] / w * pw
            area = (bb[2] - bb[0]) / w * pw * (bb[3] - bb[1]) / h * ph
            out.setdefault(i, []).append((sh.name, left, top, it, ib, area, il, ir))
    return out


def ink_of(s, inks):
    """shapes.json の画像 s に当たる描いてある範囲 (上pt, 下pt, 面積pt²)。見つからなければ枠で。"""
    row = _ink_row(s, inks)
    if row:
        return row[3], row[4], row[5]
    return s["top"], s["top"] + s["height"], s["width"] * s["height"]


def _ink_row(s, inks):
    """inks の中で s に当たる行。名前と位置で探し、無ければ位置だけで（PowerPoint は日本語の既定の名前「図 23」を
    英語の「Picture 23」で返すので、名前だけでは手作りのデッキの画像を見つけられなかった）。"""
    near = [r for r in inks if abs(r[1] - s["left"]) < 3 and abs(r[2] - s["top"]) < 3]
    return next((r for r in near if r[0] == s["name"]), near[0] if len(near) == 1 else None)


def visible_rect(s, inks):
    """見えている範囲：画像は描いてある範囲（白い余白を除く）、文字は文字の範囲、ほかは枠。
    図の PNG は周りに白い余白を持つので、枠で測ると、描いた線は余白の内側なのにページの余白に出たと数えていた（講座の見本の第8枚）。"""
    if s.get("type") == MSO_PICTURE:
        row = _ink_row(s, inks)
        if row:
            name, left, top, it, ib, area, il, ir = row
            return (il, it, ir, ib) if ir > il and ib > it else rect_of(s)
    return rect_of(s)


def band_slides(pptx_path):
    """下の帯のある枚の番号の集合（レイアウトに下の帯の枠がある枚）。pptx が読めなければ None（全部の枚に帯があるとみなす）。
    帯の無い構造（結論ヘッダー・結論タイトルなど）の枚では、帯にかかる検査の代わりに、ページの下の余白で見る。"""
    try:
        from pptx import Presentation
        from zemi import band_placeholder_idx
        prs = Presentation(pptx_path)
    except Exception:
        return None
    out = set()
    for i, sl in enumerate(prs.slides, 1):
        if band_placeholder_idx(sl.slide_layout, prs.slide_height) is not None or any(sh.name == "青帯" for sh in sl.shapes):
            out.add(i)
    return out


def stale_slides(pptx_path, data, shapes):
    """描画結果（shapes.json）が今の pptx と食い違うスライド番号の一覧。pptx の文字が shapes.json に無ければ古い描画。
    OneDrive 上の pptx を PowerPoint がクラウドの古い版で開き、直したはずの指摘が残って見えた反省（過去の論文紹介）。"""
    try:
        from pptx import Presentation
        prs = Presentation(pptx_path)
    except Exception:
        return []
    norm = lambda t: re.sub(r"\s+", "", t or "")  # noqa: E731
    if len(prs.slides) != data["slides"]:
        return list(range(1, max(len(prs.slides), data["slides"]) + 1))
    out = []
    for i, slide in enumerate(prs.slides, 1):
        drawn = {norm(s.get("text")) for s in shapes if s["slide"] == i}
        mine = {norm(sh.text_frame.text) for sh in slide.shapes if sh.has_text_frame}
        if any(len(t) >= 4 and t not in drawn for t in mine):
            out.append(i)
    return out
