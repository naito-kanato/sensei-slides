"""講座の設計メモの確認：スライドを作る前（構成を決めた段階）に、設計メモ（memo.md）を機械的に確かめる（references/course.md 手順4）。

    python <skill>/scripts/check_memo.py _work/<講座フォルダ名>_<回の番号>/memo.md

確かめること（✘ が1つでもあれば終了コード 1。△ は終了コードに入れない）
  1. 本文の枚数：2節「話の順番」の表で、表紙・確認問題・解答を除いた行（＝本文のスライド）が、既定の10〜15枚に入っているか。
     外れたら ✘。話を足す（前提の説明・具体例・数値の例・つまずきやすい所・前後の回とのつながり）か回をまとめる（多ければ回を分ける）。
     テーマが狭いなど、どうしても外れるなら2節に「枚数の理由：…」と書く。書いてあれば ✔
  2. 出典：3節「事実と出典」の表で、確認が「○」の行の出典に、資料を特定できる手がかり
     （URL・DOI・「題名」・著者と年・条番号・頁や図の番号）がある。「厚生労働省」「薬機法」だけ、のような行は ✘
     （渡す前の確認 check_done.py も同じことを見る）
  3. 前提と丁寧さ：1節に必須の「聞き手のテーマへの詳しさ：…」（初学者／多少知っている／かなり知っている。像の一言を添える）と「聞き手の前提知識（知っている＝…／知らない＝…）」。
     無ければ ✘。丁寧さは書いていなければ詳しさから（初学者 0・多少知っている 0・かなり知っている 1）。前の版の「初学者・多少知っている」は多少知っているとして読む
  4. 推論距離の手当て：設計メモのレビューの結果（memo.md と同じフォルダの memo_review.md）の
     穴の行（「[番号] 「A ⇒ B」｜種類｜要否｜…」）で、「要」の用語があるスライドと、丁寧さを超える「要」があるスライドが、
     「## 9. 引っかかりへの手当て」に [番号] で全部載っている。レビューの前（memo_review.md が無い）なら数えない
     （ゼミの構成案と同じ照合。check_outline.py の reasoning）
  5. 話の筋・前の枚から：1節の筋の表（状況・複雑化・問い・答え）と、2節の表の「前の枚から」（そして・しかし・だから）。story.py
  6. 題の問い：筋の問いが題の問い（設計メモの見出し・地図のこの回の題）と語を1つも共有しなければ △。筋の表の「たとえ」が無ければ △。
     確認問題6問に、題の問いに答える問（〔題の問い〕か、答えの枚を根拠にした〔型：仕組み〕・なぜ の問）が無ければ △
  7. 資料との照らし合わせ（資料が土台の回。source_based）：2b節が無い・行き先も理由も無い行・理由の無い「使わない」・無い枚を指す行は ✘。
     根の段のあと、行き先を AI の問いにした持ち物に資料の問いが無ければ ✘（references/story.md 4節）
"""
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_done import vague_sources  # noqa: E402
import check_layout  # noqa: E402  字数の目安（TEXT_AIM）はここの1か所から

BODY_MIN, BODY_MAX = 10, 15                  # 講座の1回の本文の枚数（references/course.md の既定）


