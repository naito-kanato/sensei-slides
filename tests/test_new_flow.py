"""一言から渡すまでの流れの部品：描画の代わり・枠・ページとコメントのつながり。"""
import json
import re
import sys

import pytest
from paths import SKILL

import answers_add
import check_env
import comments_read
import livelib
import notes_html
import render as R

sys.path[:0] = [str(SKILL)]


def deck(frame, path, lang="ja-JP", cover=("題の1行目", "題の2行目"), section="段", title="この枚で言うこと", notes="原稿。"):
    f = frame(lang=lang)
    f.notes(f.cover(list(cover)), notes)
    f.notes(f.slide(section, title)[0], notes)
    f.save(path)
    return path


@pytest.fixture
def no_powerpoint(monkeypatch):
    monkeypatch.setattr(check_env, "has_powerpoint", lambda: False)


def test_draws_without_powerpoint(frame, tmp_path, no_powerpoint):
    ok, tool, bad = R.render(deck(frame, tmp_path / "a.pptx"), tmp_path / "png")
    assert ok and "使わない" in tool and not bad
    assert len(list((tmp_path / "png").glob("slide-*.png"))) == 2 and (tmp_path / "png" / "shapes.json").exists()


def test_check_reports_a_slide_without_notes(frame, tmp_path, no_powerpoint, monkeypatch, capsys):
    import check
    for notes, code in (("原稿。", 0), ("", 1)):
        p = deck(frame, tmp_path / "a.pptx", notes=notes)
        monkeypatch.setattr(sys, "argv", ["check.py", str(p), str(tmp_path / "png")])
        assert check.main() == code
        assert ("ノート欄に原稿が無い" in capsys.readouterr().out) == bool(code)


def page(tmp_path, name, title, lang):
    html = tmp_path / notes_html.language.sibling(tmp_path / f"{name}.pptx", "slides", "script").name
    if lang == "英語":
        html = tmp_path / f"{name}_script.html"
    items = [(title, "", "", "")]
    html.write_text(notes_html.build_html(title, items, [PIXEL], lang=lang), encoding="utf-8")
    return html


PIXEL = ""


@pytest.fixture(autouse=True)
def pixel():
    global PIXEL
    import base64
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (400, 225), "white").save(b, "JPEG")
    PIXEL = base64.b64encode(b.getvalue()).decode()


def test_two_line_title_is_the_title_the_browser_shows(tmp_path):
    """題に改行があると、ブラウザの document.title（空白1つ）と食い違い、ライブが始まらず、コメントが届かなかった"""
    assert livelib.deck_of(page(tmp_path, "題", "題の1行目\n題の2行目", "日本語")) == "題の1行目 題の2行目"


@pytest.mark.parametrize("lang,top", [("日本語", "コメント"), ("英語", "comments")])
def test_the_folder_of_one_page_points_to_its_store(tmp_path, lang, top):
    html = page(tmp_path, "T", "T", lang)
    assert livelib.qa_work(tmp_path) == livelib.store_dir(html) == tmp_path / top / "T"
    page(tmp_path, "U", "U", lang)
    assert livelib.qa_work(tmp_path) == tmp_path      # 2つあれば決めない


def test_region_comment_is_cut_from_the_page(frame, tmp_path, monkeypatch, capsys):
    """デッキの名前が <題>.pptx でも、その枚の原稿と、囲んだ所の切り抜きを出す"""
    deck(frame, tmp_path / "題.pptx", notes="一枚目の原稿。")
    html = page(tmp_path, "題", "題", "日本語")
    w = livelib.store_dir(html)
    c = {"id": "a", "n": 1, "slide": 1, "kind": "region", "rect": [0.1, 0.1, 0.5, 0.5], "comment": "ここは何？"}
    livelib.write_atomic(livelib.live_path(w), json.dumps({"format": "zemi-comments", "version": 1, "deck": "題", "html": str(html), "comments": [c]}))
    monkeypatch.setattr(sys, "argv", ["comments_read.py", str(livelib.live_path(w)), "--out", str(w / "comments"), "--no-move"])
    comments_read.main()
    out = capsys.readouterr().out
    assert "一枚目の原稿。" in out and (w / "comments" / "c1_s1.png").exists() and "切り抜き" in out


def test_the_next_worker_starts_from_zero(tmp_path, monkeypatch, capsys):
    """「交代」を出したら数を0に戻す（戻さないと、次の AI は1件答えるたびに交代になる）"""
    w = tmp_path / "コメント" / "題"
    w.mkdir(parents=True)
    answers_add.shift_set(w, answers_add.PER_WORKER)
    monkeypatch.setattr(answers_add, "run", lambda a: 0)
    assert answers_add.main([str(w), "--wait", "1"]) == 0
    assert "交代" in capsys.readouterr().out and answers_add.shift_count(w) == 0


def test_the_steps_name_only_files_that_exist():
    """手順書（*.md）が指すファイルが、スキルの中にある"""
    for md in SKILL.glob("*.md"):
        for name in re.findall(r"`?(?:<K>/|<S>/)([\w./一-龥ぁ-んァ-ヶ]+\.(?:py|md))", md.read_text(encoding="utf-8")):
            assert (SKILL / name).exists() or (SKILL / "scripts" / name).exists(), f"{md.name}：{name}"


def test_long_title_breaks_near_the_middle(frame, tmp_path):
    """英語の題は空白で、日本語の題は「、」で切る。1行に入る題は切らない。’ のあとが広くあかない"""
    f = frame(lang="en-US")
    one, _ = f.slide("Part", "Satellites only talk; your phone does the working out")
    two, a = f.slide("Part", "Why the satellites’ clocks have to be corrected for relativity before launch")
    f.save(tmp_path / "t.pptx")
    assert "\v" not in one.shapes.title.text_frame.text
    first, second = two.shapes.title.text_frame.text.split("\v")
    assert abs(len(first) - len(second)) < 12 and "’" not in first and a.y > 1.3
    s, _ = frame().slide("段", "超伝導の対の形は、探針を近づけたときの割れ方から、ここまで決められる")
    assert "、\v" in s.shapes.title.text_frame.text
