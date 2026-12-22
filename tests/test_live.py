"""ライブ（原稿のページを開いたまま、コメントが作業フォルダに保存され、答えがそのままページに出る。references/answer-deck.md「ライブ」）。

サーバー（live_server.py）は、この PC の中（127.0.0.1）の空いている番号で立てて確かめる。外へはつながない。
- コメントの保存（形は「書き出し」と同じ・ページの場所が入る）と、ほかのサイト・ほかのページからの求めを断ること
- answers_add.py で答えを入れると、待っているページへの返事（/live/state）が変わり、図は番地で出ること
- 答えの欄だけの書き換えでは「新しい版」と言わず、ページを作り直したときだけ言うこと
- live_wait.py が未回答のコメントを拾って終わり、控え（回答中）を書くこと
- ファイルをじかに開いたページ（file://）では、ライブの部分が動かない作りであること
- コメント・答えのファイルが「無い」と「あるのに読めない（壊れた・同期の途中）」を分けること：読めないときは空とみなさず、
  書きこむ処理は書かずに ✘、サーバーは前に読めた答えを出して 503、検査は ✘、待ち受けは終わりの番号 3
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

import answers_add as aa
import live_server as ls
import live_wait as lw
import livelib
import notes_html as nh
from paths import SKILL

ITEMS = [("第1回 題", "", "", "表紙の原稿。"), ("T", "液面", "細い管ほど高い", "一文目です。\n二文目です。"),
         ("T", "確認問題", "", "")]
DECK = "第1回 題"


def comment(n, slide=2, text="なぜ？", **kw):
    c = {"id": f"c{n}", "n": n, "slide": slide, "kind": "text", "comment": text, "created": "2026-12-07T10:00:00.000Z",
         "quote": "一文目", "start": 0, "end": 3, "prefix": "", "suffix": "です。"}
    c.update(kw)
    return c


def export(html, comments, deck=DECK):
    return {"format": "zemi-comments", "version": 1, "deck": deck, "html": "/" + html.as_posix(),
            "exported": "2026-12-07T10:01:00.000Z", "comments": comments}


def setup(tmp_path, comments=None):
    course = tmp_path / "X講座"
    course.mkdir()
    html = course / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], [[], [], [("1-1", "問いの文")]]), encoding="utf-8")
    w = tmp_path / "_work" / "X講座_01" / "質問回答"
    (w / "comments").mkdir(parents=True)
    if comments is not None:
        (w / "comments" / "comments.json").write_text(json.dumps(export(html, comments), ensure_ascii=False), encoding="utf-8")
    return w, html


@pytest.fixture
def live(tmp_path):
    w, html = setup(tmp_path, [comment(1)])
    lv = ls.Live(w, html)
    ls.seed_comments(w, lv.deck, lv.page)
    servers = ls.make_servers(lv, 0)
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    yield w, html, servers[0].server_address[1], lv
    for s in servers:
        s.shutdown()
        s.server_close()


def call(port, path, data=None, headers=None):
    """(番号, 中身)。data を渡すと POST"""
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            return r.status, (json.loads(body) if "json" in r.headers.get("Content-Type", "") else body)
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def post(port, d, origin=True):
    h = {"Content-Type": "application/json"}
    if origin:
        h["Origin"] = f"http://127.0.0.1:{port}"
    return call(port, "/live/comments", json.dumps(d, ensure_ascii=False).encode("utf-8"), h)


def test_server_serves_the_page_and_saves_comments(live):
    w, html, port, lv = live
    code, body = call(port, "/")
    assert code == 200 and b"/live/state" in body
    # はじめは、読んだコメント（comments.json）が出発点に写っている。ページの場所はファイルを開いたときの形
    code, d = call(port, "/live/comments")
    assert [c["n"] for c in d["data"]["comments"]] == [1] and d["data"]["html"] == livelib.page_path(html)
    # ページが送ったコメント（形は書き出しと同じ）を live.json に保存。html はサーバーがページの場所に直す
    sent = export(html, [comment(1), comment(2, text="二つ目")])
    sent["html"] = "/01_題_原稿.html"
    code, r = post(port, sent)
    assert code == 200 and r["n"] == 2
    saved = json.loads(livelib.live_path(w).read_text(encoding="utf-8"))
    assert [c["n"] for c in saved["comments"]] == [1, 2] and saved["html"] == livelib.page_path(html)
    assert saved["format"] == "zemi-comments" and saved["deck"] == DECK
    # ほかのデッキのコメント・Origin の無い POST・ほかのサイトからの求めは断る
    assert post(port, export(html, [comment(3)], deck="別のデッキ"))[0] == 400
    assert post(port, sent, origin=False)[0] == 403
    assert call(port, "/live/comments", json.dumps(sent).encode(), {"Content-Type": "application/json", "Origin": "http://example.com"})[0] == 403
    assert call(port, "/", headers={"Host": "example.com"})[0] == 403
    assert call(port, "/live/ans/..%2Fanswers.json")[0] == 404


def test_answers_reach_the_waiting_page(live):
    w, html, port, lv = live
    _, s0 = call(port, "/live/state?doc=" + urllib.request.quote(DECK))
    assert s0["live"] == 1 and s0["answers"] == [] and s0["page"] == livelib.page_path(html)
    got = {}

    def wait():
        got["s"] = call(port, "/live/state?doc=" + urllib.request.quote(DECK) + "&v=" + s0["v"] + "&wait=15")[1]

    th = threading.Thread(target=wait)
    th.start()
    time.sleep(0.5)
    (w / "ans").mkdir()
    Image.new("RGB", (400, 200), "white").save(w / "ans" / "f.png")
    (w / aa.DRAFT).write_text(json.dumps({"#1": {"text": "そう。細い管ほど高い。", "fig": "ans/f.png", "alt": "左右の管"}},
                                         ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    th.join(20)
    s = got["s"]
    assert not s.get("same") and s["v"] != s0["v"]
    a = s["answers"][0]
    assert a["id"] == "c1" and a["text"].startswith("そう") and a["comment"] == "なぜ？"
    assert re.match(r"^/live/ans/f\.png\?v=\d+$", a["img"]) and (a["w"], a["h"]) == (400, 200)   # 図は番地で（data URL にしない）
    code, png = call(port, a["img"])
    assert code == 200 and png[:8] == b"\x89PNG\r\n\x1a\n"
    # ふだんの流れと同じく、ファイルのページの答えの欄にも入っている（ライブを止めても答えが残る）
    assert "c1" in aa.page_ids(html)
    # 答えの欄だけの書き換えでは、ページの指紋は変わらない（「新しい版」と言わない）。作り直すと変わる
    assert s["html"] == s0["html"]
    html.write_text(nh.build_html(DECK, [ITEMS[0], ("T", "液面", "", "直した原稿です。"), ITEMS[2]], ["", "", ""]), encoding="utf-8")
    assert call(port, "/live/state")[1]["html"] != s0["html"]


def test_waiting_tells_the_page_that_the_ai_attends(live):
    w, html, port, lv = live
    assert call(port, "/live/state")[1]["attend"] is False
    assert lw.alive(port, w)                              # 待ち受けの知らせ
    assert call(port, "/live/state")[1]["attend"] is True
    assert not lw.alive(port, w.parent)                   # 別の作業フォルダのサーバーは、動いていないのと同じ


def test_live_wait_picks_unanswered_comments(tmp_path, capfd):
    w, html = setup(tmp_path, [comment(1)])
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1), comment(2, text="二つ目の問い")]), ensure_ascii=False))
    (w / aa.DRAFT).write_text(json.dumps({"#1": "答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    capfd.readouterr()
    assert lw.main([str(w), "--no-server", "--timeout", "10"]) == 0
    out = capfd.readouterr().out
    assert "まだ答えていないコメント 1 件（#2）" in out and "二つ目の問い" in out and "答え済みの 1 件は省いた" in out
    assert livelib.read_working(w) == ["c2"]                                    # ページに「回答中」と出す控え
    copied = json.loads((w / "comments" / "comments.json").read_text(encoding="utf-8"))
    assert [c["n"] for c in copied["comments"]] == [1, 2]                         # answers_add.py が #2 を引けるように写す
    # 答えを入れたら、控えの時刻が新しくなる（AI がまだ付いている）。全部答えたら、待っても何も来ない
    t0 = livelib.working_time(w)
    time.sleep(0.05)
    (w / aa.DRAFT).write_text(json.dumps({"#2": "二つ目の答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    assert livelib.working_time(w) > t0
    assert lw.main([str(w), "--no-server", "--timeout", "1"]) == 0          # 時間切れは失敗ではない（知らせの来ない道具が同じ命令をくり返す）
    out = capfd.readouterr().out
    assert out.splitlines()[-1].startswith("まだ来ていません") and "新しいコメントはなし" in out and "同じ命令をもう一度" in out
    # 終わるとき：印を消す
    assert lw.main([str(w), "--off"]) == 0
    assert livelib.read_working(w) == [] and livelib.working_time(w) == 0


def test_live_wait_stops_when_no_server(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1)])
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert lw.main([str(w), "--port", str(port)]) == 2
    assert "サーバーが動いていません" in capsys.readouterr().out


def test_answers_add_counts_comments_that_came_after_reading(tmp_path, capsys):
    """ライブ中は、読んだあとに届いたコメント（live.json の方が新しい）も「まだ答えていない」に数える"""
    w, html = setup(tmp_path, [comment(1)])
    time.sleep(0.05)
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1), comment(2)]), ensure_ascii=False))
    (w / aa.DRAFT).write_text(json.dumps({"#1": "答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    assert "まだ答えていないコメント：#2" in capsys.readouterr().out


def test_figure_can_follow_the_text(tmp_path, capsys):
    """文を先に返し、図はあとから --fig で同じ答えに付ける（前の文はそのまま。答えの時刻が変わり、ページでは未読に戻る）"""
    w, html = setup(tmp_path, [comment(1)])
    (w / aa.DRAFT).write_text(json.dumps({"#1": "先に文だけ。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    at0 = aa.load_answers(w)["c1"]["at"]
    assert aa.main([str(w), "--fig", "#1", "g"]) == 1
    out = capsys.readouterr().out
    assert "図のファイルが無い：ans/g.png" in out and "alt" in out
    (w / "ans").mkdir()
    Image.new("RGB", (300, 100), "white").save(w / "ans" / "g.png")
    (w / aa.DRAFT).write_text(json.dumps({"#9": "触らない下書き"}, ensure_ascii=False), encoding="utf-8")
    time.sleep(1.1)
    assert aa.main([str(w), "--fig", "#1", "g", "--alt", "左右の管"]) == 0
    a = aa.load_answers(w)["c1"]
    assert a["text"] == "先に文だけ。" and a["fig"] == "ans/g.png" and a["alt"] == "左右の管" and a["at"] != at0
    assert json.loads((w / aa.DRAFT).read_text(encoding="utf-8")) == {"#9": "触らない下書き"}    # --fig は下書きに触らない
    assert aa.read_page_answers(html)["c1"]["img"].startswith("data:image/png")


def test_server_refuses_pages_from_before_live(tmp_path):
    w, html = setup(tmp_path, [comment(1)])
    old = tmp_path / "古い_原稿.html"
    old.write_text('<html><head><title>x 原稿</title></head><body><script id="cm-answers" type="application/json">{"answers":[]}</script></body></html>',
                   encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        ls.main([str(w), "--html", str(old)])
    assert "notes_html.py で作り直して" in str(e.value)
    assert livelib.deck_of(html) == DECK and 8900 <= livelib.default_port(html) < 9100


def test_page_live_code_does_nothing_on_file_pages():
    """ライブの部分は http://localhost… のときだけ動く。ファイルをじかに開いたページ（file://）では、コメントを送らず、読みに行かない
    （問い合わせるのは、このページのサーバーが動いているかの画像1枚だけ：test_file_page_is_read_only_and_moves_to_live）"""
    page = nh.build_html(DECK, ITEMS, ["", "", ""])
    js = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]
    assert re.search(r"async function liveStart\(\)\{if\(!LIVE_OK\)return;", js)
    assert re.search(r"function livePush\(\)\{if\(!LIVE\.on\)return;", js)
    assert re.search(r"async function liveSend\(\)\{if\(!LIVE\.on", js)
    assert "LIVE={on:false" in js and js.rstrip().endswith("liveStart();")
    assert 'id="live-dot" hidden' in page and 'id="live-st" class="live-st" role="status" hidden' in page
    if not shutil.which("node"):
        pytest.skip("node が無い")
    line = re.search(r"const LIVE_OK=[^;]+;", js).group(0)
    cases = {"file:|": False, "http:|localhost": True, "http:|127.0.0.1": True, "http:|[::1]": True,
             "http:|example.com": False, "https:|localhost.example.com": False}
    for case, want in cases.items():
        proto, host = case.split("|")
        code = f"const location={{protocol:{json.dumps(proto)},hostname:{json.dumps(host)}}};{line}console.log(LIVE_OK)"
        r = subprocess.run(["node", "-e", code], capture_output=True, text=True)
        assert r.stdout.strip() == str(want).lower(), (case, r.stderr)


def test_english_page_has_live_words_in_english():
    en = nh.build_html("Deck", ITEMS, ["", "", ""], lang="英語")
    assert '"live": "● Live"' in en and '"working": "Answering"' in en and '"queued": "Queued"' in en
    words = json.loads(re.search(r"const L=(\{.*?\});", en).group(1))
    assert not any(re.search(r"[ぁ-んァ-ヶ一-龥]", v) for v in words.values())


def free_port():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_round_work_folder_points_to_the_answer_folder(tmp_path):
    """スクリプトには回の作業フォルダを渡せばよい（置き場はその下の 質問回答）"""
    w, html = setup(tmp_path)
    (w.parent / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    assert livelib.qa_work(w.parent) == w and livelib.qa_work(w) == w
    other = tmp_path / "どこか"
    assert livelib.qa_work(other) == other


def test_detach_and_stop(tmp_path, capsys):
    """--detach：切り離して起動し、番地を出してすぐ戻る（会話・コマンドが終わっても動く）。--stop で止まる"""
    w, html = setup(tmp_path, [comment(1)])
    port = free_port()
    try:
        assert ls.main([str(w), "--html", str(html), "--port", str(port), "--detach"]) == 0
        out = capsys.readouterr().out
        assert f"ライブを始めました：http://localhost:{port}/" in out and "切り離して動いています" in out and "--stop" in out
        assert "--timeout 480" in out                                            # 知らせの来ない道具の待ち方も出す
        h = ls.hello(port)
        assert h and h["live"] and h["pid"] and livelib.server_info(w)["pid"] == h["pid"]
        assert (w / livelib.LOG_NAME).exists()
        assert lw.alive(port, w)                                                 # 待ち受けからも見える
        assert ls.main([str(w), "--html", str(html), "--port", str(port), "--detach"]) == 0
        assert "すでに動いています" in capsys.readouterr().out
    finally:
        assert ls.main([str(w), "--html", str(html), "--port", str(port), "--stop"]) == 0
    assert "ライブを止めました" in capsys.readouterr().out
    assert ls.hello(port) is None and not (w / livelib.SERVER_NAME).exists()
    assert ls.main([str(w), "--html", str(html), "--port", str(port), "--stop"]) == 0
    assert "動いていません" in capsys.readouterr().out


def test_live_wait_picks_an_export_first(tmp_path, capfd, monkeypatch):
    """「コメントに答えて」でライブを始めたとき、ファイルのページで書き出した分にまだ答えていないコメントがあれば、先に拾う"""
    import comments_read
    w, html = setup(tmp_path, [comment(1)])
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1)]), ensure_ascii=False))
    (w / aa.DRAFT).write_text(json.dumps({"#1": "答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    dl = tmp_path / "dl"
    dl.mkdir()
    monkeypatch.setattr(comments_read, "DL", dl)
    (dl / "01_題_コメント.json").write_text(json.dumps(export(html, [comment(1), comment(5, text="ファイルで書いた問い")]), ensure_ascii=False),
                                         encoding="utf-8")
    (dl / "別_コメント.json").write_text(json.dumps(export(html, [comment(7)], deck="別のデッキ"), ensure_ascii=False), encoding="utf-8")
    capfd.readouterr()
    assert lw.main([str(w.parent), "--no-server", "--timeout", "1"]) == 0     # 回の作業フォルダを渡してよい
    out = capfd.readouterr().out
    assert "書き出しのコメントを先に拾う" in out and "ファイルで書いた問い" in out and "#7" not in out
    assert [c["n"] for c in aa.load_comments(w)["comments"]] == [1, 5]
    (w / aa.DRAFT).write_text(json.dumps({"#5": "ファイルの問いへの答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    capfd.readouterr()
    assert lw.main([str(w), "--no-server", "--timeout", "1"]) == 0           # 答えたら、もう拾わない
    assert "まだ来ていません" in capfd.readouterr().out
    assert lw.main([str(w), "--no-server", "--timeout", "1", "--no-export"]) == 0


def test_handoff_and_answer_start_default_to_live(tmp_path, monkeypatch, capsys):
    """1回を渡すとき・「コメントに答えて」のときの案内は、既定でライブ。設定「コメントへの答え：書き出し」ならライブを使わず、ファイルで書ける形（--no-live）"""
    import next_step
    monkeypatch.chdir(tmp_path)
    work = tmp_path / "_work" / "X講座_01"
    work.mkdir(parents=True)
    h = next_step.handoff_text(work)
    assert "live_server.py _work/X講座_01 --detach" in h and "『コメントに答えて』" in h and "ファイルで開いたページは読むだけ" in h
    assert "新しい会話で『次の回を作って』" in h and "ライブにできないとき" in h
    assert next_step.main([str(work / "質問回答")]) == 0
    out = capsys.readouterr().out
    assert "live_server.py" in out and "live_wait.py" in out and "回答の担当1人を起動" in out
    (work / "memo.md").write_text("# 設計メモ\n\n## オプション\n\n| オプション | 今の値 |\n|---|---|\n| コメントへの答え | 書き出し |\n", encoding="utf-8")
    h = next_step.handoff_text(work)
    assert "live_server.py _work/X講座_01 --no-live" in h and "--detach" not in h and "新しい会話で『コメントに答えて』" in h
    assert next_step.main([str(work / "質問回答")]) == 0
    assert "--detach" not in capsys.readouterr().out


BROKEN = '{"format": "zemi-answers", "version": 1, "answers": [{"id": "c1", "te'     # 途中で切れた（同期の途中・書きかけ）


def test_missing_is_empty_but_unreadable_is_not(tmp_path):
    """無いファイルは空（まだ何も無い）。あるのに読めない・形が違うファイルは Unreadable（空とみなすと、上書きで消える）"""
    w, html = setup(tmp_path)
    assert aa.load_answers(w) == {} and aa.load_comments(w) == {} and livelib.load_json(livelib.live_path(w)) is None
    (w / aa.STORE).write_text(BROKEN, encoding="utf-8")
    with pytest.raises(livelib.Unreadable):
        aa.load_answers(w)
    (w / aa.STORE).write_text('{"answers": {"c1": "答え"}}', encoding="utf-8")       # JSON だが答えの組の形ではない
    with pytest.raises(livelib.Unreadable):
        aa.load_answers(w)
    (w / aa.COMMENTS).write_text("[1, 2", encoding="utf-8")
    with pytest.raises(livelib.Unreadable):
        aa.load_comments(w)
    # 読めなくても困らないもの（AI が付いている印）は、今までどおり既定値
    livelib.working_path(w).write_text("{", encoding="utf-8")
    assert livelib.read_working(w) == [] and livelib.working_time(w) == 0.0


def test_writers_stop_without_writing_when_a_file_is_unreadable(tmp_path, capsys):
    """answers_add.py：answers.json か comments.json が読めなければ、取りこまずに止まる（answers.json・原稿のページ・下書きを変えない）"""
    w, html = setup(tmp_path, [comment(1), comment(2, text="二つ目")])
    (w / aa.DRAFT).write_text(json.dumps({"#1": "答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    (w / aa.STORE).write_text(BROKEN, encoding="utf-8")
    page0 = html.read_bytes()
    (w / aa.DRAFT).write_text(json.dumps({"#2": "二つ目の答え。"}, ensure_ascii=False), encoding="utf-8")
    draft0 = (w / aa.DRAFT).read_bytes()
    capsys.readouterr()
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "✘ 読めないファイルがある" in out and "answers.json" in out and "書きこまずに止めた" in out
    assert (w / aa.STORE).read_text(encoding="utf-8") == BROKEN and html.read_bytes() == page0 and (w / aa.DRAFT).read_bytes() == draft0
    # 読んだコメントが壊れていても同じ（「comments.json が無い」とは言わない）
    (w / aa.STORE).unlink()
    (w / aa.COMMENTS).write_text('{"format": "zemi-comments", "comm', encoding="utf-8")
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "読めないファイルがある" in out and "が無い" not in out and not (w / aa.STORE).exists()


def test_checks_fail_when_answers_are_unreadable(tmp_path, monkeypatch, capsys):
    """check_done.py・next_step.py・comments_read.py：answers.json が読めなければ ✘（「まだ答えていない」「0 件」に倒さない）"""
    import check_done as cd
    import comments_read
    import next_step
    monkeypatch.chdir(tmp_path)
    w, html = setup(tmp_path, [comment(1)])
    (w / aa.DRAFT).write_text(json.dumps({"#1": "答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    assert cd.answer_checks(w, html) == [("✔", "コメントへの答え", "1 件がサイドバーに入っている")]
    (w / aa.STORE).write_text(BROKEN, encoding="utf-8")
    [(mark, item, msg)] = cd.answer_checks(w, html)
    assert mark == "✘" and item == "コメントへの答え" and "answers.json が読めない" in msg
    out, nxt = next_step.steps_for(w)
    assert out[-1][:2] == (False, "読めないファイル") and nxt.startswith("止めてユーザーに伝える") and "前の答えが消える" in nxt
    # comments_read.py --out：答え済みを省けないので止まる（全部を「まだ」と出さない）
    src = tmp_path / "書き出し.json"
    src.write_text(json.dumps(export(html, [comment(1)]), ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["comments_read.py", str(src), "--out", str(w / "comments"), "--no-move"])
    with pytest.raises(SystemExit) as e:
        comments_read.main()
    assert "✘ 答え（answers.json）が読めない" in str(e.value)


def test_server_keeps_the_last_good_data_when_files_are_unreadable(live):
    """ライブのサーバー：answers.json が読めなければ前に読めた答えを出し、ページに「読めない」と知らせる。
    live.json が読めなければ、コメントの読み出しも保存も 503（ページの分だけで上書きしない）。直れば元どおり"""
    w, html, port, lv = live
    (w / aa.DRAFT).write_text(json.dumps({"#1": "前の答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    s = call(port, "/live/state")[1]
    assert [a["text"] for a in s["answers"]] == ["前の答え。"] and s["unreadable"] == []
    good = (w / aa.STORE).read_bytes()
    (w / aa.STORE).write_text(BROKEN, encoding="utf-8")
    s = call(port, "/live/state")[1]
    assert [a["text"] for a in s["answers"]] == ["前の答え。"] and s["unreadable"] == ["answers.json"]
    # live.json が壊れた：読み出しも保存も 503。ファイルはそのまま
    livelib.live_path(w).write_text('{"format": "zemi-comments", "comments": [{"id": "c', encoding="utf-8")
    raw = livelib.live_path(w).read_bytes()
    assert call(port, "/live/comments")[0] == 503
    assert post(port, export(html, [comment(9, text="このタブだけ")]))[0] == 503
    assert livelib.live_path(w).read_bytes() == raw
    assert call(port, "/live/state")[1]["unreadable"] == ["answers.json", "live.json"]
    # 直ると、元どおり
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1)]), ensure_ascii=False))
    (w / aa.STORE).write_bytes(good)
    assert call(port, "/live/comments")[0] == 200
    assert post(port, export(html, [comment(1), comment(2)]))[0] == 200
    s = call(port, "/live/state")[1]
    assert s["unreadable"] == [] and [a["text"] for a in s["answers"]] == ["前の答え。"]


# ページの保存の部分（page.js の重ね方 mergeC と livePush〜liveComments）を node で動かし、本物のサーバーに当てる。
# タブは vm の別々の場所で動かす（タブごとに C・LIVE・消した印を持つ。ブラウザの2つのタブと同じ）
PAGE_TABS_JS = r"""
const fs=require('fs'),vm=require('vm');const [,,js,base,pid,lp]=process.argv;const t=fs.readFileSync(js,'utf8');
const cut=(a,b)=>t.slice(t.indexOf(a),t.indexOf(b));
const CODE=cut('const wrote=','function nextN(){')+cut('function livePush(){','/* サーバーの状態を、ページのデータ');
function tab(){const ctx={log:[],renders:0,console,setTimeout,clearTimeout,JSON,Set,Map,Object,Array,Math,Promise,String,encodeURIComponent,
    fetch:(u,o={})=>{ctx.log.push((o.method||'GET')+' '+u.split('?')[0]);return fetch(base+u,Object.assign({},o,{headers:Object.assign({},o.headers,{Origin:base})}))}};
  vm.createContext(ctx);
  vm.runInContext("const LIVE={on:true,v:'',cv:null},DQ='doc="+encodeURIComponent(process.env.DECK)+"&page="+pid+"',L={},toast=()=>{},saveLocal=()=>{},liveNote=()=>{};"
    +"let DEL=new Set(),C=[];const liveRender=()=>{renders++};"
    +"const exportData=()=>Object.assign({format:'zemi-comments',version:1,deck:"+JSON.stringify(process.env.DECK)+",exported:new Date().toISOString(),comments:C},DEL.size?{deleted:[...DEL]}:{});"
    +CODE+";globalThis.T={get C(){return C},set C(v){C=v},LIVE,DEL,liveSend,liveComments};",ctx);
  return ctx}
