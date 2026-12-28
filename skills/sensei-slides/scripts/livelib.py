"""コメントの置き場の定義と、ライブ（原稿のページを開いたまま、コメントが置き場に保存され、答えがそのままページに出る流れ）の小さな部品。

live_server.py・live_wait.py・answers_add.py・comments_read.py・notes_html.py が読む。
置き場 W は、原稿のページと同じフォルダの コメント/<ページの名前>/（英語などのデッキは comments/<名前>/。store_dir）。
講座なら講座フォルダの中、発表なら資料フォルダの中で、利用者が見るのはフォルダ1つ（コメント/）だけ。ページの名前は
「01_題_原稿.html」から「_原稿」を外したもの（回ごと・デッキごとに1つ。回答デッキのページも別に1つ）。
W の中の約束：

    W/comments/live.json    ライブのページが自動で保存するコメント（形は「書き出し」と同じ zemi-comments）
    W/comments/comments.json  comments_read.py --out が写す、読んだコメント（ふだんの流れと同じ。answers_add.py が読む）
    W/answers.json          答え（ライブでも、ふだんの流れでも、ここ1つ）
    W/ans/                  答えの図（PNG）
    W/live_working.json     AI がいま答えを書いているコメントの控え（ページに「回答中」と出す）
    W/live_server.json      動いているサーバーの番号・ページの場所・プロセスの番号（live_wait.py・live_server.py --stop が読む）
    W/live_server.log       live_server.py --detach で始めたサーバーの出力
    W/live_id               ページの印（page_id。notes_html.py がページに入れる）
"""
from __future__ import annotations

import html as htmllib
import json
import os
import re
import secrets
import shutil
import sys
import time
import zlib
from pathlib import Path

LIVE_NAME = "live.json"
WORK_NAME = "live_working.json"
SERVER_NAME = "live_server.json"
LOG_NAME = "live_server.log"
STORE_TOP = ("コメント", "comments")   # 置き場の上のフォルダ（日本語のデッキ・それ以外）
ATTEND_AGE = 1800     # 控えの時刻がこれより新しければ、AI がライブに付いている（答えを書いている最中）とみなす
WAIT_AGE = 45         # 待ち受け（live_wait.py）の知らせがこれより新しければ、付いているとみなす
PORT0, PORTS = 8900, 200


def store_dir(html) -> Path:
    """コメントの置き場（定義はここ1つ）：原稿のページと同じフォルダの コメント/<ページの名前>/。
    英語などのデッキ（X_script.html）は comments/<名前>/。ページの名前は「_原稿」「_script」を外したもの"""
    import language
    h = Path(html)
    top = STORE_TOP[1] if h.stem.endswith(language.SUFFIXES["script"][1]) else STORE_TOP[0]
    return h.parent / top / language.strip_suffix(h.stem, "script")


def is_store(p) -> bool:
    """置き場（コメント/<名前>/）そのものか"""
    return Path(p).parent.name in STORE_TOP


def qa_work(p) -> Path:
    """コメントの置き場 W。置き場そのものか、原稿のページのあるフォルダ（ページが1つのとき）を渡してよい。"""
    p = Path(p)
    if is_store(p):
        return p
    html = find_page(p)
    return store_dir(html) if html else p


def find_page(work):
    """フォルダの中の原稿のページ（X_原稿.html・X_script.html）。1つに決まらなければ None"""
    import language
    pages = [h for h in Path(work).glob("*.html") if h.stem.endswith(tuple(language.SUFFIXES["script"]))] if Path(work).is_dir() else []
    return pages[0] if len(pages) == 1 else None


def live_path(work) -> Path:
    return Path(work) / "comments" / LIVE_NAME


def working_path(work) -> Path:
    """控えは作業フォルダの直下（comments/ には置かない：書き出しと混ざらないように）"""
    return Path(work) / WORK_NAME


SAVE_RE = re.compile(r"書き出し(?:の)?保存先\s*[:：]\s*(.+)")


def memo_lines(path):
    """資料フォルダのメモ（00_README.md など）の行"""
    folder = path.resolve().parent
    memos = sorted(folder.glob("00_*.md")) + sorted(folder.glob("*README*.md")) + sorted(folder.glob("*メモ*.md"))
    for memo in dict.fromkeys(memos):
        yield from memo.read_text(encoding="utf-8", errors="ignore").splitlines()


