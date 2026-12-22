"""発表（ゼミ）の構成案の確認：中身を作る前（構成案を書いた段階）に、outline.md の本文の枚数を発表時間と比べる（SKILL.md 手順2）。

    python <skill>/scripts/check_outline.py _work/<資料名>/outline.md

確かめること（✘ が1つでもあれば終了コード 1。△ は終了コードに入れない）
  本文の枚数：「## 構成」の表で、表紙と区切り（論文の表紙など、●見出しが「—」の行）を除いた行の数を、
  「## オプション」の表の発表時間と比べる。
    - 下限：発表時間÷2分（20分なら10枚）。下回ったら ✘。抜けている話（前提・図の読み方・結果の論理・
      聞き手が引っかかる所の説明）が無いか見直す。枚数合わせの水増しはしない
    - 上限はゆるめ：発表時間÷1.2分（20分なら16枚）。超えたら ✘。範囲を絞るか、1枚にまとめられる所をまとめる
    - どうしても外れるなら、outline.md に「枚数の理由：…」と書く。書いてあれば ✔
  発表時間が書いていない（ひとりゼミなど）ときは数えない。
  前提と丁寧さ：必須の「聞き手のテーマへの詳しさ（初学者／多少知っている／かなり知っている。像の一言を添える）」と「聞き手の前提知識（知っている＝…／知らない＝…）」が
    書いてある。無ければ ✘（小さな依頼でも。聞いて書くまで先へ進まない）。丁寧さは、書いていなければ詳しさから（初学者 0・多少知っている 0・かなり知っている 1）。
    前の版の「初学者・多少知っている」は多少知っているとして読む
    （構成案のレビューの推論距離の監査が、これを前提にする。references/inference-distance.md）
  推論距離の行き先：構成案のレビューの結果（outline.md と同じフォルダの outline_review.md）の
    穴の行（「[番号] 「A ⇒ B」｜種類｜要否｜…」、穴1つに1行。要否は 筋・語・あと・像・深 のうち当たるもの全部）で、要1・要2・要4があるスライドと、要3が丁寧さより多いスライドに、
    行き先がある：outline.md の「## 引っかかりへの手当て」（根で閉じた・本文か原稿に入れた・採らない）か、outline_review.md の「## AI の問い」か「## 設計に戻す穴」に [番号] で載っている。
    「深」と、要と深の両方の行（迷い）は数えない（迷いは一覧に出す）。載っていなければ ✘。
    レビューの前（outline_review.md が無い）・根の段の前（「## 根」が無い）なら数えない。AI の問いの行の形は precomments.lines_check
  照合できるのは、数えた結果と手当てが食い違っていないかまで。穴の数そのものは推論距離の担当の判断。
  話の筋・前の枚から：筋の表（状況・複雑化・問い・答え）と、構成の表の「前の枚から」（そして・しかし・だから）。story.py
  原稿：設計の担当が書く script.md。無い・短い枚・字数の外れ（目安は 発表時間×300字÷本文の枚数）・図の指し方・
    手当てで原稿に回したのに無い（✘）。check_memo と同じ検査（check_memo.script_checks）
"""
import math
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_memo import table_rows  # noqa: E402

MIN_PER_SLIDE = 2.0      # 下限：1枚 2分（これより少ないと、抜けている話がある）
LOOSE_PER_SLIDE = 1.2    # 上限：1枚 1.2分（目安の 1.5分よりゆるめ）


def minutes(text: str):
    """「## オプション」の表の発表時間（分）。無ければ None。"""
    rows = table_rows(text, "オプション")
    for r in (rows or [])[1:]:
        if r and "発表時間" in r[0] and len(r) > 1:
            m = re.search(r"(\d+(?:\.\d+)?)", r[1])
            if m:
                return float(m.group(1))
    return None


def body_rows(text: str):
    """「## 構成」の表で、本文のスライドの見出し。表が無ければ None。"""
    rows = table_rows(text, "構成")
    if rows is None:
        return None
    head = rows[0]
    i_h = next((k for k, h in enumerate(head) if "見出し" in h), None)
    i_t = next((k for k, h in enumerate(head) if "タイトル" in h), None)
    i_r = next((k for k, h in enumerate(head) if h.strip() == "役割"), None)
    out = []
    for r in rows[1:]:
        h = r[i_h] if i_h is not None and len(r) > i_h else ""
        t = r[i_t] if i_t is not None and len(r) > i_t else ""
        role = r[i_r].strip() if i_r is not None and len(r) > i_r else ""
        if "表紙" in t or "表紙" in h or h.strip() in ("", "—", "-", "－"):
            continue
        if role and role != "本文":      # 想定質問・確認問題・質問待機などは本文の枚に数えない
            continue
        out.append(h)
    return out


REVIEW = "outline_review.md"
KINDS = ("用語", "出どころ", "論拠", "比較", "範囲", "根拠")
HOLE = re.compile(r"^\s*[-*]?\s*\[\s*(\d+)\s*\]\s*「(.+?)」\s*｜\s*(" + "|".join(KINDS) + r")\s*(?:[（(][^）)]*[）)])?\s*｜\s*((?:要[1-4]?|筋|あと|語|像|深)(?:\s*[・／/、,]\s*(?:要[1-4]?|筋|あと|語|像|深))*)\s*｜", re.M)
HOLE_FORM = "「[番号] 「A ⇒ B」｜種類｜要否（筋・語・あと・像・深 のうち当たるもの全部。例：筋・像）｜補う前提：…｜使う所：…｜架け方：…」"


