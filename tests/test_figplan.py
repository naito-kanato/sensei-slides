"""図の案とスライドの図の突き合わせ（figplan.py）と、流れ図の上限。"""
from pptx import Presentation

import figplan as fp


def test_planned_kind():
    assert fp.planned_kind("学習の2段階の流れ図") == "流れ図"
    assert fp.planned_kind("表：推定値と 90% の範囲") == "表"
    assert fp.planned_kind("経路図に所要時間・休息・駐車場所") == "図"
    assert fp.planned_kind("—") is None


def test_slide_numbers_and_limit():
    assert fp.slide_numbers("8–9") == [8, 9] and fp.slide_numbers("12") == [12]
    assert [fp.flow_limit(n) for n in (5, 10, 12, 16)] == [2, 2, 3, 4]      # 本文4枚に1枚、最低2枚


def test_course_example_follows_its_plan(built):
    work = built / "examples" / "course" / "_work" / "AI活用講座_01"
    prs = Presentation(built / "examples" / "course" / "AI活用講座" / "01_生成AIは何をしているか_スライド.pptx")
    plan = fp.plan_from_text((work / "memo.md").read_text(encoding="utf-8"), "memo")
    assert fp.actual_kinds(prs.slides[4]) == {"流れ図"}                     # 5枚目：1つ選んで足す流れ
    assert "図" in fp.actual_kinds(prs.slides[2])                          # 3枚目：棒グラフ
    assert fp.mismatches(prs, plan, skip={1, 14, 15, 16, 17}) == []
    plan[3] = "—"                                                           # 案から図を消すと…（図は残っていてよい）
    plan[5] = "—"                                                           # 案に無い流れ図は見つかる
    assert fp.mismatches(prs, plan, skip={1, 14, 15, 16, 17}) == [(5, "図の案に無い流れ図")]
    prs.slides[4].shapes[-1].name = "まとめの地"                            # s.recap が組んだまとめの枚の箱と矢印は数えない
    assert fp.mismatches(prs, plan, skip={1, 14, 15, 16, 17}) == []


def test_too_many_flows_need_a_reason():
    assert fp.flow_check(8, 11, "", "設計メモ")[0] is None                   # 上限 2枚を超える
    assert fp.flow_check(8, 11, "流れ図の理由：手順の講座", "設計メモ")[0] == "✔"
    assert fp.flow_check(2, 10, "", "設計メモ")[0] == "✔"


def test_decision_kind_is_not_taken_for_flow():
    """「判定の流れ図」を「流れ図」と取り違えない（menu_name は前から探す）。判定の目的のおすすめの先頭。"""
    import figplan
    assert figplan.parse_fig("判定：判定の流れ図：30条の4の判定") == ("判定", "判定の流れ図")
    assert figplan.menu_name("流れ図：申請の手順") == "流れ図"
    rec = dict((p, k) for p, _, k in figplan.FIG_PURPOSES)
    assert rec["判定"][0] == "判定の流れ図"
    assert figplan.pptx_part("判定：判定の流れ図：要件") == "s.decision"


def test_decision_slide_kinds(tmp_path):
    """s.decision の枚は「判定の流れ図」として数え、手順の流れ図の数には入れない。問いが4つ以上は止める。"""
    import pytest
    import figplan
    import slide_profile as sp
    from pptx import Presentation
    from zemi import Deck
    deck = Deck(workdir=tmp_path / "build", **sp.deck_options({}, name="下の帯"))
    s = deck.slide("t", summary="享受目的が無ければ許諾は不要")
    s.heading("判定")
    s.decision([("享受が目的か？", "許諾が要る"), ("利益を不当に害するか？", "許諾が要る")], "許諾なしで使える", y=1.9)
    with pytest.raises(ValueError):
        s.decision([("a", "b")] * 4, "c")
    out = tmp_path / "d.pptx"
    deck.save(out)
    slide = Presentation(out).slides[0]
    kinds = figplan.actual_kinds(slide)
    assert "判定の流れ図" in kinds and "流れ図" not in kinds
    assert figplan.slide_type(slide, 1, 1) == "判定の流れ図"


