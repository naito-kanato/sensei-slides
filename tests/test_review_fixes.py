"""見直しで見つかった、誤って出る所の直し：設計の段の作業メモの語・流れ図の向き・TODO の印・本文の図・戻す穴の「なし」・先送りの数え方・構成案の残す△。
どれも、誤って出ていた入力が出ないことと、本当の当たりが出続けることの両方を見る。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_layout  # noqa: E402
import check_memo  # noqa: E402
import check_notes  # noqa: E402
import next_step  # noqa: E402


def _hit(t):
    return bool(check_memo.DESIGN_WORK_MEMO.search(check_memo._design_spoken(t, False)))


def test_design_work_memo_skips_audience_words():
    for t in ["カードの4つは、第1回で見た性質です。", "この効果は、まだ実験では確認できていません。", "お手元の資料にはありませんが、",
              "表から2行だけを抜き出します。", "TODOリストを毎朝3つに絞ります。", "メールでは、書き手が相手を想像します。",
              "※（資料外の補足）手元の資料には無いが、", "<!-- ノートへ：図の左から読む -->本文です。"]:
        assert not _hit(t), t


def test_design_work_memo_keeps_work_words():
    for t in ["この数字の元の表は確認できていません。", "TODO 数字を入れる", "制作のカードの3枚目に回す", "手元の資料には無いので補います。",
              "出典の表はまだ確認できていません。", "ノートへ：ここで図を指す"]:
        assert _hit(t), t


def test_production_work_memo_is_unchanged():
    assert check_notes.WORK_MEMO.search("カードの4つは")   # 制作の段は前のまま（本当の当たりを落とさない）


def test_todo_mark_only_scaffold_marks():
    for t in ["TODO", "TODO 題名", "  TODO 一言2", "本文\nTODO", "前提の一言\r⇒ TODO 確かめた結果", "入力 | TODO 値", "電圧 → TODO 右"]:
        assert check_layout.TODO_MARK.search(t), t
    for t in ["TODOリストを3つに", "コードの TODO コメントを残す"]:
        assert not check_layout.TODO_MARK.search(t), t


def test_flow_reading_skips_inner_reading_and_single_arrow():
    assert check_layout.FLOW_MIN_ARROWS == 2
    for s in ["左の従来の箱を、上から順に読んでください。", "本文を左から読んだら、右の図の箱を上から見てください。", "矢印の左の条件を、上から順に見てください。"]:
        assert check_layout.INNER_READ.search(s), s
    assert not check_layout.INNER_READ.search("流れ図を左から見てください。")


def test_body_care_skips_figure_inside():
    assert not check_notes.BODY_CARE.search("→ 本文の図に「入力電圧と出力電圧と電流の向き」")
    assert check_notes.BODY_CARE.search("→ 本文に「電圧は押す力の差」")


def test_returned_holes_keep_rows_with_nashi_inside(tmp_path):
    rv = tmp_path / "memo_review.md"
    rv.write_text("## 設計に戻す穴\n- [5] 事実が要る\n\n## 根\nR1\n\n## 設計に戻す穴\n- [3] 根R1：前置きなしで使える山越えの像を先に1枚\n- 戻す穴はなし\n", encoding="utf-8")
    rows = next_step.returned_holes(rv, tmp_path / "memo.md")
    assert rows == ["- [5] 事実が要る", "- [3] 根R1：前置きなしで使える山越えの像を先に1枚"]


def test_deferred_skips_past_and_duplicates():
    secs = {1: "答えは12枚目で出します。", 2: "その問いの答えは12枚目で出します。", 3: "1990年代後半に、実験で確かめられました。",
            4: "このあとで、図を見ます。", 5: "測定の後で、値を確かめます。"}
    assert len(check_memo.deferred(secs)) == 1
    assert len(check_memo.deferred({1: "答えは12枚目で出します。", 2: "理由は9枚目で見ます。"})) == 2
