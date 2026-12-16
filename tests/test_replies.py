"""コメントへのコメント（追加のコメント #3-1。references/answer-deck.md「原稿HTMLのコメント機能」）。

書き出しの形は今までのコメントに replies を足しただけ（古い書き出しも読める）。答えのキーは "#3-1"。
- answers_add.py：#3-1 のキーで取りこみ、答えの組に追加のコメントの写しと、もとのコメントの写し（pc）を持つ
- 未回答の数え方：もとのコメントに答えていても、追加のコメントに答えていなければ「まだ」
- comments_read.py：「↳ 追加 #3-1【未回答】」と、前の答え・選んだ文・答えの図の切り抜き
- live_wait.py：追加のコメントも拾い、回答中の控えにその id を書く
- ページ：答えの欄に入り（別のブラウザでも出る）、#3-1 のリンクはその追加のコメントへ
"""
import json
import re
import shutil
import subprocess

import pytest
from PIL import Image

import answers_add as aa
import comments_read
import live_server as ls
import live_wait as lw
import livelib
import notes_html as nh
from test_inline_answers import ITEMS, comment, draft, page_answers, setup


def reply(n, text="まだ分からない", **kw):
    r = {"id": f"r{n}", "n": n, "comment": text, "created": "2026-12-07T11:00:00"}
    r.update(kw)
    return r


def with_replies(c, *rs):
    c["replies"] = list(rs)
    return c


def test_reply_keys_are_imported_and_carry_the_parent(tmp_path, capsys):
    w, html = setup(tmp_path, [with_replies(comment(1), reply(1, quote="細い管ほど", of="#1", on="ans")), comment(2)])
    draft(w, {"#1": "そう。細い管ほど液面が高い。"})
    assert aa.main([str(w)]) == 0
    out = capsys.readouterr().out
    assert "まだ答えていないコメント：#1-1・#2" in out      # もとのコメントに答えても、追加のコメントは残る
    draft(w, {"#1-1": "前の答えの「高い」は、管の外の液面より高いという意味。", "#2": "答え。"})
    assert aa.main([str(w)]) == 0
    out = capsys.readouterr().out
    assert "取りこんだ：2 件（#1-1・#2）" in out and "まだ答えていないコメント：なし" in out
    a = aa.load_answers(w)["r1"]
    assert a["kind"] == "reply" and a["n"] == 1 and a["rn"] == 1 and a["parent"] == "c1"
    assert a["comment"] == "まだ分からない" and a["quote"] == "細い管ほど" and a["of"] == "#1" and a["on"] == "ans"
    assert a["pc"]["id"] == "c1" and a["pc"]["comment"] == "なぜ？"          # もとのコメントの写し（ブラウザに無くても組が出る）
    got = page_answers(html)
    assert set(got) == {"c1", "c2", "r1"} and got["r1"]["rn"] == 1 and got["r1"]["pc"]["slide"] == 2
    assert aa.label(got["r1"]) == "#1-1" and aa.label(got["c1"]) == "#1"


def test_reply_errors_and_replace(tmp_path, capsys):
    w, html = setup(tmp_path, [with_replies(comment(1), reply(1))])
    draft(w, {"#1-2": "無い追加", "1-1": "番号に # が無くても引ける。"})
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "#1-2：その番号・id のコメントが書き出しに無い" in out and "1-1：" not in out
    draft(w, {"r1": "id でも引ける。"})
    assert aa.main([str(w)]) == 0
    draft(w, {"#1-1": "答え直し。"})
    assert aa.main([str(w)]) == 1 and "#1-1：前に答えたコメント" in capsys.readouterr().out
    assert aa.main([str(w), "--replace"]) == 0 and aa.load_answers(w)["r1"]["text"] == "答え直し。"
    # 答えたあとで追加のコメントの文を直したら、まだ答えていないに戻る
    cs = [with_replies(comment(1), reply(1, text="直した問い"))]
    assert aa.todo_labels(cs, aa.load_answers(w)) == ["#1", "#1-1"]
    assert [c["n"] for c in aa.unanswered(cs, aa.load_answers(w))] == [1]


