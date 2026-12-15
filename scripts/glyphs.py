"""論文 PDF の文の、数式の記号の字形の化けを見つけ、安全なものだけを直す（pdf_pages.py text・extract と excerpt.py が使う）。

一部の出版社の PDF（APS の論文誌など）では、数式の記号が別の字として取り出される。
    ¼ → =    þ → +    ð … Þ → ( … )    =（すき間なしで、字と字の間）→ /（分数のスラッシュ）
    ½ � → [ ]    pffiffi… → 根号 √    ˆρ → ρ̂    _f → ḟ
論文全体に「 ¼ 」「 þ 」「ð…Þ」の型が2つ以上あるときだけ、この化けがある論文として扱う（APS 型）。
APS 型の論文では、取り違えのおそれが小さい ¼ þ ð…Þ = を直す。直すのは1字を1字に置き換えるだけ（行・字の位置は変わらない）。
  - URL・www・?・& を含む語の = は直さない（?c=11247 など）
  - あとに英語の語が続く ¼（「¼ of」：4分の1かもしれない）は直さない
  - 語の中の þ・組にならない ð Þ（人の名前の字かもしれない）は直さない
直さないもの（½ � 根号 アクセント、残った ¼ þ ð Þ）は「△字形」として、頁と行を出す。頁の画像で確かめてから値・式を写す。
APS 型でない論文の ¼（4分の1）や人の名前の þ ð Þ は直さず、根号の化けだけを疑いとして出す。

    import glyphs
    pages, info = glyphs.fix_pages(pages)          # info = {"aps": bool, "fixed": {"¼→=": 3, …}, "enabled": bool}
    for line in glyphs.report(pages, info): print(line)
"""
from __future__ import annotations

import re

MARK = "△字形"
HOW = "頁の画像（pdf_pages.py extract の pNN.png）で確かめてから、値・式を写す"
OFF_FLAG = "--no-glyph-fix"
REPORT_MAX = 20          # 疑いの行を出す数の上限（残りは「ほか N 行」）

# 論文が APS 型かを決める型（演算子として前後に空白がある ¼ と þ、組になる ð…Þ）
STRONG = [re.compile(r"(?:^|\s)¼\s"), re.compile(r"\sþ\s"),
          re.compile(r"ð[^ðÞ\s]{1,40}Þ(?![a-zß-ÿ])")]
ROOT = re.compile(r"p?f*(?:iffi){2,}f?|pffiffi\w*")
LOWER_WORD = re.compile(r"[ \t]*[a-z]{2,}\b")
URL_BEFORE = re.compile(r"(?:https?://|www\.)\S*\s?$")


def is_aps(texts) -> bool:
    """文の並び（頁ごとなど）の全体で、APS の字形の化けの型が2つ以上あるか。"""
    n = 0
    for t in texts:
        for r in STRONG:
            n += len(r.findall(t or ""))
        if n >= 2:
            return True
    return False


def _token(t: str, i: int) -> tuple[int, str]:
    """位置 i を含む、空白で区切った語（語の始まり, 語）。"""
    a = i
    while a > 0 and not t[a - 1].isspace():
        a -= 1
    b = i
    while b < len(t) and not t[b].isspace():
        b += 1
    return a, t[a:b]


def fix_text(t: str) -> tuple[str, dict]:
    """APS 型の論文の文（1頁など）で、安全に直せる化けを直す。（直した文, {"¼→=": 回数, …}）。字数は変わらない。"""
    n: dict = {}

    def cnt(k):
        n[k] = n.get(k, 0) + 1

    # = → /：すき間のない = で、両側が字・数字・かっこのとき（URL の ?a=b は残す）
    out = list(t)
    for i, c in enumerate(t):
        if c == "=" and 0 < i < len(t) - 1:
            prev, nxt = t[i - 1], t[i + 1]
            okp = prev.isalnum() or prev in ")]}Þ�"
            okn = nxt.isalnum() or nxt in "([{ð½−-"
            if not (okp and okn):
                continue
            start, tok = _token(t, i)
            url = ("://" in tok or "www." in tok or "?" in tok or "&" in tok
                   or bool(URL_BEFORE.search(t[max(0, start - 80):start])))
            if not url:
                out[i] = "/"
                cnt("=→/")
    t = "".join(out)

    # ¼ → =（あとに英語の語が続く「¼ of」などは、4分の1かもしれないので残す）
    out = list(t)
    for i, c in enumerate(t):
        if c == "¼" and not LOWER_WORD.match(t, i + 1):
            out[i] = "="
            cnt("¼→=")
    t = "".join(out)

    # þ → +（前が字でなく、あとが小文字でないとき。語の中の þ は残す）
    out = list(t)
    for i, c in enumerate(t):
        if c == "þ":
            prev = t[i - 1] if i else " "
            nxt = t[i + 1] if i + 1 < len(t) else " "
            if not prev.isalpha() and not nxt.islower():
                out[i] = "+"
                cnt("þ→+")
    t = "".join(out)

    # ð … Þ → ( … )：組になるものだけ。Þ のあとに小文字が続く（Þór のような語の頭）ものは組にしない
    chars = list(t)
    stack, pairs = [], []
    for i, c in enumerate(chars):
        if c == "ð":
            stack.append(i)
        elif c == "Þ":
            nxt = chars[i + 1] if i + 1 < len(chars) else " "
            if stack and not nxt.islower() and i - stack[-1] <= 120:
                pairs.append((stack.pop(), i))
    for a, b in pairs:
        chars[a], chars[b] = "(", ")"
        cnt("ð Þ→( )")
    return "".join(chars), n


