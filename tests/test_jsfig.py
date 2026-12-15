"""答えに付ける動かせる図（つまみ・▶ で動く図。references/jsfig.md）。

- answers_add.py：答えの js（ans/名前.js）を取りこみ、ページの答えの欄に図のスクリプトの中身（jsrc）と、描画部品（"jsfig"）を入れる。
  描画部品は、動かせる図のある答えがあるときだけ。js には同じ名前の止まった図（fig）が要る
- 確かめる前の印：--fig で js だけを付けると「まだ確かめていない」。止まった図ができたあと、同じ --fig で印が外れる
- 動かせる図を囲んだ追加のコメント：つまみの値（knobs）を答えの組に写し、comments_read.py が「そのときのつまみ」と、そのときの絵から切り抜きを出す
- ライブ：/live/jsfig.js で部品を渡し、図のスクリプトが変わると /live/state が変わる
- jsfig_check.py：手順書の例が描ける・誤りの行を言う・ブラウザが無ければ知らせて止まる（ブラウザの要る確かめは、無ければ飛ばす）
"""
import base64
import io
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

import answers_add as aa
import comments_read
import jsfig_check as jc
import notes_html as nh
from test_inline_answers import comment, draft, page_answers, setup
from test_live import call, live  # noqa: F401（live はフィクスチャ）

ROOT = Path(__file__).resolve().parents[1]
SWING = ("PF.reg('swing',{w:6,h:3,params:[{id:'t',label:'時間',min:0,max:1,step:0.01,value:0.3,show:false},"
         "{id:'a',label:'強さ',min:0.2,max:1,step:0.01,value:0.6}],play:{id:'t',sec:4},"
         "draw(g,p){g.seg(0.5,1.5,0.5+5*p.t,1.5+p.a,{col:g.COL.blue,lw:g.LW.curve});g.label(3,2.6,'ばね',{fs:14});}});\n")
BROWSER = bool(jc.find_browsers())
need_browser = pytest.mark.skipif(not BROWSER, reason="Edge も Chrome も無い")


def block(html):
    return json.loads(aa.BLOCK.search(html.read_text(encoding="utf-8")).group(2))


def put(w, name, js=True, png=True):
    (w / "ans").mkdir(exist_ok=True)
    if js:
        (w / "ans" / f"{name}.js").write_text(SWING.replace("'swing'", f"'{name}'"), encoding="utf-8")
    if png:
        Image.new("RGB", (600, 300), "white").save(w / "ans" / f"{name}.png")


def test_js_answer_goes_into_the_page_with_the_drawing_parts(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1), comment(2)])
    draft(w, {"#1": "そう。"})
    assert aa.main([str(w)]) == 0
    assert "jsfig" not in block(html)           # 動かせる図が無いうちは、描画部品を入れない
    put(w, "swing")
    time.sleep(0.05)
    draft(w, {"#2": {"text": "（動かせる図）▶ を押すと動く。", "fig": "ans/swing.png", "js": "ans/swing.js", "alt": "動かせる図。ばねが伸びる"}})
    assert aa.main([str(w)]) == 0
    out = capsys.readouterr().out
    assert "まだ確かめていない" not in out
    a = aa.load_answers(w)["c2"]
    assert a["js"] == "ans/swing.js" and a["fig"] == "ans/swing.png"
    got = page_answers(html)["c2"]
    assert got["jsrc"] == SWING and got["js"] == "ans/swing.js" and got["img"].startswith("data:image/png")
    lib = block(html)["jsfig"]
    assert lib.startswith("/* 動かせる図") and "var PF=" in lib and lib == aa.LIB.read_text(encoding="utf-8")
    assert "</script" not in html.read_text(encoding="utf-8").split('id="cm-answers"')[1].split("</script>")[0]   # 欄の中で閉じない
    # 作り直しても（前のページから引き継いでも）、図のスクリプトと部品は残る
    w.joinpath(aa.STORE).unlink()
    keep = aa.read_page_answers(html)
    again = json.loads(aa.page_block(None, keep))
    assert again["answers"][1]["jsrc"] == SWING and "jsfig" in again


def test_draft_js_needs_its_still_figure(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1), comment(2), comment(3), comment(4)])
    put(w, "swing", png=False)
    put(w, "other", js=False)
    draft(w, {"#1": {"text": "答え。", "js": "ans/swing.js", "alt": "動かせる図。"},
              "#2": {"text": "答え。", "js": "ans/none.js", "fig": "ans/other.png", "alt": "動かせる図。"},
              "#3": {"text": "答え。", "js": "ans/swing.js", "fig": "ans/other.png", "alt": "動かせる図。"},
              "#4": {"text": "答え。", "js": "ans/swing.js", "fig": "ans/other.png"}})
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "#1：動かせる図には止まった図（fig）も付ける（jsfig_check.py が ans/swing.png を作る）" in out
    assert "#2：動かせる図のファイルが無い：ans/none.js" in out
    assert "#3：js（ans/swing.js）と fig（ans/other.png）の名前が違う" in out
    assert "#4：図に alt" in out
    assert not (w / aa.STORE).exists()


