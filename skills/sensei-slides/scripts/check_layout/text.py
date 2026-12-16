"""字数と文の形：本文の量・文章調・動詞止め・文の塊の数・「右の図」などの指し方・箱の型の枚の決まり。"""
import re

import language as LG

from .settings import cfg, PH_TITLE, PT
from .shapes import BOX_AREA_MIN, BOX_FILL_H, BOX_FILL_W, BOX_NAMES, BOX_SOLID, COMPARE_MIN_LINES, HEADER_SHAPES, is_body, paragraphs, rect_of, shape_rect


def body_amount(items):
    """本文テキストボックスの字数（空白を除く）、行数（空でない段落）、最長の行の字数。"""
    chars = lines = longest = 0
    for s in items:
        if not is_body(s):
            continue
        for t in paragraphs(s):
            n = LG.measure(t, cfg.LANG)
            chars += n
            lines += 1
            longest = max(longest, n)
    return round(chars), lines, round(longest)


SENTENCE_END = re.compile(r"(ます|です|する|しない|できる|できない|ない|いる|ある|れる|られる|なる|える|める|った|だ|。)$")


QUOTED = re.compile(r"「[^」]*」|『[^』]*』|“[^”]*”")


def unquoted(t):
    """かぎかっこの中（会話の例・人の言葉の引用）を除いた行。話し言葉の例は文章調・動詞止めに数えない
    （コミュニケーション講座で「趣味は？」「映画です」が文章調の WARN になり、直しを1回むだにした）。"""
    return QUOTED.sub("", t).rstrip("）)]：: 　")


def sentence_lines(items):
    """文章調の行（文末が動詞・助動詞・「。」で終わる本文の行）。スライドの本文は体言止め・短い言い切りにする（style-guide 2節）。
    過去の質問回答デッキが「〜できない」「〜でいられる」の文章調で書かれ、読みにくいと指摘された反省。"""
    out = []
    for s in items:
        if not is_body(s):
            continue
        for t in paragraphs(s):
            u = unquoted(t)
            if u and (SENTENCE_END.search(u) if LG.is_japanese(cfg.LANG) else LG.is_sentence(t, cfg.LANG)):
                out.append(t)
    return out


# 動詞の終止形・「〜にくい／〜やすい」で終わる行（SENTENCE_END に当たらないもの）。文章調ほど強くはないが、名詞句にできることが多い。
# 過去の論文紹介で「進む」「伸びる」「ずれる」「抜ける」「上げる」「当たりにくい」の8行を見逃し、完成後のレビューで指摘された
VERB_END = re.compile(r"(にくい|やすい|[ぁ-んァ-ヶ一-龥][うくぐすつぬぶむる])$")


def verb_lines(items):
    if not LG.is_japanese(cfg.LANG):   # 動詞の終止形で見るのは日本語だけ
        return []
    out = []
    for s in items:
        if not is_body(s):
            continue
        for t in paragraphs(s):
            u = unquoted(t)
            if re.search(r"[＋+][^＋+：:]*$", u):   # 「受ける＋掘る」のように、動詞の形の名前を並べた行は数えない
                continue
            if u and not SENTENCE_END.search(u) and VERB_END.search(u):
                out.append(t)
    return out


# 1枚の文の塊（言いたいことの単位）の数。塊の見出し1つ・見出しの無い説明（s.lead）・問い・手順・場合分け・定義・横の矢印の展開1組・
# 比較の2列・部品を使わない文の箱を、それぞれ1と数える。外から見た採点で「1枚に言いたいことが2つ以上入っている」と減点された枚は3〜4つだった
UNIT_ONE = ("問い", "手順", "場合分け", "定義")
UNIT_KNOWN = ("塊の見出し", "塊の本文", "帰結", "展開の左", "展開の右", "答え") + UNIT_ONE
UNITS_WARN, UNITS_MAX = 3, 4   # 3つで WARN、4つ以上で ERROR
# 図解の部品の中の文字（カードの値・前後の値・並べた図のラベルと値・大きな数字の説明・比較の2列）は塊に数えない（比較は全体で1つ）
UNIT_PART_TEXT = ("比較の", "カードの値", "前後の値", "並べた図", "大きな数字", "判定の", "注目の", "まとめの")


