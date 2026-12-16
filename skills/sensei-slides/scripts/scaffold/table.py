"""構成案・設計メモの表を読む（列・要点・確認問題・出典の短い形）・行の折り返しと、スキルの場所（HERE・SKILL）。"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]   # scripts/
SKILL = HERE.parent

EMPTY = ("", "—", "-", "－", "なし")


def q(s: str) -> str:
    """Python の文字列の中身に（" と \\ と改行を逃がす）。設計メモの文がコードの記号として入らないように（fit_estimate が exec する）。"""
    return (s or "").replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n")


def items_of(cell: str):
    """本文の要点のセル → 項目のリスト（／ / ； 改行で分ける。「★」の付いた項目は赤字 {r:…} にする）。
    「・」では分けない（「眠気・気分・集中」のような並びを1項目に保つ）。"""
    cell = re.sub(r"<br\s*/?>", "／", cell or "")
    parts = [p.strip() for p in re.split(r"\s*(?:／|/|；|;)\s*", cell) if p.strip()]
    if parts and not any("★" in p for p in parts[:5]):   # ★を付け忘れた枚：事実の印の付いた要点の数値を赤字に（比べで「赤字が無い」が8本で約60回）
        for k, p in enumerate(parts[:5]):
            m = AUTO_RED.search(re.sub(r"〔[^〕]*〕", lambda x: "\0" * len(x.group(0)), p)) if re.search(r"〔(?:事実|データ)", p) else None
            if m:
                parts[k] = p[:m.start()] + "{r:" + m.group(0).strip() + "}" + p[m.start() + len(m.group(0).rstrip()):]
                break
    # 〔事実N〕の印と「（データN）」（3b節の組を指す設計メモの印）はスライドに出さない（比べの試しで「（データ1）」が本文に残り、採点者2人が減点した）
    return [bold(underline(red(re.sub(r"\s*(?:〔[^〕]*〕|[（(]データ\s*\d+(?:[・,、]\s*\d+)*[)）])", "", p)))) for p in parts[:5]]


def bold(p: str) -> str:
    """「**語**」（設計メモで決めた要の語）→「{b:語}」。"""
    return re.sub(r"\*\*([^*]+?)\*\*", r"{b:\1}", p)


SUB = "｜"   # 設計メモの要点の中身を1行に1つずつ並べる区切り（「予言：R19,46 約10.3 kΩ｜R98,46 約5.2 kΩ」）


def sub_lines(body: str, w) -> list:
    """中身を「｜」で分けた行（2つ以上なら頭に「・」）。w は折り返し。"""
    parts = [x.strip() for x in body.split(SUB) if x.strip()]
    if len(parts) <= 1:
        return [w(body.strip())] if body.strip() else []
    return [w("・" + x) for x in parts]


AUTO_RED = re.compile(r"約?\d+分の\d+|約?\d+(?:[.,]\d+)?\s?(?:[%％℃倍割]|[A-Za-zµ°]+|万|億|年|時間|分(?!の)|秒|個|人|件|回|度)?")


def underline(p: str) -> str:
    """「PSR B1913+16（下線）」→「{u:PSR B1913+16}」（構成案の下線の印を、骨組みの書き方に）。"""
    return re.sub(r"((?:[A-Za-z0-9+\-.]+ )*[A-Za-z0-9+\-.]+|[^\sA-Za-z0-9・、：:／/（(]+)（下線）", r"{u:\1}", p)


