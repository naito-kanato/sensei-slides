"""読み上げ原稿（notes.md）の確認。渡す前の確認（check_done.py）が呼ぶ。単独でも走らせられる。

    python <skill>/scripts/check_notes.py <work>          # <work>/notes.md と、構成案（outline.md）か設計メモ（memo.md）

確かめること
  ✘ 手当ての抜け：構成案・設計メモの「引っかかりへの手当て」で、原稿に回すと書いた枚（行に「原稿」とある [番号]）について、
     notes.md のその枚に、手当ての中身が入っているか。中身は行の中のかぎかっこで見る：
       - 「原稿で「…」」「原稿で〇〇を「…」と言う」の「…」：その言い回し（7割以上が続けて一致）が原稿にある
       - 「用語「…」」（「用語の穴「…」」も可）の語：その語が原稿にある（本文で手当てした語は、スライドに書いてあればよい）
     かぎかっこの無い行は数えない（何を言うかを書いていないので確かめられない。手当ては「…」で書く）
  ✘ 補足の札の位置：「（資料外の補足）」「（教科書外の補足）」の札が行（段落）の途中にある。札は「※（資料外の補足）…」の行か、段落の頭に置く
     （文の途中の札は原稿のページで札にならず、そのままの文字で読む人の目に残る）
  ✘ 本文の手当ての抜け（組んだあと、スライドの文字を渡されたときだけ。make_deck・渡す前の確認）：手当ての行の「→」より後ろの
     「本文に「…」」「要点に「…」」「括弧で「…」」の中身（語が3つ以上）が、スライドの文字にも原稿にも無い（本文を縮めて消えた）
  △ 書き方の目安（読み上げやすさ。決めるのは人）
       - 1文が 90字を超える（読み上げで息が続かない。2文に分ける）
       - 中身の無いつなぎだけの文（「では次に。」「次のスライドです。」など。次の枚で何を見るかを言う）
       - 原稿全体の長さが、発表時間（構成案の ## オプション の「発表時間」）に比べて多すぎる・少なすぎる（1分 300字の目安で ±40%）
       - 1枚あたりの原稿が少ない本文の枚（ゼミは 発表時間×300字÷本文の枚数 の半分、講座は 240字に届かない。字数は句読点・空白を除いて数える）
  言語（設定の「言語」）が空白で語を区切る言語（英語など）なら、字数の代わりに語数で見る：1文 40語、1分 150語、講座の1枚の下限 120語
  （日本語の原稿1字が英語の約0.5語。scripts/language.py）
"""
from __future__ import annotations

import re
import sys
import zipfile
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from pptx.exc import PythonPptxError

import language as LG   # scripts/ の中の部品（スクリプトとして走らせても、同じフォルダから import しても見つかる）

SENT_MAX = 90            # 1文の長さの目安（字）
LEN_TOL = 0.4            # 発表時間との釣り合いの幅（読み上げの速さは language.per_min：日本語 1分 300字・語で数える言語 150語）
NOTE_LOW_SHARE = 0.5     # 発表の本文の枚の原稿の床：1枚あたりの目安（発表時間×速さ÷本文の枚数）のこの割合に届かない枚は △
MATCH_SHARE = 0.7        # 中身の語の無い言い回し（かな・記号だけ）は、続けて一致する部分がこの割合以上なら入っているとみなす
NOTE_MIN_COURSE = 240    # 講座の本文の枚の原稿の床：これより少ない枚は △（句読点・空白を除いた字数。見本の講座は 250〜450字）。
                         # 目安（書く量）は check_memo.SCRIPT_AIM で、これは目安とは別の「切ったら知らせる」線
SENT_MAX_WORDS = 40      # 語で数える言語の1文の長さの目安（語）
WORD_RATIO = 0.5         # 日本語の原稿1字 → 語で数える言語の語数（見本の講座を英語にした原稿で 0.5）
EMPTY_LINK = re.compile(r"^(では|それでは|続いて|次に|次は)?[、,]?\s*(次の(スライド|ページ)(です|に(進みます|行きます|移ります))|次に(進みます|行きます|移ります)|"
                        r"次のスライドをご覧ください|では次に|それでは次に)[。．]?$")
QUOTE = re.compile(r"「([^「」]{2,})」")
QUOTE_BEFORE = re.compile(r"「([^「」]{2,})」\s*[（(]\s*原稿\s*[）)]")   # 言い回しのあとに（原稿）と書く形
# 読み上げる原稿に残った作業のメモ（書き手が迷った所は返答に書く。※の行も聞き手に見える）
EMPTY_LINK_EN = re.compile(r"^(so,?\s*|now,?\s*|okay,?\s*)?(next slide|on to the next slide|let'?s (move on|go to the next slide|move to the next slide)"
                           r"|moving on|here is the next slide|this is the next slide)[.!]?$", re.I)
