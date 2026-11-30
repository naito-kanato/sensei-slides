"""本文の折り返しの決まり（scaffold の下ごしらえと zemi の組むときの折り返し、check_layout の検査で同じものを使う）。

読みやすい折り返しは、文節の切れ目で折り、語の途中で折らないこと。前は幅だけで折る所があり、
「動かない f／電子」「下ゲート／に届く」「R98,46／は約5.2 kΩ」のように、語の途中や助詞の前で切れていた（2026-11-30）。

break_rank(s, i)：s[:i] と s[i:] の間で折るときの良さ。
  3 ＝ 句読点・中黒・かっこ閉じ・「：」の後ろ（いちばん良い）
  2 ＝ 助詞の後ろ（次が漢字・カタカナ・英数）、語と語の間の空白
  1 ＝ 文字の種類が変わる所（ひらがなの送りの後ろに次の語、漢字とカタカナの境など）
  0 ＝ 語の中（漢字の続き・カタカナの続き・送りがな・助詞の前）。ほかに折れる所が無いときだけ
 -1 ＝ 折らない（行頭禁則・行末禁則・英数の語の中・数と単位の間・短い記号と次の語の間・「約」と数の間）
hang(text)：折った2行目以降の頭に付ける字下げ（「⇒」「・」の後ろ、「見出し：」の後ろにそろえる）。
"""
import math
import re

NO_START = set("、。，．,.・：；？！?!:;)）]］}｝」』】ー〜～ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮ")
NO_END = set("([｛〔〈《「『【（［{")
BREAK_AFTER = set("、。，,・）」』】：；!！?？")
PARTICLES = ("では", "には", "とは", "から", "まで", "より", "ので", "のに", "ほど", "など", "が", "を", "に", "は", "で", "と", "も", "へ", "や", "の")
LEADING_PARTICLES = ("か", "なら", "だけ", "しか", "って")   # 行頭に来ると読みにくい語（助詞のほか）
MARKS = ("⇒", "→", "・", "□", "☐", "•")
UNIT = re.compile(r"^(?:[kMGTmµμnp]?(?:V|A|Ω|Hz|m|s|g|eV|W|J|Pa|F)|K|T|mK|%|％|℃|°C?|min|h|rpm|dB|ppm|wt%|mol)(?![A-Za-z0-9])")   # 1字の C・H・S・L・M は記号と紛れるので入れない
NUM_KANJI = set("万億兆千百十分倍割個人件回度年月日時秒枚本台点名")
PREFIX_NO_BREAK = set("約計各第毎")


def kind(c: str) -> str:
    if not c:
        return ""
    o = ord(c)
    if c in " 　":
        return "sp"
    if 0x3041 <= o <= 0x309F:
        return "hira"
    if 0x30A0 <= o <= 0x30FF or c == "ー":
        return "kata"
    if 0x4E00 <= o <= 0x9FFF or c in "々〆":
        return "kanji"
    if c.isascii() and (c.isalnum() or c in ".,'%+-_/^=<>"):
        return "latin"
    if c in "µμΩÅ°℃αβγδεθλνπρστφψωΔΣΦΨΓ²³⁻⁺₀₁₂₃":
        return "latin"
    return "other"


def _tok_left(s: str, i: int) -> str:
    m = re.search(r"(\S+)[ 　]*$", s[:i])
    return m.group(1) if m else ""


def _tok_right(s: str, i: int) -> str:
    m = re.match(r"[ 　]*(\S+)", s[i:])
    return m.group(1) if m else ""


def _short_symbol(t: str) -> bool:
    """「f」「V」「Cp」「T1」のような短い英字の記号（日本語の文の中で次の語にくっつく）。"""
    return 0 < len(t) <= 3 and all(kind(c) == "latin" for c in t) and any(c.isalpha() for c in t)


def break_rank(s: str, i: int) -> int:
    if i <= 0 or i >= len(s):
        return -1
    a, b = s[i - 1], s[i]
    if b in NO_START or a in NO_END:
        return -1
    ka, kb = kind(a), kind(b)
    if a in ",." and kind(s[i - 2] if i >= 2 else "") == "latin" and kb == "latin":
        return -1                         # 「R98,46」「10.3」の中
    if a in "）」』】" and kb == "hira":
        return 0                          # 「（…）と」の助詞を行頭にしない
    if a == "・" and i >= 2 and kind(s[i - 2]) == "latin" and kb == "latin":
        return 0                          # 「14 T・νf」の中点（記号どうし）
    if a in BREAK_AFTER:
        return 3
    if ka == "sp" or kb == "sp":
        lt, rt = _tok_left(s, i), _tok_right(s, i)
        if not lt or not rt:
            return -1
        if re.search(r"[0-9]$", lt) and UNIT.match(rt):
            return -1                     # 数と単位（10.3 kΩ・5 mV）
        jp_right, jp_left = kind(rt[0]) in ("hira", "kanji", "kata"), kind(lt[-1]) in ("hira", "kanji", "kata")
        if _short_symbol(lt) and jp_right:
            return -1                     # 「f 電子」「V で」「Cp が」
        if kind(rt[0]) == "hira":
            return 0                      # 「R19,46 は」の「は」を行頭にしない
        if jp_left and _short_symbol(rt):
            return 1                      # 「混成 V」の前
        return 2
    if ka == "latin" and kb == "latin":
        return -1
    if ka == "latin" and a.isdigit() and b in NUM_KANJI:
        return -1                         # 1万・3倍
    if a in PREFIX_NO_BREAK and (kb == "latin"):
        return -1                         # 約10
    if ka == "hira":
        if kb == "hira":
            return 0
        if any(s[:i].endswith(p) for p in PARTICLES[:-1]):
            return 2
        return 1                          # 「の」の後ろ・送りがなの後ろ
    if kb == "hira":
        return 0                          # 送りがな・助詞の前
    if ka == kb:
        return 0                          # 漢字の続き・カタカナの続き
    return 1