def table_rows(text: str, section: str):
    """「## <番号>. <section>」の節にある最初の表を [ヘッダ, 行, ...]（セルのリスト）で返す。無ければ None。"""
    m = re.search(rf"^##\s*\d*\.?\s*{section}.*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if not m:
        return None
    rows = [l for l in m.group(1).splitlines() if l.strip().startswith("|")]
    if len(rows) < 2:
        return None
    cells = [[c.strip() for c in l.strip().strip("|").split("|")] for l in rows]
    return [cells[0]] + cells[2:]            # 区切り行（|---|）を除く


def body_rows(text: str):
    """2節の表から本文のスライドの見出しのリスト。表が無ければ None。"""
    rows = table_rows(text, "話の順番")
    if rows is None:
        return None
    head = rows[0]
    i = next((k for k, h in enumerate(head) if "見出し" in h), 1)
    out = []
    for r in rows[1:]:
        h = r[i] if len(r) > i else ""
        if h and not not_body_heading(h):
            out.append(h)
    return out


def not_body_heading(h: str) -> bool:
    """表紙・確認問題・解答（・区切り）の行の●見出しか。日本語でない見出し（"Review Questions (1-1 to 1-3)"・"Answers"）も見る。
    英語の試しで、英語の確認問題の見出しを本文に数え、設計の担当が見出しを日本語に戻して逃げた。"""
    import language as LG
    return (any(w in h for w in ("表紙", "問題", "解答")) or LG.is_qa_heading(h) or bool(re.match(r"\s*(title|cover)\b", h, re.I))
            or h.strip() in ("まとめ", "Summary"))   # まとめの枚（役割「まとめ」）は本文の枚数に数えない


SCRIPT_AIM = "300〜400字"   # 講座の script.md：本文の枚の読み上げの字数の目安。依頼文（brief.py の {script_aim}）・scaffold の notes.md のコメント・
                            # cards・check_notes・steps.md はここから読むか、ここと同じ数を書く（tests/test_char_targets.py が見張る）
SCRIPT_MIN, SCRIPT_MAX = 280, 420   # これを外れた枚を △（目安 SCRIPT_AIM の少しの外れは知らせない）
SCRIPT_MEMO = re.compile(r"私の概算|概算です|開いていません|開いていない|開けていない|原資料|検索で|検索した|確かめていません|確かめられていません|未確認です|抜粋で")   # 原稿に残った作業の言い方

# 原稿が話す図の種類と、図の案の種類の食い違い（原稿は図より先に書くので、話す図と案の図が別物になりやすい）
TALK_GRAPH = re.compile(r"グラフ|曲線|横軸|縦軸|折れ線|線を超え|線と交わ")
TALK_TABLE = re.compile(r"表の[左右上下0-9０-９一二三四五]|表を見|この表|表のとおり")
TALK_FLOW = re.compile(r"流れ図")
TALK_PICTURE = re.compile(r"図は[、,][^。]{0,40}(?:位置|断面|粒|描いた|描き)")
GRAPH_KINDS_T = ("棒グラフ", "折れ線", "概略グラフ", "帯グラフ", "年表", "資料の図")
TEXTBOX_KINDS_T = ("比較", "前後", "カード", "表", "大きな数字", "流れ図", "判定の流れ図")


def figure_talk(secs: dict, kinds: dict) -> list:
    """[(枚, 原稿の言い方, 図の案の種類)]：原稿が話す図と、その枚の図の案の種類が合わない枚。
    比べで、図の案は「比較」「流れ図」なのに、原稿は「図は、同じ時刻の上と下の空気の粒の位置です」「概略のグラフで…重さの線を超えた
    ところで」と話し、採点者2人とも「原稿が描いていない図を指す」と減点した。"""
    out = []
    for n, t in secs.items():
        k = kinds.get(n)
        if not k:
            continue
        body = "\n".join(l for l in t.splitlines() if not l.strip().startswith("※"))
        for pat, ok, what in ((TALK_GRAPH, lambda k: k in GRAPH_KINDS_T, "グラフ"), (TALK_TABLE, lambda k: k == "表", "表"),
                              (TALK_FLOW, lambda k: "流れ図" in k, "流れ図"),
                              (TALK_PICTURE, lambda k: k not in TEXTBOX_KINDS_T, "絵の中身")):
            m = pat.search(body)
            if m and not ok(k):
                out.append((n, m.group(0), k, what))
                break
    return out


# 部品の図の向きと合わない、図の中の指し方（棒グラフは横棒で上から並ぶ・流れ図は上から下。位置で指すこと自体はよい）
SCRIPT_POS = {"棒グラフ": re.compile(r"右端|左端|(?:棒|グラフ)の(?:左|右)|(?:左|右)(?:が|側|の棒|から)"),
              "流れ図": re.compile(r"(?:左|右)から(?:見|読|順|右|左)|(?:左|右)の箱|右へ進")}
RECAP_MIN_BODY = 6   # 本文がこの枚数以上の講座は、最後にまとめの枚（輪読の型は、最後の拍が節のまとめなので要らない）


SCRIPT_WORDS = {   # script.md の検査の言い方（講座：講師が学習者に／発表：発表者が聞き手に）
    "memo": {"who": "学習者", "where": "設計メモの3節の確認の列か8節", "mine": "（資料外の補足）〜"},
    "outline": {"who": "聞き手", "where": "構成案の末尾の「## 迷った所」", "mine": "ここからは私のまとめです"},
}
SCRIPT_MEMO_TALK = re.compile(SCRIPT_MEMO.pattern.replace("私の概算|概算です|", ""))   # 発表の原稿：「私の概算です」は発表者が言ってよい

# 原稿の先送り：答え・中身を次の枚より先へ回す文（「答えは14枚目で出します」「理由は9枚目で見ます」「あとで」「後半で」「のちほど」）。
# あとの枚に回してよいのは筋の問いの1つだけ（references/story.md 3節）。1枚ずつ読む学習者役の試しで、1枚目と2枚目の先送りが
# 14枚目と15枚目を指し、どちらの答えを待つのか分からなくなった。「最後に、〜に答えます」（筋の問いを最後へ回す言い方と、終わりの枚の予告）は数えない
DEFER = re.compile(r"(?P<n>[0-9０-９]+(?:[・,、][0-9０-９]+)*)\s*枚目(?:の枚)?\s*(?:で|に|まで)|あとで|後で|あとの枚|後の枚|後ろの枚|後半|のちほど|後ほど")
DEFER_DO = re.compile(r"答え|見(?:ます|ましょう|てい|せま)|確かめ|扱い|説明し|出します|示します|明かし|戻り|戻って|回収|触れ|詳しく|お話し|解き|分かります")
DEFER_LAST = re.compile(r"^(?:では、?)?最後")
# 先送りでない文：過去のこと（「1990年代後半に確かめられました」）・すぐ後（「このあとで」「測定の後で」）。見直しで数えすぎていた
DEFER_NOT = re.compile(r"(?:ました|でした)[。！？]?\s*$|年代(?:の)?後半|この(?:あと|後)で|の(?:あと|後)で")
DEFER_MAX = 1   # 1回の原稿で、あとの枚へ回してよい数（筋の問いの1つ）


def deferred(secs: dict) -> list:
    """[(枚, 文)]：script.md の各枚の原稿で、答え・中身を次の枚より先へ回す文（次の枚へのつなぎ・「最後に」の予告は数えない）。"""
    import scaffold
    import check_notes as _cn
    z2h = str.maketrans("０１２３４５６７８９", "0123456789")
    out, seen = [], set()
    for n in sorted(secs):
        for s in _cn.sentences(scaffold.spoken(secs[n])):
            m = DEFER.search(s)
            if DEFER_LAST.search(s) or DEFER_NOT.search(s) or not m or not DEFER_DO.search(s[m.start():]):
                continue
            if m.group("n"):
                to = max(int(x) for x in re.split(r"[・,、]", m.group("n").translate(z2h)))
                if to <= n + 1:
                    continue   # 次の枚までは先送りではない（つなぎ）
                if to in seen:
                    continue   # 同じ行き先（表紙と問いの枚で同じ問いを2回予告）は1つに数える
                seen.add(to)
            out.append((n, s))
    return out


# 設計の段で ✘ にする作業メモの語：制作の段の check_notes.WORK_MEMO のうち、聞き手向けの文にも出る語を絞った物。
# 見直しで、「カードの4つは」（画面の部品 s.cards を指す）・「まだ実験では確認できていません」・「お手元の資料には」・「表から行だけを抜き出します」・
# 「TODOリスト」が設計の段の ✘ になり、良い文を書き換えさせていた。制作の段は前のまま（本当の当たりを落とさない）
DESIGN_WORK_MEMO = re.compile(r"(?<![A-Za-z])TODO(?=[\s:：]|$)|note to self|check the source|not sure (if|whether) the (paper|source)|ノートへ[:：]|出典を確かめ|"
                              r"確かめてから話して|(?:出典|資料|原文|論文|元の|表)[^。\n]{0,12}確認できていません|仕上げ(役|段階)|書き手(?:役|の担当)|"
                              r"(?:作業|制作|共通)のカード|cards/|(?<!お)手元の資料に(は)?(ありません|ない|無い)", re.M)


def _design_spoken(text: str, src_tags: bool) -> str:
    """設計の段の作業メモの検査に当てる原稿：読み上げない物（scaffold.spoken）・HTML のコメント・※ の行（出典と資料外の断り）を外す。"""
    import scaffold
    t = re.sub(r"<!--.*?-->", "", scaffold.spoken(text, src_tags), flags=re.S)
    return "\n".join(l for l in t.splitlines() if not l.strip().startswith("※"))


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"   # スキルに同梱の見本
EXAMPLE_SKIPPED = "同梱の見本なので見ていない（見本はこの検査より前の版で作った。作り直すときに入れる）"


def bundled_example(path) -> bool:
    """スキルに同梱の見本（examples/ の下）か。前はパスのどこかに「examples」という名前があるだけで見本とみなし、
    利用者の作業フォルダの上の段にその名前のフォルダがあると、検査が黙って切れた。"""
    return Path(path).resolve().is_relative_to(EXAMPLES)


def skip_as_example(path, what: str):
    """同梱の見本か、テストの切り替え（SENSEI_SKIP_EXAMPLE_COPY：テストは見本を写して使う）なら、検査を飛ばしたことを言う
    「・」の行の list。見本でなければ None（黙って [] を返すと、見ていないのに通ったように見えた）。"""
    import os
    if bundled_example(path) or os.environ.get("SENSEI_SKIP_EXAMPLE_COPY"):
        return [("・", what, EXAMPLE_SKIPPED)]
    return None


def script_checks(work, srows, text: str, kind: str = "memo", aim=None) -> list:
    """script.md（設計の担当が書く読み上げ原稿。scaffold が notes.md に入れ、制作の担当は書き直さない）の [(印, 項目, 説明)]。
    講座（check_memo）と発表（check_outline、kind="outline"）で共通。aim＝本文の枚の字数の (下, 上, 目安の言い方)：
    省くと講座の SCRIPT_AIM。発表は check_outline が 発表時間×300字÷本文の枚数 から渡し、出どころ〔p.12〕は組むときに外すので数えない。
    同梱の見本では「・ 見ていない」の1行だけ（skip_as_example）。"""
    import scaffold
    work = Path(work)
    skip = skip_as_example(work, "原稿")
    if skip:
        return skip
    lo, hi, say = aim or (SCRIPT_MIN, SCRIPT_MAX, SCRIPT_AIM)
    W = SCRIPT_WORDS[kind]
    res = []
    sp = work / "script.md"
    body_n = [r["#"] for r in srows if (scaffold.col(r, "役割") or "本文") in ("本文", "まとめ")]
    if not sp.exists():
        return [("△", "原稿", "script.md が無い（本文の枚ごとに「## N」と読み上げる原稿。設計の担当が書き、scaffold が notes.md に入れる）")]
    secs = {int(m.group(1)): m.group(2) for m in scaffold.NOTE_SEC.finditer(sp.read_text(encoding="utf-8"))}
    plain = (lambda s: scaffold.SRC_TAG.sub("", s)) if kind == "outline" else (lambda s: s)
    # 読み上げる字数（※ の出典・要確認の行は数えない）
    got = {n: len(re.sub(r"\s", "", plain("\n".join(l for l in t.splitlines() if not l.strip().startswith("※"))))) for n, t in secs.items()}
    short = [n for n in body_n if got.get(n, 0) < 150]
    if short:
        res.append(("△", "原稿", "script.md に原稿が無いか短い枚（150字未満）：" + "・".join(map(str, short[:8]))
                    + f"（本文の枚は{say}。1文目で前の枚からつなぎ、図の読み方・根拠・橋渡し・次への予告）"))
    # 本文の枚の字数の幅（比べの4本で、300〜400字に入ったのは 3〜10 枚/10 とばらつき、最大 501 字の枚があった。少しの外れは許す）
    body_only = [r["#"] for r in srows if (scaffold.col(r, "役割") or "本文") == "本文"]
    off = [f"{n}（{got[n]}字）" for n in body_only if got.get(n, 0) >= 150 and not lo <= got[n] <= hi]
    if off:
        res.append(("△", "原稿の字数", f"本文の枚の原稿が{say}から外れた枚：" + "・".join(off[:8])
                    + f"（長い枚は1文を短くして補足を削る。短い枚は根拠の数字・例か、{W['who']}の経験への橋渡しを足す）"))
    # 作業の経緯の言い方（※ の行は出典・要確認の行なので見ない）。断りは設計メモ・構成案へ、原稿は聞き手に言う言い方だけ
    import check_notes as _cn
    memo_re = SCRIPT_MEMO if kind == "memo" else SCRIPT_MEMO_TALK
    # 制作の段の原稿の検査（check_notes.WORK_MEMO）が ✘ にする言い方は、ここでも ✘（notes.md に入るのと同じ、読み上げない物を外した原稿に当てる）。
    # 設計の段で △ のまま通すと、制作の担当が原稿を書き直していた
    work_hits = [f"{n}「{m.group(0)}」" for n, t in secs.items() for m in [DESIGN_WORK_MEMO.search(_design_spoken(t, kind == "outline"))] if m]
    memo_hits = [f"{n}「{m.group(0)}」" for n, t in secs.items()
                 for m in [memo_re.search("\n".join(l for l in t.splitlines() if not l.strip().startswith("※")))] if m]
    hits = list(dict.fromkeys(work_hits + memo_hits))
    if hits:
        card = "。「カードの」は作業のメモと同じ言い方なので、画面の箱は「下の4つ」のように位置か中身の言葉で指す" if any("カードの" in h for h in work_hits) else ""
        res.append(("✘" if work_hits else "△", "原稿の作業メモ", "原稿は聞き手に向けた言葉だけにする。作り手の作業の言い方が残っている枚：" + "・".join(hits[:6])
                    + (f"（うち {'・'.join(work_hits[:4])} は制作の段の原稿の検査でも ✘）" if work_hits else "")
                    + f"（確かさの断り・作業の経緯は{W['where']}へ。原稿は「〜とされます」「{W['mine']}」のように聞き手に言う形だけ{card}）"))
    mid = _cn.mid_tags(secs)   # 資料外の補足の札が文の途中（原稿のページで札にならない。比べの講座で2か所）
    if mid:
        res.append(("✘", "補足の札の位置", "資料外の補足の札が文の途中にある：" + "・".join(f"{n}「…{s}」" for n, s in mid[:5])
                    + "（札は行の頭に：読まない補足なら別の行にして「※（資料外の補足）…」、講座の講師のまとめは改行して段落の頭に「（資料外の補足）」）"))
    late = deferred(secs)
    if len(late) > DEFER_MAX:   # 先送りが2つ以上：筋の問いのほかにも、あとの枚へ回した問い・中身がある
        res.append(("△", "原稿の先送り", f"答え・中身をあとの枚へ回す文が {len(late)} か所：" + "・".join(f"{n}「{s[:24]}」" for n, s in late[:4])
                    + f"。あとの枚に回してよいのは筋の問いの1つだけ（重なると、{W['who']}はどの答えを待っているのか分からなくなる）。"
                    "ほかの問い・中身はその枚か次の枚で答え、「N枚目で見ます」「あとで」と先送りしない"))
    import figplan as _fp
    kinds = {r["#"]: _fp.parse_fig(scaffold.col(r, "図で見せるもの", "図"))[1] for r in srows}
    # 部品の図の向きと合わない指し方（比べと見本で「右端の〜」「棒グラフの左が」が横棒の上下、「左から」が縦の流れ図だった）
    pos = [f"{n}「{m.group(0)}」" for n, t in secs.items() for k in [kinds.get(n)] if k in SCRIPT_POS
           for m in [SCRIPT_POS[k].search(t)] if m]
    if pos:
        res.append(("△", "原稿の図の指し方", "部品の図の向きと合わない指し方（棒グラフは横棒で図の案の順に上から、流れ図は上から下）：" + "・".join(pos[:6])
                    + "（「右の棒」→「下の『〇〇』の棒」、「左から見て」→「上から見て」。位置で指すのはよい）"))
    talk = figure_talk(secs, {n: k for n, k in kinds.items() if k})
    if talk:
        res.append(("△", "原稿の図の種類", "原稿は、その枚の図の案の図を話す（原稿は図より先に書くので、話す図が案と別物になりやすい）。"
                    "食い違う枚：" + "・".join(f"{n}「{s[:14]}」→図の案は{k}" for n, s, k, _ in talk[:5])
                    + "。原稿を図の案に合わせて直すか、図の案をその図に替える"))
    # 手当てで原稿に回したものが script.md にあるか（制作の段の check_notes で見つかると、制作の担当が原稿を直していた）
    import check_notes as _cn
    lack = _cn.missing_care(text, secs)
    if lack:
        res.append(("✘", "原稿の手当て", "手当てで原稿に回すと書いたのに、script.md に無い：" + "、".join(f"[{n}] {w}" for n, w in lack[:6])
                    + "（手当ては script.md のその枚の原稿に直接入れる。制作の担当は原稿を書き直さない。言い方を変えたなら、手当ての行も直す）"))
    return res


def recap_check(text: str, srows, col):
    """講座の最後のまとめの枚（役割「まとめ」）。本文6枚以上で無ければ ✘。睡眠の比べで、まとめの枚が無いと採点者2人が減点した
    （部品 s.recap と scaffold の組みはあったが、標準の回の設計の担当に知らせる所も検査も無く、作られなかった）。"""
    import story
    role = lambda r: col(r, "役割") or "本文"   # noqa: E731
    body = [r["#"] for r in srows if role(r) == "本文"]
    name, _ = story.arc_of(text)
    if len(body) < RECAP_MIN_BODY or (name or "").startswith("輪読"):
        return []
    rec = [r["#"] for r in srows if role(r) == "まとめ"]
    if not rec:
        return [("✘", "まとめの枚", f"本文 {len(body)} 枚の講座に、最後のまとめの枚が無い。2節の表の最後の本文の枚のあと（確認問題の前）に、"
                 f"●見出し「まとめ」・役割「まとめ」の行を1つ足す（形は話の型の既定「{story.recap_kind(text)}」。青帯は筋の表の「答え」の一文。"
                 "新しい事実は入れない。references/story.md 3節）。scaffold が s.recap で組む")]
    after = [n for n in body if n > rec[0]]
    if after:
        return [("✘", "まとめの枚", f"まとめの枚（{rec[0]}枚目）のあとに本文の枚がある（{after[0]}枚目）。まとめは最後の本文の枚のあと・確認問題の前に")]
    r = next(x for x in srows if x["#"] == rec[0])
    band = re.sub(r"\s", "", col(r, "青帯（結論）", "青帯") or "")
    kind_ = story.recap_kind(text)
    pts = [p.strip() for p in re.split(r"\s*/\s*", col(r, "本文の要点") or "") if p.strip() and p.strip() not in ("—", "-")]
    bad = []
    if len(band) > 36:
        bad.append(f"青帯が {len(band)} 字（36字まで。答えの一文を縮める）")
    if kind_ in ("前と後", "選び方"):
        pairs = [p for p in pts if re.search(r"→|⇒", p)]
        if not 2 <= len(pairs) <= 3:
            bad.append(f"本文の要点に「{'聞く前の見方 → 今わかったこと' if kind_ == '前と後' else 'こんなとき → 選ぶもの'}」の対を「 / 」で区切って2〜3組（今 {len(pairs)} 組）")
        long_ = [s for p in pairs for s in re.split(r"\s*(?:→|⇒)\s*", p) if len(re.sub(r"\s", "", s)) > 14]
        if long_:
            bad.append("対の片側は14字まで（箱の中で1行）：" + "・".join(f"「{s[:16]}」" for s in long_[:3]))
    if bad:
        return [("✘", "まとめの枚", f"{rec[0]}枚目（形「{kind_}」）：" + "。".join(bad))]
    out = [("✔", "まとめの枚", f"{rec[0]}枚目（形「{kind_}」）")]
    ans = ((story.story_table(text) or {}).get("答え") or ("", None))[0]
    if kind_ in ("前と後", "選び方") and ans:   # ほかの形は scaffold が筋の答えをそのまま入れる
        right = " ".join(re.split(r"\s*(?:→|⇒)\s*", p, maxsplit=1)[-1] for p in pts if re.search(r"→|⇒", p))
        if right and not (story.words(right) & story.words(ans)):
            out.append(("△", "まとめの要点と答え", f"{rec[0]}枚目の対の右（今わかったこと）に、筋の答え（答えの一言）の語が無い。"
                        "1組目を「題の問いへの素朴な答え → 答えの一言」に（片側14字まで）"))
    return out


def lesson_titles(text: str, memo: Path):
    """(題の候補, 地図の問い) ：設計メモの見出し「# 設計メモ：第N回 <題>（<講座名>）」と、講座の地図のこの回の行の「題」（と「問い」の列があればそれ）。"""
    titles, asks = [], []
    m = re.search(r"^#\s*設計メモ\s*[：:]\s*(?:第\s*[0-9０-９]+\s*回\s*)?(.+?)\s*(?:（[^（）]*）)?\s*$", text, re.M)
    if m and "<" not in m.group(1):
        titles.append(m.group(1).strip())
    work = Path(memo).resolve().parent
    lesson = re.search(r"_(\d{2})$", work.name)
    if lesson:
        readme = work.parent.parent / work.name[:lesson.start()] / "00_README.md"
        sec = re.search(r"^##\s*全体の地図.*?(?=^##\s|\Z)", readme.read_text(encoding="utf-8"), re.M | re.S) if readme.exists() else None
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in (sec.group(0).splitlines() if sec else []) if l.strip().startswith("|")]
        if len(rows) >= 3:
            head = rows[0]
            for r in rows[2:]:
                if r and re.sub(r"\D", "", r[0]) == str(int(lesson.group(1))):
                    for k, h in enumerate(head):
                        v = r[k] if k < len(r) else ""
                        if v and v not in ("—", "-"):
                            if h == "題" and v not in titles:
                                titles.append(v)
                            elif h == "問い":
                                asks.append(v)
    return titles, asks


