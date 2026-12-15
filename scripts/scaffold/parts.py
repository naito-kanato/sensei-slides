"""図の部品のコード：本文の形・比べる・流れ図・判定・前後・カード・大きな数字・表を、表の案から build.py の行に。"""
from __future__ import annotations

import re

from .table import col, EMPTY, q, qs, sub_lines, TAG, wrap_jp

def form_code(forms: str, pts, lim: float = 0):
    """本文の形 → 部品の呼び出しの行。要点は、形の入れる所の書き方（structures.SLOTS）から入れる所に割り振る。
    入れる所が空なら TODO（書き手が埋める）。"""
    import structures
    out = []
    w = lambda t: wrap_jp(t, lim)   # noqa: E731
    keys = [k for k in structures.form_key(forms or "") if isinstance(k, str)]
    for k, ps in structures.assign(keys, list(pts)):
        ps = ps or []
        if k in ("帰結", "縦の結論"):
            pre, then = [], ""
            for p in ps:
                if "⇒" in p and not then:
                    a, _, b = p.partition("⇒")
                    if a.strip():
                        pre.append(a.strip())
                    then = b.strip()
                else:
                    pre.append(p)
            pre = pre or ["TODO 前提"]
            then = then or "TODO 帰結の一言（赤字になる）"
            if k == "帰結":
                out.append("s.lead([" + qs([y for x in pre[:3] for y in sub_lines(x, w)]) + f'], "{q(w(then))}")')
            else:
                out.append(f's.lead_down("{q(chr(10).join(pre[:3]))}", "{q(then)}")')
        elif k == "ラベル":
            # 見出しが同じ要点（「例：a」「例：b」）は1つの塊に（塊は2つまで・多くて3つ。要点を1つずつ塊にすると4つになって ERROR だった）
            groups = {}
            for p in (ps or ["TODO 見出し：説明"])[:4]:
                h, _, rest = p.partition("：")   # 半角の「:」は文字の書式 {r:…} に使うので、全角の「：」だけで分ける
                body, _, then = rest.partition("⇒")
                g = groups.setdefault(h.strip(), [[], ""])
                g[0] += sub_lines(body, w) or ["TODO 説明"]
                g[1] = then.strip() or g[1]
            for h, (bodies, then) in groups.items():
                then_arg = f', then="{q(w(then))}"' if then else ""
                out.append(f's.block("{q(h)}：", [' + qs(bodies) + f"]{then_arg})")
        elif k == "場合分け":
            pairs = [p.partition("：")[::2] for p in ps] or [("TODO 条件", "TODO 説明")]
            out.append("s.cases([" + ", ".join(f'("{q(c.strip())}", "{q(w(d.strip())) or "TODO 説明"}")' for c, d in pairs[:3]) + "])")
        elif k == "展開":
            p = ps[0] if ps else "TODO 左 → TODO 右"
            a, _, b = p.partition("→")
            out.append(f's.develop("{q(w(a.strip()))}", "{q(w(b.strip())) or "TODO 結果"}")')
            out += [f's.p("{q(x)}")   # TODO 展開に入らなかった要点（入れる所を決める）' for x in ps[1:]]
        elif k == "問い":
            for p in (ps or ["TODO 問い？⇒ TODO 確かめた結果"])[:3]:
                a, _, b = p.partition("⇒")
                out.append(f's.ask("{q(w(a.strip()))}", "{q(w(b.strip())) or "TODO 確かめた結果"}")')
        elif k == "手順":
            steps = []
            for p in ps:
                chunks = re.split(r"(?<![0-9])[0-9０-９][.．](?![0-9])\s*", p)
                steps += [x.strip() for x in (chunks[1:] if len(chunks) > 1 else chunks) if x.strip()]   # 「1.」の前（見出し）は外す
            out.append("s.numbered([" + qs([w(x) for x in (steps or ["TODO 段1", "TODO 段2"])[:5]]) + "])")
        elif k == "式の注釈":
            out.append('# TODO 式と項の注釈：s.peq(...) と s.defs(...)（references/structures.md「式の注釈」）'
                       + (f'  要点：{"／".join(ps)[:80]}' if ps else ""))
        elif k == "余り":
            out += [f's.p("{q(p)}")   # TODO 形の入れる所の書き方でない要点（入れる所に移すか、ノートへ）' for p in ps]
        else:
            out += [f's.p("{q(w(p))}")' for p in (ps or ["TODO 要点"])[:4]]
    return out