# 資料外の補足の札（「※（資料外の補足）…」の行、講座の講師のまとめは段落の頭。steps.md「原稿のモード」）。英語などの原稿は ※ (Not from the source)
SIDE_TAG = re.compile(r"[（(]\s*(?:資料外の補足|教科書外の補足|Not from the source)\s*[）)：:]", re.I)
WORK_MEMO = re.compile(r"TODO|note to self|check the source|not sure (if|whether) the (paper|source)|ノートへ[:：]|抜き出し|出典を確かめ|確かめてから話して|確認できていません|仕上げ(役|段階)|書き手|カードの|手元の資料に(は)?(ありません|ない|無い)")


def _norm(s: str) -> str:
    return re.sub(r"[\s、。，．,.・「」『』（）()\-－—]", "", s or "")


def _care_section(text: str):
    m = re.search(r"^##\s*\d*\.?\s*引っかかりへの手当て.*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def care_items(text: str):
    """[(スライド番号, [原稿で言う言い回し], [用語の穴の語], 行)]：手当ての節の、原稿に回すと書いた行。"""
    out = []
    for line in _care_section(text).splitlines():
        m = re.match(r"\s*[-*]\s*\[\s*(\d+)\s*\](.*)", line)
        if not m or "原稿" not in m.group(2):
            continue
        body = m.group(2)
        say = []
        for part in re.split(r"(?=原稿)", body)[1:]:        # 「原稿」より後ろのかぎかっこ（次の「本文」までの間）
            part = re.split(r"本文[にでの]", part)[0]
            say += QUOTE.findall(part)
        say += [q for q in QUOTE_BEFORE.findall(body) if q not in say]   # 「…」（原稿）の形（根の言い直しの行）
        terms = []
        for t in re.findall(r"用語(?:の穴)?((?:「[^「」]+」)+)", body):
            terms += QUOTE.findall(t)
        out.append((int(m.group(1)), say, terms, line.strip()))
    return out


WORD = re.compile(r"[一-龥々]{2,}|[ァ-ヶー]{2,}|[A-Za-z]{2,}|\d+(?:\.\d+)?")
WORD_SHARE = 0.6         # 言い回しの中身の語のうち、原稿にあればよい割合（言い方を変えてよい）


def _contains(hay: str, needle: str) -> bool:
    """needle の中身が hay にあるか：そのまま入っているか、中身の語（漢字・カタカナの2字以上の語、英字、数）の6割以上が入っている。"""
    h, n = _norm(hay).lower(), _norm(needle).lower()
    if not n or n in h:
        return True
    words = set(WORD.findall(needle))
    if not words:
        m = SequenceMatcher(None, h, n, autojunk=False).find_longest_match(0, len(h), 0, len(n))
        return m.size >= MATCH_SHARE * len(n)
    return sum(w.lower() in hay.lower() for w in words) >= WORD_SHARE * len(words)


def _in_any(phrase: str, *texts: str) -> bool:
    """phrase の中身が、texts のどれかにある（_contains のゆるさで）。手当ての抜けの2つの確かめが共通に使う。"""
    return any(_contains(t, phrase) for t in texts)


def missing_care(plan_text: str, notes: dict, slide_texts: dict | None = None):
    """[(番号, 足りないもの)]：手当てで原稿に回すと書いたのに、原稿（とスライド）に中身が無い。"""
    out = []
    for n, say, terms, line in care_items(plan_text):
        note = notes.get(n, "")
        lack = [f"「{s}」" for s in say if not _in_any(s, note)]
        lack += [f"用語「{t}」" for t in terms if not _in_any(t, note, (slide_texts or {}).get(n, ""))]
        if lack:
            out.append((n, "・".join(lack)))
    return out


# 本文の側の手当て：手当ての行の「→」より後ろの「本文に「…」」「要点に「…」」「括弧で「…」」（「…」を括弧で）。
# 本文を縮めると消えやすいので、組んだあとに、スライドの文字か原稿のどちらかに中身があるかを見る（_contains と同じゆるさ）。
# 過去のデッキで測った（42本・186件）：スライドにも原稿にも無いと出たのは3件で、どれも言い換えて入っていた（中身の語が2つ以下の
# 短い言い回し）。中身の語が3つ以上の言い回しだけを見る
BODY_CARE = re.compile(r"(?:(?:本文|要点)(?:の(?!図)[^「」、。→]{0,14})?に\s*(?:括弧で|括弧)?|括弧(?:で|に|の一言)?\s*[：:]?)\s*「([^「」]{2,})」"
                       r"|「([^「」]{2,})」\s*を\s*括弧で")
BODY_CARE_MIN_WORDS = 3


def _after_arrow(body: str) -> str:
    """手当ての行の、かぎかっこの外の最初の「→」より後ろ（無ければ全部）。前は穴の説明で、今の本文の言葉を引くことがある。"""
    depth = 0
    for k, ch in enumerate(body):
        if ch == "「":
            depth += 1
        elif ch == "」":
            depth = max(0, depth - 1)
        elif ch == "→" and depth == 0:
            return body[k + 1:]
    return body


def body_care_items(text: str):
    """[(スライド番号, 言い回し)]：手当ての節で、本文の側に入れると書いた言い回し（中身の語が3つ以上のもの）。
    「原稿」「ノート」「※」と同じ区切りの中の言い回しは原稿の側（care_items が見る）なので除く。"""
    out = []
    for line in _care_section(text).splitlines():
        m = re.match(r"\s*[-*]\s*\[\s*(\d+)\s*\](.*)", line)
        if not m:
            continue
        care = _after_arrow(m.group(2))
        for q in BODY_CARE.finditer(care):
            if re.search(r"原稿|ノート|※", re.split(r"[、。；;／/]", care[:q.start()])[-1]):
                continue
            phrase = re.sub(r"〔[^〕]*〕|★|\{r:|\}", "", q.group(1) or q.group(2)).strip()
            item = (int(m.group(1)), phrase)
            if len(set(WORD.findall(phrase))) >= BODY_CARE_MIN_WORDS and item not in out:
                out.append(item)
    return out


def missing_body_care(plan_text: str, notes: dict, slide_texts: dict):
    """[(番号, 言い回し)]：本文の側の手当ての中身が、その枚のスライドの文字にも原稿にも無い（ほかの枚に移したものは通す）。"""
    out = []
    for n, phrase in body_care_items(plan_text):
        if _in_any(phrase, *slide_texts.values(), *notes.values()):   # その枚になくても、ほかの枚に移したものは通す
            continue
        out.append((n, phrase))
    return out


# slide_texts が pptx を開けないときに出す例外（無い・壊れた zip・python-pptx が読めない形）。呼ぶ側はこれを受けて「確かめなかった」と出す
UNREADABLE = (OSError, zipfile.BadZipFile, KeyError, PythonPptxError)


def slide_texts(pptx) -> dict:
    """スライド番号 → その枚の文字（文字の枠・グループの中・表のセル）。
    開けなければ UNREADABLE の例外のまま（前は None を返して、本文の手当ての確かめが黙って無効になっていた）。"""
    from pptx import Presentation
    prs = Presentation(str(pptx))

    def walk(shapes):
        for sh in shapes:
            if getattr(sh, "shape_type", None) == 6:   # グループ
                yield from walk(sh.shapes)
            elif getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                yield sh.text_frame.text
            elif getattr(sh, "has_table", False) and sh.has_table:
                yield from (c.text for r in sh.table.rows for c in r.cells)
    return {i: "\n".join(walk(s.shapes)) for i, s in enumerate(prs.slides, 1)}


def sentences(text: str):
    body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("※"))   # 出典・補足の行は除く
    return [s.strip() for s in re.split(r"(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z0-9\"“(])|\n", body) if s.strip()]