def knowledge(text: str) -> bool:
    """聞き手の前提知識（知っている＝…／知らない＝…）が書いてあるか。"""
    return bool(re.search(r"知っている\s*[＝=]\s*\S", text) and re.search(r"知らない\s*[＝=]\s*\S", text))


def familiarity_value(text: str) -> str:
    """「聞き手のテーマへの詳しさ」の値（段の名前と像の一言）。オプションの表か「聞き手のテーマへの詳しさ：…」の行から。無ければ空。"""
    from slide_profile import read_options, FAMILIARITY_KEY
    v = read_options(text).get(FAMILIARITY_KEY, "")
    if not v:
        m = re.search(FAMILIARITY_KEY + r"\s*[：:|]\s*([^\n|]+)", text)
        v = m.group(1) if m else ""
    return v


def familiarity(text: str):
    """聞き手のテーマへの詳しさの段（初学者・多少知っている・かなり知っている）。前の版の「初学者・多少知っている」は多少知っている。無ければ None。"""
    from slide_profile import familiarity_label
    return familiarity_label(familiarity_value(text))


def politeness(text: str):
    """丁寧さ（1枚に許す要3 の数。既定は 0 か 1）。オプションの表か「丁寧さ：1」の行から。無ければ None。"""
    for r in (table_rows(text, "オプション") or [])[1:]:
        if r and "丁寧さ" in r[0] and len(r) > 1:
            m = re.search(r"\d", r[1])
            if m:
                return int(m.group(0))
    m = re.search(r"丁寧さ\s*[：:]\s*(\d)", text)
    return int(m.group(1)) if m else None


def holes(review_text: str):
    """レビュー結果の推論距離の行（穴1つに1行）：{スライド番号: [(つなぎ目, 種類, 要否)]}。"""
    out = {}
    for n, joint, kind, need in HOLE.findall(review_text):
        out.setdefault(int(n), []).append((joint.strip(), kind, need))
    return out


HOLE_ANY = re.compile(r"^\s*[-*]?\s*\[\s*(\d+)\s*\]\s*「(.+?)」\s*｜\s*([^｜\r\n]+?)\s*｜\s*([^｜\r\n]+?)\s*｜([^\r\n]*)$", re.M)


def returned_slides(review_text: str) -> set:
    """「## 設計に戻す穴」の行の [番号]（✔ を付けた行も。節が2つでも全部）"""
    return {int(n) for sec in re.findall(r"^##\s*設計に戻す穴\s*$(.*?)(?=^##\s|\Z)", review_text, re.S | re.M)
            for n in re.findall(r"^\s*[-*]\s*(?:✔\s*)?\[\s*(\d+)\s*\]", sec, re.M)}


NAMES_MAX = 2   # 1枚に新しく出る名前（要2）の数の目安（inference-distance.md 1節）


def hole_form(review_text: str, plan_text: str = ""):
    """推論距離の行の形の [(印, 項目, 説明)]：種類が6つでない・要否が読めない行（数えていない）は ✘、
    要4 の補う前提が「像：」で始まらない行と、全部の枚がちょうど1穴にそろった形は △。"""
    rows = HOLE_ANY.findall(review_text)
    res = []
    bad = [(int(n), kind) for n, _, kind, need, _ in rows if re.sub(r"[（(][^）)]*[）)]$", "", kind).strip() not in KINDS or not labels(need)]
    if bad:
        res.append(("✘", "推論距離の行の形", f"種類か要否が決まりの形でない行が {len(bad)} 行（" + "・".join(f"[{n}] {k}" for n, k in bad[:6])
                    + ("…" if len(bad) > 6 else "") + "）。この行は数えていない。推論距離の担当に推論距離の節だけやり直させる（【続けて頼む】。新しく起動するなら `brief.py 推論距離の担当 <work>` に「推論距離の節だけ」と添える。種類は " + "・".join(KINDS) + " から1つ、要否は 筋・語・あと・像・深 のうち当たるもの全部）。メインが書き直さない"))
    y4 = [int(n) for n, _, kind, need, rest in rows if "要4" in labels(need) and not re.search(r"補う前提\s*[：:]\s*像", rest)]
    if y4:
        res.append(("△", "推論距離の像", "像 なのに補う前提が「像：〇〇と思い浮かべる → 実際は△△」の形でない行：" + "・".join(f"[{n}]" for n in y4)
                    + "（像 は動作の語の像のずれだけ。当たらないなら 筋・語・あと に付け直す）"))
    per = {}
    for n, *_ in rows:
        per[int(n)] = per.get(int(n), 0) + 1
    if len(per) >= 6 and set(per.values()) == {1}:
        res.append(("△", "推論距離の数", f"{len(per)} 枚が全部ちょうど1穴にそろっている。枚ごとの数はそろえない（穴の無い枚は書かず、つなぎ目ごとに穴があれば何行でも）。つなぎ目を試し直す"))
    names = {}   # 要2（名前の付いた知らない語）の穴を枚ごとに数える。迷いの行は数えない
    for n, _, _, need, _ in rows:
        if "要2" in labels(need) and not unsure(need):
            names[int(n)] = names.get(int(n), 0) + 1
    back = returned_slides(review_text)
    many = sorted(n for n, c in names.items() if c > NAMES_MAX and n not in back
                  and not re.search(rf"\[{n}\][^\n]*理由[：:]\s*\S", review_text + "\n" + plan_text))   # その枚の手当ての行（設計メモ・構成案）か穴の行に理由があれば通す。設計に戻した枚は設計の担当が直す
    if many:
        res.append(("✘", "推論距離の名前の数", "知らない名前（語）が1枚に3つ以上ある枚：" + "・".join(f"{n}枚目（{names[n]}つ）" for n in many)
                    + f"。1枚に新しく出る名前は{NAMES_MAX}個まで：枚を分けるか、前の枚で先に出す（構成を変えるので、推論距離の担当は「設計に戻す穴」に `- [番号] 筋：名前が多い…` と書く。"
                    "どうしても要るなら、その枚の手当ての行に「理由：…」を書く）"))
    return res


