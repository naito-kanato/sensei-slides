"""ライブ用の小さなサーバー：原稿のページを開いたまま、コメントが置き場に保存され、答えがそのままページに出る
（references/answer-deck.md「ライブ：ページを開いたまま答える」）。

    python live_server.py <回の作業フォルダ> --detach                         # 切り離して起動し、番地を出してすぐ戻る（ふだんはこれ。どの道具でも使える）
    python live_server.py <回の作業フォルダ> --stop                           # 動いているライブを止める（--detach で始めたものも、前景のものも）
    python live_server.py <回の作業フォルダ>                                  # 止めるまで前景で動く
    python live_server.py <work> --html "<資料名>_原稿.html"                    # ページの場所を指定（ふだんは作ったデッキの隣から分かる）
    python live_server.py <work> --port 8950                                    # ポートを指定（既定は、ページごとに決まった番号）

<回の作業フォルダ> は _work/<名前>/ でも、その下の 質問回答/ でも、コメントの置き場そのもの（原稿のページと同じフォルダの
コメント/<ページの名前>/。livelib.store_dir）でもよい（置き場に読み替え、前の置き場 質問回答/ にコメントと答えがあれば写す。livelib.qa_work）。
読み手は、始まりに出る番地（http://localhost:ポート/）をブラウザで開く。ファイルをじかに開いたページ（file://）は今までどおり。
--detach の記録は 置き場の live_server.log（サーバーの出力）と live_server.json（ポート・ページ・プロセスの番号）。
この PC の中からだけつながる（127.0.0.1 と ::1 で待ち、ほかのサイトのページからの求めは断る）。

    /                 原稿のページ（notes_html.py で作ったもの。開くたびに、いまのファイルを出す）
    /live/state       答え（answers.json）と、いまの状態。変わるまで最大 20 秒待って返す（ページはこれをくり返し呼ぶ）
    /live/comments    GET：保存してあるコメント ／ POST：ページのコメントを W/comments/live.json に保存（形は「書き出し」と同じ）。
                      POST は ?base=ページが最後に読んだ・書いた版（cv）を添え、いまの版と違えば 409 で断る（ページは読みこんで
                      重ねてから送り直す。別のタブが先に保存した分を、上書きで消さない）
    どの求めも ?page=ページの印（body の data-page-id）を添え、このサーバーの出しているページの印と違えば断る（state は live 0・
    other 1、comments は 421）。同じ番地で前に動いていた、別の作業フォルダのライブのタブが、コメントを混ぜないように
    /live/ans/名前    答えの図（W/ans/名前.png）
    /live/ping.png    ファイルで開いたページ（読むだけ）の問い合わせ：?page= の印がこのサーバーのページの印なら小さな画像、違えば 404。
                      ページは画像を1枚読むだけで、このページのライブが動いているかを知り、動いていればライブの番地へ移る。
                      答えるのは「このページのサーバーか」だけ（コメント・作業の場所は返さない。印は乱数なので、ほかのサイトは当てられない）
    /live/jsfig.js    動かせる図の描画部品（assets/jsfig.js。ファイルのページに入っていないとき、ページが読む）。
                      図のスクリプト（W/ans/名前.js）の中身は、/live/state の答えの jsrc で渡る（変わると、ページがその図だけ読み直す）

答えは answers.json の1つだけ（ライブ用の別の置き場は作らない）。answers_add.py で足すと、ページに出る。
answers_add.py はふだんどおり原稿のページの答えの欄も書き換えるので、ライブを止めたあとも、ファイルを開けば答えが出る。
コメント（まだ答えていない分も）も、保存が HTML_QUIET 秒とだえたら、原稿のページの答えの欄（comments）に入れる（止めるときも）。
ファイルで開いた読むだけのページが、コメントと答えを全部出せるように。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import answers_add  # noqa: E402
import livelib  # noqa: E402

WAIT_MAX = 20.0      # 状態が変わるのを待つ長さ（秒）
TICK = 0.25          # ファイルを見に行く間隔（秒）
# 原稿のページ（HTML）にコメントを入れるのは、コメントの保存がこれだけとだえてから（秒）。書くたびに入れない：ページはスライドの画像を
# 埋めこんだ数 MB のファイルで、OneDrive などの同期は書き換えのたびに丸ごと送り直す。読みながら続けて書くあいだは待ち、ひと区切り
# （1分の静けさ）で1回にまとめる。続けて書き続けても HTML_MAX 秒で1回は入れ、止めるときにも入れる（入れ残さない）
HTML_QUIET = 60.0
HTML_MAX = 600.0
PING_PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c63606060"
                         "60000000050001a5f645400000000049454e44ae426082")   # 1×1 の透明な画像


class Live:
    """作業フォルダのいまの状態。ファイルの時刻と大きさが変わったときだけ読み直す"""

    def __init__(self, work, html, deck=None):
        self.work, self.html = Path(work), Path(html)
        self.deck = deck if deck is not None else livelib.deck_of(self.html)
        self.page = livelib.page_path(self.html)
        self.ans_path = self.work / answers_add.STORE
        self.live_path = livelib.live_path(self.work)
        self.lock = threading.Lock()
        self._json = {}           # パス → (時刻と大きさ, 中身)
        self._html = (None, "")   # (時刻と大きさ, 答えの欄を除いたページの指紋)
        self._snap = (None, None)
        self.wait_t = 0.0         # 待ち受け（live_wait.py）が最後に知らせてきた時刻
        self.bad = set()          # あるのに読めないファイルの名前（サーバーの出力と、ページの「ライブ」の行に出す）
        self.pid = livelib.page_id(self.work)
        self._hp = (None, None)   # 出しているページの時刻と大きさ → そのページに入っている印
        self.win_sig = None       # 窓口（ダウンロードの専用フォルダ）へ最後に写した状態の指紋
        self.page_t = (0.0, 0.0)  # ページにまだ入れていないコメントの保存（最初の時刻, 最後の時刻）。(0, 0) なら無し
        self.page_lock = threading.Lock()

    def attend(self) -> bool:
        """AI がライブに付いているか：待ち受けが動いている、または、答えを書いている最中（控えの時刻が新しい）。
        付いているあいだに届いたコメントには、拾う前でも、ページが「回答中」「順番待ち」と出す"""
        now = time.time()
        if now - self.wait_t < livelib.WAIT_AGE:
            return True
        t = livelib.working_time(self.work)
        return 0 < now - t < livelib.ATTEND_AGE

    def _bad(self, name, bad):
        """読めない・読めるようになったを、変わったときに1回だけ出す"""
        if bad and name not in self.bad:
            self.bad.add(name)
            print(f"！{name} が読めません（壊れた・同期の途中）。空とはみなさず、直るまで前に読めた答えを出し、コメントの保存は断ります", flush=True)
        elif not bad and name in self.bad:
            self.bad.discard(name)
            print(f"{name} が読めるようになりました", flush=True)

    def _load(self, p):
        """JSON を読む（変わっていなければ前のもの）。無ければ空。あるのに読めなければ、前に読めたもの（なければ空）を使い、
        読めないことを self.bad に残す（空とみなして出すと、ページの答えが消えて見える）"""
        k = livelib.stat_key(p)
        old = self._json.get(p)
        if old and old[0] == k:
            return old[1]
        if k is None:
            self._json[p] = (None, {})
            self._bad(p.name, False)
            return {}
        try:
            d = livelib.load_json(p)
        except livelib.Unreadable:
            d = None
        if not isinstance(d, dict):
            self._bad(p.name, True)
            d = old[1] if old else {}
            self._json[p] = (k, d)          # 同じファイルを何度も読み直さない（変わったら、また読む）
            return d
        self._bad(p.name, False)
        self._json[p] = (k, d)
        return d

    def answers(self) -> dict:
        d = self._load(self.ans_path)
        return {a["id"]: a for a in d.get("answers", []) if isinstance(a, dict) and a.get("id")}

    def html_sig(self) -> str:
        """答えの欄を除いたページの指紋。answers_add.py が答えの欄だけを書き換えても変わらず、
        notes_html.py で作り直したときだけ変わる（ページに「新しい版を読みこむ」を出す）"""
        k = livelib.stat_key(self.html)
        if k != self._html[0]:
            try:
                t = self.html.read_text(encoding="utf-8", errors="replace")
                self._html = (k, hashlib.md5(answers_add.BLOCK.sub("", t).encode("utf-8")).hexdigest()[:12])
            except OSError:
                self._html = (k, "")
        return self._html[1]

    def html_pid(self):
        """出しているページに入っている印（body の data-page-id。前の版で作ったページには無いので None）"""
        k = livelib.stat_key(self.html)
        if self._hp[0] != k:
            pid = None
            try:
                pid = livelib.html_page_id(self.html)
            except OSError:
                pass
            self._hp = (k, pid)
        return self._hp[1]

    def mine(self, q) -> bool:
        """求めが、このサーバーのページからか（?page= の印で照らす）。印は、置き場の live_id か、出しているページに入っている
        もの（--html で渡したページなど）。印の無い求め（前の版で作ったページ）は、出しているページにも印が無いときだけ受ける"""
        p = (q.get("page") or [None])[0]
        hp = self.html_pid()
        if p is None:
            return hp is None
        return p in (self.pid, hp)

    def sig(self) -> str:
        """状態の指紋：答え・コメント・ページ・答えの図・控えのどれかが変わると変わる"""
        with self.lock:
            answers = self.answers()
            parts = [livelib.stat_key(self.ans_path), livelib.stat_key(self.live_path), self.html_sig(),
                     livelib.stat_key(livelib.working_path(self.work)), self.attend(), sorted(self.bad)]
            parts += [(a[k], livelib.stat_key(self.work / a[k])) for a in answers.values() for k in ("fig", "js") if a.get(k)]
        return hashlib.md5(repr(parts).encode("utf-8")).hexdigest()[:16]

    def cv(self) -> str:
        k = livelib.stat_key(self.live_path)
        return "%d-%d" % k if k else ""

    def fig_url(self, rel, path):
        """答えの図の番地（?v=時刻。図を描き直すと番地が変わる）と幅・高さ"""
        k = livelib.stat_key(path)
        if not k:
            return None
        return "/live/ans/%s?v=%d" % (Path(rel).name, k[0] // 1000000), livelib.png_size(path)

    def snapshot(self) -> dict:
        sig = self.sig()
        with self.lock:
            if self._snap[0] == sig:
                return self._snap[1]
            rows = answers_add.page_rows(self.work, self.answers(), self.fig_url)
            snap = {"live": 1, "doc": self.deck, "v": sig, "cv": self.cv(), "answers": rows, "html": self.html_sig(),
                    "page": self.page, "attend": self.attend(), "unreadable": sorted(self.bad),
                    "working": livelib.read_working(self.work)}      # AI がいま答えを書いているコメント（ページに「回答中」と出す）
            self._snap = (sig, snap)
            return snap

    def _read_live(self):
        """保存してあるコメント（無ければ None）。あるのに読めなければ Unreadable（lock の中で呼ぶ）"""
        try:
            d = livelib.load_json(self.live_path)
        except livelib.Unreadable:
            self._bad(self.live_path.name, True)
            raise
        self._bad(self.live_path.name, False)
        return d

    def comments(self):
        """保存してあるコメント。あるのに読めなければ Unreadable（None を返すと、ページが自分の分だけを送って上書きする）"""
        with self.lock:
            d = self._read_live()
        return d if livelib.valid_export(d, self.deck) else None

    def save_comments(self, d, base=None) -> str:
        """ページのコメントを保存する。今の live.json があるのに読めなければ Unreadable で、書かない
        （ページはそれを読みこめていないので、上書きすると、ページに無いコメントが消える）。
        base（ページが最後に読んだ・書いた版）が、いまの版と違えば Stale で、書かない（そのあいだに別のタブが保存した。
        ページは 409 を受けて、読みこんで重ねてから送り直す）。base の無い保存（前の版のページ）は、今までどおり書く"""
        d["html"] = self.page      # 書き出したときのページの場所（comments_read.py がデッキと README の保存先を探す）
        with self.lock:
            self._read_live()
            if base is not None and base != self.cv():
                raise Stale(self.cv())
            livelib.write_atomic(self.live_path, json.dumps(d, ensure_ascii=False, indent=1))
            now = time.time()
            self.page_t = (self.page_t[0] or now, now)
            return self.cv()

    def write_page(self) -> bool:
        """置き場のコメントと答えを、原稿のページの答えの欄に入れる（answers_add.page_block。ファイルで開いても全部見えるように）。
        同じなら書かない。置き場のファイルが読めなければ書かずに False（ページのコメントを消さない。あとでやり直す）。書き換えは原子的"""
        with self.page_lock:
            key = livelib.stat_key(self.ans_path)
            try:
                block = answers_add.page_block(self.work, answers_add.load_answers(self.work))
                t = self.html.read_text(encoding="utf-8")
            except (livelib.Unreadable, OSError):
                return False
            m = answers_add.BLOCK.search(t)
            if m and m.group(2) != block:
                answers_add.inject(self.html, block)
            return livelib.stat_key(self.ans_path) == key     # 書くあいだに answers_add.py が答えを足した：もう一度

    def flush_page(self, force=False) -> None:
        """コメントの保存がとだえて HTML_QUIET 秒（か、最初から HTML_MAX 秒）たったら、ページに入れる。force なら今すぐ（止めるとき）"""
        t0, t1 = self.page_t
        now = time.time()
        if not t1 or not (force or now - t1 >= HTML_QUIET or now - t0 >= HTML_MAX):
            return
        self.page_t = (0.0, 0.0)
        if not self.write_page():
            self.page_t = (t0, now)       # 読めなかった・追い越された：あとでもう一度


    def window_tick(self) -> None:
        """窓口（ダウンロードの専用フォルダ。ライブが立たなかった日にページが書いた所）と正本（置き場）を合わせる。
        始めと、page_writer が数秒おきに呼ぶ。窓口のコメント（<頭>.comments.json）を正本へ重ね（2つのタブと同じ決まり。鍵の中で、
        ページの保存と混ぜない）、正本・答えが変わったら、窓口のフォルダがあれば <頭>.answers.json を書き直す（無ければ何もしない：
        ライブだけで使う人の所にフォルダを作らない）"""
        pid = self.html_pid() or self.pid
        try:
            with self.lock:
                got = livelib.window_comments(pid, lambda d: livelib.valid_export(d) and d.get("page_id") == pid)
                if got and livelib.merge_store(self.work, got[2], livelib.valid_export):
                    now = time.time()
                    self.page_t = (self.page_t[0] or now, now)      # HTML の写しも、少し間を置いて書き直す
                    print(f"窓口の {got[1].name} を、正本に重ねた", flush=True)
            sig = self.sig()
            if sig != self.win_sig and livelib.push_window(livelib.dl_base(self.html), answers_add.window_payload(self.work, self.html, pid)):
                self.win_sig = sig
        except (livelib.Unreadable, OSError):       # 読めない・書けない：次の回にもう一度
            pass


class Stale(Exception):
    """ページが送ってきた版（base）が、いまの live.json の版と違う"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "sensei-live"

    def log_message(self, *a):      # 1件ごとの記録は出さない（待つあいだ、何も書かない）
        pass

    def reply(self, code, body=b"", ctype="application/json; charset=utf-8", cache="no-store"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def local(self) -> bool:
        """この PC の、このサーバーあての求めだけを受ける（ほかのサイトのページからの求めは断る）"""
        if (self.headers.get("Host") or "").lower() not in self.server.hosts:
            return False
        o = self.headers.get("Origin")
        return o is None or o.lower() in self.server.origins

    def do_GET(self):
        live = self.server.live
        if not self.local():
            return self.reply(403, {"error": "local only"})
        u = urlparse(self.path)
        q = parse_qs(u.query)
        path = unquote(u.path)
        if path in ("/", "/index.html") or (path.endswith(".html") and "/" not in path[1:]):
            try:
                return self.reply(200, live.html.read_bytes(), "text/html; charset=utf-8")
            except OSError as e:
                return self.reply(404, f"page not readable: {live.html.name} ({e})", "text/plain; charset=utf-8")
        if path == "/live/hello":
            if q.get("wait"):       # 待ち受けからの知らせ（AI が付いている）
                live.wait_t = time.time()
            return self.reply(200, {"live": 1, "doc": live.deck, "work": str(live.work.resolve()), "html": str(live.html.resolve()),
                                    "pid": os.getpid()})
        if path == "/live/state":
            if (q.get("doc") or [live.deck])[0] != live.deck:
                return self.reply(200, {"live": 0, "doc": live.deck})
            if not live.mine(q):        # 題が同じ、別の作業フォルダのページ（写し・試し）
                return self.reply(200, {"live": 0, "doc": live.deck, "other": 1})
            have = (q.get("v") or [""])[0]
            try:
                wait = min(WAIT_MAX, max(0.0, float((q.get("wait") or ["0"])[0])))
            except ValueError:
                wait = 0.0
            end = time.monotonic() + wait
            while have and live.sig() == have and time.monotonic() < end:
                time.sleep(TICK)
            if have and live.sig() == have:
                return self.reply(200, {"live": 1, "doc": live.deck, "v": have, "same": 1})
            return self.reply(200, live.snapshot())
        if path == "/live/comments":
            if not live.mine(q):
                return self.reply(421, {"error": "another work folder's page", "other": 1})
            try:
                return self.reply(200, {"cv": live.cv(), "data": live.comments()})
            except livelib.Unreadable:
                return self.reply(503, {"error": f"{livelib.LIVE_NAME} is not readable"})
        if path == "/live/ping.png":    # ファイルで開いたページの問い合わせ：このページのサーバーか、だけを答える
            p = (q.get("page") or [""])[0]
            if livelib.ID_RE.fullmatch(p) and p in (live.pid, live.html_pid()):
                return self.reply(200, PING_PNG, "image/png")
            return self.reply(404, b"", "text/plain; charset=utf-8")
        if path.startswith("/live/ans/"):
            name = path[len("/live/ans/"):]
            p = live.work / "ans" / name
            if not name or "/" in name or "\\" in name or name.startswith(".") or p.suffix.lower() != ".png" or not p.is_file():
                return self.reply(404, {"error": "not found"})
            # 番地に ?v=時刻 が付くので、同じ番地の中身は変わらない（ブラウザに覚えさせてよい）
            return self.reply(200, p.read_bytes(), "image/png", "public, max-age=31536000, immutable" if q.get("v") else "no-store")
        if path == "/live/jsfig.js":
            return self.reply(200, answers_add.LIB.read_bytes(), "text/javascript; charset=utf-8")
        if path == "/favicon.ico":
            return self.reply(204)
        return self.reply(404, {"error": "not found"})

    do_HEAD = do_GET

    def do_POST(self):
        live = self.server.live
        try:
            n = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            n = 0
        if n <= 0 or n > 50 * 1024 * 1024:
            self.close_connection = True
            return self.reply(413, {"error": "size"})
        raw = self.rfile.read(n)      # 断るときも先に読む（読まずに返すと、送っている側の接続が切れる）
        if not self.local() or self.headers.get("Origin") is None:
            return self.reply(403, {"error": "local only"})
        u = urlparse(self.path)
        if u.path != "/live/comments":
            return self.reply(404, {"error": "not found"})
        q = parse_qs(u.query, keep_blank_values=True)
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.reply(415, {"error": "json only"})
        try:
            d = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.reply(400, {"error": "json"})
        if not livelib.valid_export(d, live.deck):
            return self.reply(400, {"error": f"not the comments of this page ({live.deck})"})
        if not live.mine(q):
            return self.reply(421, {"error": "another work folder's page (not overwritten)", "other": 1})
        try:
            cv = live.save_comments(d, (q.get("base") or [None])[0])
        except Stale as e:
            return self.reply(409, {"error": "another tab saved first (not overwritten)", "cv": e.args[0]})
        except livelib.Unreadable:
            return self.reply(503, {"error": f"{livelib.LIVE_NAME} is not readable (not overwritten)"})
        except OSError as e:
            return self.reply(500, {"error": f"could not save: {e}"})
        return self.reply(200, {"ok": 1, "cv": cv, "n": len(d["comments"])})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False      # Windows では、同じポートに2つ目が黙って付いてしまうので、使い回さない

    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionError, TimeoutError, OSError)):     # ページを閉じた・読み込み直した
            return
        super().handle_error(request, client_address)