def compare_code(fig: str):
    """図の案「…：比較：A（a、b）と B（c）…」から s.compare の行。読めなければ None（TODO のまま）。"""
    body = fig.split("：", 2)[-1]
    m = re.search(r"([^（）：。、]{1,16})（([^（）]{2,80})）\s*と\s*([^（）：。、]{1,16})（([^（）]{2,80})）", body)
    if not m:
        return None
    side = lambda h, t: '("' + q(h.strip()) + '", [' + qs([x.strip() for x in re.split(r"[、／/]", t) if x.strip()][:4]) + "])"   # noqa: E731
    return f"s.compare({side(m.group(1), m.group(2))}, {side(m.group(3), m.group(4))}, y=s.cur_y + 0.3)"


def _fold(t: str, width: float, size: float = 18) -> str:
    """箱に入る幅で2行に（zemi.wrap_to）。読めなければそのまま。"""
    try:
        import zemi
        return zemi.wrap_to(t.strip(), width, size)
    except Exception:
        return t.strip()


def flow_code(fig: str):
    """図の案「…：流れ図：A → B → C」から、右の列に縦に並べる s.flow の行（比べの build.py の置き方）。読めなければ None。"""
    body = fig.split("：", 2)[-1]
    inner = [x for x in re.findall(r"[（(]([^（）()]*)[）)]", body) if re.search(r"→|⇒|->", x)]
    body = inner[0] if inner else re.sub(r"[（(][^）)]*[）)]\s*$", "", body)   # 「確かめ方（A → B → C）」はかっこの中が流れ
    body = body.strip()
    items = [x.strip(" 。") for x in re.split(r"\s*(?:→|⇒|->)\s*", body) if x.strip(" 。")]
    if not 3 <= len(items) <= 5 or any(len(x) > 24 for x in items):
        return None
    its = ", ".join('"' + q(_fold(x, 3.4)) + '"' for x in items)
    return f's.flow([{its}], x=deck.area["fig_x"] + 0.8, y=deck.area["top"], w=3.6, h=0.75, gap=0.45, size=18)'


def decision_code(fig: str):
    """図の案「…：判定の流れ図：問い1？→ はい：結論1／いいえ：問い2？→ はい：結論2／いいえ：最後」から s.decision の行。読めなければ None。"""
    body = fig.split("：", 2)[-1]
    steps = re.findall(r"([^？?：／→（(]{3,40}[？?])\s*→\s*はい\s*[：:]\s*([^／)）]{1,30})", body)
    last = re.findall(r"いいえ\s*[：:]\s*([^／？?)）]{1,30})(?:[)）]|$|。)", body)
    if not steps:   # 「問い1？→ 結論1、問い2？→ 結論2、全部いいえ → 最後」の書き方（見本の講座の書き方）
        steps = [(a.strip("、／ "), b.strip()) for a, b in re.findall(r"([^、／？?→（(：]{3,40}[？?])\s*→\s*([^、／→？?（(]{1,30})(?=[、／。）)]|$)", body)]
        last = re.findall(r"(?:全部|すべて|どれも)\s*いいえ\s*(?:→|[：:])\s*([^、／。）)]{1,30})", body)
    if not 1 <= len(steps) <= 3 or not last:
        return None
    st = ", ".join('("' + q(_fold(a, 3.0)) + '", "' + q(_fold(b, 2.2)) + '")' for a, b in steps)
    return f's.decision([{st}], "{q(_fold(last[-1], 2.2))}", x=deck.area["fig_x"] - 1.3, y=deck.area["top"], q_w=3.0, out_w=2.2)'


