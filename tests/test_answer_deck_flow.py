"""質問回答のデッキの流れ（references/answer-deck.md）：作業フォルダ <回の作業フォルダ>/質問回答 で担当が起動できるか、
図が PowerPoint の部品（s.flow など）だけのデッキを、next_step と check_done が同じく「図は済み」とみるか。

AI活用講座 第1回の質問回答デッキ（2枚目は s.flow の流れ図）で、brief.py が「_work/ の直下に無い」で止まり、
next_step は figs.py を求めて「図がまだ」のまま進まず、check_done は中身の無い figs.py を ✘ にした（2と3が食い違った）。
"""
import pytest

import brief
import check_done as cd
import figdraft
import next_step

HEAD = ("# 質問回答：テスト\n\n## 構成\n\n"
        "| # | ●見出し | コメント | 元の枚 | 青帯（結論） | 図で見せるもの | 本文の要点 | ノートへ | 本文の形 | 役割 |\n"
        "|---|---|---|---|---|---|---|---|---|---|\n"
        "| 1 | 表紙 | — | — | — | — | 題／質問への回答 | — | — | 表紙 |\n")
FLOW = "| 2 | 確かめ方 | #1 どう確かめた？ | 3 | 1件ずつ探した | 流れ：流れ図：文献 → 検索 → 号を開く | 要点 | — | ラベル | 本文 |\n"
SCHEMATIC = "| 2 | 液面の高さ | #1 なぜ上がる？ | 3 | 細い管ほど高い | 仕組み：模式図：細い管と太い管の液面を左右に | 要点 | — | ラベル | 本文 |\n"

BUILD_FLOW = 'from pathlib import Path\nHERE = Path(__file__).resolve().parent\nFIG = HERE / "figs"\ns.flow(["文献", "検索", "号を開く"])\n'
PART_FIG = 's = deck.slide("T")\nif (FIG / "s02.png").exists(): s.figure_beside(FIG / "s02.png")\n'
EMPTY_FIGS = '"""図。この回は描く図が無い（流れ図は s.flow）。"""\nfrom figkit import save  # noqa: F401\n'


