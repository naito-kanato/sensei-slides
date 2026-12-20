"""ライブ：まだ答えていないコメントが来るまで待ち、来たら中身を出して終わる（references/answer-deck.md「ライブ」）。

    python live_wait.py <回の作業フォルダ>                         # 来るまで待つ（待つあいだは何も出さない）
    python live_wait.py <work> --timeout 480                        # 480 秒待って来なければ「まだ来ていません」と出して、ふつうに終わる（0）
    python live_wait.py <work> --port 8950                          # live_server.py で --port を指定したとき
    python live_wait.py <work> --off                                # ライブを終えるとき（AI が付いている印を消す。待たない）

<回の作業フォルダ> は _work/<名前>/ でも、その下の 質問回答/ でも、コメントの置き場（コメント/<ページの名前>/）でもよい
（W＝置き場。livelib.qa_work）。回し方は道具で2通り（references/agents.md「ライブの2通り」）：
    終わりの知らせが来る道具：バックグラウンドで走らせ、知らせが来るまで何もしない
    知らせが来ない道具：--timeout を付けて前景で走らせる。「まだ来ていません」と出たら、同じ命令をもう一度
        （1回の待ちは、道具のコマンドの時間制限より短くする）
読むのは W/comments/live.json。来たら comments_read.py で読み（W/comments/comments.json に写り、答え済みは省く）、
出力は comments_read.py と同じ。答えを入れたら、もう一度これを走らせて次を待つ（answers_add.py --wait <秒> なら、入れると待つが1回の呼び出しで済む）。
コメントへのコメント（追加のコメント #3-1）も、まだ答えていなければ1件として拾う（答えのキーは "#3-1"）。
始めに、このページの「書き出し」（ダウンロードフォルダ・ページの隣・README の保存先の *_コメント.json）に、
まだ答えていないコメントがあれば、そちらを先に出す（前の形のページや Firefox・Safari で書き出した分。--no-export で見ない）。

終わりの番号：0＝コメントが来た（または --timeout で時間切れ。「まだ来ていません」と出る）　2＝ライブのサーバーが動いていない
              3＝live.json か answers.json があるのに読めない（BAD_WAIT 秒読み直しても。空とみなして待ち続けない）
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import answers_add  # noqa: E402
import livelib  # noqa: E402

BAD_WAIT = 10.0      # 読めないファイルを読み直す長さ（秒）。同期や書きこみの途中なら、このあいだに読めるようになる


def alive(port: int, work: Path) -> bool:
    """サーバーが動いているか。同時に「待ち受けが動いている」と知らせる（ページが、届いたコメントにすぐ「回答中」と出せる）"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/live/hello?wait=1", timeout=2) as r:
            return Path(json.loads(r.read().decode("utf-8")).get("work", "")) == work.resolve()
    except Exception:   # noqa: BLE001
        return False


def todo(work: Path) -> list:
    """live.json のコメントのうち、次に答えるもの（答えが無い・答えたあとで文を直した。answers_add.pick の順：
    読む人のコメントがあれば全部、なければ AI の問いを1件）。追加のコメント（#3-1）も1件に数える。[(番号, コメント, 追加のコメント か None)]。
    live.json か answers.json があるのに読めなければ livelib.Unreadable（空とみなすと、来ているコメントを見逃して待ち続ける）"""
    d = livelib.load_json(livelib.live_path(work))
    if not livelib.valid_export(d):
        return []
    return answers_add.pick(answers_add.todo_entries(d["comments"], answers_add.load_answers(work)))


def read_comments(argv: list) -> int:
    """comments_read.py をこのプロセスの中で走らせる（別の python を立ち上げると、読みこみ直しに1秒ほどかかる）。終わりの番号を返す"""
    import comments_read
    sys.stdout.flush()
    try:
        comments_read.main(argv)
    except SystemExit as e:      # comments_read が止まった（sys.exit）：別のプロセスで走らせたときと同じ番号・知らせに
        if e.code is None or isinstance(e.code, int):
            return e.code or 0
        print(e.code, file=sys.stderr)
        return 1
    finally:
        sys.stdout.flush()
    return 0