def _vis_split(raw: str, i: int):
    """書式の印 {r:…} の入った文字列の、i の前後の見える文字列。"""
    strip = lambda t: re.sub(r"\{[a-z]+:|\}", "", t)   # noqa: E731
    return strip(raw[:i]), strip(raw[i:])


def raw_rank(raw: str, i: int) -> int:
    """書式の印の入った文字列での break_rank。印「{r:」の中では折らない。"""
    for m in re.finditer(r"\{[a-z]+:", raw):
        if m.start() < i < m.end():
            return -1
    left, right = _vis_split(raw, i)
    if not left or not right:
        return -1
    return break_rank(left + right, len(left))


def hang(text: str, sp: str = "　") -> str:
    """折った2行目以降の頭の字下げ：元の行の頭の空白に、「⇒」「・」「1.」の後ろか「見出し：」の後ろにそろえる分を足す。"""
    vis = re.sub(r"\{[a-z]+:|\}", "", text)
    lead = vis[:len(vis) - len(vis.lstrip(" 　"))]
    rest = vis[len(lead):]
    if rest.startswith(MARKS) or re.match(r"^\d+[.．]\s", rest):
        return lead + sp + (" " if rest[1:2] == " " else "")   # 「⇒ 」の半角の空白の分もそろえる
    m = re.match(r"^([^：。、]{1,10})：(?=\S)", rest)
    if m:
        return lead + sp * math.ceil(_width(m.group(0)))
    return lead


def _width(t: str) -> float:
    return sum(0.5 if (c.isascii() or c in " ") else 1.0 for c in t)


def wrap(text: str, lim: float, width=_width, sp: str = "　") -> str:
    """lim（全角に直した字数）を超える行を、break_rank の良い所で折る（字下げは hang）。最後の行が短すぎれば少し詰めて折り直す。"""
    out = []
    for line in text.split("\n"):
        out.append(_wrap_line(line, lim, width, sp))
    return "\n".join(out)


def _wrap_line(line: str, lim: float, width, sp: str) -> str:
    vis = lambda t: re.sub(r"\{[a-z]+:|\}", "", t)   # noqa: E731
    if not lim or width(vis(line)) <= lim:
        return line
    ind = hang(line, sp)

    def greedy(L):
        rows, s, first = [], line, True
        for _ in range(12):
            cap = L if first else L - width(ind)
            if width(vis(s)) <= cap:
                break
            best, best_key = None, None
            for i in range(1, len(s)):
                w = width(vis(s[:i]))
                if w > cap:
                    break
                r = raw_rank(s, i)
                if r < 0 or w < cap * 0.4:
                    continue
                key = (r if w >= cap * 0.55 else r - 2, i)
                if best_key is None or key > best_key:
                    best, best_key = i, key
            if best is None:   # 折れる所が無い：入る所で切る
                best = max(1, next((i for i in range(1, len(s)) if width(vis(s[:i])) > cap), len(s)) - 1)
            rows.append(s[:best].rstrip())
            s = s[best:].lstrip(" 　")
            first = False
        rows.append(s)
        return rows

    rows = greedy(lim)
    if len(rows) >= 2 and width(vis(rows[-1])) < lim * 0.3:   # 最後の行が短い：少し詰めて、行数が増えなければそちら
        for k in (0.9, 0.8):
            alt = greedy(lim * k)
            if len(alt) == len(rows) and width(vis(alt[-1])) > width(vis(rows[-1])):
                rows = alt
                break
    return ("\n" + ind).join(rows)


def bad_breaks(lines) -> list:
    """組んだ行の並びで、語の途中・助詞の前・数と単位の間で折れている所（前の行の終わり｜次の行の頭）。"""
    out = []
    for a, b in zip(lines, lines[1:]):
        a2, b2 = a.rstrip(" 　"), b.lstrip(" 　")
        if not a2 or not b2 or a2.endswith(MARKS) or b2.startswith(MARKS):
            continue   # 次の行が「・」「⇒」で始まるのは新しい項目（折り返しではない）
        # 行ごとに別の項目を並べた枠もあるので、はっきり悪い所だけ：折らない所（-1）か、漢字・カタカナ・記号の後ろでひらがなが行頭
        sep = " " if kind(a2[-1]) == "latin" and kind(b2[0]) == "latin" else ""   # 英数どうしの行は空白で分かれていたとみる
        r = break_rank(a2 + sep + b2, len(a2) + len(sep))
        if r < 0 or (kind(a2[-1]) != "hira" and b2.startswith(PARTICLES + LEADING_PARTICLES)):
            out.append(f"{a2[-6:]}｜{b2[:6]}")
    return out
