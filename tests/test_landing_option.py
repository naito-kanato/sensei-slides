"""聞き手の着地点を、最初に見せる設定の一覧に「おまかせ」で出す（詳しさの3段だけでは、理由をどこまで書くか・どの形の根拠で見せるかが、
ユーザーに見えないまま担当が決めていた）。最初の【質問】では聞かず、設計の担当が決めた行を返答で返す。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_settings_list_shows_landing_point_as_auto():
    import slide_profile as sp
    rows = {o[0]: o for o in sp.OPTIONS}
    assert rows["聞き手の着地点"][1] == "おまかせ"
    assert rows["聞き手の着地点"][3] is False          # 必須ではない（最初の【質問】では聞かない）


def test_course_readme_and_briefs_carry_the_landing_point():
    readme = (ROOT / "assets" / "course" / "README.md").read_text(encoding="utf-8")
    assert "- 聞き手の着地点：おまかせ" in readme
    design = (ROOT / "assets" / "briefs" / "軽量の設計の担当.md").read_text(encoding="utf-8")
    assert "着地点の行" in design.split("返すもの：", 1)[1]
    assert "「おまかせ」以外" in design