def save_setting(pptx):
    """資料フォルダの README の「書き出しの保存先: …」を読む。戻り値 (フォルダ名, パス) か None。
    値が「このフォルダ」で始まればメモのあるフォルダ、それ以外はパス（相対ならメモのフォルダから）"""
    folder = pptx.resolve().parent
    for line in memo_lines(pptx):
        m = SAVE_RE.search(line)
        if m:
            v = m.group(1).strip().strip("`")
            p = folder if v.startswith("このフォルダ") else (folder / v).resolve()
            return p.name, str(p)
    return None


def server_info(work) -> dict:
    """live_server.py が始めたときに書いた {"port": …, "html": …}（無ければ空）"""
    d = read_json(Path(work) / SERVER_NAME, {})
    return d if isinstance(d, dict) else {}


MODE_RE = re.compile(r'(<body [^>]*data-mode=")([a-z]*)(")')
FILE_MODE = "file"


def page_mode(html) -> str:
    """原稿のページの形：FILE_MODE（ファイルで書ける形。ライブが立たないとき）か ""（ふつう：ライブで書き、ファイルで開くと読むだけ）"""
    try:
        m = MODE_RE.search(Path(html).read_text(encoding="utf-8", errors="replace")[:200000])
    except OSError:
        return ""
    return m.group(2) if m else ""


def set_page_mode(html, mode: str) -> bool:
    """原稿のページの形を切り替える（body の data-mode だけを書き換える。原子的）。変えたら True。印の無い前の版のページは False"""
    t = Path(html).read_text(encoding="utf-8")
    m = MODE_RE.search(t)
    if not m or m.group(2) == mode:
        return False
    write_atomic(html, t[:m.start(2)] + mode + t[m.end(2):])
    return True


SKILL = "sensei-slides"
DL_SUB = SKILL + "-comments"
DL_RE = re.compile(r"^" + re.escape(DL_SUB) + r"_.+_([0-9a-f]{8})\.(comments|answers)(?: ?\(\d+\))?\.json$")   # 「(1)」は、ブラウザが同じ名前を避けて付ける
DL_BAD = re.compile(r'[\\/:*?"<>|\s]+')       # ページが保存する専用のフォルダ（ダウンロードの中。ダウンロード全体の許可を出させないため）


def downloads_dir() -> Path:
    """OS の既定のダウンロードのフォルダ（Windows は既知フォルダの API。取れなければ ~/Downloads）。
    環境変数 LIVE_DOWNLOADS があればそこ（テストが、使い手のダウンロードに触らないため）"""
    if os.environ.get("LIVE_DOWNLOADS"):
        return Path(os.environ["LIVE_DOWNLOADS"])
    if sys.platform == "win32":
        try:
            import ctypes
            import uuid
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]
            g = uuid.UUID("374DE290-123F-4565-9164-39C4925E467B")       # FOLDERID_Downloads
            guid = GUID(g.fields[0], g.fields[1], g.fields[2], (ctypes.c_ubyte * 8)(*g.bytes[8:]))
            out = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0:
                try:
                    return Path(out.value)
                finally:
                    ctypes.windll.ole32.CoTaskMemFree(out)
        except Exception:   # noqa: BLE001
            pass
    return Path.home() / "Downloads"


def dl_folder(make=True) -> Path:
    """窓口：ライブが立たないときにページとやりとりする専用のフォルダ <ダウンロード>/<スキル名>-comments（AI が先に作っておく）。
    ダウンロード全体ではなくここを選ばせる：ファイルで開いたページは、ブラウザの中で保存の置き場（IndexedDB・許可）を分け合う
    （Chromium・Chrome・Edge で確かめた）ので、全体の許可を残すと、あとで開いた別のローカルの HTML がダウンロードの中を読み書きできうる。
    この PC の中だけ（OneDrive などでは同期されない）。正本は置き場で、ここは窓口"""
    d = downloads_dir() / DL_SUB
    if make:
        d.mkdir(parents=True, exist_ok=True)
    return d


def make_dl_base(name: str, pid: str) -> str:
    """窓口のファイルの決まった名前の頭：<DL_SUB>_<ページの名前（短く・ファイル名に使える字に）>_<ページの印の頭8桁>。
    ページが書くのは <頭>.comments.json、スクリプトが書くのは <頭>.answers.json。notes_html.py がページに入れる（data-dl）"""
    stem = re.sub(r"_(原稿|script)\.html$", "", name)
    stem = re.sub(r"\.html$", "", stem)
    return f"{DL_SUB}_{DL_BAD.sub('_', stem)[:24] or 'page'}_{(pid or '0')[:8]}"