const settle=async(...x)=>{for(let i=0;i<40;i++){await new Promise(r=>setTimeout(r,150));if(x.every(y=>!y.T.LIVE.pushing&&!y.T.LIVE.dirty))return}};
const ids=x=>x.T.C.map(c=>c.id+':'+c.n).sort();
const mk=(id,n)=>({id,n,slide:2,kind:'block',comment:id,created:new Date().toISOString()});
(async()=>{const out={},good=fs.readFileSync(lp);
  // 1. live.json が読めないあいだに、2つのタブがそれぞれ書く → 直したあと、両方残る
  const A=tab(),B=tab();await A.T.liveComments();await B.T.liveComments();fs.writeFileSync(lp,good.slice(0,good.length>>1));
  A.T.C.push(mk('ca',2));B.T.C.push(mk('cb',2));
  for(const x of [A,B]){x.T.LIVE.dirty=true;await x.T.liveSend()}
  out.during=[A.log.at(-1),B.log.at(-1),A.T.LIVE.resync,B.T.LIVE.resync];
  fs.writeFileSync(lp,good);
  for(const x of [A,B]){x.T.LIVE.dirty=true;await x.T.liveSend()}
  await settle(A,B);await A.T.liveComments();out.A=ids(A);out.B=ids(B);
  // 2. 壊れていないとき：同じ版から続けて保存 → 後のほうは 409 で、重ねて送り直す。消した印は、別のタブが送っても戻らない
  A.T.DEL.add('ca');A.T.C=A.T.C.filter(c=>c.id!=='ca');A.T.LIVE.dirty=true;await A.T.liveSend();
  B.log.length=0;B.T.C.push(mk('cb2',9));B.T.LIVE.dirty=true;await B.T.liveSend();await settle(A,B);await A.T.liveComments();
  out.Blog=B.log;out.A2=ids(A);out.B2=ids(B);
  console.log(JSON.stringify(out));process.exit(0)})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node が無い")