def title_question_check(text: str, memo: Path):
    """筋の問いが、題の問い（地図のこの回の題・問い）につながっているか（講座）。語が1つも重ならず、同じ問いの語（なぜ・本当 など）も無ければ △。
    題が問いの形でない（「ベイズの定理」）・地図に問いの列も無いなら見ない（全部は機械で判定できないので、ゆるく）。
    比べの試しで、冒頭の驚きのデータに引っぱられて筋の問いが題の問いからずれ、
    まとめにも確認問題にも題の問いの答えが入らなかった。"""
    import story
    titles, asks = lesson_titles(text, memo)
    qs = [t for t in titles if story.QUESTION_SHAPE.search(t)] + asks
    q = ((story.story_table(text) or {}).get("問い") or ("", None))[0]
    if not qs or q in ("", "—", "-"):
        return []
    if re.search(r"問いを(?:題から)?変える理由[：:]\s*\S", text):
        return [("✔", "題の問い", "筋の問いを題から変えている（理由あり）")]
    if any(story.linked(q, t) for t in qs):
        return [("✔", "題の問い", f"筋の問い「{q[:24]}」は題「{qs[0][:24]}」につながる")]
    return [("△", "題の問い", f"筋の問いに答えると、題の問いにも答えたことになるか確かめる（機械は語の重なりだけを粗く見ている）。"
             f"筋の問い「{q[:30]}」が、題の問い「{qs[0][:30]}」と語を1つも共有していない。"
             "入口は学習者がすでに持っている経験か予想から入り、題の問いへ橋渡しする（学習者の予想・経験 → それと食い違う事実 → 題の問い）。"
             "題と違う問いにするなら1節に「問いを変える理由：…」")]


def analogy_check(text: str, body_n: int):
    """筋の表の「たとえ」（答えの仕組みを日常の何に置き換えるか）。講座の本文6枚以上で、行が無い・空なら △。"""
    import story
    st = story.story_table(text)
    if st is None or body_n <= 5 or not (st.get("答え") or ("",))[0]:
        return []
    t = (st.get("たとえ") or ("", None))[0]
    if t in ("", "—", "-"):
        return [("△", "筋のたとえ", "筋の表に「たとえ」の行が無い（答えの下に「| たとえ | — | 〜は、〜のようなもの | <答えの枚> |」。"
                 "答えの一言を学習者の日常に置き換える一文。答えの枚の図と原稿で使う）")]
    return [("✔", "筋のたとえ", t[:30])]


def quiz_title_check(text: str):
    """確認問題6問のうち1問が、題の問いに答える問か：〔題の問い〕の印があるか、答えの枚（story.answer_slides）を根拠にした
    〔型：仕組み〕か「なぜ」の問があれば ✔、無ければ △。比べの試しで、6問に題の問いを問う問が無かった。"""
    import story
    import structures
    items = structures.quiz_items(text)
    if not items:
        return []
    tagged = [k for k, v in items.items() if "題の問い" in v[0]]
    if tagged:
        return [("✔", "確認問題の題の問い", f"{tagged[0]}（〔題の問い〕）")]
    ans = story.answer_slides(text, "memo")
    form, _, want = story.ANSWER_FORM.get(story.q_type(text), story.ANSWER_FORM["なぜ"])
    hit = [k for k, v in items.items() if v[2] in ans and
           ((m := structures.QUIZ_TYPE_TAG.search(v[0])) and m.group(1).strip() in want or re.search(r"なぜ|どうして", v[0]))]
    if hit:
        return [("✔", "確認問題の題の問い", f"{hit[0]}（{items[hit[0]][2]}枚目＝答えの枚）")]
    where = "・".join(map(str, ans)) or "<答えの枚>"
    return [("△", "確認問題の題の問い", "確認問題の1問は、この回の題の問いに答えられたかを確かめる。6問に、題の問い（筋の問い）に答える問が無い。"
             f"1問を、答えの枚を根拠に「<題の問い>」へ{form}で答えさせる問にする"
             f"（〔題の問い〕〔ゴールN・{where.split('・')[0]}枚目〕〔型：{want[0]}〕。解答の〔要素〕に答えの一言と根拠。"
             f"答えの枚：{where}。6問ちょうど・型3種類以上はそのまま）")]


# ---- 悪い回の底上げ（同じ版でも1本ごとに出来が揺れる。下振れの回に共通した抜けを、書いた段で知らせる） ----

ROADMAP = re.compile(r"^\s*-\s*道筋\s*[：:]\s*(.+?)\s*$", re.M)
ROADMAP_STEP_MAX = 14   # 1段の字数の目安（表紙の1行に3〜4段が入る）


def roadmap_of(text: str):
    """1節の「- 道筋：A → B → C」の段のリスト（無ければ None）。表紙に載る。"""
    m = ROADMAP.search(text or "")
    if not m or m.group(1).strip() in ("", "—", "-") or m.group(1).lstrip().startswith("<"):
        return None
    return [s.strip() for s in re.split(r"\s*(?:→|⇒|->)\s*", m.group(1)) if s.strip()]


def roadmap_check(text: str, body_n: int):
    """学習者が答えまでの地図を先に持てるように、表紙に今日の道筋を1行。本文6枚以上で、無い・段の数や長さが外れていれば △。"""
    if body_n <= 5:
        return []
    steps = roadmap_of(text)
    if steps is None:
        return [("△", "道筋", "学習者が答えまでの地図を先に持てるように、1節に「- 道筋：<段1> → <段2> → <段3>」を1行"
                 f"（3〜4段、1段{ROADMAP_STEP_MAX}字まで。段の後ろに（その段が答える問い）を足せる。表紙の題の下に点と線で載る）")]
    long_ = [s for s in steps if len(re.sub(r"[（(].*?[）)]\s*$", "", s)) > ROADMAP_STEP_MAX]   # （答える問い）は数えない
    if not 2 <= len(steps) <= 5 or long_:
        return [("△", "道筋", f"道筋は3〜4段・1段{ROADMAP_STEP_MAX}字まで（今：{len(steps)}段"
                 + (f"、長い段：{'・'.join(long_[:3])}" if long_ else "") + "）")]
    return [("✔", "道筋", " → ".join(steps))]


GOAL_STOP = {"説明", "理由", "自分", "見分", "判断", "根拠", "違", "仕組", "見方", "指摘", "場合", "全体", "一言", "部分"}
DRAWN_KINDS = ("模式図", "棒グラフ", "折れ線", "概略グラフ", "帯グラフ", "年表", "資料の図", "写真", "流れ図", "判定の流れ図")   # 流れ図は順序・手順を見せる


def goals_of(text: str) -> list:
    """1節の「言えるようになること」の番号つきの行。"""
    m = re.search(r"言えるようになること[^\n]*\n((?:\s*\d+[.．].*\n?)+)", text or "")
    return [re.sub(r"^\s*\d+[.．]\s*", "", l).strip() for l in (m.group(1).splitlines() if m else []) if l.strip()]


def goal_figure_check(text: str):
    """ゴールに出てくる話題（漢字・カタカナの語）を見出し・青帯で扱う本文の枚が、どれも文字の箱（カード・比較・前後・表・流れ図）だけなら △。
    比べで、ゴールの1つ（乱気流のとき機内で起きること）の枚が文字の箱だけで、採点者2人が「核心の一部にしか図が無い」と減点した。"""
    import figplan
    rows = table_rows(text, "話の順番")
    goals = goals_of(text)
    if not rows or not goals:
        return []
    head = rows[0]
    ix = lambda *ns: next((k for k, h in enumerate(head) if any(n in h for n in ns)), None)   # noqa: E731
    i_head, i_sum, i_fig, i_role = ix("見出し"), ix("青帯", "結論"), ix("図で見せる"), ix("役割")
    get = lambda r, i: (r[i] if i is not None and i < len(r) else "")   # noqa: E731
    body = [r for r in rows[1:] if r and r[0].strip().isdigit() and (get(r, i_role) or "本文").strip() == "本文"]
    bad = []
    for g in goals:
        for w in dict.fromkeys(re.findall(r"[一-龥々ァ-ヴー]{2,}", g)):
            if w in GOAL_STOP:
                continue
            hit = [r for r in body if w in get(r, i_head) + get(r, i_sum)]
            if not hit or len(hit) == len(body):   # どの枚にも出ない語・全部の枚に出る語（テーマそのもの）は見ない
                continue
            if any(figplan.REASON_WORDS.search(get(r, i_fig)) for r in hit):   # 文字の比べが合う話題（誤りの説明の比べなど）は「外す理由：…」で通す
                continue
            if not any(figplan.parse_fig(get(r, i_fig))[1] in DRAWN_KINDS for r in hit):
                bad.append(f"「{w}」（{'・'.join(r[0].strip() for r in hit)}枚目）")
    if not bad:
        return [("✔", "ゴールの図", "ゴールの話題を扱う枚に、図（模式図・グラフなど）がある")]
    return [("△", "ゴールの図", "ゴールに入っている話題は、少なくとも1枚を図（模式図・グラフ）で見せる（文字の箱だけだと、その話題のしくみが残らない）。"
             "文字の箱だけの話題：" + "・".join(bad[:4]) + "。その中の1枚の図の案を、模式図かグラフに"
             "（誤りの説明の比べのように文字の比べが合う枚は、図の案に「外す理由：…」）")]


ASKS_REASON = re.compile(r"なぜ|理由|どう変わる|どうなる|比べ|違い|予想")
GIVES_REASON = re.compile(r"から|ため|ので|なぜなら|により|によって|ことで|結果|せいで|おかげで|すると|すれば|⇒|→|その[^、。]{1,10}で|\bbecause\b|\bso\b|\bsince\b|therefore|\bthus\b|as a result|which means")


def quiz_reason_check(text: str):
    """どの解答にも、理由のつなぎ（〜から・〜ため・〜ことで）が無ければ △（理由を問わない問題も。誤りの指摘ならなぜ誤りか、
    やり方ならなぜ効くか）。比べで、「〜を超えると〜になる」のような結論だけの解答が、採点者2人に「なぜかが無い」と減点された。
    理由を問う問題に限っていたときは、「何を変えるか」の解答の理由の無さを採点者が減点し続けた。"""
    import structures
    items = structures.quiz_items(text)
    bare = [k for k, v in items.items() if v[3] and not GIVES_REASON.search(re.sub(r"〔[^〕]*〕", "", v[3]))]
    if not items:
        return []
    if not bare:
        return [("✔", "解答の理由", "どの解答にも理由がある")]
    return [("△", "解答の理由", "解答は、結論だけでなく、なぜそうなるかまで1文で書く（誤りの指摘ならなぜ誤りか、やり方ならなぜ効くか、"
             "計算なら何が何倍に効くから）。学習者が自分の答えのどこが足りないかを確かめられる。"
             "理由のつなぎ（〜から・〜ため・〜ことで）が無い解答：" + "・".join(bare[:6]))]


EXPERIENCE = re.compile(r"体験|経験|予想|思って|思い込|感じ|あなた|ふだん|普段|いつも|日常|身近|したこと|見たこと|乗った|乗る|使った|使う|手を")


def entry_experience_check(text: str):
    """本文の最初の2枚の見出し・青帯・要点に、学習者がすでに持っている経験か予想が一言も無ければ △（数字・定義・よく聞く説明だけで始まる）。
    比べで、本文の1枚目が数字の比べから入った回は、原稿の表紙で体験に触れていても、採点者2人が入口を低く付けた。"""
    rows = table_rows(text, "話の順番")
    if not rows:
        return []
    head = rows[0]
    ix = lambda *ns: next((k for k, h in enumerate(head) if any(n in h for n in ns)), None)   # noqa: E731
    i_role = ix("役割")
    cols = [k for k in (ix("見出し"), ix("青帯", "結論"), ix("本文の要点")) if k is not None]
    body = [r for r in rows[1:] if r and r[0].strip().isdigit()
            and ((r[i_role] if i_role is not None and i_role < len(r) else "本文").strip() == "本文")]
    if len(body) <= 5:
        return []
    first = body[:HOOK_BODY]
    said = " ".join(r[k] for r in first for k in cols if k < len(r))
    if EXPERIENCE.search(said):
        return [("✔", "入口の経験", "本文の最初の枚に、学習者の経験か予想がある")]
    return [("△", "入口の経験", "入口は学習者がすでに持っている経験か予想から入る（数字・定義・よく聞く説明だけで始めない）。"
             f"本文の最初の {len(first)} 枚（{'・'.join(r[0].strip() for r in first)}枚目）の見出し・青帯・要点に、"
             "学習者の体験や予想を一言（「〜したとき、〜と感じた」「〜だと思っていませんか」）。原稿だけで触れても画面に残らない")]