def test_unchecked_mark_comes_and_goes(tmp_path, capsys):
    """ライブで先に出す：--fig で js だけを付けると「まだ確かめていない」。止まった図ができたら、同じ --fig で外れる"""
    w, html = setup(tmp_path, [comment(1)])
    draft(w, {"#1": "先に文だけ。"})
    assert aa.main([str(w)]) == 0
    put(w, "swing", png=False)
    capsys.readouterr()
    assert aa.main([str(w), "--fig", "#1", "swing", "--alt", "動かせる図。ばねが伸びる"]) == 0
    out = capsys.readouterr().out
    assert "WARN #1：まだ確かめていない動かせる図（ans/swing.js）" in out and "まだ確かめていない動かせる図 1 枚：#1 ans/swing.js" in out
    a = aa.load_answers(w)["c1"]
    assert a["js"] == "ans/swing.js" and not a["fig"] and a["text"] == "先に文だけ。"
    assert aa.unchecked_js(aa.load_answers(w)) == [("#1", "ans/swing.js")]
    got = page_answers(html)["c1"]
    assert got["jsrc"] == SWING and "img" not in got and "jsfig" in block(html)
    # 確かめた（止まった図ができた）あと、同じ --fig で印が外れる
    put(w, "swing", js=False)
    assert aa.main([str(w), "--fig", "#1", "swing"]) == 0
    out = capsys.readouterr().out
    assert "まだ確かめていない" not in out and "図を付けた：#1（ans/swing.png・ans/swing.js）" in out
    assert aa.unchecked_js(aa.load_answers(w)) == [] and page_answers(html)["c1"]["img"].startswith("data:image/png")
    # js を直したのに確かめ直していなければ WARN
    js = w / "ans" / "swing.js"
    js.write_text(SWING + "// 直した\n", encoding="utf-8")
    t = time.time() + 5
    os.utime(js, (t, t))
    assert aa.main([str(w), "--fig", "#1", "swing"]) == 0
    assert "swing.js を直したあと、まだ確かめていない" in capsys.readouterr().out


def test_page_code_for_moving_figures():
    """ページの側：部品と図を1回ずつ動かす・一覧で止まった図を置きかえる・大きく見る・囲んだときの絵とつまみ・ライブで部品を読む"""
    h = nh.build_html("T", [("T", "", "", "原稿。")], [""])
    for part in ("function jsLib(", "function jsReg(", "function mountJs(", "PF.mount(", "PF.snap(", "PF.pause(", "PF.build(",
                 "'/live/jsfig.js'", "class=\"jsbig\"", ".jsctl{", "L.js_wait", "knobs:sn.knobs"):
        assert part in h, part
    assert '"jsfig": "動かせる図"' in h and '"knobs": "そのときのつまみ："' in h
    en = nh.build_html("T", [("T", "", "", "Script.")], [""], lang="English")
    assert '"jsfig": "Interactive figure"' in en
    assert "var PF=" not in h      # 答えの無いページに部品は入らない