def entry_id(e) -> str:
    """回答中の控えに書く id（追加のコメントなら、その id）"""
    return ((e[2] or e[1]).get("id") or "") if e else ""


def export_dirs(html) -> list:
    """「書き出し」が置かれる所：ダウンロードフォルダ・ページの隣・README の「書き出しの保存先」"""
    import comments_read
    dirs = [Path(comments_read.DL)]
    if html is not None:
        dirs.append(Path(html).parent)
        try:
            s = livelib.save_setting(Path(html))
            if s and s[1]:
                dirs.append(Path(s[1]))
        except Exception:   # noqa: BLE001
            pass
    return list(dict.fromkeys(d.resolve() for d in dirs if d.is_dir()))


def pending_export(work: Path, html):
    """このページの書き出しのうち、まだ答えていないコメント（ライブのページに無いもの）を持つ、いちばん新しいもの。無ければ None。
    ファイルをじかに開いたページで書いて「書き出し」した分を、ライブで待つ前に拾う"""
    if html is None or not Path(html).exists():
        return None
    deck = livelib.deck_of(html)
    try:
        answers = answers_add.load_answers(work)
        lv = livelib.load_json(livelib.live_path(work), {})
    except livelib.Unreadable:      # 書き出しは見ない。待つところ（todo）で、読めないと言って止まる
        return None
    lv = lv if isinstance(lv, dict) else {}
    in_live = {((r or c).get("id"), (r or c).get("comment"))
               for _, c, r in answers_add.entries([c for c in (lv.get("comments") or []) if isinstance(c, dict)])}
    hits = []
    for d in export_dirs(html):
        for f in {*d.glob("*_コメント*.json"), *d.glob("*_comments*.json")}:
            if f.name == livelib.LIVE_NAME:
                continue
            try:
                x = livelib.load_json(f)
            except livelib.Unreadable as e:     # 飛ばすが、黙らない（それがいちばん新しい書き出しかもしれない）
                print(f"！書き出しが読めない（飛ばした）：{e}")
                continue
            if not livelib.valid_export(x, deck):
                continue
            left = [e for e in answers_add.todo_entries(x["comments"], answers)
                    if ((e[2] or e[1]).get("id"), (e[2] or e[1]).get("comment")) not in in_live]
            if left:
                hits.append(f)
    return max(hits, key=lambda f: f.stat().st_mtime) if hits else None


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="ライブ：まだ答えていないコメントが来るまで待つ")
    ap.add_argument("work", help="<回の作業フォルダ>（か、その下の 質問回答・コメントの置き場）")
    ap.add_argument("--timeout", type=float, default=0, help="待つ長さ（秒）。0 は、来るまで")
    ap.add_argument("--port", type=int)
    ap.add_argument("--no-server", action="store_true", help="サーバーが動いているかを確かめない")
    ap.add_argument("--off", action="store_true", help="ライブを終える：AI が付いている印を消して終わる（待たない）")
    ap.add_argument("--no-export", action="store_true", help="始めに「書き出し」のコメントを探さない")
    a = ap.parse_args(argv)
    work = livelib.qa_work(a.work)
    if a.off:
        livelib.clear_working(work)
        print("ライブの印を消しました（このあとのコメントは「未回答」と出る）")
        return 0
    server = f'python "{HERE / "live_server.py"}" "{a.work}" --detach'
    info = livelib.server_info(work)
    html = Path(info["html"]) if info.get("html") else (answers_add.html_of(work) or livelib.find_page(work))
    port = a.port or info.get("port")
    # ファイルで書ける形（ライブが立たないとき）：サーバーは無い。窓口（ダウンロードの専用フォルダ）のコメントを正本へ重ねて待つ
    fmode = html is not None and livelib.page_mode(html) == livelib.FILE_MODE
    if fmode:
        a.no_server = True
        livelib.dl_folder()     # ページが選ぶ専用のフォルダ（--no-live で作ったはず。消されていても作り直す）
    if not a.no_server and not port:
        port = livelib.default_port(work, html) if html else 0
    if not a.no_server and not alive(port, work):
        print(f"ライブのサーバーが動いていません。先に始める：{server}")
        return 2

    exp = None if a.no_export else pending_export(work, html)
    if exp is not None:      # ファイルのページで書いて「書き出し」したコメントを、先に拾う
        print(f"書き出しのコメントを先に拾う：{exp}\n")
        sys.stdout.flush()
        r = read_comments([str(exp), "--out", str(work / "comments")])
        try:
            d = answers_add.load_comments(work)
            livelib.write_working(work, [i for i in map(entry_id, answers_add.todo_entries(d.get("comments", []), answers_add.load_answers(work))) if i])
        except (OSError, livelib.Unreadable):     # 読めないことは comments_read.py が言って、終わりの番号を返す
            pass
        print(f"\n答え方：{work.as_posix()}/answers_add.json に下書き → answers_add.py（原稿のページの答えの欄に入る）。"
              "答えを入れると、ライブのページにも答えとの組で出る（ファイルのページは開き直すと出る）")
        print("入れたら、もう一度 live_wait.py を走らせて、ライブのページのコメントを待つ")
        return r

    lp, ap_ = livelib.live_path(work), work / answers_add.STORE
    t0 = checked = time.monotonic()
    seen, left, bad_since = None, [], None
    pulled, told = 0.0, set()
    win = html is not None and (fmode or not (port and alive(port, work)))
    while True:
        # サーバーが動いていないとき（ファイルで書ける形・--no-server）は、ここで窓口と正本を合わせる（動いていれば、サーバーがする）
        if win and time.monotonic() - pulled > 2:
            pulled = time.monotonic()
            try:
                for m in answers_add.sync_window(work, html):
                    if m not in told:
                        print(m)
                        sys.stdout.flush()
                    if m == livelib.WINDOW_MISSING:
                        told.add(m)
            except livelib.Unreadable:      # 正本が読めない：下の todo が言って止まる
                pass
        key = (livelib.stat_key(lp), livelib.stat_key(ap_))
        if key != seen:
            try:
                left = todo(work)
            except livelib.Unreadable as e:
                bad_since = bad_since or time.monotonic()
                if time.monotonic() - bad_since > BAD_WAIT:
                    print(f"読めないファイルがあります：{e}\n"
                          "直してから（同期の途中なら終わってから。壊れていれば前の版に戻してから）、もう一度走らせる")
                    return 3
                time.sleep(0.5)
                continue
            seen, bad_since = key, None
            if left:
                break
        if a.timeout and time.monotonic() - t0 > a.timeout:
            print(f"まだ来ていません（{a.timeout:g} 秒のあいだ、新しいコメントはなし）。続けて待つなら、同じ命令をもう一度走らせる")
            return 0
        if not a.no_server and time.monotonic() - checked > 10:
            checked = time.monotonic()
            if not alive(port, work):
                print(f"ライブのサーバーが止まりました。もう一度始める：{server}")
                return 2
        time.sleep(0.5)

    time.sleep(0.3)      # 続けて保存された分も入るよう、少しだけ待つ
    try:
        left = todo(work) or left
    except livelib.Unreadable:
        pass
    try:                 # ページに「回答中」と出す（拾ったコメントの控え。答えが付くと、ページの側で消える）
        livelib.write_working(work, [i for i in map(entry_id, left) if i])
    except OSError:
        pass
    print(f"ライブ：まだ答えていないコメント {len(left)} 件（{'・'.join(k for k, _, _ in left)}）\n")
    sys.stdout.flush()
    r = read_comments([str(lp), "--out", str(work / "comments"), "--no-move"])
    print(f"\n答え方：{work.as_posix()}/answers_add.json に下書き → answers_add.py --wait <秒>（すぐページに出て、そのまま次を待つ）。"
          "図をあとから付けるなら answers_add.py --fig 番号 ans/名前.png --alt …")
    return r


if __name__ == "__main__":
    sys.exit(main())