CONCRETE = re.compile(r"[0-9０-９]|「[^」]+」|例[：:）)]|たとえば|例えば")
CONCRETE_MIN = 0.5    # 本文のスライドのうち、具体的なもの（数値・具体例）がある枚の割合の下限


def concreteness(rows):
    """2節の表で、本文の各行（図で見せるもの・本文の要点・青帯）に数値か具体例（「…」・例：）があるか。半分に満たなければ △。
    以前の試験で、本文が「〜を確認」「〜を考慮」の言い換えばかりで、数値の出てくる枚が11枚中2枚だった。"""
    head = rows[0]
    i_h = next((k for k, h in enumerate(head) if "見出し" in h), 1)
    cols = [k for k, h in enumerate(head) if any(w in h for w in ("図で見せる", "本文", "青帯"))]
    body, plain = 0, []
    for r in rows[1:]:
        h = r[i_h] if len(r) > i_h else ""
        if not h or not_body_heading(h):
            continue
        body += 1
        t = re.sub(r"第[0-9０-９]+回", "", " ".join(r[k] for k in cols if k < len(r)))   # 「第1回の〜」は数値に数えない
        if not CONCRETE.search(t):
            plain.append(r[0])
    if not body:
        return ("✔", "中身の具体さ", "本文のスライドが無い")
    n = body - len(plain)
    if n >= CONCRETE_MIN * body:
        return ("✔", "中身の具体さ", f"本文 {body}枚のうち {n}枚に数値か具体例がある")
    return ("△", "中身の具体さ", "各枚の行は、その題材でしか言えない中身（値・名前・場面・結果）を持つ（どの題材にも言える一般論で終わらせない）。"
            f"本文 {body}枚のうち、数値か具体例（「…」・例：）がある枚が {n}枚（半分以上に）。無い枚：{'・'.join(plain)}。"
            "各枚に、出典つきの数値・実際の場面の例・間違いやすい例のうち合うものを1つ足す")


POINTS_MIN = 3        # 本文の要点の数の下限（SKILL.md の書き方は 3〜4個）
THIN_ROWS_MAX = 0.5   # 要点が POINTS_MIN に満たない本文の行の割合の上限（見本：講座 1/10・ゼミ 0/12、Codex の試作 7/10）


def point_count(cell: str) -> int:
    """本文の要点のセルの項目の数（／ / ； ・ 改行で分ける）。"""
    cell = re.sub(r"<br\s*/?>", "／", cell or "")
    return len([p for p in re.split(r"\s*(?:／|/|・|；|;)\s*", cell) if p.strip(" ★")])


TAG = re.compile(r"〔[^〕]+〕")
NUMERIC = re.compile(r"[0-9０-９]")


def untagged_numbers(rows, what="設計メモ2節"):
    """本文の要点のうち、数値があるのに出どころ〔…〕が無い項目のある枚 → △。書き手（軽いモデル）が材料を探さずに書けるように、
    構成を決めるときに「どこから引くか」まで決めておく（論文なら〔II. Observation〕〔Fig. 2〕〔要旨〕、講座なら〔事実3〕＝3節の表の3行目、
    自分の計算なら〔発表者の概算〕、講座は〔講師の概算〕）。"""
    head = [h.strip() for h in rows[0]]
    k = next((i for i, h in enumerate(head) if "本文の要点" in h), None)
    kr = next((i for i, h in enumerate(head) if "役割" in h), None)
    if k is None:
        return None
    bad, n_num = [], 0
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit() or (kr is not None and kr < len(r) and r[kr].strip() not in ("", "本文")):
            continue
        items = [x for x in re.split(r"\s*(?:／|/|；|;)\s*", r[k] if k < len(r) else "") if x.strip()]
        nums = [x for x in items if NUMERIC.search(TAG.sub("", x))]
        n_num += len(nums)
        if any(not TAG.search(x) for x in nums):
            bad.append(r[0].strip())
    if not n_num:
        return None
    if bad:
        return ("△", "要点の出どころ", f"数値のある要点に出どころ〔…〕が無い枚：{'・'.join(bad)}。要点の後ろに〔II. Observation〕〔Fig. 2〕〔要旨〕"
                f"（講座は〔事実3〕＝3節の表の行）、自分の計算なら〔発表者の概算〕（講座は〔講師の概算〕）と書く（{what}。カードが、その所を書き手に渡す）")
    return ("✔", "要点の出どころ", f"数値のある要点 {n_num}個すべてに出どころ")


def thin_points(rows, what="設計メモ2節"):
    """本文の行のうち、要点が POINTS_MIN 個に満たない行が半分を超えたら ✘（スライドの中身が薄くなる。Codex の試作は要点2個の行ばかりで、
    スライドの本文も中身の無い字数合わせの行で埋まった）。役割の列があれば本文の行だけを見る。"""
    head = [h.strip() for h in rows[0]]
    k = next((i for i, h in enumerate(head) if "本文の要点" in h), None)
    if k is None:
        return None
    kr = next((i for i, h in enumerate(head) if "役割" in h), None)
    kh = next((i for i, h in enumerate(head) if "見出し" in h), 1)
    body, thin = 0, []
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit():
            continue
        role = r[kr].strip() if kr is not None and kr < len(r) else ""
        h = r[kh] if kh < len(r) else ""
        if (role and role != "本文") or (not role and (not_body_heading(h) or "区切り" in h)):
            continue
        body += 1
        if point_count(r[k] if k < len(r) else "") < POINTS_MIN:
            thin.append(r[0].strip())
    if not body:
        return None
    if len(thin) > THIN_ROWS_MAX * body:
        return ("✘", "本文の要点の数", f"本文 {body}枚のうち {len(thin)}枚で、本文の要点が {POINTS_MIN}個に満たない（{'・'.join(thin)}）。"
                f"{what}の「本文の要点」を枚ごとに 3〜4個にする：結論を支える中身（根拠・数値・例・限り・間違いやすい所など、その枚に合うもの）。"
                "数は部品の箱が埋まって本文の場所に入る量の目安。言い換えや「〜の見方」のような中身の無い要点は数えない")
    return ("✔", "本文の要点の数", f"本文 {body}枚のうち、要点が {POINTS_MIN}個に満たない枚は {len(thin)}枚")


AMOUNT_MIN = 80   # 講座の本文の要点の字数（〔…〕・★・区切りを除く）の下限。目安は 100〜150字
AMOUNT_FLOOR = 40        # 講座で、これ未満の本文の枚は ✘（画面だけで何の話か分からない）
AMOUNT_FLOOR_TALK = 30   # 発表で、これ未満の本文の枚は ✘（極端に少ない枚だけ。見本のゼミの図が大きい枚は 38字）


def thin_amount(rows, talk=False, what="設計メモ2節"):
    """本文の枚で要点の字数が AMOUNT_FLOOR（発表は AMOUNT_FLOOR_TALK）未満なら ✘、講座は AMOUNT_MIN 未満なら △（大きな数字・図が主役・本文の形の無い枚とまとめは除く）。
    要点はそのまま画面に載るので、短いと画面だけで概要がつかめず、原稿と往復になる（2026-11-27、要点1つ20字までで作った講座は1枚 26〜61字で、本人が見にくいと言った。
    100〜150字のころの講座は見やすかった）。AI は「スライドの文字は少なく」という発表向けの助言に寄りやすく、作る側も削るほど検査が通るので、少ない側を止める。"""
    head = [h.strip() for h in rows[0]]
    k = next((i for i, h in enumerate(head) if "本文の要点" in h), None)
    if k is None:
        return None
    kr = next((i for i, h in enumerate(head) if "役割" in h), None)
    kh = next((i for i, h in enumerate(head) if "見出し" in h), 1)
    kf = next((i for i, h in enumerate(head) if "本文の形" in h), None)
    kg = next((i for i, h in enumerate(head) if "図で見せるもの" in h), None)
    body, short, bare = 0, [], []
    floor = AMOUNT_FLOOR_TALK if talk else AMOUNT_FLOOR
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit():
            continue
        role = r[kr].strip() if kr is not None and kr < len(r) else ""
        h = r[kh] if kh < len(r) else ""
        if (role and role != "本文") or (not role and (not_body_heading(h) or "区切り" in h)) or "まとめ" in h:
            continue
        form = r[kf].strip() if kf is not None and kf < len(r) else ""
        fig = r[kg] if kg is not None and kg < len(r) else ""
        if (kf is not None and form in ("—", "-", "－", "なし", "")) or "大きな数字" in fig or "図が主役" in fig + form:
            continue   # 文字が少ないのが形の枚（全面の図・大きな数字・図が主役）
        body += 1
        cell = re.sub(r"\s*(?:／|/|；|;)\s*|[★⇒｜\s]", "", TAG.sub("", r[k] if k < len(r) else ""))
        import figplan
        if fig and figplan.pptx_part(fig):   # 比較・表・カード・前後は PowerPoint の部品の文字として画面に載るので数える
            cell += re.sub(r"[\s（）()、と→|｜／=＝]", "", fig.split("：", 2)[-1])
        if len(cell) < floor:
            bare.append(f"{r[0].strip()}（{len(cell)}字）")
        elif len(cell) < AMOUNT_MIN and not talk:
            short.append(f"{r[0].strip()}（{len(cell)}字）")
    if not body:
        return None
    if bare:
        aim = check_layout.TALK_AMOUNT["TEXT_AIM"] if talk else check_layout.COURSE_AMOUNT["TEXT_AIM"]   # 目安は check_layout の1か所から
        return ("✘", "本文の量", f"要点の字数が {floor}字未満の本文の枚：{'・'.join(bare[:10])}"
                + (f"（ほかに {AMOUNT_MIN}字未満：{'・'.join(short[:10])}）" if short else "")
                + f"。画面だけでは何の話か分からない。{what}の要点を 1枚 {aim}に：「見出し：中身」の中身に、根拠の数値・理由・例・限りまで書く"
                "（言い換えや中身の無い句で埋めない。文字が少ないのが形の枚なら、図で見せるものを「大きな数字」か「図が主役」に）")
    if short:
        return ("△", "本文の量", f"要点の字数が {AMOUNT_MIN}字未満の枚：{'・'.join(short[:10])}。要点はそのまま画面に載る。"
                "学習者が画面だけで概要をつかめるよう、1枚 " + check_layout.COURSE_AMOUNT["TEXT_AIM"] + "に：「見出し：中身」の中身に、根拠の数値・理由・例・限りまで書く"
                "（言い換えや中身の無い句で埋めない）")
    return ("✔", "本文の量", f"本文 {body}枚のうち、要点が {AMOUNT_MIN}字未満の枚は {len(short)}枚")


# 要点の文章調：組んだあとに描画の検査（check_layout.sentence_lines）が文章調の WARN にする行を、設計メモの段で知らせる。
# 標準の流れでは制作の担当は WARN を直さないので、文で書いた要点がそのまま画面に残っていた。
# 数えない行：見出し（「〜とは：」の所）・限定の語尾（事実の限定は残す決まり）・読点の無い短い言い切り（「〜を示す」程度は残してよい）
PROSE_HEDGE = re.compile(r"(?:とされる|ことがある|場合がある|ことが多い|とは限らない|かもしれない|うる|可能性がある)$")
PROSE_MIN = 20   # 読点の無い行は、この字数以上だけ数える


def point_lines(form: str, cell: str) -> list:
    """[(行, 見出しか)]：本文の要点を、骨組みと同じ部品（scaffold.form_code）に入れたときの文字の行（書式の印 {r:…} は外す）。"""
    import ast
    import scaffold
    out = []
    for code in scaffold.form_code(form, scaffold.items_of(cell)):
        try:
            tree = ast.parse(code.strip())
        except SyntaxError:
            continue
        heads = {id(c.args[0]) for c in ast.walk(tree) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "block" and c.args}
        lits = sorted((x for x in ast.walk(tree) if isinstance(x, ast.Constant) and isinstance(x.value, str) and "TODO" not in x.value),
                      key=lambda x: (x.lineno, x.col_offset))
        for x in lits:
            t = x.value
            while re.search(r"\{[a-z]+:[^{}]*\}", t):
                t = re.sub(r"\{[a-z]+:([^{}]*)\}", r"\1", t)
            out += [(line.strip(), id(x) in heads) for line in t.split("\n") if line.strip()]
    return out


