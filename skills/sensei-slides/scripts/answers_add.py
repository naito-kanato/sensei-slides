"""原稿のページへのコメントの答えを、原稿HTMLの右のサイドバーに入れる（既定の答え方。references/answer-deck.md）。

    python answers_add.py <置き場>                       # 下書きを確かめて answers.json に足し、原稿HTMLに入れる
    python answers_add.py <置き場> --replace             # 前に答えたコメントの答えを書きかえる
    python answers_add.py <置き場> --wait 570            # ライブ：入れたら、そのまま live_wait.py で次を待つ（入れると待つを1回の呼び出しに。✘ なら待たない）
                                                        # この担当が PER_WORKER 件答えたら、待たずに「交代」と出して終わる（新しい担当に替える）
    python answers_add.py <置き場> --fig-later           # ライブ：文を先に入れ、図はこのあと --fig で足す（ページに「図はこのあと足します」と出る）
    python answers_add.py <置き場> --html "<…_原稿.html>"   # 原稿HTMLの場所を指定（ふだんは置き場の場所・コメントの書き出しから分かる）
    python answers_add.py <置き場> --fig "#3" ans/x.png --alt "図が何を示すかの1文"
                                                                    # あとから図を足す：前に入れた答えの文はそのままで、図だけを付ける
                                                                    # （名前だけでもよい。ans/名前.png と、あれば ans/名前.js を付ける）

<置き場> はコメントの置き場（原稿のページと同じフォルダの コメント/<ページの名前>/。livelib.store_dir）。回の作業フォルダ
（_work/<名前>/）か、その下の 質問回答/ を渡しても、置き場に読み替える（livelib.qa_work。前の置き場の中身は写す）。置き場の中：
- comments/comments.json … comments_read.py --out <work>/comments が写す、読んだコメントの書き出し（いちばん新しいもの）
- answers_add.json … 今回の答えの下書き（毎回書きかえる）。{"#3": "答え", "#5": {"text": "答え", "fig": "ans/x.png", "alt": "図が何を示すかの1文"}}。
  キーはコメントの番号 "#3" か、書き出しの id。確認問題への答え（「1-1 への答え」）も同じく番号で。
  コメントへのコメント（一覧の「＋ コメントを足す」・答えの文を選ぶ・答えの図を囲む。書き出しの replies）は "#3-1"（もとの番号-追加の番号）か、その id
- answers.json … たまった答え（手で直さない）。コメント本体（番号・枚・選んだ文・前後・範囲・コメントの文）も写して持つので、
  ブラウザでコメントを消しても・別のブラウザで開いても、答えはページに出る
- ans/*.png … 答えの図（1つの答えに1枚まで）
- ans/*.js … 動かせる図（つまみ・▶ で動く図。references/jsfig.md）。答えは {"text": …, "fig": "ans/名前.png", "js": "ans/名前.js", "alt": "動かせる図。…"}。
  fig は jsfig_check.py が作る止まった図（スクリプトが動かないときに出る）。js があるときだけ、原稿HTMLに描画部品（assets/jsfig.js）が入る
  （答えの欄の "jsfig"。外の部品は読まないので、ファイルをじかに開いても動く）

動かせる図の流れ：ans/名前.js を書く → jsfig_check.py <置き場> 名前 で確かめる（ans/名前.png ができる）→ 下書きに fig と js を書く。
  ライブで先に出すときだけ、確かめる前に --fig "#3" 名前 で js だけを付けてよい（WARN「まだ確かめていない」。ページには「確かめる前の図」と出る）。
  jsfig_check.py で確かめたあと、同じ --fig をもう一度走らせると止まった図が付き、印が外れる

✘（1つでもあれば何も取りこまない）：答えが空・番号がコメントに無い・図のファイルが無い・図に alt が無い・図が2枚以上・前に答えたコメント（--replace なしで）・
  式の $ が対でない・式の { } が閉じていない・ページが組めない式の命令（下の MATH_CMD にないもの）・
  動かせる図（js）のファイルが無い・js に止まった図（fig）が付いていない（下書きでは要る）・js と fig の名前が違う
WARN：答えが長い（目安は2〜5文。6文以上・200字超（日本語）。[式] の行は数えない）・式が文字で書いてある（[式] の行か $…$ で組んで出す）・
  まだ確かめていない動かせる図（--fig で js だけを付けた・止まった図より js が新しい）
答えの式：[式] の行（白い帯に組んだ式）と、文の中の $…$。書き方は references/answer-deck.md「答えの書き方」
取りこんだら下書きを {} に戻し、原稿HTMLの答えの欄（<script id="cm-answers">）だけを書き換える（スライドの画像は作り直さない）。
終わりに、まだ答えていないコメントの番号を出す。
ライブ（live_server.py。references/answer-deck.md「ライブ」）が動いていれば、取りこんだ答えは、開いているページにそのまま出る。
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import livelib  # noqa: E402

DRAFT = "answers_add.json"
STORE = "answers.json"
COMMENTS = Path("comments") / "comments.json"
# 担当の交代：1人の担当が答える件数。会話が長くなるほど、呼ぶたびの読み直しが重くなる（2026-12-21 の講座：28件を1人で答え、
# 会話が 1.7万→26万トークンに伸び、後ろの4分の1の呼び出しが前の4分の1の約3倍を使った）。この件数で待たずに返し、メインが新しい担当を起動する
SHIFT = "answer_shift.json"   # この担当が入れた答えの件数（brief.py 回答の担当 が 0 に戻す）
PER_WORKER = 6
BLOCK = re.compile(r'(<script id="cm-answers" type="application/json">)(.*?)(</script>)', re.S)
KEEP = ("id", "n", "slide", "kind", "quote", "start", "end", "prefix", "suffix", "rect", "q", "comment")
# 追加のコメント（replies）への答えの組だけが持つもの：rn＝追加の番号、parent＝もとのコメントの id、
# of・on＝どこへのコメントか（"#3" の ans＝答えの文・fig＝答えの図・cm＝コメントの文）、pc＝もとのコメントの写し（ブラウザに無くても組が出る）
RKEEP = ("rn", "parent", "of", "on", "pc", "knobs")   # knobs＝動かせる図を囲んだときの、つまみの値（ページが書き出しに入れる）
LIB = Path(__file__).resolve().parent.parent / "assets" / "jsfig.js"   # 動かせる図の描画部品
MAX_SENT, MAX_CHARS = 5, 200
# 答えの式で使える命令（原稿のページの assets/notes_page/page.js の ansMath が組めるもの。足すときは両方に）
MATH_CMD = set("""frac dfrac tfrac sqrt overline bar dot ddot hat widehat tilde widetilde vec mathcal mathscr left right quad qquad text mathrm mathit mathbf operatorname
alpha beta gamma delta epsilon varepsilon zeta eta theta kappa lambda mu nu xi pi rho sigma tau phi varphi chi psi omega
Gamma Delta Theta Lambda Sigma Phi Psi Omega hbar infty partial ell
propto approx simeq sim times cdot pm mp le leq ge geq ll gg neq ne to rightarrow leftarrow Rightarrow cdots ldots langle rangle equiv sum int prod mid lvert rvert odot
sin cos tan exp log ln sinh cosh tanh max min lim arcsin arccos arctan""".split())
FX_LINE = re.compile(r"^[ \t　]*[\[［]式[\]］]\s*(.*)$")
INLINE_MATH = re.compile(r"\$([^$\n]+)\$")
PLAIN_MATH = re.compile(r"[₀-₉√]|[A-Za-zα-ωΔ]\s*[=∝≈]\s*[A-Za-zα-ωΔ0-9(]")


def comment_at(c: dict) -> str:
    return c.get("updated") or c.get("created") or ""


def load_comments(work: Path) -> dict:
    """読んだコメントの書き出し（comments/comments.json）。無ければ空。あるのに読めなければ livelib.Unreadable"""
    p = Path(work) / COMMENTS
    d = livelib.load_json(p, {})
    if not isinstance(d, dict):
        raise livelib.Unreadable(f"{p}（書き出しの形ではない）")
    return d


def load_answers(work: Path) -> dict:
    """{id: 答えの組}。無ければ空。あるのに読めない・形が違うときは livelib.Unreadable
    （空とみなして足すと、save_answers が前の答えを消す）"""
    p = Path(work) / STORE
    d = livelib.load_json(p, {"answers": []})
    rows = d.get("answers", []) if isinstance(d, dict) else None
    if not isinstance(rows, list) or not all(isinstance(a, dict) and a.get("id") for a in rows):
        raise livelib.Unreadable(f"{p}（答えの組の形ではない）")
    return {a["id"]: a for a in rows}


def shift_count(work: Path) -> int:
    d = livelib.read_json(Path(work) / SHIFT, {})
    return int(d.get("n", 0) or 0) if isinstance(d, dict) else 0


def shift_set(work: Path, n: int) -> None:
    livelib.write_atomic(Path(work) / SHIFT, json.dumps({"n": n}) + "\n")


def unreadable_msg(e) -> str:
    """読めないファイルの知らせ（止まった理由と、直し方）"""
    return (f"✘ 読めないファイルがある：{e}\n"
            "  前の答え・コメントを消さないよう、書きこまずに止めた。同期の途中なら終わってからもう一度。"
            "壊れていれば、前の版（同期の履歴・衝突でできた写し）に戻してから")


def save_answers(work: Path, answers: dict, html: str = "") -> None:
    rows = sorted(answers.values(), key=sort_key)
    data = {"format": "zemi-answers", "version": 1, "html": html, "answers": rows}
    # 別の名前で書いてから置きかえる（ライブのサーバーが、書きかけの answers.json を読まないように）
    livelib.write_atomic(Path(work) / STORE, json.dumps(data, ensure_ascii=False, indent=1))


def label(a: dict) -> str:
    """答えの組の番号：#3、追加のコメントへの答えは #3-1"""
    return f"#{a.get('n')}" + (f"-{a['rn']}" if a.get("rn") else "")