def _fig_body(fig: str) -> str:
    """図の案の「目的：種類：」より後ろ。「（外す理由：…）」と〔事実N〕の印は外す。"""
    body = fig.split("：", 2)[-1]
    body = re.sub(r"[（(]\s*外す理由[：:][^）)]*[）)]", "", body)
    return TAG.sub("", body).strip(" 。")


def _top_split(s: str, seps: str) -> list:
    """かっこ・かぎかっこの外にある区切り（seps のどれか）で分ける。"""
    out, cur, depth = [], "", 0
    for ch in s:
        if ch in "（(「『":
            depth += 1
        elif ch in "）)」』":
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def _head_inner(part: str):
    """「見出し（a、b）」→ ("見出し", "a、b")。かっこが無ければ (part, "")。"""
    m = re.match(r"^(.*?)[（(](.*)[）)]\s*$", part.strip())
    return (m.group(1).strip(), m.group(2).strip()) if m and m.group(1).strip() else (part.strip(), "")


def before_after_code(fig: str):
    """図の案「…：前後：A（a、b）→ B（c）」から s.before_after の行。見出しが長ければ「前」「後」を見出しに。読めなければ None。"""
    parts = _top_split(_fig_body(fig), "→⇒")
    if len(parts) != 2:
        return None
    sides = []
    for p, label in zip(parts, ("前", "後")):
        h, inner = _head_inner(p)
        lines = [x.strip() for x in re.split(r"[、／/]", inner) if x.strip()] if inner and "→" not in inner else ([inner] if inner else [])
        if len(h) > 12:
            h, lines = label, [h] + lines
        sides.append('("' + q(h) + '", [' + qs([_fold(x, 4.6, 22) for x in lines[:3]]) + "])")
    # 帯のすぐ下に置き、本文はその下へ（本文のあとに置くと、要点の多い枚で下にはみ出して高さが負になった）
    return f's.cur_y = s.before_after({sides[0]}, {sides[1]}, y=deck.area["top"] + 0.1, h=1.5).bottom + 0.4'


def cards_code(fig: str):
    """図の案「…：カード：題（見出し1＝説明1／見出し2＝説明2）」か「題（「a」「b」「c」）」から s.cards の行（2〜4枚）。読めなければ None。"""
    _, inner = _head_inner(_fig_body(fig))
    if not inner:
        return None
    if "＝" in inner:
        items = [tuple(x.strip() for x in it.split("＝", 1)) for it in _top_split(inner, "／/") if "＝" in it]
    else:
        quoted = re.findall(r"「([^」]+)」", inner)
        texts = quoted or [x.strip() for x in re.split(r"[、／/]", inner) if x.strip()]
        items = [(f"{'①②③④'[i]}", t) for i, t in enumerate(texts[:4])]
    if not 2 <= len(items) <= 4:
        return None
    its = ", ".join('("' + q(h) + '", "' + q(_fold(d, 3.4, 20)) + '")' for h, d in items)
    return f's.cards([{its}], layout="row", y=s.cur_y + 0.3, size=20)'


_KM_NUM = r"[0-9０-９][0-9０-９.,，．]*"
_KM_UNIT = r"(?:[万億千兆])?(?:%|％|倍|人|件|円|点|年|割|回|時間|分|日|か月|ヶ月|週|歳|個|社|校|本|枚|台|km|kg|m|t|℃|度|σ)?"
_KM_PRE = r"(?:約|ほぼ|およそ|最大|最小|最低|最高|少なくとも|わずか|平均)?"
_KM_CORE = rf"(?:[MＭ]\s*)?{_KM_NUM}\s*{_KM_UNIT}(?:\s*[〜~～\-－–—]\s*{_KM_PRE}{_KM_NUM}\s*{_KM_UNIT})?(?:に\s*{_KM_NUM}\s*{_KM_UNIT})?"
_KM_QUAL = r"(?:程度以上|程度以下|程度|以上|以下|未満|超え|超|前後|強|弱|近く|ほど|余り|あまり)?"
KEY_NUMBER = re.compile(rf"({_KM_PRE})({_KM_CORE})(\s*{_KM_QUAL})")


