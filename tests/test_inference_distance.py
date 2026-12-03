"""推論距離の決まりの置き場所（inference-distance.md）と、名前の数の検査・深の行をカードへ渡すこと。"""
import cards
import check_outline as co
import guide

ROWS = """## 推論距離
- [3] 「A ⇒ B」｜用語｜要2｜補う前提：Aの中身｜使う所：3｜架け方：括弧で一言
- [3] 「C ⇒ D」｜用語｜要2｜補う前提：Cの中身｜使う所：3｜架け方：括弧で一言
- [3] 「E ⇒ F」｜用語｜要2｜補う前提：Eの中身｜使う所：3｜架け方：括弧で一言
- [4] 「G ⇒ H」｜用語｜要2・深｜補う前提：Gの中身｜使う所：4｜架け方：原稿
- [5] 「I ⇒ J」｜論拠｜深｜補う前提：Iの背景｜使う所：なし｜架け方：原稿の ※
"""


def test_many_names_on_one_slide():
    res = {item: (mark, msg) for mark, item, msg in co.hole_form(ROWS)}
    mark, msg = res["推論距離の名前の数"]
    assert mark == "✘" and "3枚目（3つ）" in msg and "4枚目" not in msg


def test_deep_rows_go_to_cards(tmp_path):
    (tmp_path / "outline_review.md").write_text(ROWS, encoding="utf-8")
    assert cards.deep_rows(tmp_path, "outline") == {5: ["Iの背景"]}   # 迷い（要2・深）は渡さない


def test_rules_live_in_one_file(capsys):
    for key in ("1", "2", "3", "4", "5", "6", "7"):
        assert guide.main(["inference-distance", key]) == 0
    out = capsys.readouterr().out
    assert "要4" in out and "丁寧さ" in out and "D4" in out
    assert guide.main(["final-review", "D. 構成案との突き合わせ"]) == 0
    assert "D4 縮めて開いた穴" in capsys.readouterr().out


def test_new_and_old_label_names():
    # 要否の名前：筋・語・あと・像・深。前の名前（要1〜要4）で書いた行も同じに読む
    assert co.labels("筋・像") == co.labels("要1・要4") == {"要1", "要4"}
    assert co.labels("あと・深") == {"要3", "深"} and co.unsure("あと・深")
    row = "- [3] 「A ⇒ B」｜用語｜語｜補う前提：Aの中身｜使う所：3｜架け方：括弧で一言\n"
    assert co.holes(row)[3][0][2] == "語"


def test_deep_rows_only_for_experts(tmp_path):
    # 深は、かなり知っている聞き手のときだけ1枚に1つまで。初学者・多少知っている（前の版の「初学者・多少知っている」も）では書き手に渡さない
    rows = ROWS + "- [5] 「K ⇒ L」｜論拠｜深｜補う前提：Kの背景｜使う所：なし｜架け方：原稿の ※\n"
    cases = (("初学者", {}), ("多少知っている（分野の入門の授業まで）", {}), ("初学者・多少知っている", {}),
             ("かなり知っている（その分野が専門）", {5: ["Iの背景"]}))
    for i, (fam, want) in enumerate(cases):
        d = tmp_path / str(i)
        d.mkdir()
        (d / "outline_review.md").write_text(rows, encoding="utf-8")
        (d / "outline.md").write_text(f"聞き手のテーマへの詳しさ：{fam}\n", encoding="utf-8")
        assert cards.deep_rows(d, "outline") == want


def test_landing_point_reaches_rules_and_briefs(capsys):
    # 説明の着地点（底・向き・通貨）：1節に書く行、監査で底より下を穴にしないこと、両方の担当の依頼文に入ること
    assert guide.main(["inference-distance", "1"]) == 0
    s1 = capsys.readouterr().out
    assert "聞き手の着地点：底＝" in s1 and "通貨" in s1
    assert guide.main(["inference-distance", "3"]) == 0
    s3 = capsys.readouterr().out
    assert "底より下" in s3 and "向き違い" in s3 and "通貨のずれ" in s3
    from pathlib import Path
    briefs = Path(__file__).resolve().parents[1] / "assets" / "briefs"
    assert "聞き手の着地点" in (briefs / "軽量の設計の担当.md").read_text(encoding="utf-8")
    assert "着地点" in (briefs / "推論距離の担当.md").read_text(encoding="utf-8")