def suspects(line: str, aps: bool = True) -> list[str]:
    """直していない化けの疑い（ラベルの並び）。aps=False（APS 型でない論文）では、根号の化けだけを見る。"""
    t = line or ""
    out = []
    if ROOT.search(t):
        out.append("根号（pffi…）")
    if not aps:
        return out
    if "¼" in t:
        out.append("¼（= か 1/4）")
    if "þ" in t:
        out.append("þ（+）")
    if "ð" in t or "Þ" in t:
        out.append("ð Þ（かっこ）")
    if "½" in t or "�" in t:
        out.append("½ �（[ ]）")
    if re.search(r"ˆ\S", t):
        out.append("ˆ（ハット）")
    if re.search(r"(?:^|\s)_[A-Za-zα-ω]", t):
        out.append("_（上の点）")
    return out


def fix_pages(pages, enabled: bool = True):
    """頁ごとの文の並びに当てる。（直した頁の並び, {"aps": APS 型か, "fixed": {種類: 回数}, "enabled": 直すか}）。
    enabled=False なら直さず、見つけるだけ（疑いは report で出る）。"""
    pages = list(pages)
    aps = is_aps(pages)
    total: dict = {}
    if aps and enabled:
        for k, p in enumerate(pages):
            pages[k], n = fix_text(p or "")
            for key, v in n.items():
                total[key] = total.get(key, 0) + v
    return pages, {"aps": aps, "fixed": total, "enabled": enabled}


def scan(pages, aps: bool):
    """疑いの残る行：[(頁, 行, [ラベル], 行の文)]。頁は1から、行は頁の文の先頭の空白を除いてから1から数える（pNN.txt の行）。"""
    out = []
    for p, page in enumerate(pages, 1):
        body = (page or "").strip()
        for k, line in enumerate(body.splitlines(), 1):
            s = suspects(line, aps)
            if s:
                out.append((p, k, s, line.strip()))
    return out


def locate(piece: str, text: str, aps: bool):
    """抜き出し（excerpt.py の1つの範囲）の中の疑いの行を、資料全体（頁は \\f 区切り）の頁と行で。[(頁, 行, [ラベル], 行の文)]。"""
    out, seen = [], set()
    for line in (piece or "").splitlines():
        s = suspects(line, aps)
        if not s or not line.strip() or line.strip() in seen:
            continue
        seen.add(line.strip())
        pos = text.find(line.strip())
        if pos < 0:
            out.append((0, 0, s, line.strip()))
            continue
        page_no = text.count("\f", 0, pos) + 1
        start = text.rfind("\f", 0, pos) + 1
        lead = len(text[start:pos]) - len(text[start:pos].lstrip())
        out.append((page_no, text.count("\n", start + lead, pos) + 1, s, line.strip()))
    return out


def summary(info: dict, how_off: str = OFF_FLAG) -> str:
    """直したかどうかの1行（APS 型でなければ空）。"""
    if not info.get("aps"):
        return ""
    if info.get("fixed"):
        return ("字形：数式の記号の化け（APS 型）を直した：" + "・".join(f"{k} {v}" for k, v in sorted(info["fixed"].items()))
                + f"（直さないなら {how_off}）")
    if not info.get("enabled", True):
        return f"字形：数式の記号の化け（APS 型）がある。{how_off} で直さずにいる（疑いは {MARK} の行）"
    return ""


def lines(found, limit: int = REPORT_MAX) -> list[str]:
    """疑いの行を「△字形 p3・12行：根号（pffi…）｜行の文」の形で。"""
    out = []
    for p, k, s, line in found[:limit]:
        where = f"p{p}・{k}行" if p else "頁不明"
        out.append(f"{MARK} {where}：{'・'.join(s)}｜{line[:70]}")
    if len(found) > limit:
        out.append(f"{MARK} ほか {len(found) - limit} 行")
    return out


def report(pages, info: dict, how_off: str = OFF_FLAG, limit: int = REPORT_MAX) -> list[str]:
    """直したかどうかの1行と、疑いの行（頁・行つき）。どちらも無ければ空。"""
    out = [x for x in [summary(info, how_off)] if x]
    found = scan(pages, info.get("aps", False))
    if found:
        out.append(f"{MARK}（数式の記号の化けの疑い {len(found)} 行。{HOW}）：")
        out += lines(found, limit)
    return out
