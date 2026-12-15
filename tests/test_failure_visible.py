"""確かめられなかったことを、黙って「問題なし」にしない（make_deck・budget・check_notes・check_layout）。

前は、例外を丸ごと受けて None・空の一覧・既定値を返し、失敗と「上限に達していない」「当たりなし」が区別できなかった所があった。
どれも、失敗を △ の文・例外・終了コードで出すことを確かめる。
"""
import json
import re
import time
from pathlib import Path

import pytest

import budget
import check_layout as cl
import check_notes
import make_deck

ROOT = Path(__file__).resolve().parents[1]


# ---- PowerPoint で描けなかった理由は、エラーの文（OS の言語で変わる）でなく終了コードで分ける

@pytest.mark.parametrize("code, text, word", [
    (2, "", "サンドボックス"),
    (3, "", "開けない"),
    (4, "", "起動できなかった"),
    (1, "Exception from HRESULT: 0x80070005", "サンドボックス"),   # スクリプトが動く前に止められた：番号は言語によらない
])
def test_powerpoint_failure_reason_by_exit_code(code, text, word):
    assert word in make_deck.why_pp_failed(code, text), (code, text)


@pytest.mark.parametrize("text", ["アクセスが拒否されました。", "Zugriff verweigert", "ファイルを開けません"])
def test_powerpoint_failure_reason_ignores_localized_messages(text):
    """言語ごとのエラーの文では理由を決めない（終了コード 1 なら、理由の分からない失敗として出す）。"""
    assert make_deck.why_pp_failed(1, text) == "PowerPoint で描けなかった（終了コード 1）"


def test_render_check_ps1_uses_the_same_exit_codes():
    """render_check.ps1 が返す番号と make_deck.PP_EXIT が食い違わない（片方だけ変えると、理由が入れ替わって出る）。"""
    ps1 = (ROOT / "scripts" / "render_check.ps1").read_text(encoding="utf-8-sig")
    assert "return 2" in ps1 and "-2147024891" in ps1, "アクセスの拒否（0x80070005）は 2"
    assert "@($_, 3)" in ps1, "Presentations.Open の失敗は 3"
    assert "Stop-Render $_ 4" in ps1, "PowerPoint を起動できないのは 4"
    assert sorted(make_deck.PP_EXIT) == [2, 3, 4]


def test_python_render_failure_keeps_its_output(monkeypatch, tmp_path):
    """新しい描画が落ちたら、隠していた途中の出力の最後の行を理由に添える。"""
    def broken(pptx, out):
        print("slide 3: 図形の大きさがマイナス")
        raise ValueError("negative extent")
    monkeypatch.setattr(make_deck.render_check_py, "render", broken)
    ok, bad = make_deck.render_py(tmp_path / "x.pptx", tmp_path / "render")
    assert ok is False
    assert "ValueError: negative extent" in bad[0]
    assert any("図形の大きさがマイナス" in line for line in bad[1:])


# ---- トークンの上限：記録が読めないのと、上限に達していないのを分ける

def _work(tmp_path):
    w = tmp_path / "_work" / "X講座_01"
    w.mkdir(parents=True)
    return w


def test_tokens_guard_reports_unreadable_records(monkeypatch, tmp_path):
    w = _work(tmp_path)

    def unreadable(work):
        raise ValueError("壊れた行")
    monkeypatch.setattr(budget, "window_rows", unreadable)
    with pytest.raises(ValueError):
        budget.check_tokens(w)            # 前は None（上限に達していない）を返していた
    stop, note = budget.tokens_guard(w)
    assert stop is None
    assert note.startswith("△") and "確かめられなかった" in note and "ValueError: 壊れた行" in note


def test_tokens_guard_is_quiet_under_the_cap(tmp_path):
    assert budget.tokens_guard(_work(tmp_path)) == (None, None)


def test_tokens_guard_stops_over_the_cap(monkeypatch, tmp_path):
    w = _work(tmp_path)
    monkeypatch.setattr(budget, "window_rows", lambda work: [])
    monkeypatch.setattr(budget, "token_usage", lambda work, rows=None: {"Codex": budget.TOKEN_CAPS["Codex"] + 1})
    stop, note = budget.tokens_guard(w)
    assert stop.startswith("✘ トークンの上限") and note is None