def sort_key(a: dict):
    return (a.get("slide") or 0, a.get("n") or 0, a.get("rn") or 0)


def entries(comments: list):
    """(番号, コメント, 追加のコメント か None)：コメントと、その追加のコメント（replies。古い書き出しには無い）を順に"""
    for c in comments:
        yield f"#{c.get('n')}", c, None
        for r in c.get("replies") or []:
            if isinstance(r, dict):
                yield f"#{c.get('n')}-{r.get('n')}", c, r


def todo_entries(comments: list, answers: dict) -> list:
    """まだ答えていないもの（コメントも追加のコメントも）：答えが無い・答えたあとで文を直した。[(番号, コメント, 追加 か None)]"""
    out = []
    for k, c, r in entries(comments):
        x = r or c
        a = answers.get(x.get("id"))
        if a is None or a.get("comment") != x.get("comment"):
            out.append((k, c, r))
    return out


def is_ai(c: dict) -> bool:
    """AI の問い（根の担当が書き、precomments.py が入れた事前のコメント。"by": "ai"）か"""
    return isinstance(c, dict) and c.get("by") == "ai"


def pick(entries: list) -> list:
    """次に答えるもの（todo_entries の一部）：読む人のコメント（追加のコメントも）があれば、それを全部（先に）。
    なければ AI の問いを1件だけ（根の問いが先、あとは番号の順。葉の答えが根の答えを #番号 で引けるように）。
    1件ずつ答えて入れると、そのあいだに届いた読む人のコメントが、次の待ちで先に拾われる（paper-live-diagram の livelib.pick と同じ順）"""
    user = [e for e in entries if e[2] is not None or not is_ai(e[1])]
    if user:
        return user
    return sorted(entries, key=lambda e: (not e[1].get("root"), e[1].get("n") or 0))[:1]


