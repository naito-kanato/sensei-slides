"""原稿のページへのコメントの答えを、原稿HTMLの右のサイドバーに入れる（既定の答え方。references/answer-deck.md）。

    python answers_add.py <回の作業フォルダ>/質問回答              # 下書きを確かめて answers.json に足し、原稿HTMLに入れる
    python answers_add.py <work>/質問回答 --replace                # 前に答えたコメントの答えを書きかえる
    python answers_add.py <work>/質問回答 --html "<…_原稿.html>"   # 原稿HTMLの場所を指定（ふだんはコメントの書き出しから分かる）

作業フォルダ（<回の作業フォルダ>/質問回答/）：
- comments/comments.json … comments_read.py --out <work>/comments が写す、読んだコメントの書き出し（いちばん新しいもの）
- answers_add.json … 今回の答えの下書き（毎回書きかえる）。{"#3": "答え", "#5": {"text": "答え", "fig": "ans/x.png", "alt": "図が何を示すかの1文"}}。
  キーはコメントの番号 "#3" か、書き出しの id。確認問題への答え（「1-1 への答え」）も同じく番号で
- answers.json … たまった答え（手で直さない）。コメント本体（番号・枚・選んだ文・前後・範囲・コメントの文）も写して持つので、
  ブラウザでコメントを消しても・別のブラウザで開いても、答えはページに出る
- ans/*.png … 答えの図（要るときだけ1枚）

✘（1つでもあれば何も取りこまない）：答えが空・番号がコメントに無い・図のファイルが無い・図に alt が無い・図が2枚以上・前に答えたコメント（--replace なしで）
WARN：答えが長い（目安は2〜5文。6文以上・200字超（日本語））
取りこんだら下書きを {} に戻し、原稿HTMLの答えの欄（<script id="cm-answers">）だけを書き換える（スライドの画像は作り直さない）。
終わりに、まだ答えていないコメントの番号を出す。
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

DRAFT = "answers_add.json"
STORE = "answers.json"
COMMENTS = Path("comments") / "comments.json"
BLOCK = re.compile(r'(<script id="cm-answers" type="application/json">)(.*?)(</script>)', re.S)
KEEP = ("id", "n", "slide", "kind", "quote", "start", "end", "prefix", "suffix", "rect", "q", "comment")
MAX_SENT, MAX_CHARS = 5, 200


def comment_at(c: dict) -> str:
    return c.get("updated") or c.get("created") or ""


def load_comments(work: Path) -> dict:
    """読んだコメントの書き出し（comments/comments.json）。無ければ空。"""
    p = Path(work) / COMMENTS
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def load_answers(work: Path) -> dict:
    """{id: 答えの組}。無ければ空。"""
    p = Path(work) / STORE
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    return {a["id"]: a for a in d.get("answers", [])}


def save_answers(work: Path, answers: dict, html: str = "") -> None:
    rows = sorted(answers.values(), key=lambda a: (a.get("slide", 0), a.get("n", 0)))
    data = {"format": "zemi-answers", "version": 1, "html": html, "answers": rows}
    (Path(work) / STORE).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def unanswered(comments: list, answers: dict) -> list:
    """まだ答えていないコメント：答えが無い・答えたあとでコメントの文を直した。"""
    out = []
    for c in comments:
        a = answers.get(c.get("id"))
        if a is None or a.get("comment") != c.get("comment"):
            out.append(c)
    return out


def html_of(work: Path, data: dict | None = None, given: str | None = None) -> Path | None:
    """原稿HTMLの場所：--html、answers.json に覚えた場所、コメントの書き出しの html の順。"""
    if given:
        return Path(given)
    work = Path(work)
    st = work / STORE
    if st.exists():
        h = json.loads(st.read_text(encoding="utf-8")).get("html")
        if h and Path(h).exists():
            return Path(h)
    from comments_read import html_path
    h = html_path(data or load_comments(work))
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


def page_block(work: Path | None, answers: dict) -> str:
    """原稿HTMLに埋めこむ答えの JSON（図は data URL にして、幅と高さも入れる）。"""
    from PIL import Image
    rows = []
    for a in sorted(answers.values(), key=lambda a: (a.get("slide", 0), a.get("n", 0))):
        r = {k: a[k] for k in (*KEEP, "text", "alt", "at") if k in a}
        if a.get("img"):   # 前のページから引き継いだ答え（図はもう data URL）
            r.update({k: a[k] for k in ("img", "w", "h") if k in a})
        elif a.get("fig") and work is not None:
            f = Path(work) / a["fig"]
            if f.exists():
                with Image.open(f) as im:
                    r["w"], r["h"] = im.size
                r["img"] = "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()
        rows.append(r)
    return json.dumps({"answers": rows}, ensure_ascii=False).replace("</", "<\\/")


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
    Path(html).write_text(BLOCK.sub(lambda m: m.group(1) + block + m.group(3), t, count=1), encoding="utf-8")
    return True


def sentences(text: str) -> int:
    body = "\n".join(l for l in text.splitlines() if not l.strip().startswith("※"))
    return len([s for s in re.split(r"(?<=[。！？!?])|(?<=\.)\s", body) if s.strip()])


def check_draft(draft: dict, comments: list, answers: dict, work: Path, replace: bool):
    """(✘ の文の list, WARN の文の list, 取りこむ {id: 組})"""
    by_n = {f"#{c['n']}": c for c in comments}
    by_id = {c["id"]: c for c in comments}
    errs, warns, new = [], [], {}
    for key, v in draft.items():
        k = str(key).strip()
        c = by_id.get(k) or by_n.get(k if k.startswith("#") else f"#{k}")
        if c is None:
            errs.append(f"{key}：その番号・id のコメントが書き出しに無い")
            continue
        if isinstance(v, str):
            v = {"text": v}
        text = (v.get("text") or "").strip()
        if not text:
            errs.append(f"{key}：答えが空")
            continue
        fig = v.get("fig") or ""
        if isinstance(fig, list):
            errs.append(f"{key}：図は1枚まで（{len(fig)}枚ある）")
            continue
        if fig and not (work / fig).exists():
            errs.append(f"{key}：図のファイルが無い：{fig}")
        if fig and not (v.get("alt") or "").strip():
            errs.append(f"{key}：図に alt（図が何を示すかの1文）が無い")
        old = answers.get(c["id"])
        if old is not None and not replace and old.get("comment") == c.get("comment"):
            errs.append(f"{key}：前に答えたコメント（書きかえるなら --replace）")
        ns = sentences(text)
        body = "".join(l for l in text.splitlines() if not l.strip().startswith("※"))
        ja = bool(re.search(r"[ぁ-んァ-ヶ一-龥]", body))   # 字数の目安は日本語の答えだけ
        if ns > MAX_SENT or (ja and len(body) > MAX_CHARS):
            warns.append(f"{key}：答えが長い（{ns}文・{len(body)}字。目安は2〜5文。長い説明はスライドの回答デッキに回す）")
        row = {k2: c[k2] for k2 in KEEP if k2 in c}
        row.update({"comment_at": comment_at(c), "text": text, "fig": fig, "alt": (v.get("alt") or "").strip(),
                    "at": datetime.now().isoformat(timespec="seconds")})
        new[c["id"]] = row
    return errs, warns, new


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--replace", action="store_true", help="前に答えたコメントの答えを書きかえる")
    ap.add_argument("--html", help="原稿HTML（省略時はコメントの書き出しから）")
    a = ap.parse_args(argv)
    work = Path(a.work)
    data = load_comments(work)
    if not data:
        print(f"✘ {work / COMMENTS} が無い。先に comments_read.py \"<書き出し>.json\" --out {work.as_posix()}/comments")
        return 1
    comments = data.get("comments", [])
    answers = load_answers(work)
    dp = work / DRAFT
    draft = json.loads(dp.read_text(encoding="utf-8")) if dp.exists() and dp.read_text(encoding="utf-8").strip() else {}
    errs, warns, new = check_draft(draft, comments, answers, work, a.replace)
    for e in errs:
        print("✘ " + e)
    if errs:
        print(f"✘ {len(errs)} 件。直してからもう一度（何も取りこんでいない）")
        return 1
    for w in warns:
        print("WARN " + w)
    html = html_of(work, data, a.html)
    answers.update(new)
    save_answers(work, answers, str(html.resolve()) if html else "")
    if new:
        dp.write_text("{}\n", encoding="utf-8")
        print(f"取りこんだ：{len(new)} 件（{'・'.join('#' + str(r['n']) for r in sorted(new.values(), key=lambda r: r['n']))}）。answers.json は全部で {len(answers)} 件")
    if html is None:
        print("✘ 原稿HTMLが見つからない（--html で指定）。答えは answers.json に残した")
        return 1
    # 前のページにだけある答え（ほかの作業フォルダで入れた・手で入れた）も残す
    keep = {k: v for k, v in read_page_answers(html).items() if k not in answers}
    if not inject(html, page_block(work, {**keep, **answers})):
        print(f"✘ {html.name} に答えの欄が無い（古い版の notes_html.py で作ったページ）。notes_html.py で作り直してから、もう一度")
        return 1
    print(f"原稿HTMLに入れた：{html}（答え {len(keep) + len(answers)} 件。開き直すと右のサイドバーに出る）")
    left = unanswered(comments, answers)
    print("まだ答えていないコメント：" + ("・".join(f"#{c['n']}" for c in left) if left else "なし"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
