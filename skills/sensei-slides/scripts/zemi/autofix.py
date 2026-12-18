"""組む段の自動の直し：描画の検査（check_layout）が ERROR にするもののうち、直し方が1つに決まるものを、止めずに直す。

Deck.save が保存の直前に呼ぶ（AI が build.py に直接書いた s.block・s.compare・s.lead の文も、scaffold が組んだ文も、
どの文もここを通る）。見つける型は検査の定義をそのまま使う（2か所に書かない）：
  下付き       check_layout.raw_subs（RAW_SUB）の当たり「T_m」を、_{m} と同じ下付きに組む（「_」を消し、後ろを下付きの文字に）
  「。」       本文の行（check_layout.is_body の枠の段落）が「。」で終わるとき（sentence_lines と同じ見方）、その「。」を落とす。
               日本語のデッキだけ。行の中にほかの「。」がある（2文以上）行と、「。」を落としてもです・ます調で終わる行は直さない
               （言い換えが要る。ERROR のまま AI が直す）。かぎかっこの中（引用・会話の例）の「。」は見ない
  図の向き     原稿（発表者ノート）が「右の図」と言うのに右に図が無い（notes_where_mismatch）とき、その枚の図が1つだけで、
               位置が決まり（右・左・下）、原稿が図の向きを1つだけ言うなら、原稿の向きの言葉を図の位置に書き換える。図が2つ以上・
               位置が決まらない枚と、原稿が向きを2つ以上言う（「左の図…右の図」）・図の中の一部を言う（「左上の図」「図の右側のグラフ」
               「パネル」）枚は直さない（1枚の図の中のパネルを読んでいる見込みが高い。ERROR のまま AI が見る）
  語の途中の改行  本文の文字の枠で、行の境が語の途中・助詞の前（linebreak.bad_breaks）なら、境をいちばん近い文節の切れ目へ動かす。
               行の数は変えない（高さが変わらない）。動かした行が枠の右の限りを越えるなら動かさない（ERROR のまま）
英語などの「.」で終わる行は直さない：英語の箇条は文で書いて「.」で終わるのもふつうで、「.」を落としても文のまま
（検査が求めるのは句にすること。記号だけ落とすと、数を合わせただけになる）。
"""
from __future__ import annotations

import copy
import re

from pptx.text.text import _Run

from .fit import INSET_X, _LB, _RC, _strip_runs, _split_runs, line_extent_pt
from .markup import Run

SUB_BASELINE = "-25000"   # markup の _{…} と同じ下付き
MSO_TEXTBOX = 17
DIRECTION_LINE = "  原稿の図の向き [{n}] {old}→{new}"   # Deck.save が出し、make_deck が読む（notes.md の同じ枚も直す）
DIRECTION_RE = re.compile(r"^\s*原稿の図の向き \[(\d+)\] (右|左|下|上)→(右|左|下|上)\s*$", re.M)


def _cl():
    import check_layout
    return check_layout


# ---- 1. 語の途中の改行（組んだ行のまま。Deck.save が組む時点の検査の前に呼ぶ） ------------------------------------------
def _vis(line) -> str:
    return "".join(r.text for r in line)


def _n_bad(lines) -> int:
    return len(_LB.bad_breaks([_vis(l) for l in lines]))


def _right_room(s, t) -> float | None:
    """文字の枠 t の行が伸びてよい幅（pt）：今の一番長い行まで。右の限りで折る枠（fit）で、右に文字・矢印の枠が無ければ、
    右の限り（本文の場所の右・図の左端から図との間隔）まで。"""
    b, size, bold = t["box"], t["size"], t["bold"]
    cur = max((line_extent_pt(l, size, bold) for l in t["lines"] if l), default=0.0)
    if not t["fit"]:
        return cur
    side = [k for k, o in s.boxes if o is not b and k in ("text", "arrow", "eq") and o.x > b.x + 0.3
            and o.y < b.bottom - 0.02 and b.y + 0.02 < o.bottom]
    if side:   # 右に文字の枠（展開の右・比べる列など）がある：伸ばすと重なりうる
        return cur
    return max(cur, (s._right_limit(b.x, b.y, b.bottom) - b.x - INSET_X) * 72.0)