# ---- 原稿の確認：pptx を開けないときは黙って本文の手当てを省かない

@pytest.mark.parametrize("content", [None, b"not a zip file"])
def test_slide_texts_raises_when_the_pptx_cannot_be_read(tmp_path, content):
    p = tmp_path / "deck.pptx"
    if content is not None:
        p.write_bytes(content)
    with pytest.raises(check_notes.UNREADABLE):
        check_notes.slide_texts(p)


def test_check_notes_import_leaves_stdout_alone():
    """import しただけでは、呼び手の標準出力や sys.path を変えない（変えるのは単独で走らせたときの main だけ）。"""
    src = (ROOT / "scripts" / "check_notes.py").read_text(encoding="utf-8")
    top = src.split("\ndef ", 1)[0]
    assert "reconfigure" not in top and "sys.path" not in top
    assert not hasattr(check_notes, "CHARS_PER_MIN")   # 読み上げの速さは language.per_min の1か所


# ---- make_deck のほかの確かめ：確かめられなかったら △ の行で出す

def test_flow_check_failure_is_a_warning(monkeypatch, tmp_path):
    def broken(pptx):
        raise KeyError("rId9")
    monkeypatch.setattr(make_deck.check_layout, "flow_reading", broken)
    assert make_deck.flow_rows(tmp_path / "deck.pptx") == [("△", "原稿の流れ図の向き", "確かめられなかった（KeyError: 'rId9'）")]


def test_line_diffs_says_when_it_cannot_compare(tmp_path):
    (tmp_path / "a.json").write_text("{", encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"shapes": []}), encoding="utf-8")
    out = make_deck.line_diffs(tmp_path / "a.json", tmp_path / "b.json")
    assert len(out) == 1 and out[0].startswith("行数を比べられなかった")


# ---- check_layout の --brief は引数（モジュールの変数を書き換えない。同じ処理の次の呼び出しに残らない）

def test_layout_brief_is_an_argument(tmp_path, capsys):
    shapes = [{"slide": 1, "name": "TextBox 2", "type": 17, "left": 72, "top": 140, "width": 400, "height": 200, "ph": None,
               "text": "入力の量と出力の量", "tl": 77, "tt": 143, "tw": 390, "th": 194, "lines": 1, "paras": 1, "size": 20}]
    f = tmp_path / "shapes.json"
    f.write_text(json.dumps({"slideWidth": 960, "slideHeight": 540, "slides": 1, "shapes": shapes}, ensure_ascii=False), encoding="utf-8")
    cl.main(str(f), brief=True)
    brief_out = capsys.readouterr().out
    cl.main(str(f))
    full_out = capsys.readouterr().out
    assert not hasattr(cl, "BRIEF")
    assert "スライドごとの一覧" not in brief_out
    assert "スライドごとの一覧" in full_out, "brief の呼び出しのあとも、ふつうの呼び出しは一覧を出す"


# ---- 完成後のレビューが始まった時刻は1か所（回数と --final の両方が使う）

def test_final_before_review_is_not_counted_after_review(tmp_path):
    """レビュー担当の起動の記録が無くても、review.md を作る前の --final は、レビューのあとの段階では使っていない扱い。
    （前は、起動の記録が無いと「レビューのあと」の始まりが空になり、仕上げの段の --final まで数えていた）"""
    fmt = lambda s: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(s))   # noqa: E731
    t0 = time.time() - 3600
    (tmp_path / "build_log.jsonl").write_text(json.dumps({"t": fmt(t0), "sig": [], "final": True}) + "\n", encoding="utf-8")
    rv = tmp_path / "review.md"
    rv.write_text("判定", encoding="utf-8")
    stage = make_deck.run_budget(tmp_path)[0]
    assert stage == "完成後のレビューのあとの直し"
    assert make_deck.final_used(tmp_path, stage) is False
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", make_deck.review_started(tmp_path))