def test_two_tabs_never_overwrite_each_other(tmp_path):
    """ページの保存は、全部の上書きでなく重ね（mergeC）と版の確かめ（409）。
    live.json が読めないあいだに2つのタブが書いても、直したあとに両方残る（前は「書き出しの時刻より新しい物だけ残す」で、
    先に保存したタブの時刻より前に書いた、もう片方の分が消えた）。壊れていないときも、同じ版から続けて保存した後のほうは 409 で
    断られ、読みこんで重ねてから送り直す。消したコメントは消した印で、まだ持っている別のタブが送っても戻らない"""
    w, html = setup(tmp_path, [comment(1)])
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="abc0123456"), encoding="utf-8")
    lv = ls.Live(w, html)
    ls.seed_comments(w, lv.deck, lv.page)
    servers = ls.make_servers(lv, 0)
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        js = tmp_path / "tabs.js"
        js.write_text(PAGE_TABS_JS, encoding="utf-8")
        page = tmp_path / "page.js"
        page.write_text(re.findall(r"<script>(.*?)</script>", html.read_text(encoding="utf-8"), re.S)[-1], encoding="utf-8")
        r = subprocess.run(["node", str(js), str(page), "http://127.0.0.1:%d" % servers[0].server_address[1], "abc0123456",
                            str(livelib.live_path(w))], capture_output=True, timeout=120, env=dict(os.environ, DECK=DECK))
    finally:
        for s in servers:
            s.shutdown()
            s.server_close()
    out = json.loads(r.stdout.decode("utf-8") or "null")
    assert out, r.stderr.decode("utf-8", "replace")
    assert out["during"] == ["POST /live/comments", "POST /live/comments", True, True]
    assert out["A"] == out["B"] == ["c1:1", "ca:2", "cb:3"] or out["A"] == out["B"] == ["c1:1", "ca:3", "cb:2"]
    assert out["Blog"][:3] == ["POST /live/comments", "GET /live/comments", "POST /live/comments"]
    saved = json.loads(livelib.live_path(w).read_text(encoding="utf-8"))
    assert out["A2"] == out["B2"] == sorted("%s:%s" % (c["id"], c["n"]) for c in saved["comments"])
    assert "ca" not in [c["id"] for c in saved["comments"]] and "cb2" in [c["id"] for c in saved["comments"]]
    assert saved["deleted"] == ["ca"]


def test_page_of_another_work_folder_is_refused(tmp_path):
    """題が同じ、別の作業フォルダのページ（試しの回など）：状態は live 0・other 1、コメントの読み書きは 421 で、書かない。
    印の無い求め（前の版のページ）は、出しているページに印があれば断る。ページの印は回の作業フォルダの live_id で、notes_html.py が入れる"""
    w, html = setup(tmp_path, [comment(1)])
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id=livelib.page_id(w)), encoding="utf-8")
    lv = ls.Live(w, html)
    servers = ls.make_servers(lv, 0)
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        port = servers[0].server_address[1]
        me, other = "page=" + livelib.page_id(w), "page=0123456789abcdef"
        assert call(port, "/live/state?" + other)[1]["other"] == 1
        assert call(port, "/live/state?" + me)[1]["live"] == 1
        assert call(port, "/live/comments?" + other)[0] == 421
        d = json.dumps(export(html, [comment(2)])).encode()
        h = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"}
        assert call(port, "/live/comments?" + other, d, h)[0] == 421
        assert call(port, "/live/comments", d, h)[0] == 421          # 印の無い求め
        assert not livelib.live_path(w).exists()
        assert call(port, "/live/comments?" + me + "&base=", d, h)[0] == 200
        assert call(port, "/live/comments?" + me + "&base=", d, h)[0] == 409   # 古い版からの保存は断る
    finally:
        for s in servers:
            s.shutdown()
            s.server_close()
    assert f'data-page-id="{livelib.page_id(w)}"' in html.read_text(encoding="utf-8")


def test_live_wait_stops_on_an_unreadable_file(tmp_path, capfd, monkeypatch):
    """live_wait.py：live.json か answers.json が読めないままなら、空とみなして待ち続けず、番号 3 で止まる"""
    monkeypatch.setattr(lw, "BAD_WAIT", 0.3)
    w, html = setup(tmp_path, [comment(1)])
    livelib.live_path(w).write_text('{"format": "zemi-comm', encoding="utf-8")
    assert lw.main([str(w), "--no-server", "--timeout", "30", "--no-export"]) == 3
    assert "読めないファイルがあります" in capfd.readouterr().out
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1)]), ensure_ascii=False))
    (w / aa.STORE).write_text(BROKEN, encoding="utf-8")
    assert lw.main([str(w), "--no-server", "--timeout", "30", "--no-export"]) == 3
    assert "answers.json" in capfd.readouterr().out

def test_no_delete_all_button():
    """「全部消す」のボタンは置かない（押しまちがえると、コメントが全部なくなる。ライブでは live.json からも）。消すのは1件ずつ。
    日本語・英語のページとも。1件ずつ消すと、消した印（deleted）が書き出しに入り、ライブの重ねで戻らない"""
    for page in (nh.build_html(DECK, ITEMS, ["", "", ""]), nh.build_html("Deck", ITEMS, ["", "", ""], lang="英語")):
        assert "cm-clear" not in page and ">全部消す<" not in page and "Delete all" not in page
        assert '<button class="del">' in page and "function delC(id){const f=findAny(id);DEL.add(id);" in page


def test_page_id_is_a_stored_random_mark_not_the_place(tmp_path):
    """ページの印は、回の作業フォルダの live_id から読む乱数で、場所の文字列から計算しない（原稿HTMLは公開されうる。場所には
    ユーザー名や所属が入る）。はじめて要るときに1回だけ作り、あとは同じ値。質問回答 を渡しても回の作業フォルダの印。
    丸ごと写せば同じ印。make=False は作らない"""
    import hashlib
    w, html = setup(tmp_path, [comment(1)])
    rnd = w.parent
    assert livelib.page_id(w, make=False) is None and not (rnd / "live_id").exists()
    v = livelib.page_id(w)
    assert re.fullmatch(r"[0-9a-f]{16}", v) and (rnd / "live_id").read_text(encoding="ascii").strip() == v
    assert livelib.page_id(rnd) == livelib.page_id(w) == v
    for p in (html, rnd, w):
        place = str(p.resolve())
        for s in (place, place.lower(), p.resolve().as_posix(), p.resolve().as_posix().lower()):
            h = hashlib.md5(s.encode("utf-8")).hexdigest()
            assert v[:10] != h[:10] and v != h[:16]
    copy = tmp_path / "copy"
    shutil.copytree(rnd, copy)
    assert livelib.page_id(copy) == v
    (rnd / "live_id").write_text("0123456789abcdef\n", encoding="ascii")
    assert livelib.page_id(w) == "0123456789abcdef"     # 場所は同じでも、ファイルの値が印
    (rnd / "live_id").unlink()
    assert livelib.page_id(w) not in (v, "0123456789abcdef")
    assert ls.Live(w, html).pid == livelib.page_id(w)


def test_notes_html_marks_the_page_with_the_store_id(tmp_path):
    """notes_html.py は、ページの置き場（コメント/<ページの名前>/）の live_id をページに入れる。前に回の作業フォルダに印があれば、
    それを写して使う（前に作ったページの印がそのまま通る）。回答デッキのページは自分の置き場の印。作業フォルダの無いデッキも印を持つ"""
    rnd = tmp_path / "_work" / "題"
    (rnd / "質問回答").mkdir(parents=True)
    (rnd / "live_id").write_text("0123456789abcdef\n", encoding="ascii")
    deck = tmp_path / "題_スライド.pptx"
    html = tmp_path / "題_原稿.html"
    v = nh.page_mark(deck, html)
    assert v == "0123456789abcdef" and (tmp_path / "コメント" / "題" / "live_id").exists()
    qa = nh.page_mark(tmp_path / "題_質問回答_スライド.pptx", tmp_path / "題_質問回答_原稿.html")
    assert qa and qa != v and (tmp_path / "コメント" / "題_質問回答" / "live_id").exists()
    other = tmp_path / "x"
    other.mkdir()
    assert re.fullmatch(r"[0-9a-f]{16}", nh.page_mark(other / "無い_スライド.pptx", other / "無い_原稿.html"))


def test_store_is_one_folder_next_to_the_page():
    """コメントの置き場の定義は livelib.store_dir の1つ：ページと同じフォルダの コメント/<ページの名前>/（英語のデッキは comments/）"""
    from pathlib import Path
    assert livelib.store_dir(Path("X講座/01_題_原稿.html")) == Path("X講座/コメント/01_題")
    assert livelib.store_dir(Path("Y/01_Title_script.html")) == Path("Y/comments/01_Title")
    assert livelib.store_dir(Path("Z/資料_質問回答_原稿.html")) == Path("Z/コメント/資料_質問回答")
    assert livelib.is_store(Path("X講座/コメント/01_題")) and not livelib.is_store(Path("_work/X講座_01/質問回答"))


