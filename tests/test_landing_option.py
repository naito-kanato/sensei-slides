"""聞き手の着地点を、最初に見せる設定の一覧に「おまかせ」で出す（詳しさの3段だけでは、理由をどこまで書くか・どの形の根拠で見せるかが、
ユーザーに見えないまま担当が決めていた）。最初の【質問】では聞かず、設計の担当が決めた行を返答で返す。"""
from pathlib import Path
from paths import SKILL

ROOT = SKILL


def test_settings_list_shows_landing_point_as_auto():
    import slide_profile as sp
    rows = {o[0]: o for o in sp.OPTIONS}
    assert rows["聞き手の着地点"][1] == "おまかせ"
    assert rows["聞き手の着地点"][3] is False          # 必須ではない（最初の【質問】では聞かない）


def test_course_readme_and_briefs_carry_the_landing_point():
    readme = (ROOT / "assets" / "course" / "README.md").read_text(encoding="utf-8")
    assert "- 聞き手の着地点：おまかせ" in readme
    design = (ROOT / "assets" / "briefs" / "設計の担当.md").read_text(encoding="utf-8")
    assert "着地点の行" in design.split("返すもの：", 1)[1]
    assert "「おまかせ」以外" in design


def test_field_and_purpose_answer_flows_to_the_landing_point():
    """最初にチャットで聞いた「聞き手の分野と目的」が、設定の一覧・講座の README・設計メモの1節に置き場を持ち、
    着地点の「おまかせ」がこの答えを材料に決めると分かり、設計の担当・推論距離の担当・地図の担当が読む所にある。"""
    import slide_profile as sp
    rows = {o[0]: o for o in sp.OPTIONS}
    assert sp.AUDIENCE_KEY == "聞き手の分野と目的" and sp.AUDIENCE_KEY in rows
    assert "聞き手のプロフィール" not in rows                                  # 前の名前は残さない（置き場は1つ）
    assert "「聞き手の分野と目的」" in rows["聞き手の着地点"][2]
    assert "| 聞き手の分野と目的 |" in sp.options_table(None, {}, "ゼミ")
    assert "| 聞き手の分野と目的 |" in sp.options_table(None, {}, "講座")
    readme = (ROOT / "assets" / "course" / "README.md").read_text(encoding="utf-8")
    assert "- 聞き手の分野と目的：" in readme and "学習者のプロフィール" not in readme
    memo = (ROOT / "assets" / "course" / "memo.md").read_text(encoding="utf-8")
    assert "- 聞き手の分野と目的：" in memo.split("## 2.", 1)[0]
    briefs = ROOT / "assets" / "briefs"
    assert "「聞き手の分野と目的」" in (briefs / "設計の担当.md").read_text(encoding="utf-8")
    assert "「聞き手の分野と目的」" in (briefs / "地図の担当.md").read_text(encoding="utf-8")
    assert (briefs / "推論距離の担当.md").read_text(encoding="utf-8").count("分野と目的") >= 2   # 講座と発表の両方の読む所


def test_old_profile_name_is_read_as_audience():
    """前の版の「聞き手のプロフィール」（分野だけ）の行も、「聞き手の分野と目的」として読む（前の版で作った作業フォルダ）。"""
    import slide_profile as sp
    t = "## オプション\n\n| オプション | 値 |\n|---|---|\n| 聞き手のプロフィール | 機械工学 |\n"
    assert sp.read_options(t).get(sp.AUDIENCE_KEY) == "機械工学"
    t2 = "## 1. 学習者とゴール\n\n- 学習者のプロフィール：化学\n"
    assert sp.read_options(t2).get(sp.AUDIENCE_KEY) == "化学"