def _move_break(a, b, room, size, bold):
    """2行 a・b の境（語の途中）を、いちばん近い文節の切れ目へ動かした (a', b')。入らなければ None。"""
    at, bt = _vis(a), _vis(b)
    a2 = _strip_runs(a, right=True)
    lead = bt[:len(bt) - len(bt.lstrip(" 　"))]   # 2行目の頭の字下げ（「・」「見出し：」の後ろにそろえる分）は、新しい2行目にも付ける
    b2 = _strip_runs(b, left=True)
    if not a2 or not b2:
        return None
    sep = " " if _LB.kind(at.rstrip(" 　")[-1]) == "latin" and _LB.kind(bt.lstrip(" 　")[0]) == "latin" else ""
    joined = a2 + ([Run(sep)] if sep else []) + b2
    js = _vis(joined)
    p0 = len(_vis(a2)) + len(sep)
    best = None
    for p in range(1, len(js)):
        if p == p0 or _LB.break_rank(js, p) < 1:
            continue
        na, nb = _split_runs(joined, p)
        na, nb = _strip_runs(na, right=True), _strip_runs(nb, left=True)
        if not na or not nb or not _vis(na).strip() or not _vis(nb).strip():
            continue
        nb = ([Run(lead)] if lead else []) + nb
        if _LB.bad_breaks([_vis(na), _vis(nb)]):
            continue
        if max(line_extent_pt(na, size, bold), line_extent_pt(nb, size, bold)) > room + 0.01:
            continue
        key = (abs(p - p0), -_LB.break_rank(js, p))
        if best is None or key < best[0]:
            best = (key, na, nb)
    return None if best is None else (best[1], best[2])


def mend_breaks(deck) -> int:
    """本文の文字の枠の、語の途中・助詞の前の行の境を動かす。動かした境の数を返す。確認問題・解答・表紙の枚は見ない（検査と同じ）。"""
    CL = _cl()
    n = 0
    for s in deck.slides:
        if not hasattr(s, "section"):
            continue
        cand = [t for t in s._texts if t["align"] == "l" and len(t["lines"]) >= 2 and _n_bad(t["lines"])
                and CL.is_body({"type": MSO_TEXTBOX, "ph": None, "name": t["name"] or "", "text": "x", "size": t["size"]})]
        if not cand or _skip_slide(deck, s):
            continue
        for t in cand:
            lines, size, bold = list(t["lines"]), t["size"], t["bold"]
            room = _right_room(s, t)
            before = _n_bad(lines)
            for k in range(len(lines) - 1):
                if not _LB.bad_breaks([_vis(lines[k]), _vis(lines[k + 1])]):
                    continue
                moved = _move_break(lines[k], lines[k + 1], room, size, bold)
                if moved:
                    lines[k], lines[k + 1] = moved
            after = _n_bad(lines)
            if after < before:   # 直った分だけ採る（ほかの境に新しい悪い折れを作っていない）
                s._retext(t, lines)
                n += before - after
    return n


def _rows(deck, slide, idx):
    """検査と同じ形の行（render_check_lo.shape_info。文字の配置は計算しない）と、その図形。"""
    import render_check_lo
    shapes = _RC.slide_shapes(slide)
    return list(zip(shapes, render_check_lo.shape_info(slide, idx, shapes)))


def _skip_slide(deck, s) -> bool:
    """確認問題・解答・表紙・区切りの枚（検査が本文の文の形を見ない枚）。"""
    CL = _cl()
    n = deck.prs.slides.index(s.slide) + 1
    items = [r for _, r in _rows(deck, s.slide, n)]
    return CL.is_qa_slide(items) or CL.is_cover_slide(items)


# ---- 2〜4. pptx の文字（保存の直前） ---------------------------------------------------------------------------------
def _para_runs(para):
    return [r for r in para.runs]