def old_course(tmp_path, comments=None):
    """前の形の講座：置き場が _work/X講座_01/質問回答/。デッキ（と原稿のページ）は講座フォルダに"""
    w, html = setup(tmp_path, comments)
    (w.parent / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    from pptx import Presentation
    Presentation().save(str(html.parent / "01_題_スライド.pptx"))
    (w.parent / "live_id").write_text("0123456789abcdef\n", encoding="ascii")
    aa.save_answers(w, {"c1": dict(comment(1), text="答え", at="2026-12-07T10:05:00")})
    (w / "ans").mkdir()
    (w / "ans" / "x.png").write_bytes(b"png")
    (w / "answers.md").write_text("回答デッキの作業（写さない）", encoding="utf-8")
    return w, html


def test_old_store_is_copied_and_kept(tmp_path, capsys):
    """前の置き場（質問回答/）のコメントと答えは、新しい置き場へ写してから使う。前の置き場は消さない。写すのは1回
    （記録 moved_from.json）。回答デッキの作業（answers.md など）と、サーバーの記録は写さない。どの渡し方でも同じ置き場"""
    w, html = old_course(tmp_path, [comment(1)])
    new = livelib.qa_work(w.parent)
    assert new == html.parent / "コメント" / "01_題" and "写した" in capsys.readouterr().out
    for rel in ("comments/comments.json", "answers.json", "ans/x.png", "live_id"):
        assert (new / rel).read_bytes() == ((w / rel) if rel != "live_id" else (w.parent / rel)).read_bytes()
        assert ((w / rel) if rel != "live_id" else (w.parent / rel)).exists()       # 前の置き場は残す
    assert not (new / "answers.md").exists() and (new / livelib.MOVED_NAME).exists()
    rec = json.loads((new / livelib.MOVED_NAME).read_text(encoding="utf-8"))
    assert not os.path.isabs(rec["from"]) and "answers.json" in rec["files"]           # 記録に絶対パス（ユーザー名）を書かない
    assert livelib.qa_work(w) == livelib.qa_work(new) == new and capsys.readouterr().out == ""   # 2回目からは写さない
    assert aa.load_answers(new) and livelib.page_id(new) == "0123456789abcdef"


def test_moving_stops_when_both_places_differ(tmp_path):
    """両方の置き場に中身の違う同じファイルがあれば、写さずに ✘ で止める（どちらを使うかは本人が決める）。
    写したあとで前の置き場が変わった（前の版で答えた）ときも止める"""
    w, html = old_course(tmp_path, [comment(1)])
    new = livelib.store_dir(html)
    (new / "comments").mkdir(parents=True)
    (new / aa.STORE).write_text('{"format": "zemi-answers", "answers": []}', encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        livelib.qa_work(w.parent)
    assert "answers.json" in str(e.value) and "両方" in str(e.value)
    assert not (new / "comments" / "comments.json").exists() and not (new / livelib.MOVED_NAME).exists()
    (new / aa.STORE).unlink()
    assert livelib.qa_work(w.parent) == new
    (w / aa.STORE).write_text('{"format": "zemi-answers", "answers": [{"id": "c9"}]}', encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        livelib.qa_work(w)
    assert "写したあとで変わっています" in str(e.value)


def test_scripts_given_the_old_place_use_the_new_store(tmp_path, capsys):
    """前の形の道（<回の作業フォルダ>/質問回答）を渡しても、comments_read・answers_add・live_wait・サーバーは新しい置き場を読み書きする"""
    w, html = old_course(tmp_path, [comment(1), comment(2, text="どうして？")])
    import comments_read as cr
    import sys as _sys
    new = livelib.store_dir(html)
    exp = tmp_path / "書き出し.json"
    exp.write_text(json.dumps(export(html, [comment(1), comment(2, text="どうして？")]), ensure_ascii=False), encoding="utf-8")
    old_argv = _sys.argv
    try:
        _sys.argv = ["comments_read.py", str(exp), "--out", str(w / "comments"), "--no-move"]
        cr.main()
    finally:
        _sys.argv = old_argv
    out = capsys.readouterr().out
    assert "答え済みの 1 件は省いた" in out and "（#2）" in out                  # 答え済み（#1）は新しい置き場の answers.json で省く
    assert json.loads((new / "comments" / "comments.json").read_text(encoding="utf-8"))["comments"][1]["n"] == 2
    (new / aa.DRAFT).write_text(json.dumps({"#2": "そうです。理由は…"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w)]) == 0
    assert "c2" in aa.load_answers(new) and "c2" not in aa.load_answers(w)
    assert aa.html_of(new) == html



def test_ping_answers_only_whether_it_is_this_page(live):
    """ファイルで開いたページの問い合わせ（/live/ping.png?page=印）：このサーバーのページの印なら小さな画像、違えば 404。
    コメントも作業の場所も返さない。ほかのサイトのページから（Origin つき）は今までどおり断る"""
    w, html, port, lv = live
    me = lv.pid
    st, body = call(port, "/live/ping.png?page=" + me)
    assert st == 200 and body[:8] == b"\x89PNG\r\n\x1a\n" and len(body) < 200
    assert call(port, "/live/ping.png?page=0123456789abcdef")[0] == 404
    assert call(port, "/live/ping.png")[0] == 404
    assert call(port, "/live/ping.png?page=" + me, headers={"Origin": "https://example.com"})[0] == 403
    assert call(port, "/live/comments?page=" + me, headers={"Origin": "null"})[0] == 403      # コメントの読み書きは、出どころ null も断る


def test_port_comes_from_the_page_id(tmp_path):
    """番地はページの印から決まる（ファイルで開いたページも同じ計算で、このページのサーバーを探す）"""
    w, html = setup(tmp_path)
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678"), encoding="utf-8")
    assert livelib.default_port(w, html) == 8900 + 0x00ff00ff % 200
    js = re.findall(r"<script>(.*?)</script>", html.read_text(encoding="utf-8"), re.S)[-1]
    assert "8900+parseInt(PAGE_ID.slice(0,8),16)%200" in js and livelib.PORT0 == 8900 and livelib.PORTS == 200


def test_server_puts_comments_into_the_page_when_quiet(live, monkeypatch):
    """ライブのサーバーは、コメントの保存がとだえたら（HTML_QUIET 秒）、原稿のページの答えの欄にコメントを入れる（まだ答えていない分も）。
    書くたびには入れない（同期が重くならないよう、ひと区切りでまとめる）。止めるときは待たずに入れる。ページの「新しい版」の知らせは出さない"""
    w, html, port, lv = live
    sig = lv.html_sig()
    assert post(port, export(html, [comment(1), comment(2, text="まだ答えていない")]))[0] == 200
    lv.flush_page()
    assert "まだ答えていない" not in html.read_text(encoding="utf-8")          # まだ静かになっていない
    monkeypatch.setattr(ls, "HTML_QUIET", 0.0)
    lv.flush_page()
    got = json.loads(aa.BLOCK.search(html.read_text(encoding="utf-8")).group(2))
    assert [c["id"] for c in got["comments"]] == ["c1", "c2"] and lv.page_t == (0.0, 0.0)
    assert lv.html_sig() == sig
    monkeypatch.setattr(ls, "HTML_QUIET", 999.0)
    assert post(port, export(html, [comment(1)]))[0] == 200
    lv.flush_page(force=True)
    assert [c["id"] for c in json.loads(aa.BLOCK.search(html.read_text(encoding="utf-8")).group(2))["comments"]] == ["c1"]


def test_file_page_is_read_only_and_moves_to_live():
    """ファイルで開いたページ（ライブでない）は読むだけ：コメントはページの中（答えの欄の comments）から出し、書こうとすると
    「ライブで開いて」の案内。書き出し・保存先の登録・⋯（文章でコピー・読み込み）は出さない。このページのサーバーが動いていれば移る。
    ライブのページは、書き出し・保存先の登録を出さず、文章でコピー・読み込みは ⋯ の中"""
    for page, word in ((nh.build_html(DECK, ITEMS, ["", "", ""]), "ライブで開いて"),
                       (nh.build_html("Deck", ITEMS, ["", "", ""], lang="英語"), "open it live")):
        js = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]
        assert "const RO=!LIVE_OK&&!FILEMODE;" in js and "if(RO){C=(Array.isArray(D0.comments)" in js
        assert "function save(){if(RO)return;" in js and "if(RO){if(opt.tmp)opt.tmp.remove();roTell();return}" in js
        assert "function setMode(v){if(v&&RO){roTell();return}" in js and "location.replace(url+location.hash)" in js
        assert word in page
        assert "body.ro #cm-export2,body.ro #cm-export,body.ro #cm-more,body.ro #cm-extra" in page
        assert "body.live:not(.save-bad) #cm-export2,body.live:not(.save-bad) #cm-export{display:none}" in page
        assert 'id="cm-where"' not in page and "registerDir" not in page      # 保存先フォルダの登録は、ファイルで書ける形の保存に置きかえた
        assert "document.body.classList.toggle('save-bad',LIVE.saved===false||!!LIVE.down||!!LIVE.other)" in js
        extra = re.search(r'<div class="row" id="cm-extra" hidden>(.*?)</div>', page, re.S).group(1)
        assert 'id="cm-copy"' in extra and 'id="cm-import"' in extra and 'id="cm-more"' in page


def test_quiz_answer_heading_matches_the_page_mode():
    """確認問題の答えの欄の見出しは、ページの形ごとに今の動きと合う文：ライブ（ページに入る既定の文）・ファイルで書ける形・書き出しで渡す・読むだけ。
    前は形を問わず「書き出すと、まとめて添削します」で、書き出しを使わないライブと食い違った。英語のページも同じ（日本語が残らない）"""
    qs = [[], [], [("1-1", "なぜ細い管ほど高い？")]]
    for lang, W in (("日本語", nh.WORDS_JA), ("英語", nh.WORDS_EN)):
        page = nh.build_html(DECK, ITEMS, ["", "", ""], qs=qs, lang=lang)
        assert f'<div class="qa-h">{W["qa_live"]}</div>' in page.replace("&quot;", '"')
        assert "まとめて添削" not in page and "marked together" not in page
        js = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]
        assert "h.textContent=RO?L.qa_ro:FILEMODE?(FSA?L.qa_fs:L.qa_exp):L.qa_live" in js
    for W, live, ro, fs, exp in ((nh.WORDS_JA, "自動で保存", "ライブで開いて", "コメントに答えて", "「書き出し」"),
                                 (nh.WORDS_EN, "saved automatically", "open it live", "Answer my comments", '"Export"')):
        assert live in W["qa_live"] and "xport" not in W["qa_live"] and "書き出し" not in W["qa_live"]
        assert ro in W["qa_ro"] and fs in W["qa_fs"] and exp in W["qa_exp"]
    assert (nh.WORDS_JA["qa_live"], nh.WORDS_EN["qa_live"]) in nh.UI_EN      # 英語のページの置き換え表も同じ文


def test_page_block_carries_every_comment(tmp_path):
    """ページの答えの欄には、置き場のコメントを全部入れる（ライブの live.json。まだ答えていない分も）。作り直しでは、置き場に
    コメントが無ければ前のページのコメントを引き継ぐ"""
    w, html = setup(tmp_path, [comment(1)])
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1), comment(2)]), ensure_ascii=False))
    got = json.loads(aa.page_block(w, {}))
    assert [c["id"] for c in got["comments"]] == ["c1", "c2"]
    aa.inject(html, aa.page_block(w, {}))
    assert [c["id"] for c in aa.read_page_comments(html)] == ["c1", "c2"]
    n, block = nh.carried_answers(html.with_name("01_題_スライド.pptx"), html)
    assert n == 2 and [c["id"] for c in json.loads(block)["comments"]] == ["c1", "c2"]


