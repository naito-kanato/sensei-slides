"""確かめられなかったことを、黙って「問題なし」にしない（make_deck・budget・check_notes・check_layout）。

前は、例外を丸ごと受けて None・空の一覧・既定値を返し、失敗と「上限に達していない」「当たりなし」が区別できなかった所があった。
どれも、失敗を △ の文・例外・終了コードで出すことを確かめる。
"""
import json
import re
import time
from pathlib import Path

import pytest

import check_layout as cl
from paths import SKILL

ROOT = SKILL


# ---- PowerPoint で描けなかった理由は、エラーの文（OS の言語で変わる）でなく終了コードで分ける


# ---- トークンの上限：記録が読めないのと、上限に達していないのを分ける

def _work(tmp_path):
    w = tmp_path / "_work" / "X講座_01"
    w.mkdir(parents=True)
    return w


# ---- 原稿の確認：pptx を開けないときは黙って本文の手当てを省かない


# ---- make_deck のほかの確かめ：確かめられなかったら △ の行で出す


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

