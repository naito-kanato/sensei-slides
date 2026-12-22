"""AI の問い（事前のコメント）：根の担当がレビューの結果（講座 memo_review.md・発表 outline_review.md）の
「## AI の問い」に書いた行を確かめ、読む人のコメントと同じ形にして、原稿のページのコメントの置き場（comments/live.json）に入れる。

抜けると説明が粗くなる穴は本文・原稿に入れてある（inference-distance.md 5節）。残りの、もう一段深く知りたい人のための穴を、ここで AI の問いにして（総数は本文の枚数まで）、
渡したあとで回答の担当が答える（答えは根の言葉で）。paper-live-diagram の事前のコメントと同じ形・同じ印・同じ順：
入れたコメントには "by": "ai"（根の問いは "root": true も）が付き、ページでは「AI の問い」「AI の問い（土台）」の印が出る。
答える順は、読む人のコメントが先、AI の問いは1件ずつ（根の問いが先。answers_add.pick）。

使い方:
    python precomments.py <作業フォルダ>     行を確かめるだけ（引用は script.md の「## N」の原稿で探す）
    ページに入れるのは notes_html.py：原稿のページを作るたびに、まだ入っていない問いを置き場に足す
    （引用がページの原稿に無ければ、1件も入れずに ✘ を出す。check_done.py も、入っていない問いを ✘ にする）

行の形（inference-distance.md 4節。1行に問い1つ）:
    - [番号] 根R1｜引用：「原稿の語句」｜問い：…                  根の問い（根1つに1つ。根を置いた枚に）
    - [番号] 穴「A ⇒ B」｜根：R1｜引用：「原稿の語句」｜問い：…   穴の問い（根が通らない穴は 根：なし）
    - [番号] 資料「持ち物」｜引用：「原稿の語句」｜問い：…        資料の問い（資料との照らし合わせで行き先を AI の問いにした持ち物。story.md 4節）
    「A ⇒ B」は「## 推論距離」のその枚の穴の行と同じ。引用は、その枚の原稿にある語句をそのまま（問いはそこに付く）
"""
from __future__ import annotations

import hashlib
import html as _html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

HEAD = "AI の問い"
SECTION = re.compile(r"^##\s*AI\s*の問い\s*$(.*?)(?=^##\s|\Z)", re.S | re.M)
LINE = re.compile(r"^\s*[-*]\s*\[\s*(\d+)\s*\]\s*(.+)$")
ROOT_Q = re.compile(r"^根\s*(R\d+)\s*｜(.*)$")
HOLE_Q = re.compile(r"^穴\s*「(.+?)」\s*｜(.*)$")
SRC_Q = re.compile(r"^資料\s*「(.+?)」\s*｜(.*)$")   # 資料の問い（筋に乗らない資料の持ち物を、穴と別に問いにする。story.md 4節）
FIELD = re.compile(r"(根|引用|問い)\s*[：:]\s*([^｜]*)")
REVIEWS = ("memo_review.md", "outline_review.md")
FORM = ("`- [番号] 根R1｜引用：「原稿の語句」｜問い：…`（根の問い）か "
        "`- [番号] 穴「A ⇒ B」｜根：R1 か なし｜引用：「原稿の語句」｜問い：…`（穴の問い）か "
        "`- [番号] 資料「持ち物」｜引用：「原稿の語句」｜問い：…`（資料の問い）")


def has_section(review_text: str) -> bool:
    return bool(re.search(r"^##\s*AI\s*の問い\s*$", review_text, re.M))


def _unq(s: str) -> str:
    s = s.strip()
    m = re.fullmatch(r"「(.*)」", s, re.S)
    return (m.group(1) if m else s).strip()