def test_add_fig_to_a_reply_does_not_touch_the_parent(tmp_path):
    w, html = setup(tmp_path, [with_replies(comment(1), reply(1))])
    draft(w, {"#1": "もとの答え。", "#1-1": "追加への答え。"})
    assert aa.main([str(w)]) == 0
    (w / "ans").mkdir()
    Image.new("RGB", (300, 100), "white").save(w / "ans" / "g.png")
    assert aa.main([str(w), "--fig", "#1-1", "g", "--alt", "管の外と中の液面"]) == 0
    got = aa.load_answers(w)
    assert got["r1"]["fig"] == "ans/g.png" and not got["c1"].get("fig")


def test_old_exports_without_replies_still_work(tmp_path):
    cs = [comment(1), comment(2)]
    assert [k for k, _, _ in aa.entries(cs)] == ["#1", "#2"]
    assert aa.todo_labels(cs, {}) == ["#1", "#2"]
    # replies が空・壊れた項目は飛ばす
    assert [k for k, _, _ in aa.entries([with_replies(comment(1), "x")])] == ["#1"]


def test_comments_read_shows_replies_with_the_previous_answer_and_crop(tmp_path, capsys, monkeypatch):
    w, html = setup(tmp_path, [comment(1), comment(2, text="二つ目")])
    (w / "ans").mkdir()
    Image.new("RGB", (400, 200), "white").save(w / "ans" / "f.png")
    draft(w, {"#1": {"text": "そう。細い管ほど液面が高い。", "fig": "ans/f.png", "alt": "左右の管"}, "#2": "答え。"})
    assert aa.main([str(w)]) == 0
    data = json.loads((w / "comments" / "comments.json").read_text(encoding="utf-8"))
    data["comments"][0]["replies"] = [reply(1, "この枠の所が分からない", of="#1", on="fig", rect=[0.1, 0.2, 0.3, 0.4]),
                                      reply(2, "「高い」とは？", of="#1", on="ans", quote="液面が高い")]
    exp = tmp_path / "AI01_題_コメント.json"
    exp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(comments_read, "DL", tmp_path / "dl")
    capsys.readouterr()
    monkeypatch.setattr("sys.argv", ["comments_read.py", str(exp), "--out", str(w / "comments")])
    comments_read.main()
    out = capsys.readouterr().out
    assert "答え済みの 1 件は省いた" in out and "（#1-1・#1-2）" in out and "二つ目" not in out
    assert "↳ 追加 #1-1　id=r1　【未回答】" in out and "↳ 追加 #1-2　id=r2　【未回答】" in out
    assert "前の答え：そう。細い管ほど液面が高い。（図 ans/f.png）" in out       # 何が伝わらなかったかを見るため、全文で
    assert "選んだ文（#1 の答えの一部）：「液面が高い」" in out
    png = w / "comments" / "c1-1_ans.png"
    assert "選んだ範囲（#1 の答えの図の一部" in out and png.exists()           # 答えの図の切り抜き
    # 答えると、もう出ない
    draft(w, {"#1-1": "枠の所は管の外。", "#1-2": "外の液面より高いこと。"})
    assert aa.main([str(w)]) == 0
    capsys.readouterr()
    comments_read.main()
    assert "まだ答えていないコメントはありません" in capsys.readouterr().out


def test_live_wait_picks_up_replies(tmp_path, capfd):
    w, html = setup(tmp_path, [comment(1)])
    draft(w, {"#1": "答え。"})
    assert aa.main([str(w)]) == 0
    exp = json.loads((w / "comments" / "comments.json").read_text(encoding="utf-8"))
    exp["comments"][0]["replies"] = [reply(1, "追加の問い")]
    livelib.write_atomic(livelib.live_path(w), json.dumps(exp, ensure_ascii=False))
    capfd.readouterr()
    assert lw.main([str(w), "--no-server", "--timeout", "10"]) == 0
    out = capfd.readouterr().out
    assert "まだ答えていないコメント 1 件（#1-1）" in out and "↳ 追加 #1-1" in out and "追加の問い" in out
    assert livelib.read_working(w) == ["r1"]                         # ページに「回答中」と出す控えは、追加のコメントの id
    draft(w, {"#1-1": "追加への答え。"})
    assert aa.main([str(w)]) == 0
    assert lw.main([str(w), "--no-server", "--timeout", "1"]) == 0
    assert "まだ来ていません" in capfd.readouterr().out