ROOTS_MAX = 3   # 根の数の上限（inference-distance.md 3a節「根をまとめる」）
ROOT_LINE = re.compile(r"^\s*[-*]\s*(R\d+)\s+([^｜\r\n]+?)\s*｜([^\r\n]*)$", re.M)


def roots(review_text: str):
    """レビュー結果の「## 根」の行：[(R番号, 名前, 穴のスライド番号の list, 芯があるか)]。節が無ければ空。"""
    m = re.search(r"^##\s*根\s*$(.*?)(?=^##\s|\Z)", review_text, re.S | re.M)
    if not m:
        return []
    out = []
    for rid, name, rest in ROOT_LINE.findall(m.group(1)):
        hm = re.search(r"穴\s*[：:]([^｜]*)", rest)
        nums = [int(x) for x in re.findall(r"\[\s*(\d+)\s*\]", hm.group(1))] if hm else []
        core = bool(re.search(r"芯\s*[：:]\s*\S", rest))
        out.append((rid, name.strip(), nums, core))
    return out


OVERCLAIM = re.compile(r"(?<![どそこあ]れ)だけ(?!で[はも]?なく)|のみ(?!こ)|必ず|いつも|常に|決して|しか[^。、]{0,12}ない|に限って|に限り")
OVERCLAIM_OK = re.compile(r"[（(]\s*資料\s*[：:]")   # 資料が実際にそう限っている（芯の行の末尾に「（資料：どこに）」）


def root_cores(review_text: str) -> dict:
    """「## 根」の行の芯の文：{R番号: (芯の文, 行の全体)}。"""
    m = re.search(r"^##\s*根\s*$(.*?)(?=^##\s|\Z)", review_text, re.S | re.M)
    out = {}
    for line in (m.group(1) if m else "").splitlines():
        lm = ROOT_LINE.match(line)
        if not lm:
            continue
        cm = re.search(r"芯\s*[：:]\s*「([^」]*)」", line)
        out[lm.group(1)] = ((cm.group(1) if cm else "").strip(), line)
    return out


def overclaims(review_text: str) -> list:
    """芯に範囲を限る言い切り（だけ・必ず など）がある根：["R1（だけ）", …]。行に「（資料：…）」があれば通す。"""
    out = []
    for rid, (core, line) in root_cores(review_text).items():
        hits = sorted({m.group(0)[:4] for m in OVERCLAIM.finditer(core)})
        if hits and not OVERCLAIM_OK.search(line):
            out.append(f"{rid}（" + "・".join(hits) + "）")
    return out


OVERCLAIM_MSG = ("。読み直して、範囲を限る言い切りになっていたら直す（範囲を限らない言い方ならそのまま）。芯は像を言い、資料に無い限定を足さない"
                 "（食い違いを消すための「〜のときだけ」は言い過ぎになる。「この像で見れば食い違いでなくなる」までにする）。"
                 "資料が実際にそう限っているなら、芯の行の末尾に「（資料：どこに）」")


def root_check(review_text: str):
    """根を書いた直後（②の前）の検査：節がある・3つまで・芯がある（✘）。芯の言い切りの語・穴2つ以上は △。"""
    if not re.search(r"^##\s*根\s*$", review_text, re.M):
        return [("✘", "根", "「## 根」の節が無い（根が無いときも `- なし（理由）` の1行で書く）")]
    rs = roots(review_text)
    if not rs:
        return [("✔", "根", "根なし（「## 根」に理由の行がある）")]
    res = []
    if len(rs) > ROOTS_MAX:
        res.append(("✘", "根", f"根が {len(rs)} 個。{ROOTS_MAX} 個までにまとめる"))
    nocore = [rid for rid, _, _, core in rs if not core]
    if nocore:
        res.append(("✘", "根", "芯（「芯：「…」」の一文）が無い根：" + "・".join(nocore)))
    over = overclaims(review_text)
    if over:   # △：語だけでは範囲を限る言い切りかが決まらない（「雑音だけで偶然そろう」でも当たり、✘ で止めて2回とも誤りだった）
        res.append(("△", "根の芯", "芯に範囲を限る言い切りの語：" + "・".join(over) + OVERCLAIM_MSG))
    thin = [rid for rid, _, nums, _ in rs if len(set(nums)) < 2]
    if thin:
        res.append(("△", "根", "穴が1つしかつながっていない根：" + "・".join(thin) + "（2つ以上の穴が通らないなら、根にせず葉のままでよい）"))
    if not any(m == "✘" for m, _, _ in res):
        res.append(("✔", "根", "・".join(f"{rid} {name}（穴 {len(set(nums))}）" for rid, name, nums, _ in rs)))
    return res