def parse(review_text: str):
    """「## AI の問い」の行 → (問いの list, 形の崩れた行の list)。
    問い：{"slide", "root"(bool), "rid"(根の問いの R・穴の問いの根 R か ""), "hole"(「A ⇒ B」の中), "source"(資料の問いの持ち物), "quote", "comment"}"""
    m = SECTION.search(review_text)
    out, bad = [], []
    for line in (m.group(1) if m else "").splitlines():
        lm = LINE.match(line)
        if not lm:
            if line.strip().startswith(("-", "*")) and not re.fullmatch(r"[-*]\s*なし.*", line.strip()):
                bad.append(line.strip())
            continue
        slide, rest = int(lm.group(1)), lm.group(2).strip()
        rq, hq, sq = ROOT_Q.match(rest), HOLE_Q.match(rest), SRC_Q.match(rest)
        if not (rq or hq or sq):
            bad.append(line.strip())
            continue
        f = {k: v.strip() for k, v in FIELD.findall((rq or hq or sq).group(2))}
        q, c = _unq(f.get("引用", "")), _unq(f.get("問い", ""))
        rid = rq.group(1) if rq else (re.match(r"R\d+", f.get("根", "")) or [""])[0]
        if not q or not c or (hq and "根" not in f):
            bad.append(line.strip())
            continue
        out.append({"slide": slide, "root": bool(rq), "rid": rid, "hole": hq.group(1).strip() if hq else "",
                    "source": sq.group(1).strip() if sq else "", "quote": q, "comment": c})
    return out, bad


def qid(q: dict) -> str:
    """問いの id（行の順が変わっても同じ。答えと結び付くので、穴か根の中身から決める）"""
    hole = re.sub(r"\s", "", q.get("hole", ""))   # f 文字列の中に \ を書かない（Python 3.10 では書けない）
    src = re.sub(r"\s", "", q.get("source", ""))
    key = f"R|{q['rid']}" if q["root"] else f"S|{q['slide']}|{src}" if src else f"H|{q['slide']}|{hole}"
    return "ai-" + hashlib.md5(key.encode("utf-8")).hexdigest()[:10]


def _plain(s: str) -> str:
    """突き合わせ用：出どころの〔…〕・★・空白を外す"""
    return re.sub(r"\s+", "", re.sub(r"〔[^〕]*〕|★", "", s))


def script_texts(work: Path) -> dict:
    """script.md の「## N」ごとの原稿 {N: 文}。無ければ空。"""
    p = Path(work) / "script.md"
    if not p.exists():
        return {}
    out = {}
    for n, body in re.findall(r"^##\s*(\d+)\s*$(.*?)(?=^##\s|\Z)", p.read_text(encoding="utf-8"), re.S | re.M):
        out[int(n)] = body
    return out


def lines_check(review_text: str, texts: dict | None = None, measure: bool = False, body_n: int | None = None):
    """「## AI の問い」の [(印, 項目, 説明)]。根の段（「## 根」）より前は何も出さない。
    ✘：形の崩れた行・根の問いの無い根・無い根を指す行・「## 推論距離」に無い穴・引用がその枚の原稿に無い（texts があるとき）・
    問いの総数が本文の枚数 body_n を超える（分かるとき）"""
    import check_outline as co
    if measure or not re.search(r"^##\s*根\s*$", review_text, re.M):
        return []
    qs, bad = parse(review_text)
    rids = [r[0] for r in co.roots(review_text)]
    res = []
    if not has_section(review_text):
        return [("✘", "AI の問い", f"「## {HEAD}」の節が無い（根で閉じなかった穴を1つずつ問いにする。根も穴も残らなければ `- なし（理由）` の1行。"
                 "形は inference-distance.md 4節）")]
    if bad:
        res.append(("✘", "AI の問い", f"形の崩れた行 {len(bad)} 件：{bad[0][:60]}（形：{FORM}）"))
    noq = [r for r in rids if not any(q["root"] and q["rid"] == r for q in qs)]
    if noq:
        res.append(("✘", "AI の問い", "根の問いが無い根：" + "・".join(noq) + "（根1つに根の問い1つ。根を置いた枚に `- [番号] 根R1｜引用：…｜問い：…`）"))
    unknown = sorted({q["rid"] for q in qs if q["rid"] and q["rid"] not in rids})
    if unknown:
        res.append(("✘", "AI の問い", "「## 根」に無い根を指す行：" + "・".join(unknown)))
    hs = co.holes(review_text)
    stray = [f"[{q['slide']}]「{q['hole'][:20]}」" for q in qs if not q["root"] and not q["source"]
             and _plain(q["hole"]) not in {_plain(j) for j, _, _ in hs.get(q["slide"], [])}]
    if stray:
        res.append(("✘", "AI の問い", "「## 推論距離」のその枚の穴の行に無い穴：" + "・".join(stray[:4])
                    + "（「A ⇒ B」は穴の行と同じに書く）"))
    if texts:
        miss = [f"[{q['slide']}]「{q['quote'][:20]}」" for q in qs
                if _plain(q["quote"]) not in _plain(texts.get(q["slide"], ""))]
        if miss:
            res.append(("✘", "AI の問い", "引用がその枚の原稿に無い：" + "・".join(miss[:4])
                        + "（引用は、その枚の原稿の語句をそのまま。問いはそこに付く）"))
    dup = len(qs) - len({qid(q) for q in qs})
    if dup:
        res.append(("✘", "AI の問い", f"同じ穴・同じ根の問いが {dup} 件重なっている（1つの穴・根に問い1つ）"))
    if body_n is not None and len(qs) > body_n:
        res.append(("✘", "AI の問い", f"問いが {len(qs)} 件で、本文の {body_n} 枚より多い（{len(qs) - body_n} 件減らす）。"
                    "①抜けると説明が粗くなる穴は、問いにせず本文・原稿に中身を入れる ②同じことを聞く問いを1つにまとめる "
                    "③話の筋に遠いものを、手当てに理由つきで採らない（inference-distance.md 5節4）"))
    if not any(m == "✘" for m, _, _ in res):
        nr, ns = sum(q["root"] for q in qs), sum(bool(q["source"]) for q in qs)
        res.append(("✔", "AI の問い", f"根の問い {nr}・穴の問い {len(qs) - nr - ns}・資料の問い {ns}（渡したあとで回答の担当が答える）"))
    return res


