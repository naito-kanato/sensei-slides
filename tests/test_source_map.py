"""講座を1回作って前の版と比べた結果からの直し（筋を先に立てる設計で、資料の持ち物が落ちた）の仕様の記録。

- 資料との照らし合わせ（story.md 4節）：資料がある回は、筋のあとに資料の持ち物を1つずつ挙げて行き先を決める表。無い・行き先も理由も無い行は ✘
- 行き先を AI の問いにした持ち物は、根の担当が「資料の問い」にする（precomments の3つ目の形）。根の段のあと無ければ ✘
- 資料外の補足の札が文の途中にあると ✘（原稿のページで札にならない）
- 回答の担当の依頼文の作業フォルダは、実際に読み書きするコメントの置き場 W を指す
"""
from pathlib import Path

import pytest

import check_memo
import check_notes
import precomments
from paths import SKILL

MEMO_HEAD = """# 設計メモ：第1回 テスト

## 2. 話の順番

| # | ●見出し | 青帯（結論） | 本文の要点 | 役割 |
|---|---|---|---|---|
| 1 | 表紙 | — | — | 表紙 |
| 2 | 入口 | 入口の結論 | 要点 | 本文 |
| 3 | 答え | 答えの結論 | 要点 | 本文 |

"""


def course(tmp_path, readme_line: str, table: str | None = None, folder_file: bool = False):
    """作業ディレクトリ（_work/テスト講座_01/memo.md と テスト講座/00_README.md）を作って memo のパスを返す"""
    work = tmp_path / "_work" / "テスト講座_01"
    work.mkdir(parents=True)
    (tmp_path / "テスト講座").mkdir()
    (tmp_path / "テスト講座" / "00_README.md").write_text(
        f"# テスト講座\n\n## 学習者とゴール\n\n- ゴール：x\n{readme_line}\n\n## 全体の地図\n", encoding="utf-8")
    if folder_file:
        (tmp_path / "テスト講座" / "資料").mkdir()
        (tmp_path / "テスト講座" / "資料" / "教科書.pdf").write_bytes(b"%PDF-1.4")
    memo = work / "memo.md"
    memo.write_text(MEMO_HEAD + (table or "") + "## 3. 事実と出典\n", encoding="utf-8")
    return memo


@pytest.fixture
def real(monkeypatch):
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)   # この検査そのものを見る


TABLE = """## 2b. 資料との照らし合わせ

| 資料の持ち物 | 種類 | 行き先 | 理由 |
|---|---|---|---|
{rows}

"""


@pytest.mark.parametrize("line, need", [
    ("- 資料：土台：手元の講義ノート 第1章", True),
    ("- 資料：なし（テーマだけから。資料で作るなら「土台：<資料の場所と範囲>」、手元の資料をつなぐだけなら「橋渡し：<資料の場所>」）", False),   # 雛形のまま
    ("- 資料：橋渡し：学習者の卒業論文", False),                     # 橋渡しだけの講座は要らない
    ("### 資料（土台）\n\n- 土台：手元の講義録 01〜07", True),        # 前の版の README（「土台」の行）
])
def test_course_needs_map_only_when_source_is_the_base(tmp_path, line, need):
    memo = course(tmp_path, line)
    assert bool(check_memo.source_based(memo, "memo")) is need


def test_course_source_folder_counts(tmp_path):
    memo = course(tmp_path, "- 資料：なし", folder_file=True)
    assert check_memo.source_based(memo, "memo")


def test_outline_needs_map_when_option_has_source(tmp_path):
    work = tmp_path / "_work" / "論文A"
    work.mkdir(parents=True)
    plan = work / "outline.md"
    plan.write_text("## オプション\n\n| オプション | 値 |\n|---|---|\n| 資料 | 論文A.pdf |\n", encoding="utf-8")
    assert check_memo.source_based(plan, "outline")
    plan.write_text("## オプション\n\n| オプション | 値 |\n|---|---|\n| 資料 | なし |\n", encoding="utf-8")
    assert not check_memo.source_based(plan, "outline")


def test_missing_table_stops_when_source_is_the_base(tmp_path, real):
    memo = course(tmp_path, "- 資料：土台：講義ノート")
    res = check_memo.source_map_check(memo, memo.read_text(encoding="utf-8"), "memo")
    assert res[0][0] == "✘" and "2b" in res[0][2]


def test_theme_only_course_says_nothing(tmp_path, real):
    memo = course(tmp_path, "- 資料：なし（テーマだけから）")
    assert check_memo.source_map_check(memo, memo.read_text(encoding="utf-8"), "memo") == []


def test_rows_without_destination_or_reason_stop(tmp_path, real):
    rows = "\n".join([
        "| 資料の図のアイデア：2本に分かれる線 | 図 | 3枚目 | |",
        "| 後の章への伏線 | 伏線 |  | |",                # 行き先も理由も無い
        "| 付録の年表 | 構成の項目 | 使わない | |",         # 理由の無い使わない
        "| 例の数 | 例と数 | 原稿の一言（9枚目） | |",       # 無い枚
    ])
    memo = course(tmp_path, "- 資料：土台：講義ノート", TABLE.format(rows=rows))
    res = check_memo.source_map_check(memo, memo.read_text(encoding="utf-8"), "memo")
    msgs = " ".join(m for k, _, m in res if k == "✘")
    assert "後の章への伏線" in msgs and "付録の年表" in msgs and "9枚目" in msgs
    assert "資料の図のアイデア" not in msgs