def text_units(items):
    bodies = [s for s in items if (is_body(s) or s.get("name") in UNIT_KNOWN) and s.get("text")
              and not (s.get("name") or "").startswith(UNIT_PART_TEXT)]
    heads = [s for s in bodies if s.get("name") == "塊の見出し"]
    n = len(heads) + (1 if any((s.get("name") or "").startswith("比較の") for s in items) else 0)
    for s in bodies:
        nm = s.get("name")
        if nm == "塊の本文":
            if not any(abs(h["left"] - s["left"]) < 0.6 * PT and abs(s["top"] - (h["top"] + h["height"])) < 0.25 * PT for h in heads):
                n += 1
        elif nm in UNIT_ONE or nm not in UNIT_KNOWN:
            n += 1
    last = None
    for s in sorted([s for s in bodies if s.get("name") == "展開の左"], key=lambda s: s["top"]):
        if last is None or s["top"] > last + 0.15 * PT:
            n += 1
        last = max(last or 0, s["top"] + s["height"])
    return n


# 本文の「右の図」「下の図」と、図の実際の位置（図の中のパネル「the right panel」は数えない。日本語の論文紹介で「右の図」と書いた図が下にあり、外から見た採点で見つかった）
WHERE_WORDS = [("右", re.compile(r"右(の|に示す|側の)?(図|グラフ|写真|表)|(figure|graph|plot|chart|table|histogram|diagram) (on|at) the right|right(-hand)? (figure|graph|plot)", re.I)),
               ("左", re.compile(r"左(の|に示す|側の)?(図|グラフ|写真|表)|(figure|graph|plot|chart|table|histogram|diagram) (on|at) the left|left(-hand)? (figure|graph|plot)", re.I)),
               ("下", re.compile(r"下(の|に示す|側の)?(図|グラフ|写真|表)|(figure|graph|plot|chart|table) below", re.I)),
               ("上", re.compile(r"上(の|に示す|側の)?(図|グラフ|写真|表)|(figure|graph|plot|chart|table) above", re.I))]


def where_mismatch(text_shape, figs):
    """本文の箱の文が言う図の位置（右・左・下・上）に、図が1つも無ければ、その言葉を返す。図が無い枚は見ない。"""
    if not figs:
        return None
    t = text_shape.get("text") or ""
    tx0, ty0, tx1, ty1 = rect_of(text_shape)
    for word, pat in WHERE_WORDS:
        if not pat.search(t):
            continue
        ok = False
        for f in figs:
            fx0, fy0, fx1, fy1 = shape_rect(f)
            if word == "右" and fx0 >= tx1 - 0.3 * PT:
                ok = True
            elif word == "左" and fx1 <= tx0 + 0.3 * PT:
                ok = True
            elif word == "下" and fy0 >= ty1 - 0.3 * PT:
                ok = True
            elif word == "上" and fy1 <= ty0 + 0.3 * PT:
                ok = True
        if not ok:
            return word
    return None


def unit_lines(items):
    """文の塊ごとの行数（塊の見出しは、その下の説明と帰結を合わせて1つ）。text_units と同じ数え方で、行数を返す。"""
    bodies = [s for s in items if (is_body(s) or s.get("name") in UNIT_KNOWN) and s.get("text")
              and not (s.get("name") or "").startswith(UNIT_PART_TEXT)]
    heads = [s for s in bodies if s.get("name") == "塊の見出し"]
    owned, out = set(), []
    for h in heads:
        n = 1
        for s in bodies:
            if s.get("name") in ("塊の本文", "帰結") and abs(h["left"] - s["left"]) < 0.6 * PT and 0 <= s["top"] - h["top"] < 3.5 * PT:
                if id(s) not in owned and not any(h2 is not h and h["top"] < h2["top"] <= s["top"] for h2 in heads):
                    owned.add(id(s)); n += s.get("paras") or 1
        out.append(n)
    for s in bodies:
        if id(s) in owned or s.get("name") in ("塊の見出し", "展開の右", "答え"):
            continue
        out.append(s.get("paras") or 1)
    return out


BLOCK_ONE_LONG = 5        # 塊が1つだけで、これ以上の行：2つに分ける
BLOCK_LONELY = (2, 4)     # 塊が2つで、片方が2行以下・もう片方が4行以上かつ3倍以上：釣り合わない（長い塊＋少し空けて1〜2行）


# 本文と図で同じ数字（2桁以上か小数・%付き）を2つ以上言い直していたら WARN（図と文の二重。外から見た採点で「冗長」と減点された）
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?\s*[%％]|\d+\.\d+|\d{2,}")
DUP_NUMS_MIN = 2
QA_ITEM_MAX = 70     # 確認問題・解答の1つ（1つの文の箱）の字数の上限（全角に直した幅）。小さい字の長文が毎回減点された
QA_SIZE_MIN = 21     # 確認問題・解答の字の大きさの下限（本文と同じ 22pt に）


def _nums(t: str) -> set:
    return {re.sub(r"[\s,％]", lambda m: "%" if m.group(0) == "％" else "", x) for x in NUM_RE.findall(t or "")}