RESTATE_LONG = 70    # 言い直しの1文がこれより長いと、聞いて追えない（80〜90字の1文が「聞いて分かる文」で減点された）
RESTATE_SAME = 0.8   # 言い直しと芯（または言い直しどうし）の文字の重なりがこれ以上なら、同じ文の繰り返し
RESTATE_RUN = 20     # 同じ文字の並びがこれ以上続く（芯の主節をそのまま写し、後ろだけ替えた言い直し。試し講座で3回出た）


def same_restates(review_text: str, care: str, rids) -> list:
    """言い直しの行（`根R1 の言い直し：「…」`）が、芯の文やほかの言い直しとほぼ同じ根の R 番号。"""
    from difflib import SequenceMatcher
    out = []
    for rid in rids:
        cm = re.search(rf"^\s*[-*]\s*{rid}(?!\d)[^\r\n]*?芯\s*[：:]\s*「([^」]+)」", review_text, re.M)
        quotes = re.findall(rf"根\s*{rid}(?!\d)\s*の言い直し\s*[：:]\s*「([^」]+)」", care)
        texts = ([cm.group(1)] if cm else []) + quotes
        def alike(a, b):
            sm = SequenceMatcher(None, a, b, autojunk=False)
            return sm.ratio() >= RESTATE_SAME or sm.find_longest_match(0, len(a), 0, len(b)).size >= RESTATE_RUN
        if any(alike(a, b) for i, a in enumerate(texts) for b in texts[i + 1:] if b in quotes):
            out.append(rid)
    return out


def long_restates(care: str, rids) -> list:
    """言い直しの1文が RESTATE_LONG 字を超える根：["R1（[11] 88字）", …]。"""
    out = []
    for rid in rids:
        for line in care.splitlines():
            m = re.search(rf"\[\s*(\d+)\s*\][^\r\n]*?根\s*{rid}(?!\d)\s*の言い直し\s*[：:]\s*「([^」]+)」", line)
            if not m:
                continue
            longest = max((len(re.sub(r"\s", "", x)) for x in re.split(r"[。！？]", m.group(2))), default=0)
            if longest > RESTATE_LONG:
                out.append(f"{rid}（[{m.group(1)}] {longest}字）")
    return out


def doubled_care(review_text: str, care: str, rs) -> list:
    """根がつないだ穴の枚で、葉の手当ての行が穴の数だけ残っている枚（＝根で答えた穴にも葉の手当てが残る）：["[11]", …]。
    根の行（根R…）・置き換えた行・採らなかった行は葉に数えない。"""
    m = re.search(r"^##\s*推論距離\s*$(.*?)(?=^##\s|\Z)", review_text, re.S | re.M)
    holes = {}
    for n in re.findall(r"^\s*\[\s*(\d+)\s*\]", m.group(1) if m else "", re.M):
        holes[int(n)] = holes.get(int(n), 0) + 1
    leaf = {}
    for l in care.splitlines():
        lm = re.match(r"^\s*[-*]\s*\[\s*(\d+)\s*\]", l)
        if not lm or re.search(r"根\s*R\d", l) or "置き換え" in l or "採らな" in l or "根と別" in l:
            continue
        leaf[int(lm.group(1))] = leaf.get(int(lm.group(1)), 0) + 1
    rooted = {n for rid, _, nums, _ in rs for n in nums
              if re.search(rf"^\s*[-*]\s*\[\s*{n}\s*\][^\r\n]*根\s*{rid}(?!\d)", care, re.M)}
    return [f"[{n}]" for n in sorted(rooted) if holes.get(n) and leaf.get(n, 0) >= holes[n]]