class Server6(Server):
    address_family = socket.AF_INET6


def make_servers(live: Live, port: int) -> list:
    """127.0.0.1（と、使えれば ::1）で待つサーバー。port=0 なら空いている番号（テスト用）"""
    srv = Server(("127.0.0.1", port), Handler)
    port = srv.server_address[1]
    servers = [srv]
    try:
        servers.append(Server6(("::1", port), Handler))      # localhost が IPv6 に向くブラウザのため
    except OSError:
        pass
    names = [f"localhost:{port}", f"127.0.0.1:{port}", f"[::1]:{port}"]
    for s in servers:
        s.live = live
        s.hosts = set(names)
        s.origins = {"http://" + n for n in names}
    return servers


def hello(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/live/hello", timeout=1.5) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:   # noqa: BLE001
        return None


def seed_comments(work: Path, deck: str, page: str):
    """はじめてのとき：comments/comments.json（読んだ書き出し）が同じページのものなら、ライブのコメントの出発点にする。
    戻り値は表示する1行（何もしなければ空）"""
    lp = livelib.live_path(work)
    cp = work / answers_add.COMMENTS
    try:
        d = livelib.load_json(cp)
    except livelib.Unreadable as e:     # 出発点にしない（ページのコメントから始まる）。読めないことだけ言う
        return f"！読んだコメントが読めない：{e}。ライブのコメントの出発点にしなかった"
    if not lp.exists():
        if livelib.valid_export(d, deck):
            d["html"] = page
            livelib.write_atomic(lp, json.dumps(d, ensure_ascii=False, indent=1))
            return f"コメントの出発点：{cp.name}（{len(d['comments'])} 件）を {lp.name} に写した"
        return ""
    if livelib.valid_export(d, deck) and cp.stat().st_mtime > lp.stat().st_mtime:
        try:
            lv = livelib.load_json(lp)
        except livelib.Unreadable as e:
            return f"！ライブのコメントが読めない：{e}。直るまで、ページのコメントは保存されない（直したら、ページが送り直す）"
        old = {c.get("id") for c in (lv if isinstance(lv, dict) else {}).get("comments", []) if isinstance(c, dict)}
        more = [c for c in d["comments"] if c.get("id") not in old]
        if more:
            return (f"！{cp.name} に、ライブのページに無いコメントが {len(more)} 件あります。"
                    "要るなら、ライブのページの「一覧」→「読み込み」で、その書き出しを足してもらう")
    return ""


def same_live(h, work, html) -> bool:
    """番地が答えたライブが、この作業フォルダ・このページのものか"""
    return bool(h and h.get("live") and Path(h.get("work", "")) == Path(work).resolve()
                and Path(h.get("html", "")) == Path(html).resolve())


def detach(a, work: Path, html: Path, port: int) -> int:
    """自分を切り離して起動し、番地が答えるまで待って戻る。親（エージェントのコマンド・会話）が終わっても動き続ける"""
    url = f"http://localhost:{port}/"
    log = work / livelib.LOG_NAME
    cmd = [sys.executable, str(Path(__file__).resolve()), str(work.resolve()), "--port", str(port), "--html", str(html.resolve())]
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    kw = dict(stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=env, close_fds=True, cwd=str(work.resolve()))
    with open(log, "wb") as out:
        if os.name == "nt":
            flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            try:        # 道具がコマンドをジョブにまとめて、終わりにまとめて止めるときも残るように
                p = subprocess.Popen(cmd, stdout=out, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **kw)
            except OSError:
                p = subprocess.Popen(cmd, stdout=out, creationflags=flags, **kw)
        else:
            p = subprocess.Popen(cmd, stdout=out, start_new_session=True, **kw)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 30 and p.poll() is None and not same_live(hello(port), work, html):
        time.sleep(0.3)
    text = ""
    for _ in range(25):         # 始まりの出力（番地・コメントの数）が書かれるのを少し待つ
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        if "ライブを始めました" in text or p.poll() is not None:
            break
        time.sleep(0.2)
    if p.poll() is not None or not same_live(hello(port), work, html):
        print(text.strip())
        print(f"✘ ライブを始められませんでした（記録：{log}）。`--no-live` でファイルで書ける形にする（references/answer-deck.md「ライブにできないとき」）")
        if p.poll() is None:
            p.kill()
        return 1
    print(text.strip())
    print(f"  切り離して動いています（プロセス {p.pid}・記録 {log.name}）。止める：python \"{Path(__file__).resolve()}\" \"{a.work}\" --stop")
    return 0


def no_live(work: Path, html: Path) -> int:
    """ライブが立たないとき：原稿のページを「ファイルで開いても書ける形」にする。サーバーは立てない。
    窓口＝ダウンロードの中の専用のフォルダ（livelib.dl_folder。ここで作る）。ページはそこへコメントを決まった名前で保存し（Chrome・Edge は
    最初の保存でフォルダを選ばせて、以後は自動で上書き。Firefox・Safari は「書き出し」）、スクリプトが書く答えのファイルを数秒おきに読む。
    正本は置き場（W）の comments/live.json。live_wait.py が、中身の印がこのページのものだけを正本へ重ねる"""
    if "data-mode=" not in html.read_text(encoding="utf-8", errors="replace"):
        sys.exit(f"✘ {html.name} は、ファイルで書ける形に対応する前の notes_html.py で作ったページ。notes_html.py で作り直してから、もう一度")
    pid = livelib.html_page_id(html) or livelib.page_id(work)
    changed = livelib.set_page_mode(html, livelib.FILE_MODE)
    print(("原稿のページを、ファイルで開いても書ける形にした" if changed else "原稿のページは、もうファイルで書ける形") + f"：{html}")
    base = livelib.dl_base(html)
    print(f"  窓口（いま作った専用のフォルダ。この PC の中だけ）：{livelib.dl_folder()}")
    print(f"    ページが書く：{base}.comments.json（最初にコメントを保存したとき、ページが案内を出してこのフォルダを選ばせる。"
          "Firefox・Safari は「書き出し」でダウンロードの直下へ）")
    print(f"    スクリプトが書く：{base}.answers.json（答えと正本のコメントの写し。ページが数秒おきに読む）")
    for m in answers_add.sync_window(work, html):
        print("  " + m)
    print(f"  待つ：python \"{Path(__file__).with_name('live_wait.py')}\" \"{work.as_posix()}\""
          "（窓口のコメントを正本へ重ねて、まだ答えていないコメントを出す。答えは answers_add.py で入れると、開いたページに出る）")
    return 0


def flush_on_stop(work: Path, html) -> None:
    """止めたあと、置き場のコメントと答えを原稿のページに入れる（サーバーは止めるときにも入れるが、Windows では止め方が
    プロセスをじかに終わらせるので、サーバーの後始末が走らない。ここで同じ関数を使って入れる）"""
    if html is None or not Path(html).exists():
        return
    try:
        Live(work, html).write_page()
    except Exception as e:      # 入れられなくても、止めるのは済んでいる。次にライブを始めたとき・answers_add.py で入る
        print(f"！原稿のページにコメントを入れられなかった：{e}（次にライブを始めたときに入る）")


def stop(a, work: Path, html) -> int:
    """動いているライブを止める。番地に聞いて、この作業フォルダのサーバーだと確かめてから止める"""
    ports = [a.port] if a.port else []
    info = livelib.server_info(work)
    if info.get("port"):
        ports.append(int(info["port"]))
    if html is not None:
        ports.append(livelib.default_port(work, html))
    for port in dict.fromkeys(ports):
        h = hello(port)
        if not (h and h.get("live") and Path(h.get("work", "")) == work.resolve()):
            continue
        pid = int(h.get("pid") or 0)
        if not pid:
            print(f"ポート {port} のライブは、止め方を知らない古い版です。走らせている端末で止める")
            return 1
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError as e:
            print(f"止められませんでした（プロセス {pid}：{e}）")
            return 1
        t0 = time.monotonic()
        while time.monotonic() - t0 < 10 and hello(port):
            time.sleep(0.2)
        try:
            (work / livelib.SERVER_NAME).unlink()
        except OSError:
            pass
        print(f"ライブを止めました（http://localhost:{port}/・プロセス {pid}）")
        flush_on_stop(work, html)
        return 0
    print("この作業フォルダのライブは動いていません")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="ライブ用のサーバー（原稿のページを開いたまま、コメントの保存と答えの表示）")
    ap.add_argument("work", help="<回の作業フォルダ>（か、その下の 質問回答・コメントの置き場）")
    ap.add_argument("--html", help="原稿のページ（省略時は answers.json・読んだコメントの書き出し・作ったデッキの隣から）")
    ap.add_argument("--port", type=int, help="ポート（既定は、ページごとに決まった番号）")
    ap.add_argument("--detach", action="store_true", help="切り離して起動し、番地を出してすぐ戻る")
    ap.add_argument("--stop", action="store_true", help="動いているライブを止める")
    ap.add_argument("--no-live", action="store_true",
                    help="ライブが立たないとき：サーバーは立てず、原稿のページを「ファイルで開いても書ける形」にする（ライブを始めると元に戻る）")
    a = ap.parse_args(argv)
    work = livelib.qa_work(a.work)
    html = answers_add.html_of(work, None, a.html)
    if (html is None or not html.exists()) and not a.html:
        html = livelib.find_page(work)
    if a.stop:
        return stop(a, work, html)
    if html is None or not html.exists():
        sys.exit("✘ 原稿のページが見つからない。--html \"<資料名>_原稿.html\" で指定する")
    text = html.read_text(encoding="utf-8", errors="replace")
    if "/live/state" not in text:
        sys.exit(f"✘ {html.name} は、ライブに対応する前の notes_html.py で作ったページ。notes_html.py で作り直してから、もう一度")
    work.mkdir(parents=True, exist_ok=True)
    if a.no_live:
        return no_live(work, html)
    if livelib.page_mode(html) == livelib.FILE_MODE and livelib.set_page_mode(html, ""):
        print(f"原稿のページを、ふつうの形（ライブで書き、ファイルで開くと読むだけ）に戻した：{html.name}")
    port = a.port or livelib.default_port(work, html)
    url = f"http://localhost:{port}/"
    h = hello(port)
    if h and h.get("live"):
        if same_live(h, work, html):
            print(f"すでに動いています：{url}")
            print(f"  原稿のページ：{html}")
            return 0
        sys.exit(f"✘ ポート {port} は、別のライブ（{h.get('doc')}）が使っています。--port で別の番号を指定する")
    if a.detach:
        return detach(a, work, html, port)
    live = Live(work, html)
    note = seed_comments(work, live.deck, live.page)
    try:
        servers = make_servers(live, port)
    except OSError as e:
        sys.exit(f"✘ ポート {port} が使えません（{e}）。--port で別の番号を指定する")
    for s in servers[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    halt = threading.Event()
    now = time.time()
    live.page_t = (now - HTML_MAX, now - HTML_QUIET)     # 始めに1回、置き場とページを合わせる（同じなら書かない）

    live.window_tick()      # 始めに1回、窓口のコメントを正本へ重ねる

    def page_writer():
        while not halt.wait(2.0):
            live.window_tick()
            live.flush_page()
    threading.Thread(target=page_writer, daemon=True).start()
    info = work / livelib.SERVER_NAME
    livelib.write_atomic(info, json.dumps({"port": port, "html": str(html.resolve()), "pid": os.getpid()}, ensure_ascii=False))
    try:
        cs = (live.comments() or {}).get("comments") or []
        left = answers_add.todo_labels(cs, answers_add.load_answers(work))   # 追加のコメント（#3-1）も数える
    except livelib.Unreadable as e:     # 止めない（前に読めた分を出し、ページの保存は断る）。数えられないことを言う
        cs, left = None, []
        note = (note + "\n  " if note else "") + f"！読めないファイル：{e}（空とはみなさない。同期の途中なら終わるのを待ち、壊れていれば前の版に戻す）"
    print(f"ライブを始めました：{url}")
    print(f"  原稿のページ：{html}")
    print(f"  コメントの置き場：{work.resolve()}")
    if note:
        print("  " + note)
    if cs is not None:
        print(f"  コメント {len(cs)} 件・まだ答えていないもの {len(left)} 件" + (f"（{'・'.join(left[:12])}）" if left else ""))
    wait = f'python "{Path(__file__).with_name("live_wait.py")}" "{work.as_posix()}"'
    print(f"  待つ：{wait}（終わりの知らせが来る道具は、バックグラウンドで）")
    print(f"        {wait} --timeout 480（知らせが来ない道具。「まだ来ていません」と出たら、同じ命令をもう一度）")
    sys.stdout.flush()

    def on_term(*_):      # --stop（SIGTERM）で止められたとき
        raise KeyboardInterrupt
    try:
        signal.signal(signal.SIGTERM, on_term)
    except (ValueError, OSError):
        pass
    try:
        servers[0].serve_forever()
    except KeyboardInterrupt:
        print("止めました")
    finally:
        halt.set()
        live.flush_page(force=True)      # 入れ残さない
        for s in servers:
            s.server_close()
        try:
            info.unlink()
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