def qa_work(tmp_path, row=FLOW):
    """作業ディレクトリ tmp_path の _work/X講座_01/質問回答（answers.md だけ）。"""
    (tmp_path / "X講座").mkdir(parents=True)
    w = tmp_path / "_work" / "X講座_01" / "質問回答"
    w.mkdir(parents=True)
    (w.parent / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    (w / "answers.md").write_text(HEAD + row, encoding="utf-8")
    return w


def written(w, part=PART_FIG.replace("FIG", "XX").replace("figure_beside", "flow")):
    """制作役が書き終えた所：build.py・cards/02.md・parts/02.py。"""
    (w / "build.py").write_text(BUILD_FLOW, encoding="utf-8")
    (w / "cards").mkdir()
    (w / "cards" / "02.md").write_text("カード\n", encoding="utf-8")
    (w / "parts").mkdir()
    (w / "parts" / "02.py").write_text(part, encoding="utf-8")


def fig_step(w):
    out, nxt = next_step.steps_for(w)
    ok, _, msg = next(x for x in out if x[1].startswith("図"))
    return ok, msg, nxt


# 1. brief.py：<回の作業フォルダ>/質問回答 で起動できる

def test_brief_starts_roles_in_the_answer_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    w = qa_work(tmp_path)
    for role in ("制作役", "仕上げ役", "完成後のレビュー担当", "仕上げの直しの担当"):
        t = brief.build(role, "_work/X講座_01/質問回答", count=False)
        assert f"「{role}」です（講座の質問回答）" in t
        assert "作業フォルダ：_work/X講座_01/質問回答" in t
    assert "answers.md" in brief.build("完成後のレビュー担当", str(w), count=False)


def test_brief_still_stops_outside_work(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    w = tmp_path / "X講座" / "質問回答"   # 講座フォルダの中（_work/ の下でない）
    w.mkdir(parents=True)
    (w / "answers.md").write_text(HEAD + FLOW, encoding="utf-8")
    with pytest.raises(SystemExit, match="_work/ の直下に無い"):
        brief.build("制作役", str(w), count=False)


def test_brief_gives_figure_steps_only_when_there_is_a_figure_to_draw(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    flow = qa_work(tmp_path / "a")
    drawn = qa_work(tmp_path / "b", SCHEMATIC)
    assert "figdraft.py" not in brief.build("制作役", str(flow), count=False)
    assert "figdraft.py" in brief.build("制作役", str(drawn), count=False)


# 2・3. 描く図が無いデッキ：next_step と check_done が同じ判定（figdraft.needs_figs）

def test_needs_figs_reads_plan_then_build(tmp_path):
    flow, drawn = qa_work(tmp_path / "a"), qa_work(tmp_path / "b", SCHEMATIC)
    assert not figdraft.needs_figs(flow) and figdraft.needs_figs(drawn)   # 組む前は answers.md の表から
    written(flow)
    assert not figdraft.needs_figs(flow)
    (flow / "figs.py").write_text(EMPTY_FIGS, encoding="utf-8")
    assert not figdraft.needs_figs(flow)                                   # 中身の無い figs.py は描かない
    (flow / "parts" / "02.py").write_text(PART_FIG, encoding="utf-8")
    assert figdraft.needs_figs(flow)                                       # 図のファイルを読めば要る
    assert figdraft.draws("def f_s02():\n    pass\n") and not figdraft.draws(EMPTY_FIGS)


def test_next_step_passes_the_figure_step_without_figs_py(tmp_path):
    w = qa_work(tmp_path)
    ok, msg, nxt = fig_step(w)
    assert ok and "描く図なし" in msg
    assert "制作役1人" in nxt and "図の担当" not in nxt                    # 組む前：制作役を起動（図の担当は要らない）
    written(w)
    ok, _, nxt = fig_step(w)
    assert ok and "仕上げ役" in nxt                                       # 書き終えたら仕上げ役へ（以前は制作役の起動を出し続けた）
    (w / "figs.py").write_text(EMPTY_FIGS, encoding="utf-8")
    assert fig_step(w)[0]


def test_next_step_still_asks_for_figures_when_drawn(tmp_path):
    w = qa_work(tmp_path, SCHEMATIC)
    ok, msg, _ = fig_step(w)
    assert not ok and "figs.py が無い" in msg
    w2 = qa_work(tmp_path / "b")
    written(w2, PART_FIG)
    assert not fig_step(w2)[0]                                             # 部品だけの案でも、図のファイルを読むなら要る


@pytest.fixture
def course(built, tmp_path):
    import shutil
    dst = tmp_path / "course"
    shutil.copytree(built / "examples" / "course", dst)
    return dst / "AI活用講座" / "01_生成AIは何をしているか_スライド.pptx", dst / "_work" / "AI活用講座_01"


def test_check_done_accepts_empty_figs_py_when_no_figure_is_read(course):
    pptx, work = course
    (work / "figs.py").write_text(EMPTY_FIGS, encoding="utf-8")
    res = {item: (mark, msg) for mark, item, msg in cd.check(pptx, work)}
    assert res["図の検査"][0] == "✘"                                       # 見本の build.py は figs/ の図を読む：描いていない figs.py は ✘
    for p in [work / "build.py", *sorted((work / "parts").glob("*.py"))]:   # 図の行を消す＝図が PowerPoint の部品だけのデッキ
        t = p.read_text(encoding="utf-8")
        p.write_text("\n".join(x for x in t.splitlines() if "FIG /" not in x and "figs/" not in x), encoding="utf-8")
    res = {item: (mark, msg) for mark, item, msg in cd.check(pptx, work)}
    assert res["図の検査"][0] == "✔" and "描く図が無い" in res["図の検査"][1]
    (work / "figs.py").unlink()                                             # figs.py が無くても ✘ にしない
    assert {item: m for m, item, _ in cd.check(pptx, work)}.get("図の検査") != "✘"