def review_of(work: Path):
    for name in REVIEWS:
        p = Path(work) / name
        if p.exists():
            return p
    return None


def page_text(notes_html: str) -> str:
    """原稿のページの .notes の textContent（format_notes の HTML から。ページが文の位置を数えるのと同じ文字の並び）"""
    return _html.unescape(re.sub(r"<[^>]+>", "", notes_html))


def build(review_text: str, notes: list):
    """問いを、読む人のコメントと同じ形（kind text）に → (コメントの list, ✘ の list)。notes：枚ごとのページの原稿（page_text）"""
    import check_outline as co
    qs, bad = parse(review_text)
    err = [f"形の崩れた行：{b[:60]}" for b in bad]
    cores = co.root_cores(review_text)
    names = {r[0]: r[1] for r in co.roots(review_text)}
    hole_rows = {}
    for line in review_text.splitlines():
        hm = co.HOLE_ANY.match(line)
        if hm:
            hole_rows[(int(hm.group(1)), _plain(hm.group(2)))] = hm.group(5)
    out = []
    for q in qs:
        i = q["slide"] - 1
        if not 0 <= i < len(notes):
            err.append(f"[{q['slide']}]：その番号の枚が無い")
            continue
        T = notes[i]
        quote = re.sub(r"\s*〔[^〕]*〕", "", q["quote"]).strip()
        a = T.find(quote)
        if a < 0:
            err.append(f"[{q['slide']}] 引用「{quote[:24]}」がページの原稿に無い（その枚の原稿の語句に直す：レビューの「## {HEAD}」の行）")
            continue
        b = a + len(quote)
        c = {"id": qid(q), "slide": q["slide"], "kind": "text", "quote": quote, "start": a, "end": b,
             "prefix": T[max(0, a - 40):a], "suffix": T[b:b + 40], "comment": q["comment"], "by": "ai"}
        if q["root"]:
            c.update(root=True, rid=q["rid"], name=names.get(q["rid"], ""), core=(cores.get(q["rid"]) or ("",))[0])
        elif q["source"]:
            c.update(source=q["source"])
        else:
            rest = hole_rows.get((q["slide"], _plain(q["hole"])), "")
            gap = re.search(r"補う前提\s*[：:]\s*([^｜]*)", rest)
            c.update(hole=q["hole"], gap=gap.group(1).strip() if gap else "", **({"rid": q["rid"]} if q["rid"] else {}))
        out.append(c)
    return out, err