def test_complete_table_passes(tmp_path, real):
    rows = "\n".join([
        "| 資料の図のアイデア：2本に分かれる線 | 図 | 3枚目 | |",
        "| 後の章への伏線 | 伏線 | 次の回の予告 | |",
        "| 付録の年表 | 構成の項目 | 使わない | 前の回で扱った |",
    ])
    memo = course(tmp_path, "- 資料：土台：講義ノート", TABLE.format(rows=rows))
    res = check_memo.source_map_check(memo, memo.read_text(encoding="utf-8"), "memo")
    assert [r[0] for r in res] == ["✔"]


def test_ai_question_destination_needs_a_source_question_after_roots(tmp_path, real):
    rows = "| 例の数（資料の省略した書き方） | 例と数 | AI の問い（3枚目） | |"
    memo = course(tmp_path, "- 資料：土台：講義ノート", TABLE.format(rows=rows))
    review = memo.parent / "memo_review.md"
    review.write_text("## 推論距離\n\n## 根\n\n- なし（理由）\n\n## AI の問い\n\n- なし（理由）\n", encoding="utf-8")
    res = check_memo.source_map_check(memo, memo.read_text(encoding="utf-8"), "memo")
    assert ("✘", "AI の問い") in [(k, i) for k, i, _ in res]   # 項目「AI の問い」：next_step が根の担当へ回す
    review.write_text("## 推論距離\n\n## 根\n\n- なし（理由）\n\n## AI の問い\n\n"
                      "- [3] 資料「例の数（資料の省略した書き方）」｜引用：「答え」｜問い：この数はどう読むの？\n", encoding="utf-8")
    res = check_memo.source_map_check(memo, memo.read_text(encoding="utf-8"), "memo")
    assert not any(k == "✘" for k, _, _ in res)


def test_source_question_is_a_third_form():
    rv = ("## 推論距離\n\n## 根\n\n- なし（理由）\n\n## AI の問い\n\n"
          "- [3] 資料「付録の例」｜引用：「答え」｜問い：この例は何を言っているの？\n")
    qs, bad = precomments.parse(rv)
    assert not bad and qs[0]["source"] == "付録の例" and not qs[0]["root"]
    res = precomments.lines_check(rv, {3: "答えの枚の原稿"})
    assert not any(k == "✘" for k, _, _ in res)   # 「## 推論距離」に無い穴、とは見ない
    other = dict(qs[0], source="別の持ち物")
    assert precomments.qid(qs[0]) != precomments.qid(other)


def test_side_tag_in_the_middle_of_a_line():
    notes = {8: "これが答えです。（資料外の補足）講師のまとめです。\n※（資料外の補足）読まない補足。\n（資料外の補足）段落の頭は良い。",
             9: "※ (Not from the source) fine.\nThat is it. (Not from the source) mid line."}
    mid = check_notes.mid_tags(notes)
    assert [n for n, _ in mid] == [8, 9]
    assert mid[0][1].endswith("（資料外の補足）")   # 札の前の数文字＋札で、どこかを指す


def test_answer_brief_points_at_the_comment_store(tmp_path, monkeypatch):
    """回答の担当の作業フォルダの行は、実際の W（コメント/<ページ>/）を指し、「_work/ の中」と食い違わない"""
    import brief
    store = tmp_path / "講座" / "コメント" / "01_題"
    store.mkdir(parents=True)
    work = tmp_path / "_work" / "講座_01"
    work.mkdir(parents=True)
    (work / "memo.md").write_text("# 設計メモ\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("livelib.qa_work", lambda p: store)
    text = brief.build("回答の担当", str(work))
    line = next(l for l in text.splitlines() if l.startswith("作業フォルダ："))
    assert "コメント/01_題" in line and "_work/` の中" not in line and "_work/講座_01" in line


def test_rules_live_in_one_place_each():
    """直しの決まりの置き場（定義は1か所、ほかは指し先）"""
    ref = SKILL / "references"
    story = (ref / "story.md").read_text(encoding="utf-8")
    assert "## 4. 資料と照らし合わせる" in story
    brief = (SKILL / "assets" / "briefs" / "設計の担当.md").read_text(encoding="utf-8")
    assert "story 1 1b 2 4" in brief                       # 設計の担当に story 4節を写す（発表・講座とも）
    roots = (SKILL / "assets" / "briefs" / "根の担当.md").read_text(encoding="utf-8")
    assert "memo.md 1 2 2b 3 3b 4" in roots and "芯を支える事実" in roots
    course_md = (ref / "course.md").read_text(encoding="utf-8")
    assert "資料の例" in course_md and "要素の外の説明" in course_md
    assert "**軸の向き**" in (ref / "figures.md").read_text(encoding="utf-8")
    dist = (ref / "inference-distance.md").read_text(encoding="utf-8")
    assert "1枚に並ぶ2つの数" in dist and "芯を支える事実" in dist
    assert "## 2b. 資料との照らし合わせ" in (SKILL / "assets" / "course" / "memo.md").read_text(encoding="utf-8")


def test_paragraph_head_tag_renders_as_tag():
    """改行のある原稿でも、段落の頭の「（資料外の補足）」は灰色の札になる（検査が通す置き場と、ページの見え方をそろえる）。"""
    import notes_html as nh
    h = nh.format_notes("一行目の本文。\n（資料外の補足）一般にはこう言われる。\n※（資料外の補足）別の行の補足。")
    assert '<p class="extra"><span class="tag">資料外の補足</span>一般にはこう言われる。</p>' in h
    assert '<p class="aside"><span class="tag">資料外の補足</span>別の行の補足。</p>' in h
    assert "<p>一行目の本文。</p>" in h