def fit_hint(n: int) -> str:
    """1行に入る長さの言い方（日本語は全角の字数、ほかは半角の字数）。"""
    return f"全角 {n} 字以内" if LG.is_japanese(cfg.LANG) else f"半角 {n * 2} 字以内（空白を含む）"


def over_target(chars: int, lines: int) -> bool:
    """文字量が目安を超えたか（140字超か8行超）。目安の下端（80字）より少ない枚は、行数だけでは超えにしない。"""
    return chars > cfg.TEXT_TARGET_CHARS or (lines > cfg.TEXT_TARGET_LINES and chars >= cfg.TEXT_FULL_CHARS)


def unit_msgs(items):
    """文の塊の数の ERROR・WARN（[(印, 文)]）。描画の検査（main）と、組む時点の zemi/deck.py（Deck.save）が同じ基準で使う。"""
    nu = text_units(items)
    if nu >= UNITS_MAX:
        return [("ERROR", f"文の塊が多い（{nu} つ。{UNITS_WARN - 1}つまで、多くて{UNITS_WARN}つ）"
                          " → この枚の結論に要る塊だけ残し、ほかは原稿へ回すか、次の枚に分ける（言いたいことは1枚に1つ）")]
    if nu == UNITS_WARN:
        return [("WARN", f"文の塊が {nu} つ（目安は2つまで）"
                         " → 3つ目は結論に要るか確かめる。要らなければ原稿へ（図の読み方なら図の中への書き込みに）")]
    return []


def box_msgs(items, W, band_top):
    """箱の型の枚の ERROR（箱が小さい・箱の図のまわりが空いている・比較の列が短い）。items は1枚の図形の行（shapes.json の形）。
    描画の検査（main）と、組む時点の zemi/deck.py（Deck.save）が同じ基準で使う。"""
    msgs = []
    if not any((s.get("name") or "").startswith(BOX_NAMES) for s in items):
        return msgs
    heads = [s for s in items if s.get("name") in HEADER_SHAPES or s.get("ph") == PH_TITLE]
    top_ = max((s["top"] + s["height"] for s in heads), default=1.2 * PT)
    body_ = [s for s in items if s.get("ph") is None and s.get("name") not in HEADER_SHAPES and s.get("name") != "青帯"
             and s["top"] >= top_ - 2]
    if body_:
        rr = [rect_of(s) for s in body_]
        bx0, by0, bx1, by1 = min(r[0] for r in rr), min(r[1] for r in rr), max(r[2] for r in rr), max(r[3] for r in rr)
        aw, ah = W - 0.8 * PT, max(band_top - top_, 1.0)
        fw, fh = (bx1 - bx0) / aw, (by1 - by0) / ah
        # 比較の2列は、箱の面積でなく各列の行数で見る（面積の目安に届かせるには各列4行が要り、
        # 本文の行数の目安（8行）とぶつかって、どう直しても ERROR か WARN が残った。各列3行と結び1行なら両方に収まる）
        cols = {side: sum(len([ln for ln in re.split(r"[\r\n\v]", s.get("text") or "") if ln.strip()]) or 1
                          for s in body_ if s.get("name") == "比較の" + side) for side in ("左", "右")}
        compare = any(cols.values())
        solid = [shape_rect(s) for s in body_ if (s.get("name") or "").startswith(BOX_SOLID)
                 and not (s.get("name") or "").startswith("比較の")]
        barea = sum((r[2] - r[0]) * (r[3] - r[1]) for r in solid) / (aw * ah)
        if compare and min(cols.values()) < COMPARE_MIN_LINES:
            msgs.append(("ERROR", f"箱が小さい（比較の列が短い：左 {cols['左']}行・右 {cols['右']}行。各列 {COMPARE_MIN_LINES}行以上）"
                                  " → 各列3行に（根拠の数値・例・よくある間違い）。4行にすると本文の行数の目安を超えやすい"))
        elif fh < BOX_FILL_H or fw < BOX_FILL_W:
            msgs.append(("ERROR", f"箱の図のまわりが空いている（本文の塊が本文の場所の 高さ {fh:.0%}・幅 {fw:.0%}。"
                                  f"目安は高さ {BOX_FILL_H:.0%}・幅 {BOX_FILL_W:.0%} 以上）"
                                  " → 箱を大きく（文字 22pt・h を広げる・カードの3つ目に値）、下に横長の図や例を足す、"
                                  "前後の枚とまとめる。箱だけで言うことが少ないなら、別の型に"))
        elif solid and barea < BOX_AREA_MIN:
            msgs.append(("ERROR", f"箱が小さい（箱の面積が本文の場所の {barea:.0%}。目安 {BOX_AREA_MIN:.0%} 以上）"
                                  " → 箱に中身を足す（根拠の数値・例）か、箱の横・下に図を添える"))
    return msgs