def unanswered(comments: list, answers: dict) -> list:
    """まだ答えていないものを持つコメント（もとのコメントか、その追加のコメントのどれか）。"""
    ids = {id(c) for _, c, _ in todo_entries(comments, answers)}
    return [c for c in comments if id(c) in ids]


def todo_labels(comments: list, answers: dict) -> list:
    """まだ答えていないものの番号（"#3"・"#3-1"）"""
    return [k for k, _, _ in todo_entries(comments, answers)]


def html_of(work: Path, data: dict | None = None, given: str | None = None) -> Path | None:
    """原稿HTMLの場所：--html、answers.json に覚えた場所、コメントの書き出しの html の順。"""
    if given:
        return Path(given)
    work = Path(work)
    if livelib.is_store(work):     # 置き場（コメント/<名前>/）は、ページと同じフォルダの下にある
        import language
        for i in (0, 1):
            h = work.parent.parent / (work.name + language.SUFFIXES["script"][i] + ".html")
            if h.exists() and livelib.store_dir(h) == work:
                return h
    st = livelib.read_json(work / STORE, {})      # 場所の手がかりだけ（読めなければ、次の手がかりへ。中身は load_answers が確かめる）
    h = st.get("html") if isinstance(st, dict) else None
    if h and Path(h).exists():
        return Path(h)
    from comments_read import html_path
    if not data:
        try:
            data = load_comments(work)
        except livelib.Unreadable:
            data = {}
    h = html_path(data)
    return h if h and h.exists() else None


def page_ids(html: Path) -> set:
    """原稿HTMLに入っている答えの id（答えの欄が無い古いページは None でなく空）。"""
    m = BLOCK.search(Path(html).read_text(encoding="utf-8"))
    if not m or not m.group(2).strip():
        return set()
    try:
        return {a["id"] for a in json.loads(m.group(2)).get("answers", [])}
    except Exception:
        return set()


