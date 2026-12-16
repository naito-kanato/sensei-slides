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
import threading
import time
import urllib.error
import urllib.request

import pytest
from PIL import Image

import answers_add as aa
import live_server as ls
import live_wait as lw
import livelib
import notes_html as nh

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
    """ライブの部分は http://localhost… のときだけ動く。ファイルをじかに開いたページ（file://）では、何も送らず、何も読みに行かない"""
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
    """「コメントの回答を再開して」でライブを始めたとき、ファイルのページで書き出した分にまだ答えていないコメントがあれば、先に拾う"""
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
    """1回を渡すとき・「コメントの回答を再開して」のときの案内は、既定でライブ。設定「コメントへの答え：書き出し」なら今までどおり"""
    import next_step
    monkeypatch.chdir(tmp_path)
    work = tmp_path / "_work" / "X講座_01"
    work.mkdir(parents=True)
    h = next_step.handoff_text(work)
    assert "live_server.py _work/X講座_01 --detach" in h and "『コメントの回答を再開して』" in h and "『書き出し』してから" in h
    assert "新しい会話で『次の回を作って』" in h and "ライブにできないとき" in h
    assert next_step.main([str(work / "質問回答")]) == 0
    out = capsys.readouterr().out
    assert "live_server.py" in out and "live_wait.py" in out and "回答の担当1人を起動" in out
    (work / "memo.md").write_text("# 設計メモ\n\n## オプション\n\n| オプション | 今の値 |\n|---|---|\n| コメントへの答え | 書き出し |\n", encoding="utf-8")
    h = next_step.handoff_text(work)
    assert "live_server.py" not in h and "新しい会話で『コメントの回答を再開して』" in h
    assert next_step.main([str(work / "質問回答")]) == 0
    assert "live_server.py" not in capsys.readouterr().out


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


def test_notes_html_marks_the_page_with_the_work_folders_id(tmp_path):
    """notes_html.py は、デッキの回の作業フォルダの印をページに入れる（回答デッキは、その下の 質問回答 から同じ回の印）。
    作業フォルダの無いデッキは印なし"""
    (tmp_path / "_work" / "題").mkdir(parents=True)
    (tmp_path / "_work" / "題" / "質問回答").mkdir()
    deck = tmp_path / "題_スライド.pptx"
    v = nh.page_mark(deck)
    assert v and v == livelib.page_id(tmp_path / "_work" / "題") and nh.page_mark(tmp_path / "題_質問回答_スライド.pptx") == v
    other = tmp_path / "x"
    other.mkdir()
    assert nh.page_mark(other / "無い_スライド.pptx") == ""
