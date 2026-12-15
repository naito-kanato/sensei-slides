"""設計の段の検査（check_memo）に前倒しした検査：原稿の作業メモの ✘・原稿の先送り・要点の文章調・止まった検査の知らせ・終わりの一文。
後の段（制作の原稿の検査・描画の検査）で見つかっていた問題を、設計の担当が直せる段で先に出す。"""
import shutil
from pathlib import Path

import check_memo
import scaffold

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "course" / "_work" / "AI活用講座_01"


def _work(tmp_path, script: dict) -> Path:
    w = tmp_path / "_work" / "X講座_01"
    w.mkdir(parents=True)
    (w / "script.md").write_text("".join(f"## {n}\n{t}\n\n" for n, t in script.items()), encoding="utf-8")
    return w


def _rows(n=6):
    return [{"#": k, "役割": "本文"} for k in range(1, n + 1)]


def _items(res):
    return {item: (mark, msg) for mark, item, msg in res}


FILL = "部品の数と全体の重さの関係を、表の数字で確かめます。"


def test_work_memo_in_script_is_stopped_at_design(tmp_path, monkeypatch):
    """制作の段の原稿の検査が ✘ にする作業メモ（WORK_MEMO）は、設計の段でも ✘。設計の段だけの言い方（「私の概算」など）は △ のまま。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    w = _work(tmp_path, {1: FILL, 2: FILL + "この数字の元の表は確認できていません。", 3: FILL + "これは私の概算です。"})
    out = _items(check_memo.script_checks(w, _rows(3), "", "memo"))
    mark, msg = out["原稿の作業メモ"]
    assert mark == "✘" and "確認できていません」" in msg and "3「私の概算」" in msg   # 両方の言い方を1行に

    w2 = _work(tmp_path / "b", {1: FILL, 2: FILL + "これは私の概算です。"})
    assert _items(check_memo.script_checks(w2, _rows(2), "", "memo"))["原稿の作業メモ"][0] == "△"

    w3 = _work(tmp_path / "c", {1: FILL, 2: FILL + "\n※（メモ）元の表は確認できていません"})   # 読み上げないメモの行（scaffold が外す）
    assert "原稿の作業メモ" not in _items(check_memo.script_checks(w3, _rows(2), "", "memo"))


def test_work_memo_in_talk_script(tmp_path, monkeypatch):
    """発表の原稿も同じ（「私の概算です」は発表者が言ってよいので出さない。作業メモは ✘）。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    w = _work(tmp_path, {1: FILL + "これは私の概算です。", 2: FILL})
    assert "原稿の作業メモ" not in _items(check_memo.script_checks(w, _rows(2), "", "outline"))
    w2 = _work(tmp_path / "b", {1: FILL, 2: FILL + "TODO 数字を入れる"})
    assert _items(check_memo.script_checks(w2, _rows(2), "", "outline"))["原稿の作業メモ"][0] == "✘"


def test_two_deferred_answers_warn(tmp_path, monkeypatch):
    """答え・中身をあとの枚へ回す文が2つ以上なら △（あとへ回してよいのは筋の問いの1つだけ）。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    two = {1: FILL + "この問いの答えは6枚目で出します。", 2: FILL + "この差の理由は、あとで見ます。", 3: FILL}
    out = _items(check_memo.script_checks(_work(tmp_path, two), _rows(6), "", "memo"))
    assert out["原稿の先送り"][0] == "△" and "1「この問いの答えは6枚目で出します。」" in out["原稿の先送り"][1]
    assert "2「この差の理由は、あとで見ます。」" in out["原稿の先送り"][1]


def test_one_deferral_and_bridges_pass(tmp_path, monkeypatch):
    """筋の問いの1つだけの先送り・次の枚へのつなぎ・「最後に、〜に答えます」は数えない。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    ok = {1: FILL + "この問いの答えは6枚目で出します。", 2: FILL + "この差の理由は3枚目で見ます。",
          3: FILL + "次の枚で、表の残りを見ます。", 4: FILL + "最後に、冒頭の問いに答えます。"}
    out = _items(check_memo.script_checks(_work(tmp_path, ok), _rows(6), "", "memo"))
    assert "原稿の先送り" not in out
    assert check_memo.deferred({2: "その理由は、のちほど詳しく見ます。"}) == [(2, "その理由は、のちほど詳しく見ます。")]
    assert check_memo.deferred({2: "あとで分かったことがあります。"}) == []   # 「あとで」でも、答えを回す言い方でなければ数えない


def test_prose_points_warn():
    """本文の要点が文で書かれている行（読点のある行か20字以上）は △。名詞句・見出し・限定の語尾・短い言い切りは出さない。"""
    rows = [{"#": 2, "役割": "本文", "本文の形": "ラベル", "本文の要点": "重さ：部品の数を増やすと、全体の重さが増える／例：10個で2倍"},
            {"#": 3, "役割": "本文", "本文の形": "ラベル", "本文の要点": "倍の関係：部品の数を倍にすると全体の重さもおよそ倍になる"}]
    res = check_memo.prose_points(rows)
    assert res and res[0][:2] == ("△", "要点の文章調")
    assert "2 行" in res[0][2] and "[2]" in res[0][2] and "[3]" in res[0][2] and "字数は減らさない" in res[0][2]