def root_care(review_text: str, plan_text: str, measure: bool = False):
    """根の検査の [(印, 項目, 説明)]：3つまで・穴2つ以上・芯の一文・手当てか設計に戻す行・あとの枚の言い直し。"""
    rs = roots(review_text)
    if not rs:
        return [("・", "推論距離の根", "根 0（穴を全部並べて、多くの穴を消す1つの像があれば「## 根」にまとめる。無ければ書かなくてよい）")]
    res = []
    if len(rs) > ROOTS_MAX:
        res.append(("✘", "推論距離の根", f"根が {len(rs)} 個。{ROOTS_MAX} 個までにまとめる（穴が1つしか通らないものは根にせず、葉として手当てする）"))
    thin = [rid for rid, _, nums, _ in rs if len(set(nums)) < 2 and len(nums) < 2]
    if thin:
        res.append(("△", "推論距離の根", "穴が1つしかつながっていない根：" + "・".join(thin) + "（根は2つ以上の穴が通る像。1つなら葉として手当てする）"))
    nocore = [rid for rid, _, _, core in rs if not core]
    if nocore:
        res.append(("△", "推論距離の根", "芯（あとの枚で言い直す一文）が無い根：" + "・".join(nocore)))
    over = overclaims(review_text)
    if over:   # △：語だけでは範囲を限る言い切りかが決まらない（root_check と同じ）
        res.append(("△", "推論距離の根", "芯に範囲を限る言い切りの語：" + "・".join(over) + OVERCLAIM_MSG))
    if measure:
        res.append(("・", "推論距離の根", "・".join(f"{rid} {name}（穴 {len(nums)}）" for rid, name, nums, _ in rs) + "（測るだけの回：記録だけ）"))
        return res
    m = re.search(r"^##\s*\d*\.?\s*引っかかりへの手当て.*?$(.*?)(?=^##\s|\Z)", plan_text, re.S | re.M)
    care = m.group(1) if m else ""
    back = "\n".join(re.findall(r"^##\s*設計に戻す穴\s*$(.*?)(?=^##\s|\Z)", review_text, re.S | re.M))   # 節が2つでも全部
    missing, restate = [], []
    for rid, _, nums, _ in rs:
        tag = re.compile(rf"根\s*{rid}(?!\d)")
        lines = [l for l in care.splitlines() if tag.search(l)]
        if not lines and not any(tag.search(l) for l in back.splitlines()):
            missing.append(rid)
            continue
        done = {int(x) for l in lines for x in re.findall(r"\[\s*(\d+)\s*\]", l)}
        later = sorted(set(nums) - {min(nums)}) if nums else []
        lack = [n for n in later if n not in done]
        if lack and lines:
            restate.append(f"{rid}（" + "・".join(f"[{n}]" for n in lack) + "）")
    if missing:
        res.append(("✘", "推論距離の根", "手当ても設計に戻す行も無い根：" + "・".join(missing)
                    + "。根は必ず埋める：最初に要る枚より前に置き、手当てに `- [番号] 根R1 → どこに・どう` と書く（1枚要るなら「## 設計に戻す穴」に `- [番号] 根R1：…を先に1枚`）"))
    if restate:
        res.append(("△", "推論距離の根", "根を使うあとの枚に言い直しの行が無い：" + "・".join(restate)
                    + "。前を指すだけにせず、芯を1行で言い直す（`- [番号] 根R1 の言い直し：「…」（原稿）`）"))
    double = doubled_care(review_text, care, rs)
    if double:
        res.append(("✘", "推論距離の根", "根がつないだ枚に、葉の手当ても残っている：" + "・".join(double)
                    + "。根がつないだ穴の葉の手当ては根に置き換える（文を外し、9節の行を `- [番号] 穴 → 根R1 に置き換え` に。"
                    "外す文が語の説明も兼ねていたら、その説明は根の文に残す。根と別の穴への手当てなら、その行の末尾に「（根と別）」）"))
    same = same_restates(review_text, care, [rid for rid, _, _, _ in rs])
    if same:
        res.append(("✘", "推論距離の根", "言い直しが芯や互いとほぼ同じ文：" + "・".join(same)
                    + "。芯の文をそのまま繰り返さず、その枚の事実に当てはめた1行で言う"))
    longs = long_restates(care, [rid for rid, _, _, _ in rs])
    if longs:
        res.append(("✘", "推論距離の根", "言い直しの1文が長い：" + "・".join(longs)
                    + f"。{RESTATE_LONG}字までの1文か、短い2文に（原稿も同じに）"))
    if not missing and not restate and not same and not double and not longs and not over and len(rs) <= ROOTS_MAX:
        res.append(("✔", "推論距離の根", "・".join(f"{rid} {name}" for rid, name, _, _ in rs) + " に手当てがある"))
    return res