def png_size(b: bytes):
    """PNG の幅と高さ（頭の IHDR から。PNG でなければ None）"""
    if b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR":
        return [int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")]
    return None


def data_url(rel: str, f: Path):
    """図を data URL にする（ページの中に入れる）。戻り値 (src, [幅, 高さ])。
    大きさは PNG の頭から読む（入れるたびに全部の図を Pillow で開かない。PNG でないときだけ開く）"""
    b = f.read_bytes()
    wh = png_size(b)
    if wh is None:
        from PIL import Image
        with Image.open(f) as im:
            wh = list(im.size)
    return "data:image/png;base64," + base64.b64encode(b).decode(), wh


def page_rows(work: Path | None, answers: dict, fig_src=data_url) -> list:
    """ページに出す答えの組（スライド・番号の順）。図は fig_src(図の名前, パス) → (src, [幅, 高さ]) で img・w・h に。
    ふだんは data URL（ページに埋めこむ）。ライブのサーバーは番地（/live/ans/…）にする"""
    rows = []
    for a in sorted(answers.values(), key=sort_key):
        r = {k: a[k] for k in (*KEEP, *RKEEP, "text", "alt", "at", "js", "figlater") if k in a}
        if a.get("img"):   # 前のページから引き継いだ答え（図はもう data URL）
            r.update({k: a[k] for k in ("img", "w", "h") if k in a})
        elif a.get("fig") and work is not None:
            f = Path(work) / a["fig"]
            got = fig_src(a["fig"], f) if f.exists() else None
            if got:
                r["img"] = got[0]
                if got[1]:
                    r["w"], r["h"] = got[1]
        if a.get("js"):    # 動かせる図：スクリプトの中身もページに入れる（外のファイルを読まない。前のページから引き継いだ答えは、その中身のまま）
            f = Path(work) / a["js"] if work is not None else None
            if f is not None and f.exists():
                r["jsrc"] = f.read_text(encoding="utf-8")
            elif a.get("jsrc"):
                r["jsrc"] = a["jsrc"]
        rows.append(r)
    return rows


def store_comments(work: Path | None):
    """置き場のコメント（ページに入れる分）：ライブのページが保存した comments/live.json、無ければ読んだ書き出し comments/comments.json。
    無ければ None。あるのに読めなければ livelib.Unreadable（空とみなしてページに入れると、ページからコメントが消える）"""
    if work is None:
        return None
    for p in (livelib.live_path(work), Path(work) / COMMENTS):
        d = livelib.load_json(p)
        if livelib.valid_export(d):
            return [c for c in d["comments"] if isinstance(c, dict) and c.get("id")]
    return None


def page_block(work: Path | None, answers: dict, comments: list | None = None) -> str:
    """原稿HTMLに埋めこむ答えの JSON（図は data URL にして、幅と高さも入れる）。
    動かせる図のある答えがあるときだけ、描画部品（assets/jsfig.js）を "jsfig" に入れる（ページが読みこんで動かす）。
    "comments" は置き場のコメント全部（まだ答えていない分も。store_comments）。ファイルで開いた読むだけのページが、これを出す。
    comments を渡さなければ置き場から読む（読めなければ Unreadable。書きこむ側は書かずに止める）"""
    rows = page_rows(work, answers)
    d = {"answers": rows}
    cs = comments if comments is not None else store_comments(work)
    if cs:
        d["comments"] = [{k: v for k, v in c.items() if k != "lost"} for c in cs]
    if any(r.get("jsrc") for r in rows):
        d["jsfig"] = LIB.read_text(encoding="utf-8")
    return json.dumps(d, ensure_ascii=False).replace("</", "<\\/")


def read_page_comments(html: Path) -> list:
    """前の原稿HTMLに入っていたコメント（答えの欄の comments。notes_html.py が作り直すとき、置き場にコメントが無ければ引き継ぐ）"""
    if not Path(html).exists():
        return []
    m = BLOCK.search(Path(html).read_text(encoding="utf-8"))
    try:
        cs = json.loads(m.group(2).replace("<\\/", "</")).get("comments", []) if m and m.group(2).strip() else []
    except Exception:
        return []
    return [c for c in cs if isinstance(c, dict) and c.get("id")] if isinstance(cs, list) else []


def read_page_answers(html: Path) -> dict:
    """前の原稿HTMLに入っていた答え（notes_html.py が作り直すときに引き継ぐ）。"""
    if not Path(html).exists():
        return {}
    m = BLOCK.search(Path(html).read_text(encoding="utf-8"))
    if not m or not m.group(2).strip():
        return {}
    try:
        return {a["id"]: a for a in json.loads(m.group(2).replace("<\\/", "</")).get("answers", [])}
    except Exception:
        return {}


def inject(html: Path, block: str) -> bool:
    t = Path(html).read_text(encoding="utf-8")
    if not BLOCK.search(t):
        return False
    livelib.write_atomic(html, BLOCK.sub(lambda m: m.group(1) + block + m.group(3), t, count=1))
    return True


def page_answers(work: Path, html: Path) -> dict:
    """ページに入れる答え：answers.json と、前のページにだけある答え（ほかの作業フォルダで入れた・手で入れた）"""
    answers = load_answers(work)
    return {**{k: v for k, v in read_page_answers(html).items() if k not in answers}, **answers}


def window_payload(work: Path, html: Path, pid: str) -> dict:
    """窓口の answers ファイルの中身：ページの答えの欄と同じもの（答え・正本のコメントの写し・動かせる図の部品）と、消した印・ページの印"""
    d = json.loads(page_block(work, page_answers(work, html)).replace("<\\/", "</"))
    lv = livelib.load_json(livelib.live_path(work), {})
    dele = lv.get("deleted") if isinstance(lv, dict) else None
    return {"format": "zemi-window", "page_id": pid, **d, **({"deleted": dele} if dele else {})}


def sync_window(work: Path, html: Path, pull=True) -> list:
    """窓口（ダウンロードの専用フォルダ）と正本（置き場）を合わせる。サーバーが動いていないとき（live_wait.py・answers_add.py）に呼ぶ
    （動いているときは、サーバーが同じことを自分の鍵の中でする）。
    pull：窓口のコメント（ページが書いた <頭>.comments.json）を正本へ重ね、変わったら原稿のページの答えの欄も書き直す
    （HTML の写しを最新に。OneDrive でほかの所から開いても全部見える）。
    そのあと、窓口のフォルダがあれば <頭>.answers.json を書き直す。知らせの文の list を返す（無いフォルダを言うのは、ファイルで書ける形のときだけ）"""
    msgs = []
    pid = livelib.html_page_id(html) or livelib.page_id(work)
    if pull:
        got = livelib.window_comments(pid, lambda d: livelib.valid_export(d) and d.get("page_id") == pid)
        if got and livelib.merge_store(work, got[2], livelib.valid_export):
            msgs.append(f"窓口の {got[1].name} を、正本（{livelib.live_path(work)}）に重ねた")
            inject(html, page_block(work, page_answers(work, html)))
    if livelib.push_window(livelib.dl_base(html), window_payload(work, html, pid)) is None and livelib.page_mode(html) == livelib.FILE_MODE:
        msgs.append(livelib.WINDOW_MISSING)
    return msgs


def prose(text: str) -> str:
    """数える本文：※ の行と [式] の行を除き、文の中の $…$ は1字（「式」）に数える"""
    keep = (l for l in text.splitlines() if not l.strip().startswith("※") and not FX_LINE.match(l))
    return INLINE_MATH.sub("式", "\n".join(keep))


def math_issues(key: str, text: str):
    """答えの式の検査（ページが組める書き方か）。戻り値 (✘ の文の list, WARN の文の list)。
    ✘：$ が対でない・{ } が閉じていない・ページが組めない命令。WARN：式が文字で並べてある（$…$ の外の x₀・√・「E = mc」の形）"""
    errs, warns = [], []
    for ln in text.split("\n"):
        m = FX_LINE.match(ln)
        parts = [m.group(1)] if m else INLINE_MATH.findall(ln)
        if not m and ln.count("$") % 2:
            errs.append(f"{key}：$ の数が合わない（文の中の式は $…$ で囲む）：{ln.strip()[:40]}")
        for x in parts:
            if x.count("{") != x.count("}"):
                errs.append(f"{key}：式の {{ }} が閉じていない：{x.strip()[:40]}")
            unk = sorted(set(re.findall(r"\\([A-Za-z]+)", x)) - MATH_CMD)
            if unk:
                errs.append(f"{key}：ページが組めない式の命令 {' '.join(chr(92) + u for u in unk)}（references/answer-deck.md「答えの書き方」）")
        if not m and "://" not in ln and PLAIN_MATH.search(INLINE_MATH.sub("", ln)):
            warns.append(f"{key}：式が文字で書いてある（[式] の行か $…$ で組んで出す）：{ln.strip()[:40]}")
    return errs, warns


def sentences(text: str) -> int:
    body = prose(text)
    return len([s for s in re.split(r"(?<=[。！？!?])|(?<=\.)\s", body) if s.strip()])


def check_draft(draft: dict, comments: list, answers: dict, work: Path, replace: bool):
    """(✘ の文の list, WARN の文の list, 取りこむ {id: 組})"""
    by = {}
    for lab, c, r in entries(comments):   # 番号（#3・#3-1）と id から、コメント（と追加のコメント）を引く
        by[lab] = (c, r)
        if (r or c).get("id"):
            by[(r or c)["id"]] = (c, r)
    errs, warns, new = [], [], {}
    for key, v in draft.items():
        k = str(key).strip()
        c, r = by.get(k) or by.get(k if k.startswith("#") else f"#{k}") or (None, None)
        if c is None:
            errs.append(f"{key}：その番号・id のコメントが書き出しに無い（追加のコメントは \"#3-1\" の形）")
            continue
        x = r or c   # 答える相手（追加のコメントなら、その追加のコメント）
        if isinstance(v, str):
            v = {"text": v}
        text = (v.get("text") or "").strip()
        if not text:
            errs.append(f"{key}：答えが空")
            continue
        fig = v.get("fig") or ""
        js = v.get("js") or ""
        if isinstance(fig, list) or isinstance(js, list):
            errs.append(f"{key}：図は1枚まで（{len(fig) if isinstance(fig, list) else len(js)}枚ある）")
            continue
        if fig and not (work / fig).exists():
            errs.append(f"{key}：図のファイルが無い：{fig}")
        if (fig or js) and not (v.get("alt") or "").strip():
            errs.append(f"{key}：図に alt（図が何を示すかの1文）が無い")
        if js:
            je, jw = js_issues(key, js, fig, work, later=False)
            errs += je
            warns += jw
        old = answers.get(x["id"])
        if old is not None and not replace and old.get("comment") == x.get("comment"):
            errs.append(f"{key}：前に答えたコメント（書きかえるなら --replace）")
        me, mw = math_issues(key, text)
        errs += me
        warns += mw
        ns = sentences(text)
        body = prose(text).replace("\n", "")
        ja = bool(re.search(r"[ぁ-んァ-ヶ一-龥]", body))   # 字数の目安は日本語の答えだけ
        if ns > MAX_SENT or (ja and len(body) > MAX_CHARS):
            warns.append(f"{key}：答えが長い（{ns}文・{len(body)}字。目安は2〜5文。長い説明はスライドの回答デッキに回す）")
        row = {k2: c[k2] for k2 in KEEP if k2 in c}
        if r is not None:   # 追加のコメントへの答え：id・文はその追加のコメントの。もとのコメントは pc に写す
            row = {"id": r["id"], "n": c.get("n"), "rn": r.get("n"), "parent": c.get("id"), "slide": c.get("slide"), "kind": "reply",
                   **{k2: r[k2] for k2 in ("quote", "rect", "of", "on", "knobs") if k2 in r}, "comment": r.get("comment", ""), "pc": row}
        row.update({"comment_at": comment_at(x), "text": text, "fig": fig, "alt": (v.get("alt") or "").strip(),
                    "at": datetime.now().isoformat(timespec="seconds")})
        if js:
            row["js"] = js
        new[x["id"]] = row
    return errs, warns, new


def js_issues(key: str, js: str, fig: str, work: Path, later: bool):
    """動かせる図（js）の検査。戻り値 (✘ の文の list, WARN の文の list)。
    later：--fig であとから付けるとき（止まった図がまだ無くても、js だけで付けてよい。WARN で知らせる）"""
    errs, warns = [], []
    if not js.lower().endswith(".js"):
        errs.append(f"{key}：js は ans/名前.js の形で：{js}")
        return errs, warns
    if not (work / js).exists():
        errs.append(f"{key}：動かせる図のファイルが無い：{js}")
        return errs, warns
    if not fig:
        if later:
            warns.append(f"{key}：まだ確かめていない動かせる図（{js}）。ページには「確かめる前の図」と出る。"
                         f"jsfig_check.py で確かめたあと、同じ --fig をもう一度（止まった図が付き、印が外れる）")
        else:
            errs.append(f"{key}：動かせる図には止まった図（fig）も付ける（jsfig_check.py が {Path(js).with_suffix('.png').as_posix()} を作る）")
    elif Path(fig).stem != Path(js).stem:
        errs.append(f"{key}：js（{js}）と fig（{fig}）の名前が違う")
    elif (work / fig).exists() and (work / js).stat().st_mtime > (work / fig).stat().st_mtime + 1:
        warns.append(f"{key}：{js} を直したあと、まだ確かめていない（止まった図 {fig} が古い。jsfig_check.py でもう一度）")
    return errs, warns


def fig_waiting(answers: dict) -> list:
    """--fig-later で文だけ先に入れ、まだ図を足していない答えの番号"""
    return [label(a) for a in sorted(answers.values(), key=sort_key) if a.get("figlater")]


def unchecked_js(answers: dict) -> list:
    """まだ jsfig_check.py で確かめていない動かせる図（js はあるが、止まった図 fig が無い答え）→ [(番号, js)]"""
    return [(label(a), a["js"]) for a in sorted(answers.values(), key=sort_key) if a.get("js") and not a.get("fig")]


def add_fig(key: str, fig: str, alt: str | None, answers: dict, work: Path):
    """あとから図を足す（前に入れた答えの文はそのまま）。戻り値 (✘ の文の list, WARN の文の list, 取りこむ {id: 組})。
    図の名前だけ（x・x.png・x.js）なら ans/ の中とみなす。ans/x.png と、あれば ans/x.js（動かせる図）を付ける。
    js だけがあって png がまだ無い（jsfig_check.py の前）ときは、js だけを付けて WARN。alt を省けば前の図の alt を使う"""
    k = str(key).strip()
    k = k if k.startswith("#") or k in answers else f"#{k}"
    old = answers.get(k) or next((a for a in answers.values() if label(a) == k), None)
    if old is None:
        return [f"{key}：まだ答えが無い（先に文を answers_add.json に書いて取りこむ）"], [], {}
    rel = fig if "/" in fig.replace("\\", "/") else f"ans/{fig}"
    base = re.sub(r"\.(png|js)$", "", rel, flags=re.I)
    png, js = base + ".png", base + ".js"
    has_png, has_js = (work / png).exists(), (work / js).exists()
    alt = (alt or old.get("alt") or "").strip()
    errs, warns = [], []
    if not has_png and not has_js:
        errs.append(f"{key}：図のファイルが無い：{png}")
    if not alt:
        errs.append(f"{key}：図に alt（図が何を示すかの1文）が無い（--alt で）")
    if has_js:
        je, warns = js_issues(key, js, png if has_png else "", work, later=True)
        errs += je
    row = {**{x: y for x, y in old.items() if x not in ("img", "w", "h", "fig", "js", "jsrc", "figlater")},
           "fig": png if has_png else "", "alt": alt, "at": datetime.now().isoformat(timespec="seconds")}
    if has_js:
        row["js"] = js
    return errs, warns, ({} if errs else {old["id"]: row})


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--replace", action="store_true", help="前に答えたコメントの答えを書きかえる")
    ap.add_argument("--html", help="原稿HTML（省略時はコメントの書き出しから）")
    ap.add_argument("--fig", nargs=2, metavar=("番号", "図"), help="あとから図を足す：前に入れた答え（#3）に図（ans/x.png）を付ける")
    ap.add_argument("--alt", help="--fig の図が何を示すかの1文（前の図の alt のままなら省く）")
    ap.add_argument("--fig-later", action="store_true",
                    help="ライブ：図はこのあと --fig で足す（図の無い答えに印を付け、ページに「図はこのあと足します」と出す。読む人は文をすぐ読める）")
    ap.add_argument("--wait", type=float, metavar="秒",
                    help="ライブ：入れたら、そのまま live_wait.py --timeout 秒 で次を待つ（0 は来るまで）。✘ のときは待たない")
    a = ap.parse_args(argv)
    r = run(a)
    if r != 0 or a.wait is None:
        return r
    n = shift_count(livelib.qa_work(a.work))
    if n >= PER_WORKER:
        print(f"\n交代：この担当は {n} 件答えた（{PER_WORKER} 件で交代。会話が長くなるほど、呼ぶたびの読み直しが重くなる）。"
              "待たずに、ここで返答して終える。返答の最後の行は「次：回答の担当を新しく起動（交代）」"
              "（まだ答えていないコメントは、新しい担当が答える）")
        return 0
    print("\n— 続けて次を待つ（live_wait.py）—")
    sys.stdout.flush()
    import live_wait
    return live_wait.main([str(a.work), "--timeout", f"{a.wait:g}"])


def run(a) -> int:
    work = livelib.qa_work(a.work)
    try:
        data = load_comments(work)
        answers = load_answers(work)
    except livelib.Unreadable as e:
        print(unreadable_msg(e))
        return 1
    if not data:
        print(f"✘ {work / COMMENTS} が無い。先に comments_read.py \"<書き出し>.json\" --out {work.as_posix()}/comments")
        return 1
    comments = data.get("comments", [])
    dp = work / DRAFT
    if a.fig:   # 下書きは使わない（触らない）
        errs, warns, new = add_fig(a.fig[0], a.fig[1], a.alt, answers, work)
    else:
        draft = json.loads(dp.read_text(encoding="utf-8")) if dp.exists() and dp.read_text(encoding="utf-8").strip() else {}
        errs, warns, new = check_draft(draft, comments, answers, work, a.replace)
    for e in errs:
        print("✘ " + e)
    if errs:
        print(f"✘ {len(errs)} 件。直してからもう一度（何も取りこんでいない）")
        return 1
    for w in warns:
        print("WARN " + w)
    if a.fig_later and not a.fig:
        for r in new.values():
            if not r.get("fig") and not r.get("js"):
                r["figlater"] = True
    else:
        for r in new.values():
            r.pop("figlater", None)
    html = html_of(work, data, a.html)
    added = sum(1 for k in new if k not in answers)   # 新しく答えた件数（図を足す・答え直すは数えない）
    answers.update(new)
    save_answers(work, answers, str(html.resolve()) if html else "")
    if added:
        shift_set(work, shift_count(work) + added)
    try:      # ライブの最中なら、AI がまだ付いていると知らせる（次のコメントに、すぐ「回答中」が出る）
        livelib.touch_working(work)
    except OSError:
        pass
    if new and a.fig:
        got = next(iter(new.values()))
        print(f"図を付けた：{a.fig[0]}（{'・'.join(x for x in (got.get('fig'), got.get('js')) if x)}）")
    elif new:
        dp.write_text("{}\n", encoding="utf-8")
        print(f"取りこんだ：{len(new)} 件（{'・'.join(label(r) for r in sorted(new.values(), key=lambda r: (r['n'], r.get('rn') or 0)))}）。answers.json は全部で {len(answers)} 件")
    if html is None:
        print("✘ 原稿HTMLが見つからない（--html で指定）。答えは answers.json に残した")
        return 1
    # 前のページにだけある答え（ほかの作業フォルダで入れた・手で入れた）も残す
    keep = {k: v for k, v in read_page_answers(html).items() if k not in answers}
    try:
        block = page_block(work, {**keep, **answers})
    except livelib.Unreadable as e:   # コメントが読めない：ページのコメントを消さないよう、ページは書き換えない（答えは answers.json に入った）
        print(unreadable_msg(e) + "\n  答えは answers.json に入れた。原稿HTMLは書き換えていない（直したら、もう一度 answers_add.py）")
        return 1
    if not inject(html, block):
        print(f"✘ {html.name} に答えの欄が無い（古い版の notes_html.py で作ったページ）。notes_html.py で作り直してから、もう一度")
        return 1
    print(f"原稿HTMLに入れた：{html}（答え {len(keep) + len(answers)} 件。開き直すと右のサイドバーに出る）")
    port = livelib.server_info(work).get("port")
    import live_wait
    if not (port and live_wait.alive(port, work)):     # サーバーが動いていれば、サーバーが窓口へ写す
        for m in sync_window(work, html, pull=False):
            print(m)
    fw = fig_waiting(answers)
    if fw:
        print(f"図を待っている答え：{'・'.join(fw)}（図を描いて見たら answers_add.py {work.as_posix()} --fig 番号 ans/名前.png --alt …）")
    un = unchecked_js(answers)
    if un:
        print(f"まだ確かめていない動かせる図 {len(un)} 枚：{'・'.join(f'{k} {j}' for k, j in un)}"
              f"（jsfig_check.py {work.as_posix()} 名前 → answers_add.py {work.as_posix()} --fig 番号 名前）")
    lp = livelib.live_path(work)   # ライブ中は、読んだあとに届いたコメントも数える（live.json のほうが新しいとき）
    if lp.exists() and lp.stat().st_mtime > (work / COMMENTS).stat().st_mtime:
        try:
            d = livelib.load_json(lp)
        except livelib.Unreadable as e:     # 答えはもう入れた。数えられないことだけ言う（読んだ分で数えると、足りなく見える）
            d = None
            print(f"！ライブのコメントが読めない：{e}。読んだコメント（{COMMENTS}）だけで数える")
        comments = d["comments"] if livelib.valid_export(d) else comments
    left = todo_labels(comments, answers)
    print("まだ答えていないコメント：" + ("・".join(left) if left else "なし"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