def talk_minutes(plan_text: str):
    """構成案の「## オプション」の表の発表時間（分）。「20 分」「20」のどちらも読む（check_outline.minutes と同じ目安になるように）。"""
    m = re.search(r"\|\s*発表時間\s*\|\s*(\d+(?:\.\d+)?)", plan_text or "")
    return float(m.group(1)) if m else None


@dataclass
class NotesCtx:
    """確かめに共通の材料：原稿（枚 → 文）・構成案か設計メモの文・組んだスライドの文字（組む前は None）・言語に合わせた数え方。"""
    notes: dict
    plan_text: str
    slide_texts: dict | None
    lang: str | None
    words: bool          # 語で数える言語か
    unit: str            # 数える単位（字・語）
    per_min: float       # 1分に読み上げる量
    sent_max: int        # 1文の長さの目安
    mins: float | None   # 発表時間（分）。講座は None

    def amount(self, t):   # 原稿の量（字数で見る言語は句読点・空白を除いた字数、ほかは語数）
        return LG.words(t) if self.words else len(_norm(t))


def check_care(c: NotesCtx) -> list:
    """✘ 手当てで原稿に回すと書いたのに、原稿に無い（無ければ ✔ の1行）。"""
    items = care_items(c.plan_text)
    lack = missing_care(c.plan_text, c.notes, c.slide_texts)
    if lack:
        return [("✘", "原稿の手当て", "手当てで原稿に回すと書いたのに、原稿に無い：" + "、".join(f"[{n}] {w}" for n, w in lack[:6])
                 + "（notes.md のその枚に、その言い回し・用語の説明を入れる。言い方を変えたなら、手当ての行も直す）")]
    if items:
        return [("✔", "原稿の手当て", f"原稿に回した手当て {len(items)}件が、原稿に入っている")]
    return []