def prose_points(srows) -> list:
    """[(印, 項目, 説明)]：本文の枚の要点で、文で書いた行（日本語の回だけ呼ぶ）。"""
    import scaffold
    hits = []
    for r in srows:
        if (scaffold.col(r, "役割") or "本文") != "本文":
            continue
        for line, head in point_lines(scaffold.col(r, "本文の形"), scaffold.col(r, "本文の要点")):
            u = check_layout.unquoted(line).replace(" ", "").replace("　", "")
            box = {"type": check_layout.MSO_TEXTBOX, "ph": None, "text": line, "name": "本文", "size": 22}
            if head or not check_layout.sentence_lines([box]) or PROSE_HEDGE.search(u):
                continue
            if "、" in u or "，" in u or len(u) >= PROSE_MIN:
                hits.append(f"[{r['#']}]「{line if len(line) <= 22 else line[:8] + '…' + line[-12:]}」")   # 直す所は行の終わり
    if not hits:
        return []
    return [("△", "要点の文章調", f"本文の要点が文で書かれている行が {len(hits)} 行：" + "・".join(hits[:6])
             + (f" ほか {len(hits) - 6} 行" if len(hits) > 6 else "")
             + "（組むと描画の検査が文章調の WARN にする）。要点は名詞句で切る：「〜できない」→「〜不可」、「AするとBになる」→「A ⇒ B」、"
             "または「見出し：中身」。言い方だけを変え、数値・理由・例・限りと字数は減らさない（本文の量は1枚 "
             + check_layout.COURSE_AMOUNT["TEXT_AIM"] + "のまま）。「〜とされる」などの限定の語尾は残す")]


# 事実の行の限定（言い切りを弱める言葉）。「または」は並べるときにも使うので、事実の側では見ない（枚の側で残っていれば通す）
# 英語などの語も見る（英語の試しで、設計の担当が英語の要点に「(ことがある)」と日本語の印を付けて通していた）
HEDGE_FACT = re.compile(r"とされ|考慮|望ましい|努力義務|場合が?ある|ことがある|可能性|一部|原則"
                        r"|(?i:\b(?:may|might|can|could|often|usually|typically|generally|some|likely|is considered|are considered"
                        r"|is thought|are thought|in principle|recommended|should)\b)")
HEDGE = re.compile(HEDGE_FACT.pattern + r"|または|あるいは|いずれか|選択肢|例[：:）)]|の例|目安|など"
                   r"|(?i:\b(?:or|either|e\.g\.|for example|such as|about|around|approximately|up to|at least|roughly)\b|~|≈)")


def hedged_facts(text: str, rows):
    """事実の行（3節）の限定（または・一部・〜とされる・考慮・望ましい など）が、その〔事実N〕を使う枚の青帯・本文の要点で
    外れていないか（その枚の文に限定の言葉が1つも無ければ △）。試しの回で、「〜とされる」の事実が、設計メモで言い切り、スライドの表で「必須」と強まった。"""
    try:
        import facts
        _, fh, frows = facts.memo_facts(text)
    except (SystemExit, Exception):
        return None
    head = [h.strip() for h in rows[0]]
    cols = [i for i, h in enumerate(head) if "青帯" in h or "結論" in h or "本文の要点" in h]
    if not cols:
        return None
    hits = []
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit():
            continue
        line = " ".join(r)
        said = " ".join(r[i] for i in cols if i < len(r))
        for k in sorted({int(x) for x in re.findall(r"事実\s*(\d+)", line)}):
            if not 1 <= k <= len(frows):
                continue
            words = sorted(set(HEDGE_FACT.findall(" ".join(frows[k - 1][:2]))))
            if words and not HEDGE.search(said):
                hits.append(f"[{r[0].strip()}] 事実{k}の「{'・'.join(words[:2])}」")
    if not hits:
        return None
    return ("△", "事実の限定", "事実の行の限定が、その事実を使う枚の青帯・本文の要点で外れている：" + "、".join(hits[:6])
            + ("…" if len(hits) > 6 else "") + "。事実の確かさと範囲（誰に・いつ・どの程度）を、枚の文で広げも強めもしない"
            "（「〜とされる」を言い切りに、「一部」を全体に、「考慮する」を「必須」にしない）")


WHEN = re.compile(r"\d{4}\s*年|年度|\d+\s*月|時点|現在|\d{4}[-/.]\d|\b(?:19|20)\d{2}\b|(?i:\bas of\b)"   # 英語の年・as of も
                  r"|条件|温度|試料|測定|測り方|℃|°C|\d\s*K\b|の下で|において")   # 測定のデータは時点より条件（温度・試料・測り方）
DENOM = re.compile(r"分母|÷|／|うち|中\s*\d|中の|に対し|あたり|当たり|全国|全体|のなかで|に占める"
                   r"|(?i:\b(?:out of|of all|per|among|share of)\b)")


def data_slides(rows, what="設計メモ2節", dsets=None):
    """データN を使う枚（図の案か本文の要点で指す）の青帯・本文の要点に、時点（年・年度・月・時点）が無い、
    割合（%・割）なのに分母（〜のうち・全国の・÷）が無い → △。試しの回で、時点の違う値が1枚に混ざり（7年前の平均と今年の値）、
    よかった回は「分子：〇〇の数（各年3月末）／分母：全国の〇〇の数（各前年3月末）」まで書いていた。
    データの段（3b節）の「時点」「分母」の欄に書いてあれば、その データN を使う枚には要らない（8本すべてで出て、担当が枚ごとに書き足していた）。"""
    def field(refs, name):
        out = []
        for k in refs:
            v = ((dsets or {}).get(k) or (dsets or {}).get(str(k)) or {}).get("fields", {}).get(name, "")
            if re.sub(r"[—\-－\s]", "", v.split("（")[0]) or re.search(r"（.+）", v):
                out.append(v)
        return " ".join(out)
    head = [h.strip() for h in rows[0]]
    cols = [i for i, h in enumerate(head) if "青帯" in h or "結論" in h or "本文の要点" in h]
    if not cols:
        return None
    no_when, no_denom = [], []
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit() or not re.search(r"データ\s*\d", " ".join(r)):
            continue
        refs = [int(x) for x in re.findall(r"データ\s*(\d+)", " ".join(r))]
        said = " ".join(r[i] for i in cols if i < len(r))
        if not WHEN.search(said + " " + field(refs, "時点")):
            no_when.append(f"[{r[0].strip()}]")
        decided = any("分母" in ((dsets or {}).get(k) or (dsets or {}).get(str(k)) or {}).get("fields", {}) for k in refs)
        if re.search(r"%|％|割", said) and not DENOM.search(said) and not decided:
            no_denom.append(f"[{r[0].strip()}]")
    notes = []
    if no_when:
        notes.append("時点か条件が無い：" + "・".join(no_when[:8]) + "（いつ・どの条件の値か。統計なら「〇年〇月末」「〇年度」、測定なら温度・試料・測り方）")
    if no_denom:
        notes.append("割合なのに分母が無い：" + "・".join(no_denom[:8]) + "（何のうちの割合か。「全国の〇〇のうち」「÷ 全体の数」）")
    if not notes:
        return None
    return ("△", "データの枚の時点と分母", "数字には、比べられる条件（いつ・何のうち・どの条件で）を添える。"
            f"{what}でデータを使う枚の青帯・本文の要点に、" + "。".join(notes) + "。1枚に条件の違う値を混ぜるなら、それぞれに条件を書く")


FULLWIDTH = re.compile(r"[０-９Ａ-Ｚａ-ｚ．％]+")


def fullwidth_alnum(rows, what="設計メモ2節"):
    """青帯（結論）と本文の要点にある全角の英数字（「第２版」「Ｖｅｒ２．０」）を △。スライドにそのまま出て、半角の数字と混ざる。"""
    head = [h.strip() for h in rows[0]]
    cols = [i for i, h in enumerate(head) if "青帯" in h or "結論" in h or "本文の要点" in h]
    if not cols:
        return None
    hits = []
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit():
            continue
        found = sorted({m for i in cols if i < len(r) for m in FULLWIDTH.findall(r[i])})
        if found:
            hits.append(f"[{r[0].strip()}] {'・'.join(found[:3])}")
    if not hits:
        return None
    return ("△", "全角の英数字", f"{what}の青帯・本文の要点に全角の英数字：{'、'.join(hits[:6])}{'…' if len(hits) > 6 else ''}。"
            "半角に直す（「第2版」「Ver.2.0」「50項目」）。スライドにそのまま出て、半角の数字と混ざる")


MEMO_REVIEW = "memo_review.md"


CLAIM_LEFT = re.compile(r"[ぁ-ん](?:る|い|た|ない|れる)$|[くしい]て$|と$|ほど$|[がはを][^、]{1,12}(?:る|い)$")


def claim_term_holes(memo: Path) -> list:
    """memo_review.md の用語の行のうち、「A ⇒ B」の A が主張（〜が増える・〜が先に起きる）なのに、同じ枚に論拠・出どころの行が無い行 → △。
    比べで、推論距離の担当が「X が増える ⇒ Y」を用語（Y の語の意味）だけで済ませ、A がなぜ成り立つかの穴を
    書かずに残し、採点者が全員「説明の飛躍」と減点した。A の理由がその枚か前の枚にあるなら、行の末尾に「A の理由：N枚目」と書く。"""
    import check_outline as co
    rp = memo.parent / MEMO_REVIEW
    if not rp.exists():
        return []
    rows = co.HOLE_ANY.findall(rp.read_text(encoding="utf-8"))
    why = {n for n, _, kind, _, _ in rows if kind.strip() in ("論拠", "出どころ")}
    bad = []
    for n, joint, kind, need, rest in rows:
        if kind.strip() != "用語" or n in why or "の理由：" in rest or "⇒" not in joint:
            continue
        left = joint.split("⇒")[0].strip(" 「」")
        if CLAIM_LEFT.search(left):
            bad.append(f"[{n}]「{left[:16]}」")
    if not bad:
        return []
    return [("△", "主張の継ぎ目", "穴を1つ見つけても、同じ継ぎ目のほかの所（A そのもの・⇒ の理由）も試す（語の穴を埋めると、隣の理由の穴を見落としやすい）。"
             "A がその枚か前の枚で言えていなければ、論拠の行を別に立てる（答えにつながるなら筋）。語の穴だけを書いた主張の継ぎ目："
             + "・".join(bad[:5]) + "。理由がもうあるなら、行の末尾に「A の理由：N枚目」")]


def answer_chain_holes(memo: Path) -> list:
    """memo_review.md の推論距離の行のうち、論拠（なぜ・どうやって）の穴に深・あとだけが付き、「答えにつながらない：理由」も無い行 → △。
    比べで、4本とも推論距離の担当が答えの理由の1段を見つけたのに、2本は深・あとにして残し、採点者が全員減点した
    （答えの理由そのものの穴だった）。答えにつながるかは担当が決める：つながるなら筋に、つながらないなら理由を1行。"""
    import check_outline as co
    rp = memo.parent / MEMO_REVIEW
    if not rp.exists():
        return []
    bad = []
    for n, joint, kind, need, rest in co.HOLE_ANY.findall(rp.read_text(encoding="utf-8")):
        ls = co.labels(need)
        if kind.strip() != "論拠" or "要1" in ls or not (ls & {"深", "要3"}) or "答えにつながらない" in rest:
            continue
        bad.append(f"[{n}]「{joint.strip()[:20]}」（{need.strip()}）")
    if not bad:
        return []
    return [("△", "答えにつながる穴", "答えに直接つながる穴は、深・あとだけにしない（その前提が無いと、話の筋の答えの「なぜ」が1段抜けるなら筋を付けて架ける）。"
             "論拠の穴を深・あとだけにした行：" + "・".join(bad[:5]) + "。答えにつながるなら要否に筋を足して手当てする（事実が要れば「設計に戻す穴」へ）。"
             "つながらないなら、行の末尾に「答えにつながらない：理由」")]


