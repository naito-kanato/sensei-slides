import json
import re

import pytest
from PIL import Image

import answers_add as aa
import comments_read
import notes_html as nh

ITEMS = [("第1回 題", "", "", "表紙の原稿。"), ("T", "液面", "細い管ほど高い", "一文目です。\n二文目です。"),
         ("T", "確認問題", "", "")]


def comment(n, slide=2, kind="text", text="なぜ？", **kw):
    c = {"id": f"c{n}", "n": n, "slide": slide, "kind": kind, "comment": text, "created": "2026-12-07T10:00:00"}
    if kind == "text":
        c.update(quote="一文目", start=0, end=3, prefix="", suffix="です。")
    elif kind == "answer":
        c.update(q="1-1", quote="問いの文")
    else:
        c.update(rect=[0.1, 0.1, 0.2, 0.2])
    c.update(kw)
    return c


def setup(tmp_path, comments):
    """作業ディレクトリ tmp_path：講座フォルダの原稿HTMLと、_work/X講座_01/質問回答/comments/comments.json。"""
    course = tmp_path / "X講座"
    course.mkdir()
    html = course / "01_題_原稿.html"
    html.write_text(nh.build_html("第1回 題", ITEMS, ["", "", ""], [[], [], [("1-1", "問いの文")]]), encoding="utf-8")
    w = tmp_path / "_work" / "X講座_01" / "質問回答"
    (w / "comments").mkdir(parents=True)
    (w.parent / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    data = {"format": "zemi-comments", "version": 1, "deck": "第1回 題", "html": "/" + html.as_posix(), "comments": comments}
    (w / "comments" / "comments.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return w, html


def draft(w, d):
    (w / aa.DRAFT).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def page_answers(html):
    m = aa.BLOCK.search(html.read_text(encoding="utf-8"))
    return {a["id"]: a for a in json.loads(m.group(2)).get("answers", [])}


def test_add_puts_answers_into_the_page_and_keeps_old_ones(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1), comment(2, kind="region"), comment(3, slide=3, kind="answer", text="毛管現象")])
    (w / "ans").mkdir()
    Image.new("RGB", (400, 200), "white").save(w / "ans" / "f.png")
    draft(w, {"#1": "そう。細い管ほど液面が高い。\n※資料外：一般の物理", "c2": {"text": "図の左の管のこと。", "fig": "ans/f.png", "alt": "左右の管"}})
    assert aa.main([str(w)]) == 0
    out = capsys.readouterr().out
    assert "取りこんだ：2 件" in out and "まだ答えていないコメント：#3" in out
    got = page_answers(html)
    assert set(got) == {"c1", "c2"}
    assert got["c2"]["img"].startswith("data:image/png;base64,") and got["c2"]["w"] == 400
    assert got["c1"]["quote"] == "一文目" and got["c1"]["comment"] == "なぜ？"   # コメント本体も写す（ブラウザに無くても組が出る）
    assert json.loads((w / aa.DRAFT).read_text(encoding="utf-8")) == {}        # 取りこんだら下書きは空に
    # 2回目：確認問題の添削を足しても、前の答えは消えない
    draft(w, {"#3": "○ 合っている。毛管現象のこと。"})
    assert aa.main([str(w)]) == 0
    assert set(page_answers(html)) == {"c1", "c2", "c3"}
    assert "まだ答えていないコメント：なし" in capsys.readouterr().out


def test_errors_import_nothing(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1), comment(2)])
    draft(w, {"#1": "答え。", "#9": "無い番号", "#2": {"text": "図つき", "fig": ["a.png", "b.png"]}})
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "#9：その番号" in out and "図は1枚まで" in out and "何も取りこんでいない" in out
    assert not (w / aa.STORE).exists() and page_answers(html) == {}
    draft(w, {"#1": {"text": "図", "fig": "ans/none.png"}, "#2": ""})
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "図のファイルが無い" in out and "alt" in out and "答えが空" in out


def test_answering_again_needs_replace_and_long_answers_warn(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1)])
    draft(w, {"#1": "最初の答え。"})
    assert aa.main([str(w)]) == 0
    draft(w, {"#1": "一。二。三。四。五。六。七。"})
    assert aa.main([str(w)]) == 1 and "--replace" in capsys.readouterr().out
    assert aa.main([str(w), "--replace"]) == 0
    assert "WARN #1：答えが長い（7文" in capsys.readouterr().out
    assert page_answers(html)["c1"]["text"].startswith("一。")


def test_edited_comment_counts_as_unanswered(tmp_path):
    w, _ = setup(tmp_path, [comment(1)])
    draft(w, {"#1": "答え。"})
    aa.main([str(w)])
    answers = aa.load_answers(w)
    assert aa.unanswered([comment(1)], answers) == []
    assert [c["n"] for c in aa.unanswered([comment(1, text="やっぱり別の問い"), comment(2)], answers)] == [1, 2]


def test_comments_read_copies_the_export_and_skips_answered(tmp_path, capsys, monkeypatch):
    w, html = setup(tmp_path, [comment(1), comment(2, text="二つ目の問い")])
    draft(w, {"#1": "答え。"})
    aa.main([str(w)])
    exp = tmp_path / "AI01_題_コメント.json"
    exp.write_text((w / "comments" / "comments.json").read_text(encoding="utf-8"), encoding="utf-8")
    (w / "comments" / "comments.json").unlink()
    monkeypatch.setattr(comments_read, "DL", tmp_path / "dl")
    capsys.readouterr()
    monkeypatch.setattr("sys.argv", ["comments_read.py", str(exp), "--out", str(w / "comments")])
    comments_read.main()
    out = capsys.readouterr().out
    assert (w / "comments" / "comments.json").exists()
    assert "答え済みの 1 件は省いた" in out and "二つ目の問い" in out and "なぜ？" not in out
    monkeypatch.setattr("sys.argv", ["comments_read.py", str(exp), "--out", str(w / "comments"), "--all"])
    comments_read.main()
    assert "※答え済み" in capsys.readouterr().out


def test_page_has_the_sidebar_parts_and_english_words():
    ja = nh.build_html("Deck", ITEMS, ["", "", ""])
    assert '<script id="cm-answers" type="application/json">{"answers":[]}</script>' in ja
    assert 'id="cm-zoom"' in ja and 'id="cm-filt"' not in ja           # 一覧は paper-live-diagram の形（タブは無い）
    assert all(f'id="{k}"' in ja for k in ("cm-fold", "cm-unfold", "cm-new", "cm-todo", "cm-fs-dn", "cm-fs-up")) and '"badge": "添削あり"' in ja
    en = nh.build_html("Deck", ITEMS, ["", "", ""], lang="英語")
    assert '"answer": "Answer"' in en and "添削" not in en
    # 答えの JSON に </script> が入っても、ページの script を閉じない
    block = aa.page_block(None, {"x": {"id": "x", "n": 1, "slide": 1, "kind": "text", "comment": "</script>", "text": "a</script>b"}})
    assert "</script>" not in block and json.loads(block.replace("<\\/", "</"))["answers"][0]["text"] == "a</script>b"