def check_body_care(c: NotesCtx) -> list:
    """✘ 手当てで本文に入れると書いた中身が、スライドにも原稿にも無い。組んだあと（スライドの文字があるとき）だけ。"""
    if c.slide_texts is None:   # 組んだあと（make_deck・渡す前の確認）だけ。設計の段の原稿の検査は本文がまだ無い
        return []
    gone = missing_body_care(c.plan_text, c.notes, c.slide_texts)
    if not gone:
        return []
    return [("✘", "本文の手当て", "手当てで本文に入れると書いた中身が、スライドにも原稿にも無い："
             + "、".join(f"[{n}] 「{p}」" for n, p in gone[:6])
             + "（本文を縮めたときに消したなら、その枚の本文か原稿に1文で戻す。言い方は変えてよい）")]


def check_language(c: NotesCtx) -> list:
    """△ 日本語でない原稿に日本語が残っている枚。"""
    left = [n for n, t in c.notes.items() if LG.japanese_left(t, c.lang)]
    if not left:
        return []
    return [("△", "原稿の言語", f"{LG.lang_name(c.lang)}の原稿に日本語が残っている枚：" + "・".join(map(str, left[:10]))
             + "（日本語の語を言うのでなければ、その言語に直す）")]


def check_work_memo(c: NotesCtx) -> list:
    """✘ 読み上げる原稿に作業のメモ（TODO・確認できていません など）が残っている。"""
    memo = [(n, m.group(0)) for n, t in c.notes.items() for m in [WORK_MEMO.search(t)] if m]
    if not memo:
        return []
    return [("✘", "原稿の作業メモ", "読み上げる原稿に作業のメモが残っている：" + "、".join(f"[{n}] 「{w}」" for n, w in memo[:6])
             + "（迷った所・確かめたい所は原稿から消し、返答に書く。資料にあるかは資料を開いて確かめる）")]


def mid_tags(notes: dict) -> list:
    """[(枚, 札の前の数文字＋札)]：資料外の補足の札が、行の頭（※ のあと）でなく行の途中にある所。
    比べの講座で、原稿の文の途中に「（資料外の補足）」が残り、原稿のページで札にならずに文字のまま出た。"""
    out = []
    for n, t in notes.items():
        for line in (t or "").splitlines():
            s = re.sub(r"^\s*※?\s*", "", line)
            for m in SIDE_TAG.finditer(s):
                if m.start() > 0:
                    out.append((n, s[max(0, m.start() - 8):m.end()]))
    return out


def check_tag_place(c: NotesCtx) -> list:
    """✘ 資料外の補足の札が、行（段落）の途中にある。"""
    mid = mid_tags(c.notes)
    if not mid:
        return []
    return [("✘", "補足の札の位置", "資料外の補足の札が文の途中にある：" + "、".join(f"[{n}] 「…{s}」" for n, s in mid[:5])
             + "（札は行の頭に：読まない補足なら別の行にして「※（資料外の補足）…」、講座の講師のまとめは改行して段落の頭に「（資料外の補足）」）")]


def check_sentence_length(c: NotesCtx) -> list:
    """△ 1文が長い（字数か語数で sent_max を超える）。"""
    size = LG.words if c.words else len
    long = [(n, size(s)) for n, t in c.notes.items() for s in sentences(t) if size(s) > c.sent_max]
    if not long:
        return []
    return [("△", "原稿の1文の長さ", f"{c.sent_max}{c.unit}を超える文：" + "、".join(f"[{n}] {k}{c.unit}" for n, k in long[:6])
             + "（読み上げで息が続かない。2文に分ける）")]