def red(p: str) -> str:
    """「★」の付いた要点 → 赤字。★が語の前にあれば、そこから次の「・」「、」「（」までだけ（「腕 4 km・★他方は収縮・…」）。
    ★が頭か終わりにだけあれば、「見出し：説明」の説明の側（無ければ全体）を赤字にする（設計メモで決めた強調を骨組みに残す）。"""
    if "★" not in p:
        return p
    m = re.search(r"★([^・、，,（(）)★]+)", p)
    core = p.replace("★", "").strip()
    if m and not p.strip().startswith("★") and m.group(1).strip():
        seg = m.group(1).rstrip()
        return (p[:m.start()] + "{r:" + seg + "}" + p[m.start() + 1 + len(seg):]).replace("★", "")
    h, sep, rest = core.partition("：")
    # 「⇒ 帰結」は部品が別に赤字で出すので、赤字のかっこに入れない（入れると ⇒ で分けたときに } が閉じなくなる）
    body, arrow, then = (rest if sep else core).partition("⇒")
    tail = f"⇒{then}" if arrow else ""
    if not body.strip():
        return core
    return (f"{h}：{{r:{body.strip()}}}" if sep else f"{{r:{body.strip()}}}") + tail


def plan(work: Path):
    """(kind, 題, 行のリスト[{列名: 値}], 手当て {番号: 行})。"""
    from check_memo import table_rows
    import check_notes
    if (work / "memo.md").exists():
        kind, src, sec = "memo", work / "memo.md", "話の順番"
    elif (work / "outline.md").exists():
        kind, src, sec = "outline", work / "outline.md", "構成"
    elif (work / "answers.md").exists():          # 質問回答デッキ：answers.md の「## 構成」の表（コメント・元の枚の列つき）
        kind, src, sec = "answers", work / "answers.md", "構成"
    else:
        raise SystemExit(f"{work} に outline.md も memo.md も無い（先に構成案・設計メモを作る）")
    text = src.read_text(encoding="utf-8")
    rows = table_rows(text, sec)
    if not rows:
        raise SystemExit(f"{src.name} に「{sec}」の表が無い")
    head = [h.strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit():
            continue
        out.append({h: (r[k].strip() if k < len(r) else "") for k, h in enumerate(head)} | {"#": int(r[0])})
    m = re.search(r"^#\s+(?:設計メモ|構成案)[^：:]*[：:]\s*(.+?)\s*(?:（[^）]*）)?\s*$", text, re.M)
    title = m.group(1).strip() if m else work.name
    care = {}
    for n, say, terms, line in check_notes.care_items(text):
        care.setdefault(n, []).append(re.sub(r"^\s*[-*]\s*", "", line))
    return kind, title, out, care


def col(row, *names):
    for n in names:
        for k, v in row.items():
            if isinstance(k, str) and n in k:
                return v
    return ""


def qs(items):
    """["a", "b"] の形の文字列（f 文字列の中に \\ を書かないため）。"""
    return ", ".join('"' + q(p) + '"' for p in items)


BREAK_AFTER = set("、。，,・）」』】：:；;")
PARTICLES = ("では", "には", "とは", "から", "まで", "より", "ので", "のに", "が", "を", "に", "は", "で", "と", "も", "へ", "や", "の")


def _vis(t: str) -> str:
    return re.sub(r"\{[a-z]+:|\}", "", t)


def wrap_jp(t: str, lim: float) -> str:
    """1行が lim（全角に直した字数）を超える文を、句読点・空白・助詞の後ろで改行する（{r:…} の中では切らない）。
    スクリプトで組む本文が枠からはみ出さないように。lim が 0 なら何もしない。"""
    # 折る所は linebreak の決まり（文節の切れ目。語の途中・助詞の前・数と単位の間・「f 電子」の間では折らない）。
    # 2行目からは「⇒」「・」「見出し：」の後ろにそろえる。前は幅で切る所があり「下ゲート／に届く」と折れていた
    import language as LG
    import linebreak
    if not lim or "\n" in t or LG.width(_vis(t)) <= lim:
        return t
    return linebreak.wrap(t, lim, width=LG.width)


TAG = re.compile(r"\s*〔[^〕]*〕")   # 〔ゴール1〕〔事実3〕などの印（スライドには出さない）


def placements(rows) -> dict:
    """{枚: "beside" | "main"}：画像の図を置く型。左文右図（figure_beside）は本文の枚の半分まで（渡す前の確認と同じ基準）。
    要点の少ない枚から「図が主役」（figure_main：左に図・右に補足）にする。試しで、全部を左文右図にして10枚中9枚になった。"""
    import figplan
    body = [r for r in rows if (col(r, "役割") or "本文") == "本文"]
    imgs = []
    for r in body:
        fig = col(r, "図で見せるもの", "図")
        if fig not in EMPTY and not figplan.pptx_part(fig):
            imgs.append((len(items_of(col(r, "本文の要点"))), r["#"]))
    cap = int(figplan.MAX_SHARE * len(body))
    imgs.sort(key=lambda x: (-x[0], x[1]))   # 要点の多い枚ほど文を左に（左文右図）
    return {n: ("beside" if i < cap else "main") for i, (_, n) in enumerate(imgs)}


def quiz_slices(text: str, rows, ref: str = ""):
    """{枚: [(番号, 文)]}：設計メモ6節の問題と解答を、確認問題・解答の枚に順に割り振る（〔…〕の印は外す）。
    ref（「（{}枚目）」など）を渡すと、解答の文の後ろに根拠の枚を付ける（スライド用。採点者が「どの枚で習ったかが無い」と減点した）。"""
    import structures
    try:
        qi = structures.quiz_items(text) or {}
    except Exception:
        qi = {}
    if not qi:
        return {}
    ids = list(qi)
    out = {}
    for role, k in (("確認問題", 0), ("解答", 3)):
        slides = [r["#"] for r in rows if col(r, "役割") == role]
        if not slides:
            continue
        per = -(-len(ids) // len(slides))
        for j, n in enumerate(slides):
            out[n] = [(i, answer_text(qi[i]) + (ref.format(qi[i][2]) if ref and qi[i][2] else "") if k == 3
                       else TAG.sub("", qi[i][k]).strip()) for i in ids[j * per:(j + 1) * per]]
    return out


def answer_text(item) -> str:
    """解答の文（〔…〕の印を外す）。本文が無く〔要素：a／b〕だけの行は、要素をつないで文にする
    （比べで、設計メモの解答が要素だけの行になり、解答の枚の6問中4問が空白で出た）。"""
    t = TAG.sub("", item[3]).strip()
    if t.strip("。.、 ") or not item[4]:
        return t
    parts = [re.sub(r"^たとえ\s*[：:]\s*", "たとえば、", e).rstrip("。") for e in item[4]]
    return "。".join(parts) + "。"


def quiz_wrapped(qz: dict) -> dict:
    """確認問題・解答のスライド用：1行32字前後で改行（原稿は改行しない quiz_slices のまま）。"""
    return {n: [(k, wrap_jp(t, 32)) for k, t in items] for n, items in qz.items()}


def short_source(src: str) -> str:
    """出典の欄 → 図の下の短い出典（「Walters ほか 2023」の形。年が無ければ名前だけ）。
    URL と、取得日・閲覧日・「発行年の記載なし」の括弧の数字は年に取らない（比べで、取得日の年を発行年として図の下に出し、
    原稿の「発行年の記載なし」と食い違った）。"""
    src = re.sub(r"https?://\S+", "", src or "")
    src = re.sub(r"[（(][^）)]*(?:取得|閲覧|アクセス|記載なし|accessed|retrieved)[^）)]*[）)]", "", src, flags=re.I)
    m = re.match(r"\s*([A-Za-z][\w'-]+)", src)
    y = re.search(r"(19|20)\d{2}", src)
    if m:
        who = m.group(1) + (" ほか" if re.search(r"&|et al|ほか|,\s*[A-Z]\.", src) else "")
    else:
        who = re.split(r"[「（(、,]", src or "")[0].strip()[:16]
    return f"（{who} {y.group(0)}）" if who and y else f"（{who}）" if who else ""