def test_crop_command_names_the_source_pdf(tmp_path):
    """切り出すコマンドの PDF は、講座の README の「資料の扱い」の行から埋める（名前を空けると、制作の担当が PDF を探し回った）。"""
    import figdraft
    work = tmp_path / "_work" / "講座_01"
    work.mkdir(parents=True)
    (tmp_path / "paper.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / "講座").mkdir()
    (tmp_path / "講座" / "00_README.md").write_text("- 資料の扱い：土台。論文 PDF `paper.pdf`（作業ディレクトリ直下）\n", encoding="utf-8")
    assert figdraft.source_pdf(work) == "paper.pdf"
    assert "extract paper.pdf " in figdraft.crop_lines(work, {8: "資料の図：Fig.3a"})
    assert figdraft.source_pdf(tmp_path / "_work" / "無い_01") == "<資料.pdf>"


URL_MEMO = """# 設計メモ

## 2. 話の順番

| # | ●見出し | 図で見せるもの |
|---|---|---|
| 1 | 表紙 | — |
| 2 | 段の幅 | 実物：資料の図：Fig. 2 の I-V |

## 3. 事実と出典

| 事実 | 数値 | 出典 | 確認 |
|---|---|---|---|
| 掛け算で差と和の周波数が出る | 差と和 | Maker「About Amplifiers」Application Note #3 https://www.example.com/downloads/pdfs/notes/About.pdf ／ 公式（一般） | ○ |
| 時定数は C/G | τ = C/G | Agency Report 123 https://reports.example.org/api/citations/123/downloads/123.pdf （2019） | ○ |
| 段は位相のロック | — | 「Steps in a junction」arXiv:0000.00000 http://example.org/pdf/0000.00000.PDF | ○ |
"""


def test_url_sources_are_not_opened_as_local_files(tmp_path, monkeypatch, capsys):
    """設計メモの3節の出典が PDF への URL でも、図の下書きは止まらない。
    「https://host/a.pdf」が「//host/a.pdf」に切れ、Windows が共有フォルダとして探しに行って OSError（WinError 1920）で落ちた。"""
    import brief
    import figdraft
    from pathlib import Path
    work = tmp_path / "_work" / "講座_01"
    work.mkdir(parents=True)
    (work / "memo.md").write_text(URL_MEMO, encoding="utf-8")
    asked = []
    real = Path.is_file

    def is_file(self, *a, **k):
        s = self.as_posix()
        asked.append(s)
        if s.startswith("//"):   # つながらない共有フォルダ（Windows では OSError になる）
            raise OSError(1920, "ファイルにアクセスできません。", s)
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "is_file", is_file)
    assert figdraft.pdf_names(URL_MEMO) == []
    assert figdraft.pdf_names("資料 `paper.pdf`（もとは https://example.org/x/paper.pdf）、補足「付録.PDF」") == ["paper.pdf", "付録.PDF"]
    assert figdraft.source_pdf(work) == "<資料.pdf>"
    assert figdraft.main([str(work)]) == 0                       # 落ちた入力：資料の図の枚＋出典の URL
    out = capsys.readouterr().out
    assert "切り出す図" in out and "extract <資料.pdf> " in out
    assert not [s for s in asked if "example" in s]              # URL の一部を手元の名前として探していない
    # 手元の PDF の名前が同じメモにあれば、URL があってもそれを拾う
    (tmp_path / "paper.pdf").write_bytes(b"%PDF-1.4")
    (work / "memo.md").write_text(URL_MEMO + "\n- 資料の扱い：土台。論文 PDF `paper.pdf`（もとは https://example.org/x/paper.pdf）\n", encoding="utf-8")
    assert figdraft.source_pdf(work) == "paper.pdf"
    # 開けない場所（共有フォルダの名前をそのまま書いた、など）は、無いのと同じに扱う
    assert figdraft.is_local_file("//nohost.invalid/share/a.pdf") is False
    (work / "memo.md").write_text("- 資料：//nohost.invalid/share/a.pdf\n", encoding="utf-8")
    assert figdraft.source_pdf(work) == "<資料.pdf>"
    # 依頼文の補足に URL の PDF があっても、資料の文にしようとしない
    asked.clear()
    assert brief.source_text_line(None, "参考：https://www.example.com/downloads/About.pdf を見て") == ""
    assert not asked