def test_noun_phrases_headings_hedges_pass():
    rows = [{"#": 2, "役割": "本文", "本文の形": "ラベル", "本文の要点": "重さ：部品の数の増加 ⇒ 全体の重さの増加"},
            {"#": 3, "役割": "本文", "本文の形": "ラベル", "本文の要点": "数が増えると重さも増える：部品10個で2倍"},   # 見出しは数えない
            {"#": 4, "役割": "本文", "本文の形": "ラベル", "本文の要点": "例外：部品を足すと、重さが減ることがある"},   # 限定の語尾は残す
            {"#": 5, "役割": "本文", "本文の形": "ラベル", "本文の要点": "比例：数に比例して増える"},                   # 短い言い切り
            {"#": 6, "役割": "まとめ", "本文の形": "ラベル", "本文の要点": "重さ：部品の数を増やすと、全体の重さが増える"}]   # 本文の枚だけ
    assert check_memo.prose_points(rows) == []
    assert check_memo.point_lines("ラベル", "重さ：{r:部品の数の増加}") == [("重さ：", True), ("部品の数の増加", False)]


def _course(tmp_path):
    (tmp_path / "X講座").mkdir()
    (tmp_path / "X講座" / "00_README.md").write_text("# X講座\n\n## 学習者とゴール\n\n- 学習者：初学者\n- 軽さ：軽量\n", encoding="utf-8")
    w = tmp_path / "_work" / "X講座_01"
    w.mkdir(parents=True)
    for f in ("memo.md", "script.md", "data_1.md"):
        shutil.copy(EXAMPLE / f, w / f)
    return w


def test_a_stopped_check_is_shown_and_the_rest_runs(tmp_path, monkeypatch):
    """検査の途中で例外が出たら、その項目の名前と例外の一言を「・」の行で出す（✘ にはしない）。ほかの検査は続ける。"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    w = _course(tmp_path)
    s = (w / "script.md").read_text(encoding="utf-8")
    (w / "script.md").write_text(s.replace("## 2\n", "## 2\nこの数字の元の表は確認できていません。\n", 1), encoding="utf-8")

    def broken(*a, **k):
        raise RuntimeError("見積もりが壊れた")

    monkeypatch.setattr(scaffold, "fit_marks", broken)
    monkeypatch.setattr(check_memo, "term_order", broken)
    res = check_memo.check(w / "memo.md")
    dots = {item: msg for mark, item, msg in res if mark == "・"}
    assert "検査が途中で止まった" in dots["入りの見込み"] and "RuntimeError: 見積もりが壊れた" in dots["入りの見込み"]
    assert "用語の初出" in dots
    assert not any(mark == "✘" and item in ("入りの見込み", "用語の初出") for mark, item, _ in res)
    assert ("✘", "原稿の作業メモ") in {(mark, item) for mark, item, _ in res}   # 後ろの検査（原稿）は止まらずに走る
    assert check_memo.guarded([], "x", lambda: [("✔", "x", "y")]) == [("✔", "x", "y")]


def test_prose_check_runs_in_work_folders_only(tmp_path, monkeypatch):
    """要点の文章調は作業フォルダの設計メモで出す（同梱の見本とその写しのテストでは見ずに「・ 見ていない」の1行：見本はこの検査より前に作った）。"""
    w = _course(tmp_path)
    monkeypatch.setattr(scaffold, "fit_marks", lambda work: [])
    monkeypatch.setattr(check_memo, "prose_points", lambda srows: [("△", "要点の文章調", "x")])
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    assert ("△", "要点の文章調") in {(m, i) for m, i, _ in check_memo.check(w / "memo.md")}
    monkeypatch.setenv("SENSEI_SKIP_EXAMPLE_COPY", "1")
    assert {(m, i) for m, i, _ in check_memo.check(w / "memo.md") if i == "要点の文章調"} == {("・", "要点の文章調")}   # 飛ばしたことは言う


def test_the_end_line_does_not_name_the_next_stage(tmp_path, monkeypatch, capsys):
    """終わりの一文は行き先（制作など）を言わず、行き先は「次：」の行（next_step）だけが言う。"""
    import next_step
    memo = tmp_path / "memo.md"
    memo.write_text("# 設計メモ：x\n", encoding="utf-8")
    monkeypatch.setattr(next_step, "steps_for", lambda work: (None, "推論距離の担当へ"))
    for res, want, nxt in (([("✘", "a", "b")], "✘ が 1 件。直してから先へ", False),
                           ([("△", "a", "b")], "△ が 1 件。直すか理由を書いてから先へ", True),
                           ([], "✘・△ なし。次の手順へ進んでよい", True)):
        monkeypatch.setattr(check_memo, "check", lambda m, r=res: list(r))
        check_memo.main([str(memo)])
        out = capsys.readouterr().out
        assert want in out and "制作に回" not in out
        assert ("次：推論距離の担当へ" in out) == nxt
