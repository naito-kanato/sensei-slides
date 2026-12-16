"""ライブ（原稿のページを開いたまま、コメントが作業フォルダに保存され、答えがそのままページに出る流れ）の小さな部品。

live_server.py・live_wait.py・answers_add.py が読む。置き場所の約束（W＝<回の作業フォルダ>/質問回答）：

    W/comments/live.json    ライブのページが自動で保存するコメント（形は「書き出し」と同じ zemi-comments）
    W/comments/comments.json  comments_read.py --out が写す、読んだコメント（ふだんの流れと同じ。answers_add.py が読む）
    W/answers.json          答え（ライブでも、ふだんの流れでも、ここ1つ）
    W/ans/                  答えの図（PNG）
    W/live_working.json     AI がいま答えを書いているコメントの控え（ページに「回答中」と出す）
    W/live_server.json      動いているサーバーの番号・ページの場所・プロセスの番号（live_wait.py・live_server.py --stop が読む）
    W/live_server.log       live_server.py --detach で始めたサーバーの出力
"""
from __future__ import annotations

import hashlib
import html as htmllib
import json
import os
import re
import time
import zlib
from pathlib import Path

LIVE_NAME = "live.json"
WORK_NAME = "live_working.json"
SERVER_NAME = "live_server.json"
LOG_NAME = "live_server.log"
QA_DIR = "質問回答"
ATTEND_AGE = 1800     # 控えの時刻がこれより新しければ、AI がライブに付いている（答えを書いている最中）とみなす
WAIT_AGE = 45         # 待ち受け（live_wait.py）の知らせがこれより新しければ、付いているとみなす
PORT0, PORTS = 8900, 200


def qa_work(p) -> Path:
    """答えの作業フォルダ W（<回の作業フォルダ>/質問回答）。回の作業フォルダ（memo.md・outline.md・build.py がある所）を渡されたら、その下の 質問回答"""
    p = Path(p)
    if p.name == QA_DIR:
        return p
    if (p / QA_DIR).is_dir() or any((p / n).exists() for n in ("memo.md", "outline.md", "build.py")):
        return p / QA_DIR
    return p


def find_page(work):
    """回の作業フォルダから作ったデッキの原稿のページ（X_スライド.pptx の隣の X_原稿.html）。見つからなければ None"""
    try:
        import language
        import next_step
        pptx = next_step.find_pptx(Path(work).parent if Path(work).name == QA_DIR else Path(work))
    except Exception:   # noqa: BLE001
        return None
    if pptx is None:
        return None
    html = language.sibling(pptx, "slides", "script")
    return html if html.exists() else None


def live_path(work) -> Path:
    return Path(work) / "comments" / LIVE_NAME


def working_path(work) -> Path:
    """控えは作業フォルダの直下（comments/ には置かない：書き出しと混ざらないように）"""
    return Path(work) / WORK_NAME


def server_info(work) -> dict:
    """live_server.py が始めたときに書いた {"port": …, "html": …}（無ければ空）"""
    d = read_json(Path(work) / SERVER_NAME, {})
    return d if isinstance(d, dict) else {}


def default_port(html) -> int:
    """原稿のページごとに決まったポート（8900〜9099）。毎回同じ番地になるので、ブラウザに残したコメントがそのまま使える"""
    return PORT0 + zlib.crc32(Path(html).name.encode("utf-8")) % PORTS


def page_id(html) -> str:
    """原稿のページの印（ページの場所から作る）。notes_html.py がページに入れ（body の data-page-id）、ページがライブのサーバーに送り、
    サーバーが自分の出しているページの印と照らす。違うページ（同じ番地で前に動いていた、別の作業フォルダのライブのタブ）からの
    保存・読み出しは断る。題と名前が同じデッキの写し（試しの作業フォルダ）とも分かれる。ライブのページのブラウザの保存の鍵にも入れる"""
    return hashlib.md5(str(Path(html).resolve()).lower().encode("utf-8")).hexdigest()[:10]