def merge(base: dict | None, ai: list, answers: dict, meta: dict):
    """置き場の書き出し base に、まだ無い問いを足す（同じ id があれば、そのまま残す：答えと食い違わないように）。
    番号は、いまのコメントと答えのどれよりも大きく、スライドの順（同じ枚は原稿の位置の順）。ページの一覧もスライドの順に並ぶので、
    番号を根の問いから振ると、根の無い前の枚の問いが小さい番号より上に出る。根を先に答える順は answers_add.pick が根の印で決める（番号には持たせない）。
    → (書き出し, 足した数)"""
    d = dict(base) if base else {"format": "zemi-comments", "version": 1, **meta, "comments": []}
    cs = [dict(c) for c in d.get("comments") or []]
    have = {c.get("id") for c in cs}
    top = max([int(c.get("n") or 0) for c in cs] + [int(a.get("n") or 0) for a in answers.values()] + [0])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    added = 0
    for c in sorted(ai, key=lambda c: (c["slide"], c["start"])):
        if c["id"] in have or c["id"] in set(d.get("deleted") or []):
            continue
        top += 1
        cs.append({**c, "n": top, "created": now})
        added += 1
    d["comments"] = cs
    return d, added


def insert(store: Path, html: Path, review_text: str, notes: list, deck: str = ""):
    """問いを置き場の live.json に入れる → (足した数, ✘ の list)。✘ が1つでもあれば入れない"""
    import answers_add
    import livelib
    ai, err = build(review_text, notes)
    if err or not ai:
        return 0, err
    lp = livelib.live_path(store)
    try:
        base = livelib.load_json(lp, None)
        if base is None:      # ライブの正本が無い：読んだ書き出し（comments.json）の上に足す（live.json だけ作ると、ページがそちらを読まなくなる）
            base = livelib.load_json(Path(store) / answers_add.COMMENTS, None)
        answers = answers_add.load_answers(store)
    except livelib.Unreadable as e:
        return 0, [f"置き場のファイルが読めない：{e}（書きこまずに止めた）"]
    if base is not None and not livelib.valid_export(base):
        return 0, [f"{lp} が書き出しの形ではない（書きこまずに止めた）"]
    d, added = merge(base, ai, answers,
                     {"deck": deck, "html": Path(html).as_posix(), "exported": datetime.now(timezone.utc).isoformat()})
    if added:
        lp.parent.mkdir(parents=True, exist_ok=True)
        livelib.write_atomic(lp, json.dumps(d, ensure_ascii=False, indent=1))
    return added, []


def for_page(pptx: Path, html: Path, store: Path, notes_html: list, deck: str = "") -> list:
    """notes_html.py が呼ぶ：デッキの回の作業フォルダのレビューに問いがあれば、置き場に入れる。出す文の list を返す"""
    try:
        import check_done
        work = check_done.find_work(Path(pptx).resolve())
    except Exception:   # noqa: BLE001
        work = None
    rv = review_of(work) if work is not None else None
    if rv is None:
        return []
    text = rv.read_text(encoding="utf-8")
    if not parse(text)[0]:
        return []
    added, err = insert(store, html, text, [page_text(h) for h in notes_html], deck)
    if err:
        return [f"✘ AI の問いを入れなかった（{rv.name}）：" + e for e in err]
    return [f"AI の問い {added} 件を置き場に入れた（{rv.name}。渡したあとで回答の担当が答える）"] if added else []


def missing_in_store(work: Path, store: Path) -> list:
    """レビューの問いのうち、置き場（live.json か comments.json）に入っていないものの id（check_done.py が見る）"""
    rv = review_of(work)
    if rv is None:
        return []
    qs, _ = parse(rv.read_text(encoding="utf-8"))
    if not qs:
        return []
    import answers_add
    import livelib
    try:
        have = {c.get("id") for c in answers_add.store_comments(store) or []}
    except livelib.Unreadable:
        have = set()
    return [f"[{q['slide']}]" for q in qs if qid(q) not in have]


def main(argv=None):
    import report
    argv, full = report.take_all(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print(__doc__)
        return 2
    work = Path(argv[0]).resolve()
    rv = review_of(work)
    if rv is None:
        print(f"[ERROR] {work} に {' か '.join(REVIEWS)} が無い")
        return 1
    res = lines_check(rv.read_text(encoding="utf-8"), script_texts(work)) or [("・", "AI の問い", "まだ（根の担当が「## 根」のあとに書く）")]
    report.show(res, full)
    return 1 if any(m == "✘" for m, _, _ in res) else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