def data_rows(text: str, work: Path, body_no, kind: str = "memo") -> list:
    """3b節「データ」：組の書き方、図の案が指すデータNがあるか、データを描く図があるか。kind="outline" は発表の構成案（3b節は任意）。"""
    import data
    import figplan
    import structures
    if data.section(text) is None:
        if data.files(work):
            return [("✘", "データ", "data_N.md があるのに3b節が無い（python <skill>/scripts/data.py merge <work>）")]
        if kind == "outline":   # 発表も、探したかどうかは必ず残す（組が無ければ「見つからなかった：理由」でよい）
            return [("✘", "データ", "data_1.md が無い。資料の表・図から比べられる数字の組を2組まで書く。無ければ「## 見つからなかった：理由」と"
                     "「- 調べたこと：」。書いたら python <skill>/scripts/data.py merge <work>")]
        return [("・", "データ", "3b節が無い（講座は、設計の担当が筋を決める前に比べられる数字の組を data_1.md に探す。references/course.md 手順4）")]
    ds = data.datasets(text)
    nf = data.memo_not_found(text)
    res = []
    texts = [f.read_text(encoding="utf-8") for f in data.files(work)]
    n_sets, n_nf = sum(len(data.parse(t)) for t in texts), sum(len(data.not_found(t)) for t in texts)
    if texts and (n_sets, n_nf) != (len(ds), len(nf)):   # 雛形の3b節の見出しだけ残っている・data_N.md を書き足した あとに merge していない
        res.append(("✘", "データ", f"data_N.md（組 {n_sets}・見つからなかった {n_nf}）と3b節（組 {len(ds)}・見つからなかった {len(nf)}）がずれている。"
                    "python <skill>/scripts/data.py merge <work> で入れ直す"))
    bad = [f"データ{n}：{'・'.join(p)}" for n, d in ds.items() if (p := data.problems(d))]
    if bad:
        res.append(("✘", "データ", "；".join(bad[:4])))
    cells = {n: " ".join(v) for n, v in figplan.fig_cells(text, kind).items()}   # 構成の表と図の案の表の両方
    used = {n for c in cells.values() for n in data.refs(c)}
    missing = sorted(used - set(ds))
    if missing:
        res.append(("✘", "データ", f"図の案が指すデータが3b節に無い：{'・'.join(f'データ{n}' for n in missing)}"))
    if not ds:
        res.append(("・", "データ", f"比べられる数字の組は見つからなかった（{'／'.join(nf)}）。しかし はデータ無しで組む" if nf else "3b節に組が無い"))
    elif not used and not re.search(r"データを使わない理由[：:]\s*\S", text):
        res.append(("✘", "データ", "3b節にデータがあるのに、描く図が無い。強い組なら、図の案を「目的：種類：データN」（棒グラフ・折れ線・帯など）にして見せる。"
                    "弱い組（別の読み方で驚きが消える）なら使わずに、1節に「データを使わない理由：…」と書く"))
    elif not bad and not missing:
        res.append(("✔", "データ", f"{len(ds)}組。図で使うもの：{'・'.join(f'データ{n}' for n in sorted(used)) or 'なし'}"))
    return res


def fact_count(text: str):
    """3節「事実と出典」の表の行の数（空の行は数えない）。表が無ければ None。"""
    m = re.search(r"^##\s*3[.．]?\s*事実と出典.*?(?=^##\s)", text + "\n## ", re.M | re.S)
    if not m:
        return None
    rows = [l for l in m.group(0).splitlines() if l.startswith("|") and not re.match(r"^\|\s*-", l)]
    rows = rows[1:]   # 見出しの行
    return sum(1 for l in rows if any(c.strip() for c in l.strip("|").split("|")))


LATIN_NAME = re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9.-]*[A-Za-z]{2})[A-Za-z][A-Za-z0-9.-]*[A-Za-z0-9]|[A-Za-z]+-?\d[\w.-]*")


def _heads_and_bands(text: str, kind: str):
    """話の順番・構成の表の本文の枚の (●見出し, 青帯) のリスト（記号・数字を外して比べやすく）。"""
    import structures
    rows = structures._plan_table(text, kind) or []
    if not rows:
        return []
    head = rows[0]
    i_h = next((k for k, h in enumerate(head) if "見出し" in h), None)
    i_b = next((k for k, h in enumerate(head) if "青帯" in h or "結論" in h), None)
    norm = lambda s: re.sub(r"[\s、。・,.「」（）()〔〕\[\]0-9０-９%％]", "", s or "")   # noqa: E731
    out = []
    for r in rows[1:]:
        if not (r and r[0].strip().isdigit()):
            continue
        h = norm(r[i_h]) if i_h is not None and len(r) > i_h else ""
        b = norm(r[i_b]) if i_b is not None and len(r) > i_b else ""
        if (h or b) and b not in ("—", "-", ""):
            out.append((h, b))
    return out


def example_copy(text: str, kind: str, path):
    """同梱の見本（examples/ の設計メモ・構成案）の写し：本文の枚の●見出しか青帯が、見本のどれかの枚とほぼ同じ
    （似ている度合い 0.8 以上）枚が3枚以上か本文の3割以上なら ✘。見本と同じテーマの依頼で、Antigravity の設計が
    見本の見出し・つなぎ・青帯をほぼそのまま写した。"""
    import difflib
    root = Path(__file__).resolve().parents[1]
    skip = skip_as_example(path, "見本の写し")   # 見本そのもの・テスト（見本を写して使う）では見ない
    if skip:
        return skip
    mine = _heads_and_bands(text, kind)
    if len(mine) < 4:
        return []
    sim = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()   # noqa: E731
    worst = (0, None)
    for ex in sorted((root / "examples").glob("*/_work/*/memo.md")) + sorted((root / "examples").glob("*/outline.md")):
        theirs = _heads_and_bands(ex.read_text(encoding="utf-8"), "memo" if ex.name == "memo.md" else "outline")
        same = sum(1 for h, b in mine if any((len(h) >= 4 and h2 and sim(h, h2) >= 0.8) or (len(b) >= 8 and b2 and sim(b, b2) >= 0.8)
                                             for h2, b2 in theirs))
        if same > worst[0]:
            worst = (same, ex)
    n, ex = worst
    if n >= 3 or (ex and n / len(mine) >= 0.3):
        name = ex.parent.name if ex.name == "memo.md" else ex.parent.name + "/outline.md"
        return [("✘", "見本の写し", f"本文 {len(mine)} 枚のうち {n} 枚の●見出しか青帯が、同梱の見本（{name}）とほぼ同じ。"
                 "見本は形（表の列・書き方）だけを見る。話の順番・見出し・青帯は、この依頼の聞き手・ゴール・集めた事実から組み直す")]
    return []


EVERYDAY_NAMES = ("PowerPoint", "Word", "Excel", "Google", "Windows", "Mac", "iPhone", "Android", "YouTube", "LINE", "ChatGPT", "Wikipedia", "PDF", "URL", "Web")   # 説明の要らない身近な名前


def term_order(text: str, rows, scaffold):
    """用語の初出（推論距離の網。スクリプトで安く見られる所だけ。深い監査は推論距離の担当がする）：
    4節の用語が、本文の枚の青帯・要点に初めて出る枚で説明されているか（「語：」「語（」「語＝」が無く、あとの枚にあれば △）と、
    青帯・要点の英字の名前（3字以上か数字入り）が4節にも前提知識の「知っている」にも無い（△）。
    試しで、3枚目で「2048トークン」と使ってから4枚目でトークンを説明し、「BLOOM」は説明が無かった。"""
    sec4 = re.search(r"^##\s*4\..*?(?=^##\s|\Z)", text, re.S | re.M)
    gloss = sec4.group(0) if sec4 else ""
    known = re.search(r"知っている\s*[＝=]\s*([^／\n]*)", text)
    known = known.group(1) if known else ""
    terms = [t.strip() for t in re.findall(r"(?:^-\s*|、)\s*([^\s、（(：:]{2,12})（", gloss, re.M)]
    body = [(r["#"], scaffold.TAG.sub("", " / ".join(scaffold.col(r, *c) or "" for c in (("青帯（結論）", "青帯"), ("本文の要点",), ("図で見せるもの", "図")))))
            for r in rows if (scaffold.col(r, "役割") or "本文") == "本文"]
    late = []
    for t in terms:
        hits = [n for n, s in body if t in s]
        if len(hits) < 2:
            continue
        defs = [n for n, s in body if re.search(r"(?:^|[/／]\s*|[（(])★?" + re.escape(t) + r"\s*[：:＝=（(]", s)]   # 要点の頭の「語：…」「語（…」
        if defs and hits[0] not in defs and defs[0] > hits[0]:
            late.append(f"{t}（{hits[0]}枚目で使い、{defs[0]}枚目で説明）")
    names = []
    for n, s in body:
        for m in LATIN_NAME.findall(s):
            if len(m) >= 3 or any(c.isdigit() for c in m):
                if m not in gloss and m not in known and m not in EVERYDAY_NAMES and m not in [x for x, _ in names]:
                    names.append((m, n))
    out = []
    if late:
        out.append(("△", "用語の初出", "説明より前の枚で使っている：" + "・".join(late[:5]) + "（初めて出る枚で一言説明するか、言い方を変える。推論距離の担当も見る）"))
    if names:
        out.append(("△", "説明の無い英字の名前", "4節にも前提知識にも無い：" + "・".join(f"{m}（{n}枚目）" for m, n in names[:8])
                    + "（4節に一言の説明を足し、初めて出る枚でも言う。知っている側の名前なら前提知識に足す）"))
    return out


STOPPED = "検査が途中で止まった（スキルの不具合。直さなくてよい）"


def stopped(names: str, e: Exception):
    """例外で止まった検査の「・」の行（✘ にはしない。前は黙って抜け、通ったのか止まったのか担当にも分からなかった）。"""
    first = (str(e).strip().splitlines() or [""])[0]
    return ("・", names, f"{STOPPED}：{type(e).__name__}" + (f": {first[:60]}" if first else ""))


def guarded(res: list, names: str, fn):
    """fn() の結果（[(印, 項目, 説明)] か1組か None）を res に足す。例外で止まったら「・」の行を足す。"""
    try:
        out = fn()
    except Exception as e:   # noqa: BLE001
        res.append(stopped(names, e))
        return None
    if out:
        res.extend(out if isinstance(out, list) else [out])
    return out


def chunk_count(srows) -> list:
    """1枚の文の塊（見出しの違う要点＋比較・前後・カード）が3つを超える枚。描画の検査は4つで ERROR。"""
    import scaffold
    many = []
    for r in srows:
        if (scaffold.col(r, "役割") or "本文") != "本文":
            continue
        pts = scaffold.items_of(scaffold.col(r, "本文の要点"))
        heads = {p.partition("：")[0].strip("★ ") for p in pts if "：" in p and "→" not in p.partition("：")[0]}
        loose = sum(1 for p in pts if "：" not in p or "→" in p.partition("：")[0])   # 展開（A → B）・見出しの無い文は1つずつ
        fig = scaffold.col(r, "図で見せるもの", "図")
        pname = scaffold.part_name(fig)
        part = pname == "s.compare"   # 描画の検査（check_layout.text_units）と同じ数え方：比較は1つ、前後・カード・表の中の文字は数えない
        if len(heads) + loose + part > 3:
            many.append(f"[{r['#']}] 見出し{len(heads)}つ" + (f"＋見出しの無い要点{loose}つ" if loose else "") + ("＋部品" if part else ""))
        if pname == "s.compare":   # 比較の各列は3行以上（描画の検査）。図の案に各列3つ書いてあれば、スクリプトがそのまま組める
            m = re.search(r"（([^（）]{2,80})）\s*と\s*[^（）：。、]{1,16}（([^（）]{2,80})）", fig)
            if m and min(len([x for x in re.split(r"[、／/]", g) if x.strip()]) for g in m.groups()) < 3:
                many.append(f"[{r['#']}] 比較の列が3つ未満（各列3つ：根拠の数値・例・よくある間違い）")
    if not many:
        return []
    return [("✘", "文の塊の数", "塊が3つを超える枚：" + "・".join(many[:6]) + "。要点（行）は3〜4個のまま、見出しは2〜3つに："
             "同じ見出しの下に2行まとめる（「例：a」「例：b」）か、補足の要点は原稿へ（描画の検査は塊4つで ERROR。制作の担当が全部の枚を組み直していた）")]


def unbuildable_check(srows) -> list:
    """スクリプトが組めない図の案（日本語の回だけ呼ぶ）。"""
    import scaffold
    bad = scaffold.unbuildable(srows)
    if not bad:
        return []
    return [("✘", "部品の図の書き方", "スクリプトが組めない図の案：" + "；".join(f"[{n}] {name} は「{form}」の形で" for n, name, form in bad[:5])
             + "（中身まで設計メモに書く。表なら行ごとのセル、判定なら はい・いいえ の行き先）")]


def unchecked_facts(text: str) -> list:
    """確認がまだの事実を残さない（設計の担当がその場で確かめる。試しで、「一般」にした数値の行が2回とも残り、往復が増えた）。"""
    import facts
    _, fh, frows = facts.memo_facts(text)
    i_ok = next((k for k, h in enumerate(fh) if "確認" in h), 3)
    todo = [r for r in frows if facts.unchecked(r, i_ok)]
    if not todo:
        return []
    return [("✘", "事実の確かめ", f"確認がまだの行が {len(todo)} 行（設計の担当が確かめる）："
             + " / ".join(f"「{r[0][:16]}」" for r in todo[:5])
             + "。数値・年・固有の名前を含む行は「一般」にできない。確かめて ○・△ にするか、確かめきれなければ ×（確かめられず）")]