def page_path(html) -> str:
    """ページの場所を、ファイルをじかに開いたときの location.pathname と同じ形にする（/C:/Users/… ）。
    comments_read.py はこの形の html から、デッキと README の保存先を探す"""
    p = Path(html).resolve().as_posix()
    return p if p.startswith("/") else "/" + p


def deck_of(html) -> str:
    """原稿のページの題（<title> から「 原稿」「 Script」を外したもの。書き出しの deck と同じ）"""
    t = Path(html).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    title = htmllib.unescape(m.group(1).strip()) if m else ""
    return re.sub(r" (原稿|Script)$", "", title)


class Unreadable(Exception):
    """ファイルはあるのに、JSON として読めない（壊れた・書きかけ・同期中のまま）"""


def load_json(path, missing=None):
    """JSON を読む。ファイルが無ければ missing。あるのに読めなければ、少し待って読み直し、それでも駄目なら Unreadable。
    「無い」と「読めない」を分ける：読めないファイルを空とみなして上書きすると、中身が消える（コメント・答え）"""
    path = Path(path)
    err = None
    for i in range(6):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return missing
        except (ValueError, OSError) as e:
            err = e
            time.sleep(0.05 * (i + 1))
    raise Unreadable(f"{path}（{err}）")


def read_json(path, default=None):
    """読めなくても困らないファイル（AI が付いている印・サーバーの記録）だけに使う：無い・読めないときは default。
    コメント・答えは load_json で読む（読めないのを「まだ無い」とみなさない）"""
    try:
        return load_json(path, default)
    except Unreadable:
        return default


def write_atomic(path, text: str) -> None:
    """別の名前で書いてから置きかえる（読む側が、書きかけのファイルを見ないように）。
    同期のソフトなどがつかんでいて置きかえられないときは、少し待ってやり直し、だめならじかに書く"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    tmp.write_text(text, encoding="utf-8")
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    path.write_text(text, encoding="utf-8")
    try:
        tmp.unlink()
    except OSError:
        pass


def valid_export(d, deck: str | None = None) -> bool:
    """原稿のページの書き出し（zemi-comments）か。deck を渡せば、そのデッキのものか"""
    return isinstance(d, dict) and d.get("format") == "zemi-comments" and isinstance(d.get("comments"), list) \
        and (deck is None or d.get("deck") == deck)


def read_working(work, max_age=3600) -> list:
    """いま答えを書いているコメントの id。古い控え（1時間より前）は、ないものとする"""
    d = read_json(working_path(work), {}) or {}
    if not isinstance(d, dict) or time.time() - float(d.get("t") or 0) > max_age:
        return []
    return [k for k in d.get("ids") or [] if isinstance(k, str)]


def write_working(work, ids) -> None:
    write_atomic(working_path(work), json.dumps({"ids": list(ids), "t": time.time()}, ensure_ascii=False))


def working_time(work) -> float:
    d = read_json(working_path(work), {}) or {}
    try:
        return float(d.get("t") or 0) if isinstance(d, dict) else 0.0
    except (TypeError, ValueError):
        return 0.0


def touch_working(work, max_age=7200) -> bool:
    """ライブの最中なら、控えの時刻を今にする（答えを取りこんだ＝AI がまだ付いている）。ライブでなければ何もしない"""
    t = working_time(work)
    if t and time.time() - t < max_age:
        write_working(work, read_working(work))
        return True
    return False


def clear_working(work) -> None:
    """ライブを終えるとき：AI が付いている印を消す（このあとのコメントは「未回答」と出る）"""
    write_atomic(working_path(work), json.dumps({"ids": [], "t": 0}, ensure_ascii=False))


def png_size(path):
    """PNG の幅と高さ（読めなければ None）"""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
            return [int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")]
    except OSError:
        pass
    return None


def stat_key(p):
    try:
        s = Path(p).stat()
        return (s.st_mtime_ns, s.st_size)
    except OSError:
        return None