def cared(text: str):
    """「## 引っかかりへの手当て」に [番号] で載っているスライド。節が無ければ空。"""
    m = re.search(r"^##\s*\d*\.?\s*引っかかりへの手当て.*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    return {int(x) for x in re.findall(r"\[\s*(\d+)\s*\]", m.group(1))} if m else set()


# 要否の名前（inference-distance.md 1・4節）。中では前の名前（要1〜要4）にそろえて数える
LABEL_OLD = {"筋": "要1", "語": "要2", "あと": "要3", "像": "要4"}


def labels(need: str) -> set:
    """要否の欄（「筋・像」「あと・深」など、当たるもの全部。前の名前「要1・要4」も読む）を {"要1", "要4"} のような集合に。"""
    return {LABEL_OLD.get(x, x) for x in re.findall(r"要[1-4]?|筋|あと|語|像|深", need)}


def unsure(need: str) -> bool:
    """迷い：要と深の両方が付いた行。手当ての検査には数えず、一覧に出してメイン側が決める。"""
    ls = labels(need)
    return "深" in ls and any(x.startswith("要") for x in ls)


def need_care(hs: dict, care_level: int):
    """手当てが要るスライド：要1（この枚の結論のなぜ）・要2（名前の付いた知らない語）・要4（動作の語の像のずれ）がある枚（丁寧さによらず）と、
    要3（あとで使う前提）が1枚に丁寧さより多い枚。「深」と迷い（要と深の両方）は数えない。番号の無い「要」は要1と同じに扱う（厳しいほうに倒す）。"""
    out = []
    for i, hl in hs.items():
        rows = [(kind, labels(need)) for _, kind, need in hl if not unsure(need)]
        strict = any(ls & {"要", "要1", "要2", "要4"} or (kind == "用語" and any(x.startswith("要") for x in ls)) for kind, ls in rows)
        later = sum("要3" in ls and kind != "用語" for kind, ls in rows)
        if strict or later > care_level:
            out.append(i)
    return sorted(out)


def reasoning(outline: Path, text: str, require_review: bool = False, small: bool = False,
              review: str = REVIEW, default_level=None, what: str = "構成案"):
    """前提と丁寧さ・推論距離の手当ての [(印, 項目, 説明)]。require_review＝レビュー結果が無ければ ✘（渡す前の確認）。
    講座の設計メモでも使う（review="memo_review.md"、what="設計メモ"）。"""
    REVIEW = review  # noqa: N806（この関数の中だけ、講座の memo_review.md に読み替える）
    res = []
    from slide_profile import FAMILIARITY, FAMILIARITY_OLD
    fam = familiarity(text)
    old = FAMILIARITY_OLD in familiarity_value(text)
    lv = politeness(text)
    if lv is None and fam is not None:
        lv = FAMILIARITY[fam]          # 丁寧さは、書いていなければ詳しさから（初学者 0・多少知っている 0・かなり知っている 1）
    miss = [w for w, ok in (("聞き手のテーマへの詳しさ（初学者／多少知っている／かなり知っている）", fam is not None),
                            ("聞き手の前提知識（知っている＝…／知らない＝…）", knowledge(text))) if not ok]
    res.append(("✘" if miss else "✔", "前提と丁寧さ",
                f"必須の {'・'.join(miss)} が無い。聞いて書くまで先へ進まない（推論距離の監査の前提。オプションの表か設計メモの1節に書く）" if miss
                else f"詳しさ {fam}{'（前の版の「初学者・多少知っている」を多少知っているとして読んだ）' if old else ''}・前提知識あり・丁寧さ {lv}"))
    rv = outline.with_name(REVIEW)
    if not rv.exists():
        if not require_review:   # 推論距離の担当が設計のあとに見る（next_step が起動を案内する）。抜けているのが見えるように1行出す
            res.append(("・", "推論距離の手当て", f"まだ（設計のあとに推論距離の担当が {REVIEW} に穴を書く。そのあと根の担当が根の手当てと穴の行き先）"))
            return res
        res.append(("✘", "推論距離の手当て", f"{REVIEW} が無い（{what}の推論距離の監査の結果をそのまま残す）"))
        return res
    rv_text = rv.read_text(encoding="utf-8")
    hs = holes(rv_text)
    res += hole_form(rv_text, text)
    if not hs:
        res.append(("✘", "推論距離の手当て", f"{REVIEW} に推論距離の行が無い（穴1つを1行で、{HOLE_FORM} の形。references/inference-distance.md 4節）"))
        return res
    need = need_care(hs, lv if lv is not None else (default_level if default_level is not None else 1))
    from slide_profile import measure_only, MEASURE_KEY
    if measure_only(text):   # 測るだけの回：穴は記録として残し、手当ての節は求めない（inference-distance.md 8節）
        res.append(("・", "推論距離の手当て", f"測るだけ（{MEASURE_KEY}：測るだけ）：手当ての要る枚 {len(need)} 枚"
                    f"（{'・'.join(f'[{i}]' for i in need) or 'なし'}）を記録した。手当てはしない"))
        return res + root_care(rv_text, text, measure=True)
    res += root_care(rv_text, text)
    if not re.search(r"^##\s*根\s*$", rv_text, re.M):   # 推論距離の担当は穴を書くだけ。行き先は根の担当が根のあとに決める
        res.append(("・", "推論距離の手当て", f"まだ（根の担当が根をまとめて手当てしたあと、残りの穴を1つずつ 本文か原稿に入れる・AI の問い・設計に戻す・採らない に振り分ける）"))
        return res
    import precomments
    if what == "設計メモ":
        import check_memo
        body = check_memo.body_rows(text)
    else:
        body = body_rows(text)
    res += precomments.lines_check(rv_text, precomments.script_texts(outline.parent), body_n=len(body) if body else None)
    asked = {q["slide"] for q in precomments.parse(rv_text)[0] if not q["source"]}   # 資料の問いは穴の行き先にならない
    back = returned_slides(rv_text)
    missing = [i for i in need if i not in cared(text) | asked | back]
    if missing:
        res.append(("✘", "推論距離の手当て", "穴の行き先が無いスライド：" + "・".join(f"[{i}]" for i in missing)
                    + f"（筋・語・像がある、または あと が丁寧さ {lv} より多い。穴を1つずつ：根で閉じたなら手当てに `- [番号] 穴 → 根R1 に置き換え`、"
                    f"抜けると説明が粗くなるなら本文か原稿に中身を入れて手当てに `- [番号] 穴 → 原稿に「…」（根と別）`、抜けても通るなら {REVIEW} の「## AI の問い」に問いを、話の筋が切れるなら「## 設計に戻す穴」へ。採らないなら手当てに理由つきで。「深」は書かなくてよい）"))
    else:
        res.append(("✔", "推論距離の手当て", f"穴の要る {len(need)} 枚（{'・'.join(f'[{i}]' for i in need) or 'なし'}）に行き先がある"
                    "（根で閉じた・本文か原稿に入れた・AI の問い・設計に戻す・採らない）"))
    doubt = sorted({i for i, hl in hs.items() if any(unsure(need) for _, _, need in hl)} - set(need) - cared(text))
    if doubt:
        res.append(("・", "推論距離の迷い", "要と深の両方が付いた穴のある枚：" + "・".join(f"[{i}]" for i in doubt)
                    + "（数えていない。その枚の結論に要るなら手当てに載せ、要らなければ原稿の ※ の候補）"))
    return res


def bounds(t: float):
    return math.floor(t / MIN_PER_SLIDE), math.floor(t / LOOSE_PER_SLIDE)


def check(outline: Path, require_review: bool = False):
    text = outline.read_text(encoding="utf-8")
    body = body_rows(text)
    if body is None:
        return [("✘", "本文の枚数", "「## 構成」の表が無い（examples/zemi/outline.md の形で書く）")]
    # 小さな依頼（本文5枚以下）は構成案のレビューを省いてよい（SKILL.md）ので、レビュー結果を求めない
    small = len(body) <= 5
    from check_memo import fullwidth_alnum, table_rows, thin_amount, thin_points, untagged_numbers
    rows = table_rows(text, "構成")
    tp = thin_points(rows, "構成案「## 構成」") if rows else None
    ta = thin_amount(rows, talk=True, what="構成案「## 構成」") if rows else None
    ut = untagged_numbers(rows, "構成案「## 構成」") if rows else None
    fw = fullwidth_alnum(rows, "構成案「## 構成」") if rows else None
    import story
    import check_memo   # 例外で止まった検査は check_memo と同じく「・ 検査が途中で止まった」の行にする（前は黙って [] にした）
    copied = []   # 同梱の見本の写し（check_memo と同じ物差し）
    check_memo.guarded(copied, "見本の写し", lambda: check_memo.example_copy(text, "outline", outline))
    check_memo.guarded(copied, "資料との照らし合わせ", lambda: check_memo.source_map_check(outline, text, "outline"))   # story.md 4節
    fit = []
    if not (outline.parent / "memo.md").exists():   # 骨組みと同じ部品・幅で組んだときに、本文の場所に入らない枚（check_memo と同じ関数）
        check_memo.guarded(fit, "入りの見込み", lambda: __import__("scaffold").fit_marks(outline.parent))
        if not re.search(r"^\s*-\s*残す△\s*[：:]\s*図の字の見込み", text, re.M):   # 「- 残す△：図の字の見込み（理由）」（設計メモと同じ書き方）
            # 資料の図を2つ以上1枚に並べる枚（図の中の字が小さくなり、制作で1枚に絞り直していた）
            check_memo.guarded(fit, "図の字の見込み", lambda: __import__("figdraft").font_marks(outline.parent))
    return (count(text, body) + ([tp] if tp else []) + ([ta] if ta and ta[0] == "✘" else []) + ([ut] if ut else []) + ([fw] if fw else []) + story.check(text, "outline", story.body_numbers(text, "outline"), "構成案")
            + copied + flows(text, outline.parent) + roadmap(text, rows) + fit + script(outline, text)
            + reasoning(outline, text, require_review and not small, small))


def script(outline: Path, text: str):
    """標準の回の原稿 script.md（設計の担当が、発表者の読み上げる言葉で書く。scaffold が notes.md に入れる）の検査。
    講座と同じ検査（check_memo.script_checks）で、本文の枚の字数の目安だけ発表のもの（発表時間×300字÷本文の枚数、無ければ400字。その2割の外れまでは知らせない）。
    前は構成の表の「ノートへ」の列に原稿の中身を書き、制作の担当が書き直していたので、推論距離の担当が本物の原稿を見られず、制作の段で入った語が監査をすり抜けた。"""
    if (outline.parent / "memo.md").exists():   # 講座の作業フォルダ（check_memo が見る）
        return []
    import check_memo

    def run():
        import scaffold
        _, _, srows, _ = scaffold.plan(outline.parent)
        n = sum(1 for r in srows if (scaffold.col(r, "役割") or "本文") == "本文")
        t = minutes(text)
        per = t * 300 / max(n, 1) if t else 400
        say = f"{per:.0f}字前後" + (f"（発表 {t:g}分×300字÷本文 {n}枚）" if t else "")
        return check_memo.script_checks(outline.parent, srows, text, "outline", (round(per * 0.8), round(per * 1.2), say))
    res = []   # 例外で止まったら「・ 検査が途中で止まった」（check_memo.guarded。前は黙って [] を返した）
    check_memo.guarded(res, "原稿", run)
    return res


def roadmap(text: str, rows):
    """発表の道筋：「- 道筋：節の名前（その節が答える問い）→ …」。表紙に点と線で載り、段の名前と同じタイトルの枚は、上の小見出しが
    「背景 › 手法 › 結果」の進み具合になる。本文6枚以上で、無い（△）・本文の枚のタイトルが段に無い（△：その枚に進み具合が出ない）。
    見本のゼミで、問いはあっても答えまでの道筋が画面に無く、採点者2人が減点した。"""
    import check_memo
    from structures import plan_roles
    if not rows:
        return []
    head = rows[0]
    i_t = next((k for k, h in enumerate(head) if "タイトル" in h), None)
    roles = plan_roles(text, "outline") or {}
    body = [r for r in rows[1:] if r and r[0].strip().isdigit() and roles.get(int(r[0]), "本文") == "本文"]
    if len(body) <= 5:
        return []
    steps = check_memo.roadmap_of(text)
    if steps is None:
        return [("△", "道筋", "聞き手が答えまでの地図を先に持てるように、「- 道筋：<節の名前>（その節が答える問い）→ …」を1行"
                 "（3〜5段。節の名前は「構成」の表のタイトルの列と同じにする：表紙に点と線で載り、各枚の上の小見出しが今の節を示す進み具合になる。"
                 "名前は論文に合わせて：背景・解析手法・理論・計算・実験との比べ など）")]
    names = [re.sub(r"\s*[（(].*?[）)]\s*$", "", s).strip() for s in steps]
    if i_t is None:
        return [("✔", "道筋", " → ".join(names))]
    titles = list(dict.fromkeys(r[i_t].strip() for r in body if len(r) > i_t and r[i_t].strip() not in ("", "—", "-")))
    off = [t for t in titles if t not in names]
    unused = [n for n in names if n not in titles]
    if off or unused:
        return [("△", "道筋", "道筋の段の名前と、本文の枚のタイトルが合っていない"
                 + (f"（段に無いタイトル：{'・'.join(off[:5])}。この枚の上には進み具合が出ない）" if off else "")
                 + (f"（同じタイトルの枚が無い段：{'・'.join(unused[:5])}）" if unused else "")
                 + "。タイトルを段の名前にそろえるか、段を直す")]
    return [("✔", "道筋", " → ".join(names))]


def flows(text: str, folder=None):
    """流れ図の案（「図で見せるもの」の列）が上限（本文4枚に1枚、最低2枚）を超えたら ✘（「流れ図の理由：…」があれば通す）。"""
    import figplan
    plan = figplan.plan_from_text(text, "outline")
    if not plan:
        return []
    rows = table_rows(text, "構成") or []
    i_h = next((k for k, h in enumerate(rows[0]) if "見出し" in h), 3) if rows else 3
    body_no = [int(r[0]) for r in rows[1:] if r and r[0].strip().isdigit() and len(r) > i_h and r[i_h].strip() not in ("", "—", "-")]
    import structures as _st
    _roles = _st.plan_roles(text, "outline") or {}
    body_no = [n for n in body_no if _roles.get(n, "本文") == "本文"]   # 想定質問・確認問題などは本文の枚に数えない
    mark, msg = figplan.flow_check(figplan.flow_count(plan, body_no), len(body_no), text, "構成案")
    nf = figplan.no_figure(plan, body_no)
    import structures
    roles = structures.check_roles(text, "outline", "構成案")
    if roles is None:
        roles = [("✘", "役割", "構成案の" + f"表に「役割」の列が無い。枚ごとに {'・'.join(structures.ROLES)} から選んで書く（結論の一文を置くのは本文だけ）")]
    return structures.check_plan(text, "outline", body_no, "構成案", folder) + roles + structures.check_expected_qa(text, "outline") + [(mark or "✘", "流れ図の数", msg),
            ("✘" if nf else "✔", "図の無いスライド",
             f"「図で見せるもの」が「なし」・無い本文のスライド：{'・'.join(map(str, nf))}。{figplan.NO_FIGURE_HINT}" if nf
             else "本文のスライドすべてに図で見せるものがある")] + _data(text, folder, body_no)


def _data(text, folder, body_no):
    """資料の数字の組（data_N.md → 構成案の3b節）。発表では任意：無ければ何も出さない。"""
    import check_memo
    return check_memo.data_rows(text, Path(folder), body_no, "outline") if folder else []


def count(text: str, body):
    n = len(body)
    t = minutes(text)
    if t is None:
        return [("✔", "本文の枚数", f"{n}枚（発表時間が書いていないので数えない）")]
    lo, hi = bounds(t)
    aim = f"{math.floor(t / 2)}〜{math.floor(t / 1.5)}枚"
    if lo <= n <= hi:
        return [("✔", "本文の枚数", f"{n}枚（発表 {t:g}分。目安 {aim}、上限はゆるめに {hi}枚まで）")]
    if re.search(r"枚数の理由[：:]\s*\S", text):
        return [("✔", "本文の枚数", f"{n}枚（発表 {t:g}分の目安 {aim} から外れるが、理由が書いてある）")]
    if n < lo:
        hint = (f"下限 {lo}枚を下回る。抜けている話（前提・図の読み方・結果の論理・聞き手が引っかかる所の説明）が無いか見直す。"
                "枚数合わせの水増しはしない")
    else:
        hint = f"上限 {hi}枚を超える。範囲を絞るか、まとめられる所をまとめる"
    return [("✘", "本文の枚数", f"{n}枚（発表 {t:g}分。目安 {aim}）。{hint}。どうしても外れるなら outline.md に「枚数の理由：…」を書く")]


def main(argv=None):
    import report
    argv, full = report.take_all(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print(__doc__)
        return 2
    p = Path(argv[0]).resolve()
    if not p.exists():
        print(f"[ERROR] {p} が無い")
        return 1
    res = check(p)
    report.show(res, full)
    bad = sum(m == "✘" for m, _, _ in res)
    warn = sum(m == "△" for m, _, _ in res)
    nxt = "✘・△ なし。次の手順へ進んでよい"
    print("\n" + (f"✘ が {bad} 件。直してから先へ" if bad else
                  f"△ が {warn} 件。直すか理由を書いてから先へ" if warn else nxt) + f"（{p.name}）")
    if not bad:
        try:   # 次の手順も続けて出す（設計の担当が返答の最後の行に写す。メインが next_step を別に呼ばずに済む）
            import next_step
            print(next_step.next_line(p.parent, record=True))   # 終わりの目安つき（この担当の終わりの印も付ける。eta.py）
        except Exception:
            pass
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