def check(memo: Path, require_review: bool = False):
    """[(✔/✘/△, 項目, 説明)] を返す。require_review＝レビュー結果が無ければ ✘（渡す前の確認）。"""
    text = memo.read_text(encoding="utf-8")
    res = []
    body = body_rows(text)
    if body is None:
        res.append(("✘", "本文の枚数", "2節「話の順番」の表が無い（assets/course/memo.md の形で書く）"))
    else:
        n = len(body)
        reason = re.search(r"枚数の理由[：:]\s*\S", text)
        if BODY_MIN <= n <= BODY_MAX:
            res.append(("✔", "本文の枚数", f"{n}枚（既定 {BODY_MIN}〜{BODY_MAX}枚）"))
        elif reason:
            res.append(("✔", "本文の枚数", f"{n}枚（既定 {BODY_MIN}〜{BODY_MAX}枚から外れるが、理由が書いてある）"))
        else:
            hint = "話を足す（前提・具体例・数値の例・つまずきやすい所・前後の回とのつながり）か、回をまとめる" if n < BODY_MIN else "回を分ける"
            res.append(("✘", "本文の枚数", f"{n}枚（既定 {BODY_MIN}〜{BODY_MAX}枚）。{hint}。どうしても外れるなら2節に「枚数の理由：…」を書く"))
    import figplan
    plan = figplan.plan_from_text(text, "memo")
    rows = table_rows(text, "話の順番") or []
    body_no = [int(r[0]) for r in rows[1:] if r and r[0].strip().isdigit() and r[1:2] and
               not not_body_heading(r[1])]
    if plan:
        mark, msg = figplan.flow_check(figplan.flow_count(plan, body_no), len(body_no), text, "設計メモ")
        res.append((mark or "✘", "流れ図の数", msg))
        nf = figplan.no_figure(plan, body_no)
        res.append(("✘" if nf else "✔", "図の無いスライド",
                    f"5節「図の案」が「なし」・無い本文のスライド：{'・'.join(map(str, nf))}。{figplan.NO_FIGURE_HINT}" if nf
                    else "本文のスライドすべてに図の案がある"))
    if rows:
        res.append(concreteness(rows))
        tp = thin_points(rows)
        if tp:
            res.append(tp)
        ta = thin_amount(rows)
        if ta:
            res.append(ta)
        ut = untagged_numbers(rows)
        if ut:
            res.append(ut)
        import data as _dm
        for extra in (fullwidth_alnum(rows), hedged_facts(text, rows), data_slides(rows, dsets=_dm.datasets(text))):
            if extra:
                res.append(extra)
        import structures
        roles = structures.check_roles(text, "memo", "設計メモ2節")
        res += roles if roles is not None else [("✘", "役割", "設計メモ2節の" + f"表に「役割」の列が無い。枚ごとに {'・'.join(structures.ROLES)} から選んで書く（結論の一文を置くのは本文だけ）")]
        import structures
        res += structures.check_plan(text, "memo", body_no, "設計メモ2節", memo.parent)
        res += structures.check_quiz_plan(text, "memo")
        import story
        res += story.check(text, "memo", story.body_numbers(text, "memo"), "設計メモ2節")
        res += title_question_check(text, memo)   # 筋の問い・答え・確認問題を、題の問いにつなぐ（比べの試しから）
        res += analogy_check(text, len(body_no))
        res += quiz_title_check(text)
        res += roadmap_check(text, len(body_no)) + goal_figure_check(text) + quiz_reason_check(text) + entry_experience_check(text)
    res += data_rows(text, memo.parent, body_no)
    nfacts = fact_count(text)
    if nfacts is not None and body_no and nfacts < len(body_no):
        res.append(("△", "事実の数", f"3節の事実の行が {nfacts} 行で、本文の {len(body_no)} 枚より少ない。"
                    "1枚に1つ以上、そのテーマの具体（数値・年・固有の名前・実際の例）を事実の行にして本文の要点に〔事実N〕で付ける。"
                    "一般論（見方・比べ方）だけの枚が続くと、どのテーマでも言える講座になる"))
    bad = vague_sources(memo)
    if bad is None:
        res.append(("✘", "出典", "3節「事実と出典」の表が無い"))
    elif bad:
        res.append(("✘", "出典", f"○ なのに資料を特定できない行が {len(bad)} 件（書名・URL・頁などを足すか、確認を × にする）："
                    + " / ".join(f"「{a[:14]}」→{b[:20]}" for a, b in bad[:4])))
    else:
        res.append(("✔", "出典", "○ の行はすべて資料を特定できる"))
    guarded(res, "冒頭とくり返し", lambda: design_content(text))
    guarded(res, "資料との照らし合わせ", lambda: source_map_check(memo, text, "memo"))   # 筋に乗らない資料の持ち物を落とさない（story.md 4節）
    # PowerPoint の部品で組む図の案を、スクリプトが読める書き方か（読めないと、制作の担当が中身を考えて手で組む。
    # コミュニケーション講座の試しで、表の中身・判定の書き方が読めず、制作の担当が本文12枚を丸ごと書き直した）
    srows = None
    try:
        import scaffold
        _, _, srows, _ = scaffold.plan(memo.parent)
    except Exception as e:   # noqa: BLE001
        res.append(stopped("文の塊の数・用語の初出・入りの見込み・まとめの枚・見本の写し・原稿・部品の図の書き方・要点の文章調", e))
    if srows is not None:   # 1つの検査が止まっても、ほかの検査は続ける（前は1つの例外で後ろの検査がまとめて黙って抜けた）
        guarded(res, "文の塊の数", lambda: chunk_count(srows))
        guarded(res, "用語の初出", lambda: term_order(text, srows, scaffold))
        guarded(res, "入りの見込み", lambda: scaffold.fit_marks(memo.parent))   # 骨組みと同じ部品・幅で組んだときに、本文の場所に入らない枚・列に入らない要点
        guarded(res, "図の字の見込み", lambda: __import__("figdraft").font_marks(memo.parent))   # 資料の図を2つ以上1枚に並べる枚（図の中の字が小さくなり、制作で1枚に絞り直していた）
        guarded(res, "まとめの枚", lambda: skip_as_example(memo, "まとめの枚") or recap_check(text, srows, scaffold.col))   # 見本はまとめの枚より前に作った
        guarded(res, "見本の写し", lambda: example_copy(text, "memo", memo))
        guarded(res, "原稿", lambda: script_checks(memo.parent, srows, text))   # 原稿は設計の担当が script.md に書く（制作の担当は書き直さない）
        import language as _LG   # 図の案を読むスクリプト・文章調の判定は日本語の書き方だけ（ほかの言語の回は、読めない所を担当が組む）
        try:
            ja = _LG.is_japanese(_LG.deck_language(start=memo.parent))
        except Exception as e:   # noqa: BLE001
            ja = False
            res.append(stopped("部品の図の書き方・要点の文章調", e))
        if ja:
            guarded(res, "部品の図の書き方", lambda: unbuildable_check(srows))
            guarded(res, "要点の文章調", lambda: skip_as_example(memo, "要点の文章調") or prose_points(srows))   # 見本はこの検査より前に作った
    guarded(res, "事実の確かめ", lambda: unchecked_facts(text))
    import check_outline  # 関数の中で読む（check_outline → check_memo の循環を避ける）
    res += check_outline.reasoning(memo, text, require_review, review=MEMO_REVIEW, default_level=0, what="設計メモ")
    res += answer_chain_holes(memo)
    res += claim_term_holes(memo)
    return res


HOOK_BODY = 2   # 本文の最初の何枚までに、問いか意外な事実を置くか（試しで、仕組みの説明が3枚続いてから問いが出て「引き込みが遅い」と減点された）


def _fig_src(text: str, n: int) -> list:
    """5節「図の案」の表の、その枚の行の全部のセル（値の出どころの列も）。"""
    rows = table_rows(text, "図の案") or []
    return [" ".join(r) for r in rows[1:] if r and r[0].strip() == str(n)]


def design_content(text: str):
    """[(印, 項目, 説明)]：設計の中身で、外から見た採点で毎回減点された所（別のレビューが無いので ✘）。
    ・冒頭：本文の最初の HOOK_BODY 枚に、問い（？）か意外な事実（しかし・データN・数字の青帯）が無い
    ・くり返し：同じデータN を、本文の2枚以上の図で見せている（4枚目と9枚目で同じ表、と減点された）"""
    rows = table_rows(text, "話の順番")
    if not rows:
        return []
    head = rows[0]
    ix = lambda *names: next((k for k, h in enumerate(head) if any(n in h for n in names)), None)   # noqa: E731
    i_role, i_fig, i_pts, i_sum, i_link = ix("役割"), ix("図で見せる"), ix("本文の要点"), ix("青帯", "結論"), ix("前の枚から")
    get = lambda r, i: (r[i] if i is not None and i < len(r) else "")   # noqa: E731
    body = [r for r in rows[1:] if r and r[0].strip().isdigit() and (get(r, i_role) or "本文").strip() == "本文"]
    if not body:
        return []
    mark = "✘"
    out = []
    first = body[:HOOK_BODY]
    asks = lambda r: "？" in get(r, i_pts) + get(r, i_sum) or "?" in get(r, i_pts) + get(r, i_sum)   # noqa: E731
    data_ref = lambda r: re.search(r"データ\s*\d", get(r, i_fig) + get(r, i_pts) + get(r, i_sum))   # noqa: E731
    sec3b = re.search(r"^##\s*3b\..*?(?=^##\s|\Z)", text, re.S | re.M)
    surprise = bool(sec3b and re.search(r"^-\s*驚き\s*[:：]", sec3b.group(0), re.M))
    if surprise:
        # 3b節に驚きがあれば、最初の枚でそのデータを指す（冒頭の謎）。「しかし（壁）」のつなぎや筋の表の問いの枚だけでは通さない
        # （研究発表からの講座の試しで、2・3枚目が背景と「未検証」の説明だけのまま通り、驚きの数字2つが9・13枚目に回った）
        hooked = any(data_ref(r) or asks(r) for r in first)
        if hooked and not any(data_ref(r) for r in first):   # 問いはあるが、一番強い材料（驚き）があとに回っている：知らせるだけ
            out.append(("△", "冒頭の問い", f"本文の最初の {len(first)} 枚に問いはあるが、3b節の驚きのデータ（データN）を使っていない。"
                        "驚きが学習者の予想と食い違うなら、冒頭の謎の材料に（「〜のはずが、実際は〜。なぜ？」、要点に「（データN）」。謎は筋の問いの入口にし、別の問いとして先送りしない）。references/story.md 3節"))
    else:   # 驚きが無い回は前のまま：問い（？）・データN・しかし・筋の表の問いを置いた枚
        hooked = any(asks(r) or data_ref(r) or "しかし" in get(r, i_link) for r in first)
        try:
            import story
            qn = ((story.story_table(text) or {}).get("問い") or ("", None))[1]
            hooked = hooked or (qn is not None and str(qn) in {r[0].strip() for r in first})
        except Exception:
            pass
    if not hooked:
        out.append((mark, "冒頭の問い", f"本文の最初の {len(first)} 枚（{'・'.join(r[0] for r in first)}枚目）に、"
                    + "学習者が答えを知りたくなる問いが無い（背景の説明や「しかし（壁）」のつなぎだけでは引き込めない）。"
                    + (("3b節の驚きのうち一番強いものを、本文の1〜2枚目の青帯か要点で「〜のはずが、実際は〜。なぜ？」と見せ、"
                        "要点に「（データN）」と書くか、学習者の予想を問う一文（？）を置く（グラフと理由はあとの枚で1回だけ）。型の拍の順は変えない") if surprise else
                       ("1枚目の本文で、学習者の予想を問う一文（？）か、予想と食い違う事実を出す"
                        "（筋の表の問いを前へ。仕組みの説明はそのあと）"))
                    + "。references/story.md 3節"))
    last = body[-1]
    if re.search(r"[？?]\s*$", get(last, i_sum)) or re.search(r"[？?]\s*$", get(last, i_pts).split("/")[-1].split("／")[-1]):
        out.append(("△", "結びの答え", f"本文の最後の枚（{last[0].strip()}枚目）が問い（？）で終わる。冒頭の謎に戻り、"
                    "この回で言えたことを1行で答える（言えない所は「〜までは言える」と限りを付けて）"))
    import figplan
    cells = {n: " ".join(v) for n, v in figplan.fig_cells(text, "memo").items()}   # 2節の図の列と5節の図の案（値の出どころも）
    body_no = {r[0].strip() for r in body}
    seen = {}
    teaser = {r[0].strip() for r in first if asks(r)}   # 冒頭の謎（数字を一言で見せて問う枚）は くり返しに数えない
    for n, c in cells.items():
        if str(n) in body_no and str(n) not in teaser:
            for d in dict.fromkeys(re.findall(r"データ\s*(\d+)", c + " " + " ".join(r for r in _fig_src(text, n)))):
                seen.setdefault(f"データ{d}", []).append(str(n))
    for r in body:   # 青帯に同じ数字（2桁以上・%・〜の幅）をくり返す枚（試しで「誤り17〜33%」を4枚目と9枚目の青帯に）
        if r[0].strip() in teaser:
            continue
        for v in dict.fromkeys(re.findall(r"\d{2,}(?:[〜~-]\d+)?\s*[%％]|\d+[〜~-]\d+\s*[%％]", get(r, i_sum))):
            seen.setdefault(v.replace(" ", ""), []).append(r[0].strip())
    dup = {n: v for n, v in seen.items() if len(set(v)) >= 2}
    if dup:
        out.append((mark, "同じデータのくり返し", "；".join(f"{n} を {'・'.join(dict.fromkeys(v))}枚目で" for n, v in dup.items())
                    + "。同じ表・数字を2回見せない（あとの枚は、前の枚を指して言葉で振り返るか、別の数字・例にする。まとめの枚での振り返りは数えない）"))
    if not out:
        out.append(("✔", "冒頭とくり返し", f"本文の最初の {len(first)} 枚に問いか驚きの数字があり、同じデータを2回見せていない"))
    return out