def test_no_live_makes_a_file_page_and_starting_live_turns_it_back(tmp_path, monkeypatch, capsys):
    """ライブが立たないとき：live_server.py --no-live は、サーバーを立てずに、原稿のページを「ファイルで開いても書ける形」にする
    （body の data-mode="file"。原子的に書き換え、ほかは変えない）。ライブを始めると、ふつうの形に戻す"""
    w, html = setup(tmp_path, [comment(1)])
    assert livelib.page_mode(html) == "" and 'data-mode=""' in html.read_text(encoding="utf-8")
    before = html.read_text(encoding="utf-8")
    assert ls.main([str(w), "--html", str(html), "--no-live"]) == 0
    work = livelib.qa_work(w)
    after = html.read_text(encoding="utf-8")
    assert livelib.page_mode(html) == livelib.FILE_MODE and after.replace('data-mode="file"', 'data-mode=""') == before
    out = capsys.readouterr().out
    assert livelib.page_id(work, make=False) and work.as_posix() in out
    assert livelib.dl_folder(make=False).is_dir() and livelib.dl_base(html) + ".answers.json" in out     # 窓口のフォルダを作り、名前を言う
    monkeypatch.setattr(ls, "detach", lambda *a: 0)
    ls.main([str(w), "--html", str(html), "--detach"])
    assert livelib.page_mode(html) == ""


def test_file_page_saves_into_the_window_folder():
    """ファイルで書ける形：ページは決まった名前の頭（data-dl）を持ち、最初の保存で案内を出してから、ダウンロードのフォルダでウィンドウを開き
    （startIn）、専用のフォルダ（sensei-slides-comments）にだけ <頭>.comments.json を書く。ダウンロードのフォルダそのもの・ほかのフォルダは断る。
    スクリプトが書く <頭>.answers.json を数秒おきに読む。File System Access の無いブラウザは「書き出し」だけ（同じ名前）"""
    base = livelib.make_dl_base("01_題_原稿.html", "00ff00ff12345678")
    assert base == "sensei-slides-comments_01_題_00ff00ff"
    page = nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file", dl=base)
    assert f'data-mode="file" data-dl="{base}"' in page
    js = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]
    assert "const FILEMODE=!LIVE_OK&&document.body.dataset.mode==='file'" in js and "const RO=!LIVE_OK&&!FILEMODE;" in js
    assert "function fsOk(d){return String(d&&d.name||'')===DL_SUB}" in js and "DL_SUB=SKILL+'-comments'" in js
    assert "window.showDirectoryPicker({id:'zemi-dl',mode:'readwrite',startIn:'downloads'})" in js
    assert "function dlName(){return DLB+'.comments.json'}" in js and "getFileHandle(DLB+'.answers.json')" in js
    assert "const name=FILEMODE?dlName():exportName()" in js and "page_id:PAGE_ID" in js
    assert "if(!(await fsAsk(kind))){fsNote('ask');return}" in js and "kv('dl:'+SKILL,d)" in js
    assert "body.fmode #cm-export,body.fmode #cm-more,body.fmode #cm-extra,body.fmode.fsa #cm-export2{display:none!important}" in page
    for lang in ("日本語", "英語"):
        words = json.loads(re.search(r"const L=(\{.*?\});", nh.build_html("Deck", ITEMS, ["", "", ""], lang=lang, mode="file")).group(1))
        # 案内は押す物の名前と順だけの3つ（本人「窓って言わない、ウィンドウってして」「文章ももうちょいわかりやすくして」。paper-live-diagram と同じ文）
        assert "{d}" in words["fg_steps"] and words["fg_steps"].count("|") == 2 and words["fg_pick"] == "OK"
        assert "毎回" not in words["fg_steps"] and "every visit" not in words["fg_steps"]     # 「毎回許可」を勧めない（ブラウザの選択は使い手に任せる）
        assert not any("窓" in v and "窓口" not in v for v in words.values())                 # 画面の言葉は「ウィンドウ」
        assert "{d}" in words["fs_lapsed"]
    ja = json.loads(re.search(r"const L=(\{.*?\});", nh.build_html("Deck", ITEMS, ["", "", ""], mode="file")).group(1))
    assert ja["fg_head"] == "コメントの保存先を選びます" and ja["fg_cancel"] == "やめる"
    assert ja["fg_steps"].split("|")[0] == "「OK」を押すと、ダウンロードのフォルダがウィンドウで開きます。"


def _page_merge_js():
    js = (SKILL / "assets" / "notes_page" / "page.js").read_text(encoding="utf-8")
    return "\n".join(re.search(p, js, re.S | re.M).group(0) for p in
                     (r"^const wrote=.*?;$", r"^function mergeRs\(.*?\n  return out\}", r"^function mergeC\(.*?\n  return out\}"))


MERGE_CASES = [
    ([], [{"id": "a", "n": 1, "comment": "x", "created": "1"}], []),
    ([{"id": "a", "n": 1, "comment": "old", "created": "1"}], [{"id": "a", "n": 1, "comment": "new", "created": "1", "updated": "2"}], []),
    ([{"id": "a", "n": 1, "comment": "live", "created": "1", "updated": "3"}], [{"id": "a", "n": 1, "comment": "file", "created": "1", "updated": "2"}], []),
    ([{"id": "a", "n": 1, "comment": "x", "created": "1"}], [{"id": "b", "n": 1, "comment": "y", "created": "2"}, {"id": "c", "n": 5, "comment": "z", "created": "2"}], []),
    ([{"id": "a", "n": 1, "comment": "x", "created": "1"}, {"id": "b", "n": 2, "comment": "y", "created": "1"}], [{"id": "b", "n": 2, "comment": "y", "created": "1"}], ["b"]),
    ([{"id": "a", "n": 1, "comment": "x", "created": "1", "lost": True, "replies": [{"id": "r1", "n": 1, "comment": "p", "created": "1"}]}],
     [{"id": "a", "n": 1, "comment": "x", "created": "1", "replies": [{"id": "r1", "n": 1, "comment": "q", "created": "1", "updated": "2"},
                                                                      {"id": "r2", "n": 1, "comment": "s", "created": "2"}, {"id": "r3", "n": 3, "comment": "t", "created": "2"}]}], ["r3"]),
]


@pytest.mark.skipif(not shutil.which("node"), reason="node が無い")
def test_window_merge_is_the_same_as_the_page():
    """窓口のコメントを正本へ重ねる livelib.merge_comments は、ページの mergeC（2つのタブの決まり）と同じ答えになる"""
    prog = _page_merge_js() + "\nconst cases=JSON.parse(require('fs').readFileSync(0,'utf8'));" \
        "process.stdout.write(JSON.stringify(cases.map(([a,b,d])=>mergeC(a,b,new Set(d)))))"
    r = subprocess.run(["node", "-e", prog], input=json.dumps(MERGE_CASES), capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [livelib.merge_comments(a, b, set(d)) for a, b, d in MERGE_CASES]


def test_window_sync_merges_only_this_page_and_writes_answers(tmp_path, monkeypatch, capsys):
    """正本＝置き場・窓口＝ダウンロードの専用フォルダ。窓口のコメント（ページが書く <頭>.comments.json）のうち、名前の形と中身の印が
    このページのものだけを正本へ重ね（消した印は戻さない）、HTML の写しも書き直し、<頭>.answers.json（答えと正本のコメント）を書く。
    ダウンロードのほかのファイル・別のページのファイルには触らない。Firefox の書き出し（ダウンロードの直下・(1) 付き）も拾う"""
    dl = tmp_path / "dl"
    monkeypatch.setenv("LIVE_DOWNLOADS", str(dl))
    w, html = setup(tmp_path, [comment(1)])
    store = livelib.qa_work(w)
    pid = livelib.page_id(store)
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id=pid, mode="file", dl=livelib.make_dl_base(html.name, pid)), encoding="utf-8")
    base = livelib.dl_base(html)
    assert base == livelib.make_dl_base(html.name, pid)
    livelib.write_atomic(livelib.live_path(store), json.dumps({**export(html, [comment(1), comment(2, text="消す")])}, ensure_ascii=False))
    W = livelib.dl_folder()
    other = dl / "メモ_comments.json"
    other.write_text("{}", encoding="utf-8")
    mine = {**export(html, [comment(1), comment(3, text="ファイルで書いた")]), "page_id": pid, "deleted": ["c2"]}
    (W / f"{base}.comments.json").write_text(json.dumps(mine, ensure_ascii=False), encoding="utf-8")
    stranger = {**export(html, [comment(4, text="別のページ")]), "page_id": "1" * 16}
    (W / f"{livelib.DL_SUB}_x_{pid[:8]}.comments.json").write_text(json.dumps(stranger, ensure_ascii=False), encoding="utf-8")
    msgs = aa.sync_window(store, html)
    assert any("正本" in m for m in msgs)
    lv = json.loads(livelib.live_path(store).read_text(encoding="utf-8"))
    assert [c["comment"] for c in lv["comments"]] == ["なぜ？", "ファイルで書いた"] and lv["deleted"] == ["c2"]
    assert [c["comment"] for c in aa.read_page_comments(html)] == ["なぜ？", "ファイルで書いた"]      # HTML の写しも
    ans = json.loads((W / f"{base}.answers.json").read_text(encoding="utf-8"))
    assert ans["page_id"] == pid and [c["comment"] for c in ans["comments"]] == ["なぜ？", "ファイルで書いた"] and ans["deleted"] == ["c2"]
    assert other.read_text(encoding="utf-8") == "{}"
    assert aa.sync_window(store, html) == []        # 同じなら、何もしない
    # Firefox の「書き出し」：ダウンロードの直下に、同じ名前（ブラウザが付ける (1) 付き）で落ちる
    ff = {**mine, "comments": mine["comments"] + [comment(5, text="Firefox で書いた", created="2026-12-08T10:00:00.000Z")]}
    t = time.time() + 5
    (dl / f"{base}.comments (1).json").write_text(json.dumps(ff, ensure_ascii=False), encoding="utf-8")
    os.utime(dl / f"{base}.comments (1).json", (t, t))
    aa.sync_window(store, html)
    assert "Firefox で書いた" in livelib.live_path(store).read_text(encoding="utf-8")
    # 窓口のフォルダが無ければ、写せなかったことを言う（ファイルで書ける形のとき）
    shutil.rmtree(W)
    assert aa.sync_window(store, html) == [livelib.WINDOW_MISSING]


def test_first_save_shows_the_guide_then_opens_the_picker_in_downloads(tmp_path):
    """本物のブラウザ（Edge か Chrome。画面なし）：案内は開いたときには出ず、最初にコメントを保存したときに出る。「OK」を押すと、
    ダウンロードのフォルダでウィンドウを開く（startIn: 'downloads'。ウィンドウは差し替え）。2回目の保存では出ない（黙って上書き）"""
    import jsfig_check as jc
    exes = jc.find_browsers()
    if not exes:
        pytest.skip("Edge も Chrome も無い")
    pid = "00ff00ff12345678"
    html = tmp_path / "01_題_原稿.html"
    page = nh.build_html(DECK, ITEMS, ["", "", ""], page_id=pid, mode="file", dl=livelib.make_dl_base(html.name, pid))
    # 待ちは時間でなく「そうなった印」で（案内が出た・ウィンドウを開いた・ファイルが書けた）。画面なしの virtual time では
    # IndexedDB の書きこみが進まずに予算が尽き、結果が返らないことがあった（いつも飛ばされていた）
    test = """<script>(async()=>{const sleep=t=>new Promise(r=>setTimeout(r,t)),log={},files={},picks=[];
  const until=async(f,ms=8000)=>{const t0=Date.now();while(!f()&&Date.now()-t0<ms)await sleep(25);return f()};
  const dir={kind:'directory',name:'sensei-slides-comments',queryPermission:async()=>'granted',requestPermission:async()=>'granted',
    getFileHandle:async(n,o)=>{if(!(n in files)&&!(o&&o.create))throw new DOMException('x','NotFoundError');
      return{getFile:async()=>({lastModified:1,text:async()=>files[n]}),createWritable:async()=>{let b='';return{write:async s=>{b+=s},close:async()=>{files[n]=b}}}}}};
  window.showDirectoryPicker=async o=>{picks.push(o&&o.startIn);return dir};
  const shown=()=>!!document.querySelector('#fs-guide:not([hidden])');
  await sleep(300);log.on_open=shown();
  C.push(%s);save();log.after_first_save=await until(shown);log.picks_before_ok=picks.length;
  document.querySelector('#fs-guide .ok').click();await until(()=>Object.keys(files).length>0);log.picks=picks;log.files=Object.keys(files);
  const first=files[Object.keys(files)[0]];
  C.push(%s);save();await until(()=>files[Object.keys(files)[0]]!==first);log.after_second_save=shown();log.picks_after_second=picks.length;
  log.written=JSON.parse(files[Object.keys(files)[0]]||'{}').comments.length;
  const R=document.createElement('pre');R.id='T';R.textContent=JSON.stringify(log);document.body.appendChild(R)})()</script>""" % (
        json.dumps(comment(1)), json.dumps(comment(2, text="もう1件")))
    html.write_text(page.replace("</body>", test + "</body>"), encoding="utf-8")
    got = run_marked_page(html, exes[0])
    if got is None:
        pytest.skip("ブラウザが結果を返さなかった")
    log = json.loads(got)
    assert log["on_open"] is False and log["after_first_save"] is True and log["picks_before_ok"] == 0
    assert log["picks"] == ["downloads"] and log["files"] == [livelib.make_dl_base(html.name, pid) + ".comments.json"]
    assert log["after_second_save"] is False and log["picks_after_second"] == 1 and log["written"] == 2