def _sub_runs(para) -> int:
    """段落の中の「T_m」を下付きに組む。直した数。1つのランに収まっている当たりだけ（書式の境をまたぐものは直さない）。"""
    CL = _cl()
    runs = _para_runs(para)
    text = "".join(r.text for r in runs)
    hits = CL.raw_subs(text)
    if not hits:
        return 0
    starts, pos = [], 0
    for r in runs:
        starts.append(pos)
        pos += len(r.text)
    n = 0
    for m in reversed(hits):
        k = next((j for j in range(len(runs)) if starts[j] <= m.start() and m.end() <= starts[j] + len(runs[j].text)), None)
        if k is None:
            continue
        r, off = runs[k], starts[k]
        t = r.text
        u = t.index("_", m.start() - off)
        sub, post = t[u + 1:m.end() - off], t[m.end() - off:]
        r.text = t[:u]   # 前と、添字の付く文字（「T」）
        sub_el = copy.deepcopy(r._r)
        r._r.addnext(sub_el)
        sr = _Run(sub_el, r._parent)
        sr.text = sub
        sub_el.get_or_add_rPr().set("baseline", SUB_BASELINE)
        if post:
            post_el = copy.deepcopy(r._r)
            sub_el.addnext(post_el)
            _Run(post_el, r._parent).text = post
        n += 1
    return n


_TAIL = re.compile(r"。((?:[\s　）)\]：:]|「[^」]*」|『[^』]*』|“[^”]*”)*)$")   # 行末の「。」（後ろに閉じかっこ・引用・空白だけ）


def _drop_period(para) -> bool:
    """本文の行が「。」で終わる（かぎかっこの中は見ない）なら、その「。」を落とす。落としたら True。"""
    CL = _cl()
    runs = _para_runs(para)
    text = "".join(r.text for r in runs)
    line = re.sub(r"[ 　\t]", "", text)
    if not line or line.startswith("●"):
        return False
    u = CL.unquoted(line)
    if not u.endswith("。") or "。" in u[:-1]:   # 2文以上の行は言い換えが要る（落とすと「A。B」の形が残る）
        return False
    m = _TAIL.search(text)
    if not m:
        return False
    if CL.SENTENCE_END.search(CL.unquoted(re.sub(r"[ 　\t]", "", text[:m.start()] + m.group(1)))):
        return False   # です・ます調（「〜です。」）は言い換えが要る
    k, pos = m.start(), 0
    for r in runs:
        if pos <= k < pos + len(r.text):
            j = k - pos
            r.text = r.text[:j] + r.text[j + 1:]
            return True
        pos += len(r.text)
    return False


def _where_word(f, W: float) -> str | None:
    """図1つの位置を表す言葉（原稿の「〜の図」に使う）。決まらなければ None。check_layout.notes_where_mismatch と同じ見方。"""
    CL = _cl()
    x0, y0, x1, y1 = CL.shape_rect(f)
    cx = (x0 + x1) / 2
    below = y0 > 2.6 * CL.PT or y0 > 3.2 * CL.PT
    if x1 - x0 > 0.6 * W:   # 横いっぱいの図：下にあるときだけ「下の図」
        return "下" if below else None
    if abs(cx - W / 2) < 0.05 * W:   # 真ん中の細い図：右とも左とも言えない
        return "下" if below else None
    return "右" if cx > W / 2 else "左"


_EN_SIDE = {"右": "right", "左": "left"}


def _say(old: str, new: str, m: re.Match) -> str:
    """WHERE_WORDS の当たり m（old の向き）を、new の向きの言い方に。"""
    t = m.group(0)
    if re.match(r"[右左下上]", t):
        return new + t[1:]
    low = t.lower()
    noun = re.search(r"figure|graph|plot|chart|table|histogram|diagram", low)
    noun = t[noun.start():noun.end()] if noun else "figure"
    if new == "下":
        return f"{noun} below"
    if old == "下" or re.search(r"\b(?:on|at) the\b", low):
        return f"{noun} on the {_EN_SIDE[new]}"
    return re.sub(r"right|left", _EN_SIDE[new], t, count=1, flags=re.I)


def redirect(text: str, old: str, new: str) -> str:
    """原稿の文 text の「old の図」の言い方を、全部「new の図」に（make_deck が notes.md の同じ枚にも使う）。"""
    CL = _cl()
    pat = dict(CL.WHERE_WORDS)[old]
    return pat.sub(lambda m: _say(old, new, m), text)