# 資料との照らし合わせ（references/story.md 4節）：筋を先に立てる設計で、筋に乗らない資料の持ち物（図のアイデア・例・後の回への伏線）が
# 設計メモに入らずに落ちた。筋を立てたあと、持ち物を1つずつ挙げて行き先を決める表。講座は設計メモの「## 2b.」、発表は outline.md の節
SOURCE_MAP = re.compile(r"^##\s*(?:\d+[a-z]?\.\s*)?資料との照らし合わせ[^\n]*\n(.*?)(?=^##\s|\Z)", re.S | re.M)
SOURCE_NONE = ("", "—", "-", "－", "未定", "?", "？")   # 行き先が無いとみなす書き方
SOURCE_FILES = {".pdf", ".md", ".txt", ".docx", ".doc", ".pptx", ".ppt", ".tex", ".png", ".jpg", ".jpeg", ".svg", ".xlsx", ".csv"}


def _files_in(folder: Path) -> bool:
    """資料置き場に資料のファイルがあるか（方針.md・書き出した文字・作業用の物は数えない）"""
    if not folder.is_dir():
        return False
    return any(p.is_file() and p.suffix.lower() in SOURCE_FILES and p.name != "方針.md" and "_text" not in p.parent.name
               for p in folder.rglob("*"))


def source_based(plan: Path, kind: str) -> str:
    """資料との照らし合わせが要る回か（定義はここ1つ）。要るなら理由の一言、要らなければ ""。
    発表：設定の「資料」が なし 以外か、発表フォルダ（_work と並ぶ <作業フォルダの名前>/）の 資料/ にファイルがある。
    講座：資料が土台（README の学習者とゴールの「- 資料：土台…」、前の版の README はその節の「土台」の行）か、講座フォルダの 資料/ にファイルがある。
    手元の資料を橋渡しに引くだけの講座（「- 資料：橋渡し…」）は要らない（中身の出どころは一般の文献。course.md「資料の扱い」）。"""
    from slide_profile import read_options
    work = Path(plan).resolve().parent
    root = work.parent.parent
    if kind == "outline":
        v = (read_options(Path(plan).read_text(encoding="utf-8")).get("資料") or "").strip()
        if v and not v.startswith(("なし", "（未設定）", "—", "-")):
            return f"設定の「資料」：{v[:30]}"
        return "発表フォルダの 資料/ にファイルがある" if _files_in(root / work.name / "資料") else ""
    course = re.sub(r"_\d{2}$", "", work.name)
    readme = root / course / "00_README.md"
    if readme.exists():
        sec = re.search(r"^##\s*(?:学習者|受講者)とゴール\s*$(.*?)(?=^##\s|\Z)", readme.read_text(encoding="utf-8"), re.S | re.M)
        for line in (sec.group(1) if sec else "").splitlines():
            m = re.match(r"^\s*-\s*資料\s*[:：]\s*(.*)$", line)
            if m:
                if m.group(1).strip().startswith("土台"):
                    return "README の「- 資料：土台…」"
            elif "土台" in line and "<" not in line:
                return "README の学習者とゴールに「土台」の行"
    return "講座フォルダの 資料/ にファイルがある" if _files_in(root / course / "資料") else ""


def source_rows(text: str):
    """照らし合わせの節 → (節の文, [{持ち物, 行き先, 理由}])。節が無ければ (None, [])。"""
    m = SOURCE_MAP.search(text)
    if not m:
        return None, []
    lines = [l for l in m.group(1).splitlines() if l.strip().startswith("|")]
    cells = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
    if len(cells) < 2:
        return m.group(1), []
    head = cells[0]
    ix = lambda name, d: next((k for k, h in enumerate(head) if name in h), d)   # noqa: E731
    i_item, i_to, i_why = ix("持ち物", 0), ix("行き先", 2), ix("理由", 3)
    get = lambda r, i: r[i].strip() if i < len(r) else ""   # noqa: E731
    rows = [{"item": get(r, i_item), "to": get(r, i_to), "why": get(r, i_why)}
            for r in cells[2:] if any(c for c in r)]
    return m.group(1), rows


def _plain_item(s: str) -> str:
    return re.sub(r"[\s「」『』（）()]", "", s or "")


def source_map_check(plan: Path, text: str, kind: str) -> list:
    """[(印, 項目, 説明)]：資料との照らし合わせ（story.md 4節）。目的そのもの（資料の持ち物が黙って落ちない）を測るので ✘。
    ✘：書く回なのに節・行が無い／行き先も理由も無い行／理由の無い「使わない」／無い枚を指す行。
    根の段のあと（「## 根」があり、測るだけの回でない）は、行き先を AI の問いにした持ち物に資料の問いが無いと ✘（項目「AI の問い」：根の担当へ）"""
    what = "資料との照らし合わせ"
    skip = skip_as_example(plan, what)   # 同梱の見本はこの決まりより前に作った
    if skip:
        return skip
    need = source_based(plan, kind)
    sec, rows = source_rows(text)
    where = "設計メモの「## 2b. 資料との照らし合わせ」" if kind == "memo" else "outline.md の「## 資料との照らし合わせ」"
    if sec is None:
        if not need:
            return []
        return [("✘", what, f"資料がある回（{need}）なのに、{where}が無い。筋と構成の表を書いたあと、資料の持ち物（図と図のアイデア・例と数・"
                 "後の回への伏線・資料の構成案の項目）を1つ1行で挙げ、行き先（N枚目・原稿の一言・AI の問い・次の回の予告・使わない（理由））を決める。references/story.md 4節")]
    if not rows:
        if need and not re.search(r"^\s*-\s*なし", sec, re.M):
            return [("✘", what, f"{where}の表に行が無い（資料の持ち物を1つ1行。持ち物が本当に無ければ `- なし（理由）` の1行）")]
        return []
    import structures
    slides = set((structures.plan_roles(text, kind) or {}).keys())
    out = []
    empty = [r["item"] or "（持ち物が空）" for r in rows if r["to"] in SOURCE_NONE and not r["why"]]
    unused = [r["item"] for r in rows if "使わない" in r["to"] and not r["why"].strip(" —-")]
    stray = [f"{r['item'][:16]}→{n}枚目" for r in rows for n in re.findall(r"(\d+)\s*枚目", r["to"]) if slides and int(n) not in slides]
    if empty:
        out.append(("✘", what, "行き先も理由も無い持ち物：" + "・".join(f"「{x[:16]}」" for x in empty[:5])
                    + "。N枚目・原稿の一言（N枚目）・AI の問い（N枚目）・次の回の予告・使わない（理由）のどれかに決める（本線から外れる伏線・例も、捨てずに置き場所を決める）"))
    if unused:
        out.append(("✘", what, "理由の無い「使わない」：" + "・".join(f"「{x[:16]}」" for x in unused[:5])
                    + "。理由の列に、なぜ要らないかを中身で書く（「筋に乗らない」は理由にならない：原稿の一言・AI の問い・予告に置ける）"))
    if stray:
        out.append(("✘", what, "構成の表に無い枚を指す行き先：" + "・".join(stray[:5])))
    asked = [r for r in rows if "AI の問い" in r["to"] or "AIの問い" in r["to"]]
    review = plan.parent / ("memo_review.md" if kind == "memo" else "outline_review.md")
    if asked and review.exists():
        from slide_profile import measure_only
        rv = review.read_text(encoding="utf-8")
        if re.search(r"^##\s*根\s*$", rv, re.M) and not measure_only(text):
            import precomments
            have = {_plain_item(q["source"]) for q in precomments.parse(rv)[0] if q.get("source")}
            miss = [r["item"] for r in asked if _plain_item(r["item"]) not in have]
            if miss:
                out.append(("✘", "AI の問い", f"{what}で行き先を AI の問いにした持ち物に、資料の問いが無い："
                            + "・".join(f"「{x[:16]}」" for x in miss[:5]) + f"（{review.name} の「## AI の問い」に "
                            "`- [番号] 資料「持ち物」｜引用：「原稿の語句」｜問い：…`。持ち物は照らし合わせの表と同じ言葉で。inference-distance.md 4節）"))
    if not out:
        n_to = lambda key: sum(key in r["to"] for r in rows)   # noqa: E731
        n_slide = sum(bool(re.search(r"\d+\s*枚目", r["to"])) and "原稿" not in r["to"] and "AI" not in r["to"] for r in rows)   # f 文字列の中に \ を書かない（Python 3.10）
        out.append(("✔", what, f"資料の持ち物 {len(rows)} 件の行き先が決まっている（枚 {n_slide}・"
                    f"原稿の一言 {n_to('原稿')}・AI の問い {len(asked)}・予告 {n_to('予告')}・使わない {n_to('使わない')}）"))
    return out


KEEP = re.compile(r"^\s*-\s*残す△\s*[：:](.+)$", re.M)


def kept_out(memo: Path, res: list) -> list:
    """設計メモの「- 残す△：項目（理由）」に書いた項目の △ は出さない（担当が直さないと決めた △ が、呼ぶたびに長文で出ていた）。
    同じ △ を2回目から名前だけにする形は試してやめた：担当が中身を知ろうと検査のスクリプトを調べ始め、往復が増えた。"""
    keep = set()
    for m in KEEP.finditer(memo.read_text(encoding="utf-8")):
        keep |= {re.sub(r"[（(].*$", "", x).strip() for x in re.split(r"[・、,]", m.group(1)) if x.strip()}
    return [r for r in res if not (r[0] == "△" and r[1] in keep)]


def main(argv=None):
    import report
    argv, full = report.take_all(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print(__doc__)
        return 2
    memo = Path(argv[0]).resolve()
    if not memo.exists():
        print(f"[ERROR] {memo} が無い")
        return 1
    try:
        import data as datamod
        if datamod.files(memo.parent):
            before = memo.read_text(encoding="utf-8")
            datamod.merge(memo.parent)
            if memo.read_text(encoding="utf-8") != before:
                print("（data_N.md を3b節に入れた。data.py merge を別に走らせなくてよい）")
    except SystemExit:
        pass
    except Exception:
        pass
    res = check(memo)
    res = kept_out(memo, res)
    report.show(res, full)
    bad = sum(m == "✘" for m, _, _ in res)
    warn = sum(m == "△" for m, _, _ in res)
    # 行き先の名前はここでは言わない（標準の流れでは設計のあと推論距離の担当へ進む。前は「制作に回す」と言い、下の「次：」と食い違った）。
    # 行き先は next_step が決めて「次：」の行に出す
    if bad:
        print(f"\n✘ が {bad} 件。直してから先へ（{memo.name}）")
    elif warn:
        print(f"\n△ が {warn} 件。直すか理由を書いてから先へ（{memo.name}）")
    else:
        print(f"\n✘・△ なし。次の手順へ進んでよい（{memo.name}）")
    if not bad:
        try:   # 次の手順も続けて出す（設計の担当が next_step を別に呼ぶ1回を省く）
            import next_step
            print(next_step.next_line(memo.parent, record=True))   # 終わりの目安つき（この担当の終わりの印も付ける。eta.py）
        except Exception:
            pass
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