def key_number(h: str):
    """図の案の大きな数字の所（「60〜90%程度以上」「ほぼ0〜0.9%」「8割以上」「3人に1人」）→ (全体, 数字＋単位)。読めなければ None。
    範囲（〜）・単位・前の限定（約・ほぼ）・後ろの限定（程度以上・以下・未満）まで載せる。数字＋単位は、全体が大きな数字の場所に入らないときに
    大きく出す形（zemi の key_message の short。全体は説明の頭に回る）。比べの試しで、範囲と限定の付いた数字が頭の数字だけになった
    （「A〜B%程度以上」が「A」、「ほぼ0〜C%」が「0」、「N割以上」が「N割」）。"""
    m = KEY_NUMBER.search(h or "")
    return (m.group(0).strip(), m.group(2).strip()) if m else None


def key_message_code(fig: str):
    """図の案「…：大きな数字：17%（説明の一言）」から s.key_message の行（帯の下に置き、本文はその下へ）。読めなければ None。"""
    h, inner = _head_inner(_fig_body(fig))
    got = key_number(h)
    if not got:
        return None
    full, short = got
    sub = f', sub="{q(_fold(inner, 9.0, 22))}"' if inner else ""
    alt = f', short="{q(short)}"' if short != full else ""
    return f's.cur_y = s.key_message("{q(full)}"{sub}{alt}, y=deck.area["top"] + 0.1).bottom + 0.45'


LABEL_CUT = re.compile(r"(?:から|まで|より|の|は|が|を|で|に|と|・|、|／)")


def split_label(lab: str) -> str:
    """入らない行ラベルを2行に：真ん中にいちばん近い助詞・区切りの後ろで折る（「放射線だから／危険説」）。無ければ半分で。"""
    cuts = [m.end() for m in LABEL_CUT.finditer(lab) if 2 <= m.end() <= len(lab) - 2]
    i = min(cuts, key=lambda c: abs(c - len(lab) / 2)) if cuts else (len(lab) + 1) // 2
    return lab[:i] + "\n" + lab[i:]


CELL_CUT = "、・，,がはをにでの"   # 「も・と・か」は語の中にも多い（もっと・ところ）ので切らない


def fold_cell(t: str, width: float, size: float = 16) -> str:
    """表のセルの文を、箱の中の幅（in）に入る長さで、助詞・区切りの後ろで折る。最後の行が1字だけにならないように。
    英字だけの文（空白で語を区切る言語）は折らずに返す（PowerPoint が語の切れ目で折る）。"""
    t = (t or "").strip()
    if "\n" in t or not re.search(r"[ぁ-んァ-ヶ一-龥]", t):
        return t
    n = max(3, int(width / (size / 72.0)))
    out = []
    while len(t) > n:
        # 助詞が続く所（では・には）はその後ろで。余りが1行に入る切り方があれば、行の長さがそろうほうを選ぶ
        cands = [i + 1 for i, ch in enumerate(t[:n]) if i + 1 >= 2 and t[i + 1:i + 2] not in CELL_CUT
                 and (ch in CELL_CUT or ch == " " or t[max(0, i - 1):i + 1] in ("から", "まで", "より"))]
        kj, hr = r"[一-龥ァ-ヶーA-Za-z0-9]", r"[ぁ-ん]"
        if not cands:   # 助詞で切れなければ、語の始まり（ひらがなから漢字に変わる所）で。それも無ければ漢字の語の終わりで
            cands = [i + 1 for i in range(1, min(n, len(t) - 1)) if re.match(hr, t[i]) and re.match(kj, t[i + 1])] \
                or [i + 1 for i in range(1, min(n, len(t) - 1)) if re.match(kj, t[i]) and re.match(hr, t[i + 1])]
        fit = [c for c in cands if len(t) - c <= n]
        k = min(fit, key=lambda c: max(c, len(t) - c)) if fit else max(cands) if cands else n
        if len(t) - k < 2:
            k = len(t) - 2
        out.append(t[:k].strip())
        t = t[k:].strip()
    return "\n".join(out + [t])