def run_marked_page(html, exe):
    """ページを本物のブラウザで開き、ページの試しの JS が書く <pre id="T"> の中身を返す（返らなければ None）。
    Playwright があれば実時間で印を待つ（virtual time では IndexedDB の書きこみが進まず、印が出ないことがあった）。無ければ画面なしの Edge・Chrome"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sync_playwright = None
    if sync_playwright is not None:
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                try:
                    pg = b.new_page()
                    pg.goto(html.as_uri())
                    pg.wait_for_selector("#T", state="attached", timeout=30000)
                    return pg.inner_text("#T")
                finally:
                    b.close()
        except Exception:   # noqa: BLE001（Chromium が入っていない・待ちが切れた：下の画面なしのブラウザで試す）
            pass
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + td,
                            "--virtual-time-budget=8000", "--dump-dom", html.as_uri()], capture_output=True, timeout=120)
    m = re.search(r'<pre id="T">(.*?)</pre>', r.stdout.decode("utf-8", "replace"))
    return m.group(1).replace("&quot;", '"') if m else None


TAP_JS = """<script>(async()=>{const sleep=t=>new Promise(r=>setTimeout(r,t)),log={},P='%(pop)s';
  const isOpen=()=>%(open)s;
  const sel=()=>{%(select)s};
  const tap=(x,y,dx,ms)=>new Promise(r=>{const o={bubbles:true,clientX:x,clientY:y,pointerId:1,isPrimary:true};document.body.dispatchEvent(new PointerEvent('pointerdown',o));
    setTimeout(()=>{document.body.dispatchEvent(new PointerEvent('pointerup',Object.assign({},o,{clientX:x+dx})));r()},ms)});
  await sleep(300);sel();await sleep(300);log.opened=isOpen();document.querySelector(P+' textarea').value='書きかけ';
  await sleep(100);await tap(5,5,80,50);await sleep(100);log.after_drag=isOpen();
  await tap(5,5,0,900);await sleep(100);log.after_long=isOpen();
  await tap(5,5,0,50);await sleep(100);log.after_tap=isOpen();
  sel();await sleep(300);log.restored=document.querySelector(P+' textarea').value;
  document.querySelector(P+' textarea').value='';await tap(5,5,0,50);await sleep(100);log.empty_closed=!isOpen();
  sel();await sleep(300);log.after_empty=document.querySelector(P+' textarea').value;
  const R=document.createElement('pre');R.id='T';R.textContent=JSON.stringify(log);document.body.appendChild(R)})()</script>"""


def run_tap_page(html, js, size="1280,800"):
    """画面なしの Edge か Chrome で開き、TAP_JS の結果（log）を返す。ブラウザが無い・返さなければ skip"""
    import jsfig_check as jc
    exes = jc.find_browsers()
    if not exes:
        pytest.skip("Edge も Chrome も無い")
    html.write_text(html.read_text(encoding="utf-8").replace("</body>", js + "</body>"), encoding="utf-8")
    for exe in exes:   # Edge が何も返さない PC がある（起動してすぐ終わる）。次のブラウザで試す
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--window-size=" + size, "--no-first-run", "--user-data-dir=" + td,
                                "--virtual-time-budget=8000", "--dump-dom", html.as_uri()], capture_output=True, timeout=120)
        m = re.search(r'<pre id="T">(.*?)</pre>', r.stdout.decode("utf-8", "replace"))
        if m:
            break
    else:
        pytest.skip("ブラウザが結果を返さなかった")
    return json.loads(m.group(1).replace("&quot;", '"'))


def test_tap_outside_closes_the_comment_box_and_keeps_the_draft(tmp_path):
    """コメントの小窓の外を押してすぐ離したら閉じる。書きかけはこのブラウザに残り、同じ所をもう一度選ぶと戻る。空なら黙って閉じ、書きかけも消す。
    ドラッグ（選択を広げる）・長押しでは閉じない（スマホのタッチとパソコンのクリックを、同じ pointer の出来事で見る）"""
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file"), encoding="utf-8")
    sel = ("if(!document.body.classList.contains('cm-on'))document.getElementById('cm-mode').click();"
           "const n=document.querySelectorAll('section')[1].querySelector('.notes'),t=document.createTreeWalker(n,NodeFilter.SHOW_TEXT).nextNode();"
           "const r=document.createRange();r.setStart(t,0);r.setEnd(t,3);getSelection().removeAllRanges();getSelection().addRange(r);"
           "t.parentNode.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}))")
    log = run_tap_page(html, TAP_JS % {"pop": "#cm-pop", "open": "document.querySelector('#cm-pop').classList.contains('open')", "select": sel})
    assert log == {"opened": True, "after_drag": True, "after_long": True, "after_tap": False, "restored": "書きかけ",
                   "empty_closed": True, "after_empty": ""}


LIST_STEPS = """const lb=document.getElementById('cm-open'),lsOpen=()=>document.body.classList.contains('panel-open');
  const at=()=>{const r=lb.getBoundingClientRect();return [r.left,r.top,r.width,r.height].map(Math.round)};
  const hit=p=>{const e=document.elementFromPoint(p[0]+p[2]/2,p[1]+p[3]/2);return e&&lb.contains(e)?e:null};
  await sleep(300);if(lsOpen()){lb.click();await sleep(400)}
  const p0=at();log.closed0=!lsOpen();(hit(p0)||lb).click();await sleep(400);
  log.opened=lsOpen();log.same_place=JSON.stringify(at())===JSON.stringify(p0);log.label=lb.innerText.trim();
  const h=hit(p0);log.on_top=!!h;if(h)h.click();await sleep(400);log.closed=!lsOpen();"""

LIST_JS = """<script>setTimeout(async()=>{const sleep=t=>new Promise(r=>setTimeout(r,t)),log={};
  %(steps)s
  const o=document.createElement('pre');o.id='T';o.textContent=JSON.stringify(log);document.body.appendChild(o)},300)</script>"""


@pytest.mark.parametrize("size", ["375,800", "1280,800"])
def test_list_opens_and_closes_with_one_button_in_the_same_place(tmp_path, size):
    """一覧を開くボタンと閉じるボタンは、同じ所の1つ（押すたびに開く⇄閉じる。開いているあいだは「一覧を閉じる」。paper-live-diagram と同じ文言）。
    開いても閉じてもボタンは指・カーソルの下から動かず、一覧より上に出ている（スマホの幅・パソコンの幅の両方）"""
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file"), encoding="utf-8")
    log = run_tap_page(html, LIST_JS % {"steps": LIST_STEPS}, size)
    assert log == {"closed0": True, "opened": True, "same_place": True, "label": "一覧を閉じる", "on_top": True, "closed": True}


# 一覧を閉じたまま印を押したときのカード（page.js の PEEK）。#1 は答えと、答えのない追加のコメント #1-1 つき
CARD_BLOCK = json.dumps({"answers": [{"id": "c1", "n": 1, "slide": 2, "kind": "text", "quote": "二文目です", "comment": "なぜ？", "at": "t1",
                                      "text": "答えの文です。\n[式] a = \\frac{b}{c}"}],
                         "comments": [{"id": "c1", "n": 1, "slide": 2, "kind": "text", "quote": "二文目です", "start": 0, "end": 0, "prefix": "", "suffix": "",
                                       "comment": "なぜ？", "created": "2026-12-07T10:00:00.000Z",
                                       "replies": [{"id": "r1", "n": 1, "comment": "もう少し", "created": "2026-12-07T10:00:00.000Z"}]}]}, ensure_ascii=False)

CARD_STEPS = """const card=()=>!document.getElementById('cm-peek').hidden,lsOpen=()=>document.body.classList.contains('panel-open'),pk=document.getElementById('cm-peek');
  const mk=()=>document.querySelector('mark.cm-hl[data-id="c1"]');
  const tap=(x,y)=>{const t=document.elementFromPoint(x,y)||document.body,o={bubbles:true,clientX:x,clientY:y,pointerId:1,isPrimary:true};
    t.dispatchEvent(new PointerEvent('pointerdown',o));t.dispatchEvent(new PointerEvent('pointerup',o))};
  await sleep(300);if(lsOpen()){document.getElementById('cm-open').click();await sleep(300)}
  document.getAnimations().forEach(a=>a.finish());await sleep(50);   /* 閉じる動き（一覧のすべり）を終わらせる。画面なしのブラウザでは動きが進まないことがある（paper-live-diagram の CI で起きた） */
  log.unread0=!document.getElementById('cm-new').hidden;mk().scrollIntoView({block:'center',behavior:'instant'});await sleep(100);
  mk().click();await sleep(300);
  log.card=card();log.list_closed=!lsOpen();log.sheet=pk.classList.contains('sheet');
  const r=pk.getBoundingClientRect(),D=document.documentElement;log.fits=r.left>=0&&r.top>=0&&r.right<=D.clientWidth+1&&r.bottom<=innerHeight+1&&D.scrollWidth<=D.clientWidth;
  log.on_top=[[r.left+20,r.top+40],[(r.left+r.right)/2,(r.top+r.bottom)/2],[r.right-20,r.bottom-10]].every(([x,y])=>!!(document.elementFromPoint(x,y)||document.body).closest('#cm-peek'));   /* ほかの物に隠れていない */
  log.where=[r.left,r.top,r.right,r.bottom,innerWidth,innerHeight,D.clientWidth,D.scrollWidth,scrollY,(document.elementFromPoint(r.left+20,r.top+40)||{}).className];
  log.parts=[!!pk.querySelector('.q'),pk.innerText.includes('答えの文です'),!!pk.querySelector('.ans-b math'),pk.querySelectorAll('.rp').length,pk.innerText.includes('まだ答えていません')];
  log.seen=document.getElementById('cm-new').hidden;log.marked=mk().classList.contains('peek');
  tap(r.left+20,r.top+40);await sleep(100);log.inside_kept=card();
  tap(2,60);await sleep(100);log.outside_closed=!card();
  mk().click();await sleep(200);mk().click();await sleep(200);log.again_closed=!card();
  mk().click();await sleep(200);document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));await sleep(100);log.esc_closed=!card();
  document.getElementById('cm-mode').click();const t=mk().firstChild,g=document.createRange();g.setStart(t,0);g.setEnd(t,2);getSelection().removeAllRanges();getSelection().addRange(g);
  mk().dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));mk().click();await sleep(300);
  log.select_writes=document.getElementById('cm-pop').classList.contains('open')&&!card();
  document.querySelector('#cm-pop .cancel').click();document.getElementById('cm-mode').click();await sleep(100);
  mk().click();await sleep(200);pk.querySelector('.pk-list').click();await sleep(300);
  log.to_list=lsOpen()&&!card()&&!!document.querySelector('#cm-list .cm-item.sel[data-id="c1"]');
  mk().click();await sleep(200);log.list_open_no_card=!card();"""


@pytest.mark.parametrize("size", ["375,800", "1280,800"])
def test_mark_shows_a_card_when_the_list_is_closed(tmp_path, size):
    """一覧を閉じたまま本文の印を押すと、一覧は開かずに、その場でコメントと AI の答えのカードが出る（スマホの幅は下から出て、はみ出さない）。
    中身は一覧と同じ（選んだ文・コメント・組んだ式・追加のコメント・答えが無ければ「まだ答えていません」）。開くと答えを「見た」にする（印の色が変わる）。
    カードの中を押しても閉じず、外を押す・同じ印をもう一度・Esc で閉じる。コメントモードで印の上の文を選んだときは、新しいコメントを書く。
    「一覧で開く」で一覧のそのコメントへ。一覧が開いているあいだは、今までどおり一覧へ（カードは出ない）"""
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file", answers=CARD_BLOCK), encoding="utf-8")
    log = run_tap_page(html, LIST_JS % {"steps": CARD_STEPS}, size)
    where = log.pop("where")   # 落ちたときに見る：カードの位置（左・上・右・下）・画面の幅と高さ・中の幅・ページの幅・スクロール・カードの中を押した所の要素
    assert log == {"unread0": True, "card": True, "list_closed": True, "sheet": size.startswith("375"), "fits": True, "on_top": True,
                   "parts": [True, True, True, 1, True], "seen": True, "marked": True, "inside_kept": True, "outside_closed": True,
                   "again_closed": True, "esc_closed": True, "select_writes": True, "to_list": True, "list_open_no_card": True}, (log, where)


def test_card_words_and_print():
    """カードの言葉は日英そろい（paper-live-diagram と同じ文）。印刷には出さない。カードの中の #12 は、一覧を開かずにそのコメントのカードへ"""
    js = nh.page_part("page.js")
    assert "if(panelOpen()){selectItem(t.dataset.id);return}" in js and "if(rf.closest('#cm-peek')){peekGo((f.r||f.c).id);return}" in js
    assert re.search(r"@media print\{[^\n]*\.cm-peek[,{]", nh.page_part("style.css"))
    assert (nh.WORDS_JA["pk_list"], nh.WORDS_JA["pk_none"]) == ("一覧で開く", "まだ答えていません")
    assert all(k in nh.WORDS_EN for k in nh.WORDS_JA if k.startswith("pk_"))