def test_live_state_and_page_carry_reply_answers(tmp_path, monkeypatch):
    w, html = setup(tmp_path, [with_replies(comment(1), reply(1, of="#1", on="ans", quote="細い"))])
    draft(w, {"#1": "答え。", "#1-1": "追加への答え。"})
    assert aa.main([str(w)]) == 0
    lv = ls.Live(w, html)
    rows = {a["id"]: a for a in lv.snapshot()["answers"]}
    assert rows["r1"]["rn"] == 1 and rows["r1"]["parent"] == "c1" and rows["r1"]["of"] == "#1" and rows["r1"]["pc"]["n"] == 1
    # ページを作り直しても、追加のコメントへの答えを引き継ぐ
    import check_done as cd
    monkeypatch.setattr(cd, "find_work", lambda p: None)
    n, block = nh.carried_answers(html.with_name("01_題_スライド.pptx"), html)
    assert n == 3 and '"rn": 1' in block and '"parent": "c1"' in block     # 答え2件と、コメントの写し1件（追加はその中）


def page_js(answers=None, lang=None):
    page = nh.build_html("Deck", ITEMS, ["", "", ""], lang=lang, answers=answers)
    return page, re.findall(r"<script>(.*?)</script>", page, re.S)[-1]


def test_page_reply_parts():
    page, js = page_js()
    # 一覧の組の「＋ コメントを足す」・答えの図を囲む層・#3-1 のリンクは、その追加のコメントへ
    assert "rp-add" in js and '"add": "＋ コメントを足す"' in page
    assert 'class="ans-shot${jn?\' jsw\':\'\'}" data-k="${k}"' in js and "on:'fig',rect" in js and "on:onv,quote" in js
    assert re.search(r"const f=byKey\(rf\.dataset\.ref\);.*?showItem\(\(f\.r\|\|f\.c\)\.id\)\},true\);", js, re.S)
    # 書き出しは今までの形のまま（replies はコメントの中に入る）
    assert "comments:[...(list||C)].sort((p,q)=>p.slide-q.slide||p.n-q.n).map(({lost,...c})=>c)" in js
    # コメントの目次にも #3-1
    assert '<a class="c r st-${stOf(r)}' in js
    en, _ = page_js(lang="英語")
    words = json.loads(re.search(r"const L=(\{.*?\});", en).group(1))
    for k in ("reply", "add", "add_t", "of_ans", "of_fig", "of_cm", "added", "del_r", "del_with"):
        assert k in words and not re.search(r"[ぁ-んァ-ヶ一-龥]", words[k])


@pytest.mark.skipif(not shutil.which("node"), reason="node が無い")
def test_page_finds_replies_by_number_and_from_page_answers():
    """ページの部品を node でそのまま動かす：#3-1 の引き当て、ページに入っている答えだけでも、もとのコメントの下に出ること"""
    _, js = page_js()
    a, b = js.index("（REPLY-BEGIN）"), js.index("（REPLY-END）")
    part = js[js.rindex("/*", 0, a):js.index("*/", b) + 2]
    items = re.search(r"function items\(\)\{.*?return all\}", js, re.S).group(0)
    code = ("const L={of_ans:'{k} の答えの一部へ',ref_t:'go'};function esc(s){return String(s)};let IT=[],C,A;" + part + items + """
C=[{id:'c3',n:3,slide:2,kind:'text',comment:'q',replies:[{id:'r1',n:1,comment:'more',of:'#3',on:'ans'}]}];
A=[{id:'c3',n:3,slide:2,kind:'text',comment:'q',text:'a'},
   {id:'r9',n:5,rn:2,parent:'c5',slide:1,kind:'reply',comment:'old reply',pc:{id:'c5',n:5,slide:1,kind:'region',rect:[0,0,1,1],comment:'page only'},text:'b'}];
IT=items();
const out={ids:IT.map(c=>c.id),r31:(byKey('3-1')||{}).r&&byKey('3-1').r.id,r3:byKey('#3').c.id,none:byKey('3-9'),
  pr:RS(IT.find(c=>c.id==='c5')).map(r=>[r.id,r.n,!!r.page]),next5:nextRn(IT.find(c=>c.id==='c5')),
  any:findAny('r9')&&findAny('r9').c.id,of:ofHtml({of:'#3-1',on:'ans'})};
console.log(JSON.stringify(out))""")
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["ids"] == ["c3", "c5"] and out["r31"] == "r1" and out["r3"] == "c3" and out["none"] is None
    assert out["pr"] == [["r9", 2, True]] and out["next5"] == 3 and out["any"] == "c5"
    assert 'data-ref="3-1"' in out["of"] and ">#3-1</a> の答えの一部へ" in out["of"]