def table_code(fig: str, beside: bool = True):
    """図の案「…：表：列1×列2（行1＝セル／行2＝セル）」（セルが2つ以上なら「｜」で区切る）から s.table の行。
    行の中身が無ければ None（担当が中身を考えることになるので、設計メモに書く）。"""
    h, inner = _head_inner(_fig_body(fig))
    rows = [tuple(x.strip() for x in it.split("＝", 1)) for it in _top_split(inner, "／/") if "＝" in it] if inner else []
    if len(rows) < 2:
        return None
    header = [x.strip() for x in re.split(r"[×xX]", h) if x.strip()] or ["", ""]
    ncell = max(len(c.split("｜")) for _, c in rows)
    total = 5.4 if beside else 11.5
    # 行ラベルの列は、いちばん長いラベルが1行に入る幅に（固定幅だと7〜8字のラベルが1字だけ次の行に落ちた。比べの8本で18回）
    need = max(len(lab) for lab, _ in rows[:7]) * 16 / 72 * 1.05 + 0.35
    label_w = round(min(max(1.5 if beside else 1.8, need), total * 0.42), 2)
    col_w = round((total - label_w) / ncell, 2)
    rows = [(split_label(lab) if len(lab) * 16 / 72 * 1.05 + 0.35 > label_w else lab, c) for lab, c in rows]
    cells = [(lab, [fold_cell(c, col_w - 0.34, 16) for c in cell.split("｜")]) for lab, cell in rows[:7]]
    nl = max(c.count("\n") + 1 for _, cs in cells for c in cs)   # 行の高さは、いちばん行の多いセルに合わせる（固定だと2行のセルが重なった）
    row_h = round(0.2 + 0.28 * nl, 2)
    rr = ", ".join('("' + q(lab) + '", [' + qs(cs) + "])" for lab, cs in cells)
    x, y = ('deck.area["fig_x"] - 0.7', 'deck.area["top"]') if beside else ('deck.area["x"]', "s.cur_y + 0.3")
    return f"s.table({x}, {y}, {col_w}, {row_h}, [{qs(header[:ncell + 1])}], [{rr}], label_w={label_w}, size=16)"


PART_CODE = {"s.compare": compare_code, "s.flow": flow_code, "s.decision": decision_code,
             "s.before_after": before_after_code, "s.cards": cards_code, "s.key_message": key_message_code, "s.table": table_code}
PART_FORMS = {   # スクリプトが読める書き方（check_memo が、読めない図の案を ✘ にするときに出す）
    "s.compare": "違い：比較：A（a、b）と B（c、d）",
    "s.flow": "流れ：流れ図：A → B → C（3〜5段）",
    "s.decision": "判定：判定の流れ図：問い1？→ はい：結論1／いいえ：問い2？→ はい：結論2／いいえ：最後",
    "s.before_after": "違い：前後：A（a、b）→ B（c、d）",
    "s.cards": "並び：カード：題（見出し1＝説明1／見出し2＝説明2／見出し3＝説明3）",
    "s.key_message": "印象：大きな数字：17%（説明の一言）",
    "s.table": "観点：表：列1×列2（行1＝セル／行2＝セル。セルが2つ以上なら「｜」で区切る）",
}


def part_name(fig: str):
    import figplan
    ppt = figplan.pptx_part(fig) if fig not in EMPTY else None
    return ppt.split("（")[0].strip() if ppt else None


def unbuildable(rows) -> list:
    """[(枚, 部品, 書き方)]：PowerPoint の部品で組む図の案のうち、スクリプトが読めない物（担当が手で組むことになる）。"""
    out = []
    for r in rows:
        fig = col(r, "図で見せるもの", "図")
        name = part_name(fig)
        if name in PART_CODE and PART_CODE[name](fig) is None:
            out.append((r["#"], name, PART_FORMS[name]))
    return out