def dl_base(html) -> str:
    """ページに入っている決まった名前の頭（data-dl）。無ければ作る"""
    try:
        m = re.search(r'\bdata-dl="([^"]*)"', Path(html).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        m = None
    return m.group(1) if m and m.group(1) else make_dl_base(Path(html).name, html_page_id(html) or "")


def _wrote(x):
    return x.get("updated") or x.get("created") or ""


def _merge_rs(a, b, dele):
    out = [dict(r) for r in (a or []) if isinstance(r, dict) and r.get("id") not in dele]
    for r in b or []:
        if not isinstance(r, dict) or r.get("id") in dele:
            continue
        j = next((i for i, x in enumerate(out) if x.get("id") == r.get("id")), -1)
        if j >= 0:
            if _wrote(r) > _wrote(out[j]):
                k = dict(r)
                if "n" in out[j]:
                    k["n"] = out[j]["n"]
                else:
                    k.pop("n", None)
                out[j] = k
            continue
        k = dict(r)
        if any(x.get("n") == k.get("n") for x in out):
            k["n"] = max([x.get("n") or 0 for x in out], default=0) + 1
        out.append(k)
    return out


def merge_comments(a, b, dele, top0=0) -> list:
    """コメントを重ねる。ページの mergeC・mergeRs（2つのタブの決まり）と同じ：id の和・同じ id はあとで直した方
    （updated・created）・消した印 dele の id は戻さない。a の番号を残し、b にだけあって番号がぶつかる分は、続きの番号にする。
    top0：番号の下限（論文のページでは、答えの欄の番号）。テストが、ページの関数と同じ答えになることを確かめる"""
    out, by = [], {}
    for c in a or []:
        if not isinstance(c, dict) or c.get("id") in dele:
            continue
        k = {x: v for x, v in c.items() if x != "lost"}
        if isinstance(k.get("replies"), list):
            k["replies"] = _merge_rs(k["replies"], [], dele)
        out.append(k)
        by[k.get("id")] = k
    top = max([c.get("n") or 0 for c in out] + [top0])
    for c in b or []:
        if not isinstance(c, dict) or c.get("id") in dele:
            continue
        k = {x: v for x, v in c.items() if x != "lost"}
        o = by.get(c.get("id"))
        if o is None:
            if any(x.get("n") == k.get("n") for x in out):
                top += 1
                k["n"] = top
            else:
                top = max(top, k.get("n") or 0)
            if isinstance(k.get("replies"), list):
                k["replies"] = _merge_rs(k["replies"], [], dele)
            out.append(k)
            by[k.get("id")] = k
            continue
        rs = _merge_rs(o.get("replies"), k.get("replies"), dele) \
            if isinstance(o.get("replies"), list) or isinstance(k.get("replies"), list) else None
        if _wrote(k) > _wrote(o):
            n, had = o.get("n"), "n" in o
            o.clear()
            o.update(k)
            if had:
                o["n"] = n
        if rs is not None:
            o["replies"] = rs
        else:
            o.pop("replies", None)
    return out


def window_comments(wid: str, ok, dl=None):
    """窓口のコメント：ページが書いたコメントのファイル（専用のフォルダ。Firefox・Safari の「書き出し」はダウンロードの直下に落ちるので、
    直下はこの名前の形のファイルだけ開く）のうち、中身の印が wid で ok(中身) のもの、いちばん新しい (時刻, パス, 中身)。無ければ None。
    ほかのファイルには触らない"""
    if not wid or not ID_RE.fullmatch(wid):
        return None
    dl = Path(dl) if dl else downloads_dir()
    best = None
    for d in (dl / DL_SUB, dl):
        try:
            names = [p for p in d.iterdir() if (m := DL_RE.match(p.name)) and m.group(1) == wid[:8] and m.group(2) == "comments"]
        except OSError:
            continue
        for p in names:
            try:
                t = p.stat().st_mtime
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):       # 書きかけ・別の物：飛ばす（次に見るときに読む）
                continue
            if ok(data) and (best is None or t > best[0]):
                best = (t, p, data)
    return best


def merge_store(work, data, ok, top0=0) -> bool:
    """窓口のコメント data を正本（live.json）に重ねる（merge_comments：2つのタブと同じ決まり。消した印は両方の和）。
    変われば書いて True。live.json があるのに読めなければ Unreadable（書かない）"""
    lp = live_path(work)
    cur = load_json(lp, None)
    cur = cur if ok(cur) else None
    old = (cur or {}).get("comments") or []
    dele0 = {x for x in (cur or {}).get("deleted") or [] if isinstance(x, str)}
    dele = dele0 | {x for x in data.get("deleted") or [] if isinstance(x, str)}
    merged = merge_comments(old, data.get("comments"), dele, top0)
    if cur is not None and merged == old and dele == dele0:
        return False
    out = dict(cur) if cur is not None else {k: v for k, v in data.items() if k not in ("comments", "deleted")}
    out["comments"] = merged
    if dele:
        out["deleted"] = sorted(dele)
    else:
        out.pop("deleted", None)
    write_atomic(lp, json.dumps(out, ensure_ascii=False, indent=1))
    return True