# 読み込み直し。1回目：番号で2枚目へ飛び（番地に #s2 が付く）、3枚目の途中まで送って読み込み直す。2回目：同じ段落が同じ高さにあるか
RELOAD_STEPS = """const p=()=>document.querySelectorAll('section')[2].querySelector('.notes p'),top=()=>p().getBoundingClientRect().top;
  if(!sessionStorage.getItem('ph')){await sleep(700);document.querySelectorAll('nav a')[1].click();go(1);await sleep(300);
    scrollBy({top:top()-250,behavior:'instant'});sessionStorage.setItem('ph',top());location.reload();await sleep(1e7)}
  await sleep(700);log.hash=location.hash;log.off=Math.abs(top()-sessionStorage.getItem('ph'))<=2;log.moved=scrollY>300;log.cur=cur;"""


@pytest.mark.parametrize("longer", [False, True])
def test_reload_starts_where_the_reader_was(tmp_path, longer):
    """読み込み直すと、見ていた段落が同じ高さにある（前は番地の #s2 が勝ち、2枚目の頭へ戻った）。作り直しで上の枚が長くなっても、同じ段落から"""
    items = [(t, a, b, f"{i}枚目の段落。") for i, (t, a, b, _) in enumerate(ITEMS)]
    html = tmp_path / "01_題_原稿.html"
    page = nh.build_html(DECK, items, ["", "", ""], page_id="00ff00ff12345678", mode="file").replace("</head>", "<style>section{min-height:900px}</style></head>")
    if longer:   # 2回目に開いたときだけ、1枚目が長い
        page = page.replace("<body", "<script>if(sessionStorage.getItem('ph'))document.documentElement.insertAdjacentHTML('beforeend','<style>#s1{min-height:1500px!important}</style>')</script><body", 1)
    html.write_text(page, encoding="utf-8")
    log = run_tap_page(html, LIST_JS % {"steps": RELOAD_STEPS})
    assert log == {"hash": "#s2", "off": True, "moved": True, "cur": 2}, log


CLICK_STEPS = """const E=(t,k,x,y)=>t.dispatchEvent(new MouseEvent(k,{bubbles:true,cancelable:true,button:0,clientX:x,clientY:y})),wr=()=>document.querySelector('#cm-pop').classList.contains('open');
  await sleep(300);document.getElementById('cm-mode').click();const t=document.querySelector('.shot');t.style.minHeight='200px';t.scrollIntoView({block:'center',behavior:'instant'});await sleep(100);
  const r=t.getBoundingClientRect(),x=r.left+r.width*.3,y=r.top+r.height*.3;
  E(t,'mousedown',x,y);E(t,'mousemove',x+2,y+2);E(t,'mouseup',x+2,y+2);E(t,'click',x+2,y+2);await sleep(200);
  log.click=wr()||!!document.querySelector('.cm-rect.tmp');
  E(t,'mousedown',x,y);E(t,'mousemove',x+60,y+40);E(t,'mouseup',x+60,y+40);E(t,'click',x+60,y+40);await sleep(200);log.drag=wr()&&!!document.querySelector('.cm-rect.tmp');"""


def test_click_alone_does_not_start_a_comment(tmp_path):
    """コメントモードでスライドをクリックしただけでは、コメントを始めない（枠も残さない）。ドラッグで囲んだときだけ始まる"""
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file"), encoding="utf-8")
    assert run_tap_page(html, LIST_JS % {"steps": CLICK_STEPS}) == {"click": False, "drag": True}


# カードの大きさと、つかんで動かす（page.js の PEEK の「つかんで動かす」）。%(sel)s：カードの元の印、%(top)s：カードの上の端の下限（上の欄の下）
DRAG_STEPS = """const pk=document.getElementById('%(card)s'),card=()=>!pk.hidden,B=()=>pk.getBoundingClientRect(),D=document.documentElement;
  const mk=()=>document.querySelector('%(sel)s'),PD=(t,type,x,y)=>t.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,clientX:x,clientY:y,pointerId:1,isPrimary:true,button:0}));
  const drag=async(x0,y0,x1,y1)=>{PD(pk.querySelector('.pk-k'),'pointerdown',x0,y0);PD(document,'pointermove',(x0+x1)/2,(y0+y1)/2);PD(document,'pointermove',x1,y1);PD(document,'pointerup',x1,y1);await sleep(100)};
  await sleep(300);if(%(open)s){document.getElementById('cm-open').click();await sleep(300)}
  document.getAnimations().forEach(a=>a.finish());await sleep(50);   /* 一覧を閉じる動きを終わらせる（画面なしのブラウザでは進まないことがある） */
  mk().scrollIntoView({block:'center',behavior:'instant'});await sleep(100);mk().click();await sleep(300);
  let r=B();const k=pk.querySelector('.pk-k').getBoundingClientRect(),x0=k.left+10,y0=k.top+k.height/2;
  log.size=r.width<=Math.min(600,innerWidth)+1&&r.height<=innerHeight*.67+1;
  log.where=[r.left,r.top,r.right,r.bottom,innerWidth,innerHeight,D.clientWidth,pk.className];
  if(pk.classList.contains('sheet')){await drag(x0,y0,x0,y0-200);const q=B();log.sheet_fixed=card()&&Math.abs(q.top-r.top)<1}
  else{log.wide=r.width>=560;
    await drag(x0,y0,x0-200,y0-60);let q=B();log.moved=card()&&Math.abs(q.left-(r.left-200))<2&&q.top<r.top;
    await drag(x0-190,y0-60,-2000,-2000);q=B();log.in_screen=card()&&q.left>=0&&q.top>=%(top)s&&q.right<=D.clientWidth+1&&q.bottom<=innerHeight+1;
    await drag(q.left+20,q.top+10,q.left+120,q.top+90);r=B();
    pk.querySelector('a.rf').click();await sleep(300);q=B();log.ref_kept=card()&&Math.abs(q.left-r.left)<2&&Math.abs(q.top-r.top)<2;
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));await sleep(100);
    mk().click();await sleep(300);q=B();log.back_by_mark=card()&&[...mk().getClientRects()].some(m=>Math.abs(q.top-(m.bottom+8))<3||Math.abs(q.bottom-(m.top-8))<3)}"""


@pytest.mark.parametrize("size", ["375,800", "1280,800"])
def test_card_is_large_and_can_be_moved(tmp_path, size):
    """カードは幅 600px・高さ画面の2/3まで（広い画面では 560px 以上の幅）。上の欄をつかんでドラッグすると、ウィンドウのように動き、
    画面の外・上の欄へは出ない。動かしているあいだは閉じない。カードの中の #番号で替わっても動かした位置のまま、別に印から開き直すと印のそばに出る。
    スマホの幅（下から出るシート）は動かない。paper-live-diagram と同じ動き"""
    html = tmp_path / "01_題_原稿.html"
    block = CARD_BLOCK.replace("答えの文です。", "答えの文です。#1-1 も見てください。")
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file", answers=block), encoding="utf-8")
    steps = DRAG_STEPS % {"card": "cm-peek", "sel": 'mark.cm-hl[data-id="c1"]', "open": "document.body.classList.contains('panel-open')",
                          "top": "document.querySelector('header').getBoundingClientRect().bottom"}
    log = run_tap_page(html, LIST_JS % {"steps": steps}, size)
    where = log.pop("where")   # 落ちたときに見る：カードの位置（左・上・右・下）・画面の幅と高さ・中の幅・カードの class
    want = {"size": True, "sheet_fixed": True} if size.startswith("375") else \
        {"size": True, "wide": True, "moved": True, "in_screen": True, "ref_kept": True, "back_by_mark": True}
    assert log == want, (log, where)


# カードを出したあとに中身が伸びる（答えの図があとから読みこまれる・ライブで答えが入る）とき。印を画面の下寄りに置いて開く
GROW_STEPS = """const pk=document.getElementById('cm-peek'),D=document.documentElement,mk=()=>document.querySelector('mark.cm-hl[data-id="c1"]');
  await sleep(300);if(document.body.classList.contains('panel-open')){document.getElementById('cm-open').click();await sleep(300)}
  document.getAnimations().forEach(a=>a.finish());document.querySelector('main').style.paddingTop='900px';
  mk().scrollIntoView({block:'center',behavior:'instant'});await sleep(100);const y=mk().getClientRects()[0];
  mk().dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:y.left+3,clientY:y.top+3}));await sleep(200);
  const h0=pk.offsetHeight,box=document.createElement('div');box.style.height='900px';pk.querySelector('.pk-b').appendChild(box);
  await sleep(300);refitPeek();   /* 画面なしのブラウザでは ResizeObserver が来ないことがあるので、自分でも呼ぶ */
  const r=pk.getBoundingClientRect();log.grew=pk.offsetHeight>=h0&&pk.querySelector('.pk-b').scrollHeight>900;log.fits=r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=D.clientWidth;
  log.where=[r.left,r.top,r.right,r.bottom,innerWidth,innerHeight,h0];"""


@pytest.mark.parametrize("size", ["1280,800", "1000,480"])
def test_card_stays_in_the_window_when_its_content_grows(tmp_path, size):
    """カードは、出したあとに中身が伸びても（図の読みこみ・ライブの答え）画面からはみ出さない。前は、伸びる前の高さで置いたまま下へ伸びた"""
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file", answers=CARD_BLOCK), encoding="utf-8")
    log = run_tap_page(html, LIST_JS % {"steps": GROW_STEPS}, size)
    where = log.pop("where")
    assert log == {"grew": True, "fits": True}, (log, where)
    assert "new ResizeObserver" in nh.page_part("page.js")