def check_empty_links(c: NotesCtx) -> list:
    """△ 中身の無いつなぎだけの文（「では次に。」など）。"""
    empty = [n for n, t in c.notes.items() for s in sentences(t) if EMPTY_LINK.match(s) or EMPTY_LINK_EN.match(s)]
    if not empty:
        return []
    return [("△", "原稿のつなぎ", "中身の無いつなぎだけの文：" + "・".join(map(str, sorted(set(empty))))
             + "（「では次に」で済ませず、次の枚で何を見るか・なぜそこへ進むかを1文で）")]


def check_total_length(c: NotesCtx) -> list:
    """発表時間があるとき：原稿全体の長さが発表時間に釣り合うか（外れたら △、合えば ✔）。"""
    if not c.mins:
        return []
    total = sum(c.amount("\n".join(sentences(t))) for t in c.notes.values())
    want = c.mins * c.per_min
    if abs(total - want) > LEN_TOL * want:
        return [("△", "原稿の長さ", f"原稿 {total}{c.unit}（読み上げ約 {total / c.per_min:.0f}分）、発表時間 {c.mins:g}分"
                 f"（目安 {want:.0f}{c.unit} ±{LEN_TOL:.0%}）。{'削る（細部はスライドに無い補足から）' if total > want else '図の読み方・つなぎを足す'}")]
    return [("✔", "原稿の長さ", f"原稿 {total}{c.unit}（約 {total / c.per_min:.0f}分）、発表時間 {c.mins:g}分")]


def check_per_slide(c: NotesCtx) -> list:
    """△ 1枚あたりの原稿：本文の役割の枚で、発表は目安の半分、講座は床 NOTE_MIN_COURSE に届かない枚。"""
    import structures
    kind = "memo" if "話の順番" in c.plan_text else "outline"
    roles = structures.plan_roles(c.plan_text, kind) or {}
    body = [n for n, r in roles.items() if r == "本文"]
    if not body:
        return []
    if c.mins:
        per = c.mins * c.per_min / len(body)
        low = NOTE_LOW_SHARE * per
        say = f"{per:.0f}{c.unit}前後"
    else:   # 講座（AI講義モード）：目安は check_memo.SCRIPT_AIM の1か所から
        import check_memo
        r = WORD_RATIO if c.words else 1.0
        low = round(NOTE_MIN_COURSE * r, -1)
        say = "〜".join(f"{round(int(x) * r, -1):.0f}" for x in re.findall(r"\d+", check_memo.SCRIPT_AIM)) + c.unit
    short = [(n, c.amount("\n".join(sentences(c.notes.get(n, ""))))) for n in body]
    short = [(n, k) for n, k in short if k < low]
    if not short:
        return []
    return [("△", "1枚あたりの原稿", f"目安 {say}に対して少ない枚：" + "、".join(f"[{n}] {k}{c.unit}" for n, k in short[:8])
             + "（図のどこを見て何が読めるか・具体例・よくある間違い・次の枚へのつなぎを足す）")]


CHECKS = (check_care, check_body_care, check_language, check_work_memo, check_tag_place, check_sentence_length, check_empty_links,
          check_total_length, check_per_slide)   # 出す順


def check(work: Path, plan_text: str | None = None, slide_texts: dict | None = None, lang: str | None = None):
    """[(印, 項目, 説明)]。lang を省くと、構成案・設計メモの設定の「言語」（無ければ日本語）。確かめは CHECKS の順に1つずつ。"""
    from set_notes import load_notes
    work = Path(work)
    nf = work / "notes.md"
    if not nf.exists():
        return [("✘", "原稿の手当て", "notes.md が無い")]
    notes = load_notes(nf)
    if plan_text is None:
        src = work / "memo.md" if (work / "memo.md").exists() else work / "outline.md"
        plan_text = src.read_text(encoding="utf-8") if src.exists() else ""
    if lang is None:
        from slide_profile import read_options
        lang = read_options(plan_text or "").get("言語")
    words = LG.spaced(lang)   # 語で数える言語か
    c = NotesCtx(notes=notes, plan_text=plan_text, slide_texts=slide_texts, lang=lang, words=words, unit=LG.script_unit(lang),
                 per_min=LG.per_min(lang), sent_max=SENT_MAX_WORDS if words else SENT_MAX, mins=talk_minutes(plan_text))
    return [row for f in CHECKS for row in f(c)]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):   # cp932 の端末でも落ちないように（import しただけでは呼び手の出力を変えない）
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = argv or sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    res = check(Path(argv[0]))
    for mark, item, msg in res:
        print(f"{mark} {item}：{msg}")
    return 1 if any(m == "✘" for m, _, _ in res) else 0


if __name__ == "__main__":
    sys.exit(main())