# 原稿が図の向きを言う所（直すかを決めるため、向きを2つ重ねた言い方・パネルも拾う）。向きが2つ以上（「左の図…右の図」「下の図…上のグラフ」
# 「左上の図」）か、パネル・「図の右側のグラフ」のように図の中の一部を指す言い方があれば、1枚の図の中のパネルを読んでいる見込みが高いので直さない
# （手元のデッキで、パネルを読む原稿を「左右の図」「左左の図」に書き換えた）
_JP_SAY = re.compile(r"([左右上下]+)(?:の|に示す|側の)?(?:図|グラフ|写真|表|パネル)")
_EN_SAY = re.compile(r"\b(right|left)(?:-hand)? (?:figure|graph|plot|panel)|(?:figure|graph|plot|chart|table|histogram|diagram|panel) "
                     r"(?:on|at) the (right|left)|(?:figure|graph|plot|chart|table|panel) (below|above)", re.I)
_PART = re.compile(r"の[左右上下](?:の|側の)?(?:図|グラフ|写真|表)|パネル|\bpanels?\b|\b(?:upper|lower|top|bottom)[- ](?:left|right)\b", re.I)
_EN_DIR = {"right": "右", "left": "左", "below": "下", "above": "上"}


def _one_direction(text: str) -> bool:
    """原稿が図の向きを1つだけ言う（どの言い方も同じ1つの向き。図の中の一部を指す言い方が無い）。"""
    if _PART.search(text):
        return False
    dirs = {c for m in _JP_SAY.finditer(text) for c in m.group(1)}
    dirs |= {_EN_DIR[g.lower()] for m in _EN_SAY.finditer(text) for g in m.groups() if g}
    return len(dirs) == 1


def _fix_notes(deck, slide, idx, W: float, rows):
    """原稿の図の向きを、その枚のただ1つの図の位置に。直したら (枚, 前の向き, 新しい向き) のリスト。"""
    CL = _cl()
    if not slide.has_notes_slide:
        return []
    tf = slide.notes_slide.notes_text_frame
    text = tf.text if tf is not None else ""
    figs = [r for _, r in rows if CL.is_figure(r)]
    out = []
    for _ in range(4):
        w = CL.notes_where_mismatch(text, figs, W)
        if not w or len(figs) != 1 or not _one_direction(text):
            break
        new = _where_word(figs[0], W)
        if not new or new == w:
            break
        fixed = redirect(text, w, new)
        if fixed == text or CL.notes_where_mismatch(fixed, figs, W) == w:
            break
        text = fixed
        out.append((idx, w, new))
    if out:
        tf.text = text
    return out


def fix_text(deck) -> dict:
    """保存の直前に、pptx の文字を直す。{"下付き": 数, "「。」": 数, "図の向き": [(枚, 前, 後)]}。"""
    import language
    CL = _cl()
    ja = language.is_japanese(deck.lang)
    W = deck.prs.slide_width / 12700.0
    res = {"下付き": 0, "「。」": 0, "図の向き": []}
    for idx, slide in enumerate(deck.prs.slides, 1):
        rows = _rows(deck, slide, idx)
        items = [r for _, r in rows]
        prose = ja and not (CL.is_qa_slide(items) or CL.is_cover_slide(items))
        for sh, row in rows:
            if not getattr(sh, "has_text_frame", False) or not sh.has_text_frame:
                continue
            body = prose and CL.is_body(row)
            for para in sh.text_frame.paragraphs:
                res["下付き"] += _sub_runs(para)
                if body and _drop_period(para):
                    res["「。」"] += 1
        res["図の向き"] += _fix_notes(deck, slide, idx, W, rows)
    return res


def summary(n_breaks: int, res: dict) -> list:
    """Deck.save が出す行：「自動で直した：下付き 3・「。」2・図の向き 1・語の途中の改行 1」と、原稿の図の向きを直した枚。無ければ空。"""
    parts = [(k, v) for k, v in (("下付き", res.get("下付き", 0)), ("「。」", res.get("「。」", 0)),
                                 ("図の向き", len(res.get("図の向き", []))), ("語の途中の改行", n_breaks)) if v]
    if not parts:
        return []
    return (["自動で直した：" + "・".join(f"{k} {v}" for k, v in parts) + "（止めずに直した。直し方が1つに決まるものだけ）"]
            + [DIRECTION_LINE.format(n=n, old=a, new=b) for n, a, b in res.get("図の向き", [])])