REPLY_STEPS = """const pk=document.getElementById('cm-peek'),pop=document.getElementById('cm-pop'),mk=()=>document.querySelector('mark.cm-hl[data-id="c1"]'),wr=()=>pop.classList.contains('open');
  const tap=t=>{const b=t.getBoundingClientRect(),o={bubbles:true,clientX:b.left+5,clientY:b.top+5,pointerId:1,isPrimary:true};t.dispatchEvent(new PointerEvent('pointerdown',o));t.dispatchEvent(new PointerEvent('pointerup',o))};
  await sleep(300);if(document.body.classList.contains('panel-open')){document.getElementById('cm-open').click();await sleep(300)}
  mk().click();await sleep(200);pk.querySelector('.rp-add').click();await sleep(200);log.both=wr()&&!pk.hidden;
  const ta=pop.querySelector('textarea');tap(ta);await sleep(100);log.kept=wr()&&!pk.hidden;
  ta.value='カードから';pop.querySelector('.ok').click();await sleep(200);
  log.added=!wr()&&!pk.hidden&&pk.querySelectorAll('.rp').length===2&&pk.innerText.includes('カードから')&&!document.body.classList.contains('panel-open');
  document.getElementById('cm-mode').click();const t=document.createTreeWalker(pk.querySelector('.ans-b'),NodeFilter.SHOW_TEXT).nextNode(),g=document.createRange();
  g.setStart(t,0);g.setEnd(t,2);getSelection().removeAllRanges();getSelection().addRange(g);t.parentNode.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));await sleep(200);
  log.part=wr()&&!pk.hidden&&pop.querySelector('.q').textContent==='答え';"""


@pytest.mark.parametrize("size", ["375,800", "1280,800"])
def test_follow_up_can_be_written_from_the_card(tmp_path, size):
    """一覧を開かずに、カードの「＋ コメントを足す」から追加のコメントを書ける。書くあいだも足したあとも、カードは出たまま。
    コメントモードでカードの答えの文を選ぶと、その部分への追加のコメントになる（一覧と同じ）"""
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, ITEMS, ["", "", ""], page_id="00ff00ff12345678", mode="file", answers=CARD_BLOCK), encoding="utf-8")
    assert run_tap_page(html, LIST_JS % {"steps": REPLY_STEPS}, size) == {"both": True, "kept": True, "added": True, "part": True}


NAV_STEPS = """const on=()=>[...document.querySelectorAll('nav a')].findIndex(a=>a.classList.contains('on')),secs=[...document.querySelectorAll('section')];
  secs.forEach(s=>s.style.minHeight='900px');   /* 本物の枚の高さ（図の無い試しの枚は低く、2枚が見える形にならない） */
  const sc=()=>dispatchEvent(new Event('scroll'));   /* 画面なしのブラウザ（CI）ではスクロールの知らせが来ないことがあるので、自分で送る */
  await sleep(1200);window.scrollTo({top:0,behavior:'instant'});sc();await sleep(500);log.top=on();
  secs[1].scrollIntoView({block:'start',behavior:'instant'});sc();await sleep(500);log.second=on();
  log.two_visible=secs.filter(s=>{const r=s.getBoundingClientRect();return Math.min(r.bottom,innerHeight)-Math.max(r.top,0)>r.height/2}).length>=2;"""


def test_number_mark_goes_to_the_topmost_visible_slide(tmp_path):
    """縦に長い画面で2枚が半分以上見えているとき、上の番号の印は一番上の枚に付く（前は、最後に知らせの来た下の枚に付き、2枚目を見ているのに3が光った）"""
    items = ITEMS + [("T", f"枚{i}", "", "原稿。") for i in range(4, 8)]
    html = tmp_path / "01_題_原稿.html"
    html.write_text(nh.build_html(DECK, items, [""] * len(items), page_id="00ff00ff12345679", mode="file"), encoding="utf-8")
    log = run_tap_page(html, LIST_JS % {"steps": NAV_STEPS}, "1280,1600")
    assert log == {"top": 0, "second": 1, "two_visible": True}, log


def test_answers_add_can_wait_for_the_next_in_the_same_call(tmp_path, capfd, monkeypatch):
    """ライブの1件は3回の呼び出しで回す（下書きと図を書く → 図を見る → 入れて待つ）。--wait は入れたらそのまま live_wait.py で次を待つ。
    ✘ のときは何も入れず、待たない（下書きを直す番）。呼ぶたびに会話を読み直すので、回数がそのまま使用量になる"""
    w, html = setup(tmp_path, [comment(1)])
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1), comment(2, text="二つ目の問い")]), ensure_ascii=False))
    monkeypatch.setattr(lw, "alive", lambda port, work: True)
    (w / aa.DRAFT).write_text(json.dumps({"#9": "番号が無い"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w), "--wait", "5"]) == 1
    out = capfd.readouterr().out
    assert "✘" in out and "次を待つ" not in out and "二つ目の問い" not in out
    (w / aa.DRAFT).write_text(json.dumps({"#1": "答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w), "--wait", "5"]) == 0
    out = capfd.readouterr().out
    assert "取りこんだ：1 件（#1）" in out and "まだ答えていないコメント 1 件（#2）" in out and "二つ目の問い" in out
    assert out.index("取りこんだ") < out.index("二つ目の問い")
    assert "answers_add.py --wait" in out                                       # 次の答え方も、入れて待つ形で出る
    # 全部答えたら、待って時間切れ（失敗ではない）
    (w / aa.DRAFT).write_text(json.dumps({"#2": "二つ目の答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w), "--wait", "1"]) == 0
    assert capfd.readouterr().out.splitlines()[-1].startswith("まだ来ていません")


def test_comments_show_the_whole_script_of_their_slide(tmp_path, capfd):
    """まだ答えていない枚は、その枚の原稿の全文を出す（担当が答える前に原稿を読みに行く呼び出しを省く）。--all では出さない"""
    from pptx import Presentation
    w, html = setup(tmp_path, [comment(1)])
    prs = Presentation()
    for _title, _h, _b, notes in ITEMS:
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        sl.notes_slide.notes_text_frame.text = notes
    prs.save(str(html.with_name("01_題_スライド.pptx")))
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1)]), ensure_ascii=False))
    assert lw.main([str(w), "--no-server", "--timeout", "5"]) == 0
    out = capfd.readouterr().out
    assert "この枚の原稿：一文目です。 / 二文目です。" in out and "表紙の原稿" not in out
    import comments_read
    comments_read.main([str(livelib.live_path(w)), "--out", str(w / "comments"), "--all", "--no-move"])
    assert "この枚の原稿" not in capfd.readouterr().out


def test_text_first_then_the_figure_with_a_notice(tmp_path, capsys):
    """ライブは文を先に出し、図はあとから足す（読む人は文をすぐ読める）。--fig-later の答えには印が付き、ページに「図はこのあと足します」と出る。
    --fig で図を足すと印が外れ、答えの時刻が変わって未読に戻る"""
    w, html = setup(tmp_path, [comment(1), comment(2)])
    (w / aa.DRAFT).write_text(json.dumps({"#1": "先に文。", "#2": "図の無い答え。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w), "--fig-later"]) == 0
    out = capsys.readouterr().out
    assert "図を待っている答え：#1・#2" in out
    a = aa.load_answers(w)
    assert a["c1"]["figlater"] is True and a["c1"]["text"] == "先に文。"
    rows = {r["id"]: r for r in aa.page_rows(w, a)}
    assert rows["c1"]["figlater"] is True and "img" not in rows["c1"]                 # ページ（ライブのサーバーも page_rows）に印が渡る
    assert aa.read_page_answers(html)["c1"]["figlater"] is True
    at0 = a["c1"]["at"]
    (w / "ans").mkdir()
    Image.new("RGB", (300, 100), "white").save(w / "ans" / "g.png")
    time.sleep(1.1)
    assert aa.main([str(w), "--fig", "#1", "g", "--alt", "左右の管"]) == 0
    out = capsys.readouterr().out
    a = aa.load_answers(w)
    assert "figlater" not in a["c1"] and a["c1"]["fig"] == "ans/g.png" and a["c1"]["at"] != at0
    assert "図を待っている答え：#2" in out                                             # まだ足していない答えは言い続ける
    # 図を付けずに入れ直せば、印は外れる
    (w / aa.DRAFT).write_text(json.dumps({"#2": "図は要らなかった。"}, ensure_ascii=False), encoding="utf-8")
    assert aa.main([str(w), "--replace"]) == 0
    assert "figlater" not in aa.load_answers(w)["c2"] and "図を待っている" not in capsys.readouterr().out


def test_page_shows_the_figure_later_notice():
    js = (SKILL / "assets" / "notes_page" / "page.js").read_text(encoding="utf-8")
    assert "a.figlater&&!a.img" in js and "L.fig_later" in js
    assert nh.WORDS_JA["fig_later"] and nh.WORDS_EN["fig_later"]


def deck_with_notes(html, notes):
    from pptx import Presentation
    prs = Presentation()
    for n in notes:
        prs.slides.add_slide(prs.slide_layouts[6]).notes_slide.notes_text_frame.text = n
    prs.save(str(html.with_name("01_題_スライド.pptx")))


def test_live_reading_keeps_the_deck_closed_while_it_is_unchanged(tmp_path, capfd, monkeypatch):
    """ライブで1件ごとにデッキを開き直さない（開くのに1秒近くかかる）：各枚の文は置き場の控え（deck_texts.json）から読み、
    デッキが変わったら開き直す"""
    import comments_read
    _, html = setup(tmp_path)
    w = livelib.store_dir(html)      # ライブで渡すのは置き場（コメント/<ページの名前>/）
    (w / "comments").mkdir(parents=True)
    deck_with_notes(html, ["表紙の原稿。", "一文目です。"])
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1)]), ensure_ascii=False))
    args = [str(livelib.live_path(w)), "--out", str(w / "comments"), "--no-move"]
    comments_read.main(args)
    assert (w / comments_read.TEXTS_NAME).exists() and "この枚の原稿：一文目です。" in capfd.readouterr().out

    def no_open(prs):
        raise AssertionError("デッキを開き直した")
    monkeypatch.setattr(nh, "slide_texts", no_open)
    comments_read.main(args)
    assert "この枚の原稿：一文目です。" in capfd.readouterr().out
    monkeypatch.undo()
    time.sleep(0.05)
    deck_with_notes(html, ["表紙の原稿。", "直した原稿です。"])       # デッキを作り直した → 開き直して、新しい原稿を出す
    comments_read.main(args)
    assert "この枚の原稿：直した原稿です。" in capfd.readouterr().out


def test_waiting_for_the_next_does_not_load_pptx_or_pillow(tmp_path):
    """answers_add.py --wait → live_wait.py → comments_read.py は1つのプロセスで走り、デッキが変わっていなければ
    python-pptx も Pillow も読みこまない（読みこみだけで1秒ほどかかり、1件ごとの待ちが延びていた）"""
    import comments_read
    _, html = setup(tmp_path)
    w = livelib.store_dir(html)      # ライブで渡すのは置き場（コメント/<ページの名前>/）
    (w / "comments").mkdir(parents=True)
    deck_with_notes(html, ["表紙の原稿。", "一文目です。"])
    livelib.write_atomic(livelib.live_path(w), json.dumps(export(html, [comment(1)]), ensure_ascii=False))
    comments_read.main([str(livelib.live_path(w)), "--out", str(w / "comments"), "--no-move"])   # 前の件で控えができている
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import live_wait; "
            "r = live_wait.main([sys.argv[2], '--no-server', '--timeout', '5']); "
            "print('MODS', r, 'pptx' in sys.modules, 'PIL' in sys.modules)")
    p = subprocess.run([sys.executable, "-c", code, str(SKILL / "scripts"), str(w)], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert "この枚の原稿：一文目です。" in p.stdout, p.stdout + p.stderr
    assert "MODS 0 False False" in p.stdout, p.stdout + p.stderr


def test_figure_size_is_read_from_the_png_header(tmp_path):
    """答えの図の幅と高さは PNG の頭から読む（入れるたびに Pillow を読みこまない）。PNG でないときだけ Pillow で開く"""
    Image.new("RGB", (321, 123), "white").save(tmp_path / "a.png")
    Image.new("RGB", (40, 30), "white").save(tmp_path / "b.jpg")
    assert aa.png_size((tmp_path / "a.png").read_bytes()) == [321, 123]
    assert aa.png_size((tmp_path / "b.jpg").read_bytes()) is None
    assert aa.data_url("a.png", tmp_path / "a.png")[1] == [321, 123]
    assert aa.data_url("b.jpg", tmp_path / "b.jpg")[1] == [40, 30]