def push_window(base: str, payload: dict, dl=None):
    """正本 → 窓口：答えと正本のコメントの写しを、窓口の <base>.answers.json に書く（スクリプトだけが書くファイル。ページが書くのは
    <base>.comments.json：書く者ごとに分け、消し合わない）。同じなら書かない。書いた・同じなら True、窓口のフォルダが無ければ None"""
    d = (Path(dl) if dl else downloads_dir()) / DL_SUB
    if not d.is_dir():
        return None
    p = d / f"{base}.answers.json"
    text = json.dumps(payload, ensure_ascii=False)
    try:
        if p.read_text(encoding="utf-8") == text:
            return True
    except OSError:
        pass
    write_atomic(p, text)
    return True


WINDOW_MISSING = (f"！窓口のフォルダ（ダウンロードの {DL_SUB}）が無いので、答えをページへ写せませんでした。"
                  "正本（置き場）と HTML には入っています（ページを開き直すと見える）。"
                  "live_server.py --no-live をもう一度走らせると、フォルダを作り直します")


def html_page_id(html):
    """原稿のページに入っている印（body の data-page-id。印の無い前の版のページは None）"""
    try:
        m = re.search(rb'<body [^>]*data-page-id="([0-9a-f]*)"', Path(html).read_bytes())
    except OSError:
        return None
    return (m.group(1).decode() if m else "") or None


def default_port(work, html=None) -> int:
    """ページごとに決まったポート（8900〜9099）：ページの印（ページに入っている印、無ければ置き場の live_id）の頭8桁から。
    ファイルで開いたページも同じ計算（page.js の livePort）で、このページのサーバーの番地を知り、動いていればライブへ移る。
    毎回同じ番地なので、ブラウザに残した表示の設定もそのまま。印が無ければ（前の版のページ）ページの名前から"""
    pid = (html_page_id(html) if html is not None else None) or (page_id(work) if work is not None else None)
    if pid and ID_RE.fullmatch(pid):
        return PORT0 + int(pid[:8], 16) % PORTS
    return PORT0 + zlib.crc32(Path(html).name.encode("utf-8")) % PORTS if html is not None else PORT0


ID_NAME = "live_id"
ID_RE = re.compile(r"[0-9a-f]{16}")


def page_id(work, make=True):
    """ページの印：置き場（コメント/<名前>/）の live_id に置いた乱数
    （はじめて要るときに1回だけ作る。make=False なら、無ければ None）。場所からは作らない（原稿HTMLは公開されうる。
    場所にはユーザー名や所属が入り、場所から作った値は、場所の候補を当てれば確かめられる）。
    notes_html.py がページに入れ（body の data-page-id）、ページがライブのサーバーに送り、サーバーが自分の作業フォルダの印と照らす。
    違うページ（同じ番地で前に動いていた、別の作業フォルダのライブのタブ）からの保存・読み出しは断る。題と名前が同じデッキの
    別の作業フォルダ（試しの回）とも分かれる。ライブのページのブラウザの保存の鍵にも入れる。作業フォルダを丸ごと写すと、印も写る"""
    w = Path(work)
    p = w / ID_NAME
    for _ in range(2):
        try:
            v = p.read_text(encoding="ascii").strip()
            if ID_RE.fullmatch(v):
                return v
        except (OSError, UnicodeDecodeError):
            pass
        if not make or not w.is_dir():
            return None
        try:
            with open(p, "x", encoding="ascii", newline="\n") as f:    # 2つが同時に作っても、先に作ったほうの印になる
                f.write(secrets.token_hex(8) + "\n")
        except FileExistsError:
            continue
        except OSError:
            return None
    try:
        v = p.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return v if ID_RE.fullmatch(v) else None


def page_path(html) -> str:
    """ページの場所を、ファイルをじかに開いたときの location.pathname と同じ形にする（/C:/Users/… ）。
    comments_read.py はこの形の html から、デッキと README の保存先を探す"""
    p = Path(html).resolve().as_posix()
    return p if p.startswith("/") else "/" + p


def deck_of(html) -> str:
    """原稿のページの題（<title> から「 原稿」「 Script」を外したもの。書き出しの deck と同じ）"""
    t = Path(html).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    title = " ".join(htmllib.unescape(m.group(1)).split()) if m else ""   # 2行の題：ブラウザの document.title は改行を空白1つにする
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