def test_reply_on_a_moving_figure_keeps_the_knobs(tmp_path, capsys, monkeypatch):
    w, html = setup(tmp_path, [comment(1)])
    put(w, "swing")
    draft(w, {"#1": {"text": "（動かせる図）", "fig": "ans/swing.png", "js": "ans/swing.js", "alt": "動かせる図。ばね"}})
    assert aa.main([str(w)]) == 0
    buf = io.BytesIO()
    Image.new("RGB", (480, 240), (30, 90, 160)).save(buf, "PNG")
    snap = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    data = json.loads((w / "comments" / "comments.json").read_text(encoding="utf-8"))
    data["comments"][0]["replies"] = [{"id": "r1", "n": 1, "comment": "ここで止まるのはなぜ？", "created": "2026-12-07T11:00:00",
                                       "of": "#1", "on": "fig", "rect": [0.2, 0.2, 0.3, 0.3], "snap": snap, "snapwh": [480, 240],
                                       "knobs": "時間=0.50、強さ=0.80"}]
    exp = tmp_path / "AI01_題_コメント.json"
    exp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(comments_read, "DL", tmp_path / "dl")
    monkeypatch.setattr("sys.argv", ["comments_read.py", str(exp), "--out", str(w / "comments")])
    capsys.readouterr()
    comments_read.main()
    out = capsys.readouterr().out
    assert "そのときのつまみ（動かせる図）：時間=0.50、強さ=0.80" in out
    crop = w / "comments" / "c1-1_ans.png"
    assert crop.exists() and "前の答え：（動かせる図）（動かせる図 ans/swing.js）" in out
    with Image.open(crop) as im:     # 止まった図（白）ではなく、囲んだときの絵（青）から切り抜く
        assert im.convert("RGB").getpixel((im.width // 2, im.height // 2)) == (30, 90, 160)
    draft(w, {"#1-1": "つまみの強さが 0.8 のときは、ここで止まる。"})
    assert aa.main([str(w)]) == 0
    assert aa.load_answers(w)["r1"]["knobs"] == "時間=0.50、強さ=0.80" and page_answers(html)["r1"]["knobs"].startswith("時間")
    assert "snap" not in aa.load_answers(w)["r1"]      # 絵そのものは答えの組に写さない（重い）


def test_live_serves_the_parts_and_follows_script_edits(live):  # noqa: F811
    w, html, port, lv = live
    code, body = call(port, "/live/jsfig.js")
    assert code == 200 and b"var PF=" in body
    put(w, "swing")
    draft(w, {"#1": {"text": "（動かせる図）", "fig": "ans/swing.png", "js": "ans/swing.js", "alt": "動かせる図。ばね"}})
    assert aa.main([str(w)]) == 0
    s = call(port, "/live/state?doc=" + urllib.request.quote("第1回 題"))[1]
    a = s["answers"][0]
    assert a["jsrc"] == SWING and a["js"] == "ans/swing.js" and a["img"].startswith("/live/ans/swing.png")
    time.sleep(1.1)
    (w / "ans" / "swing.js").write_text(SWING.replace("'ばね'", "'のび'"), encoding="utf-8")   # 図だけ直す（答えは入れ直さない）
    s2 = call(port, "/live/state?doc=" + urllib.request.quote("第1回 題"))[1]
    assert s2["v"] != s["v"] and "'のび'" in s2["answers"][0]["jsrc"]


def doc_example():
    t = (ROOT / "references" / "jsfig.md").read_text(encoding="utf-8")
    js = re.search(r"```js\n(.*?)```", t, re.S).group(1)
    return re.search(r"PF\.reg\('([^']+)'", js).group(1), js


def test_no_browser_stops_with_a_note(tmp_path, monkeypatch, capsys):
    w = tmp_path / "質問回答"
    (w / "ans").mkdir(parents=True)
    name, js = doc_example()
    (w / "ans" / f"{name}.js").write_text(js, encoding="utf-8")
    monkeypatch.setattr(jc, "find_browsers", lambda: [])
    assert jc.main([str(w)]) == jc.NO_BROWSER
    assert "Edge も Chrome も見つからない" in capsys.readouterr().out
    assert not (w / "ans" / f"{name}.png").exists()
    assert jc.main([str(w), "無い名前"]) == 1


@need_browser
def test_doc_example_draws(tmp_path, capsys):
    """手順書（references/jsfig.md）の例が、そのまま描けて、WARN も出ない"""
    w = tmp_path / "_work" / "X_01" / "質問回答"
    (w / "ans").mkdir(parents=True)
    (w.parent / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    name, js = doc_example()
    (w / "ans" / f"{name}.js").write_text(js, encoding="utf-8")
    assert jc.main([str(w.parent)]) == 0          # 回の作業フォルダを渡しても、質問回答 を見る
    out = capsys.readouterr().out
    assert f"図: {name}" in out and "WARN" not in out
    with Image.open(w / "ans" / f"{name}.png") as im:
        assert im.width == 1440
    assert (w / "ans" / f"_js_{name}.jpg").exists()


@need_browser
def test_errors_point_at_the_line(tmp_path, capsys):
    w = tmp_path / "質問回答"
    (w / "ans").mkdir(parents=True)
    (w / "ans" / "bad.js").write_text("PF.reg('bad',{w:4,h:2,params:[],\n draw(g,p){ g.seg(0,0,1,1 }});\n", encoding="utf-8")
    (w / "ans" / "small.js").write_text("PF.reg('small',{w:4,h:2,params:[{id:'x',min:0,max:1,value:0.5}],"
                                         "draw(g,p){g.label(2,1,'小さい',{fs:10});g.seg(0,0,1,Math.sqrt(p.x-0.5));}});\n", encoding="utf-8")
    assert jc.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "✘ bad.js の 2 行目あたり" in out
    assert "14pt 未満の文字" in out and "数にならない座標" in out and (w / "ans" / "small.png").exists()


@need_browser
def test_page_turns_the_answer_figure_into_a_moving_one(tmp_path):
    """ファイルをじかに開いたページで、答えの図が canvas とつまみになる（外の部品は読まない）"""
    w, html = setup(tmp_path, [comment(1), comment(2)])
    put(w, "swing")
    draft(w, {"#1": {"text": "（動かせる図）", "fig": "ans/swing.png", "js": "ans/swing.js", "alt": "動かせる図。ばね"}, "#2": "文だけ。"})
    assert aa.main([str(w)]) == 0
    exe = jc.find_browsers()[0]
    with tempfile.TemporaryDirectory() as td:
        r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--window-size=1600,1000",
                            "--user-data-dir=" + td, "--virtual-time-budget=3000", "--dump-dom", html.as_uri()],
                           capture_output=True, timeout=120)
    dom = r.stdout.decode("utf-8", "replace")
    if not dom.strip():
        pytest.skip("ブラウザが何も返さなかった")
    assert re.search(r'<canvas class="ans-fig jsfig"[^>]*data-js="swing"', dom)
    assert dom.count('class="jsctl"') == 1 and 'type="range"' in dom and "jsplay" in dom
