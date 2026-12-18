"""next_step.py：作業フォルダのファイルから、済んだ手順と次の手順を決める。"""
import next_step


def test_empty_work_folder_starts_with_the_outline(tmp_path):
    w = tmp_path / "_work" / "論文"
    w.mkdir(parents=True)
    steps, nxt = next_step.steps_for(w)
    assert "設計の担当" in nxt   # 講座も発表も担当2人


def test_course_folder_points_to_the_first_memo(tmp_path):
    c = tmp_path / "焼き肉講座"
    c.mkdir()
    (c / "00_README.md").write_text("# 焼き肉講座\n\n## 全体の地図\n", encoding="utf-8")
    lines, nxt = next_step.course_next(c)
    assert "第1回" in nxt and "_work/焼き肉講座_01/memo.md" in nxt
    assert "地図に OK" in nxt   # 回数が分からない（全2回以上かもしれない）講座は、地図を見せる
    one = tmp_path / "一回" / "焼き肉講座"
    one.mkdir(parents=True)
    (one / "00_README.md").write_text("# 焼き肉講座（全1回）\n\n## 全体の地図\n\n| 回 | 題 |\n|---|---|\n| 1 | はじめに |\n", encoding="utf-8")
    _, nxt = next_step.course_next(one)
    assert "地図はユーザーに見せずに進む" in nxt and "地図に OK" not in nxt   # 全1回の講座は、地図を見せない


def test_example_course_reports_each_step(built, tmp_path):
    import shutil
    shutil.copytree(built / "examples" / "course", tmp_path / "course")
    w = tmp_path / "course" / "_work" / "AI活用講座_01"
    steps, nxt = next_step.steps_for(w)
    names = [s for _, s, _ in steps]
    assert "設計" in names and "制作" in names


def test_old_title_deck_is_not_a_new_lesson(tmp_path):
    """題名を変える前の古い版の pptx が残っていても、作った回は1つと数える。一式が別の _work の下にあっても見つける。"""
    root = tmp_path / "_work" / "試し"
    c = root / "焼き肉講座"
    c.mkdir(parents=True)
    (c / "00_README.md").write_text("# 焼き肉講座\n\n## 全体の地図\n", encoding="utf-8")
    for name in ("01_古い題名_スライド.pptx", "01_新しい題名_スライド.pptx"):
        (c / name).write_bytes(b"")
    w = root / "_work" / "焼き肉講座_01"
    w.mkdir(parents=True)
    lines, nxt = next_step.course_next(c)
    assert "第2回" in nxt and "作った回 1" in lines[0]


def test_course_lesson_starts_with_the_designer(tmp_path):
    """講座の回は、設計の担当が数字も探す。"""
    w = tmp_path / "_work" / "焼き肉講座_01"
    w.mkdir(parents=True)
    _, nxt = next_step.steps_for(w)
    assert "設計の担当" in nxt and "数字を探す担当" not in nxt
    c = tmp_path / "別" / "焼き肉講座"   # まだ回の作業フォルダが無い講座
    c.mkdir(parents=True)
    (c / "00_README.md").write_text("# 焼き肉講座\n\n## 学習者とゴール\n\n## 全体の地図\n", encoding="utf-8")
    nxt = next_step.course_next(c)[1]
    assert "設計の担当" in nxt and "数字を探す担当" not in nxt


def test_presentation_without_data_goes_back_to_the_designer(tmp_path, root):
    """発表：data_1.md が無ければ、設計の担当に続けて頼む。"""
    import re
    import shutil
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    for f in ("outline.md", "outline_review.md"):
        shutil.copy(root / "examples" / "zemi" / f, w / f)
    p = w / "outline.md"
    p.write_text(re.sub(r"## 3b\. データ.*?(?=^## )", "", p.read_text(encoding="utf-8"), flags=re.S | re.M), encoding="utf-8")
    _, nxt = next_step.steps_for(w)
    assert "data_1.md" in nxt and "設計の担当に続けて頼む" in nxt


def test_final_review_asking_for_fixes_comes_before_check_done(tmp_path):
    import os
    import next_step
    review, pptx = tmp_path / "review.md", tmp_path / "x_スライド.pptx"
    pptx.write_bytes(b"x")
    review.write_text("- 判定: 「直してから渡す」\n", encoding="utf-8")
    t = pptx.stat().st_mtime
    os.utime(review, (t + 5, t + 5))
    assert next_step.needs_final_fix(review, pptx)            # レビューのあと作り直していない
    os.utime(pptx, (t + 10, t + 10))
    assert not next_step.needs_final_fix(review, pptx)        # 直したあと
    review.write_text("- 判定: 「このまま渡してよい」\n", encoding="utf-8")
    os.utime(review, (t + 20, t + 20))
    assert not next_step.needs_final_fix(review, pptx)
    # 組み直したあとに review.md へ採否を書き足しても、直し済み（英語の試しで、手順9から進まなかった）
    review.write_text("- 判定: 直してから渡す\n\n## 採否と直した点\n\n- 必ず直す点 1〜4：全部採った\n", encoding="utf-8")
    os.utime(review, (t + 30, t + 30))
    assert not next_step.needs_final_fix(review, pptx)
    review.write_text("- 判定: 直してから渡す\n\n## 採否と直した点\n\n", encoding="utf-8")   # 見出しだけで中身が無いのは、まだ
    os.utime(review, (t + 40, t + 40))
    assert next_step.needs_final_fix(review, pptx)


def test_start_gives_the_main_everything_once(capsys):
    """メインが最初に1回：道具の読み替え・最初の質問・設定の一覧・次の1手（guide.py agents・course 1・slide_profile を別に呼ばない）。"""
    assert next_step.main(["--start", "講座", "--set", "聞き手のテーマへの詳しさ=初学者"]) == 0
    out = capsys.readouterr().out
    assert "Claude Code：" in out and "sensei-slides-worker" in out
    assert "① 詳しさ" in out and "| 聞き手のテーマへの詳しさ | 初学者 |" in out
    assert "初学者／多少知っている／かなり知っている" in out                       # 詳しさは3段
    assert "brief.py 地図の担当" in out and "sleep" in out
    assert len(out.encode("utf-8")) < 27000
    assert next_step.main(["--start", "発表"]) == 0
    assert "brief.py 設計の担当" in capsys.readouterr().out


def test_start_asks_field_and_purpose_in_chat_before_the_buttons(capsys):
    """着地点（「分かった」とされる水準）は聞き手の専門の分野と、学ぶ（聞く）状況・目的で決まるので、最初にチャットの文で1回聞く
    （前は専門を任意で勧めるだけで、目的はどこでも聞かず、着地点の「おまかせ」を設計の担当が推測で埋めていた）。
    ボタンの【質問】はそのあと。依頼文で分かれば聞かない。詳しさのボタンは、チャットの答えがあっても残す（推し量って省かない）。"""
    for kind, when in (("講座", "最初の回だけ"), ("発表", "新しい発表ごと")):
        assert next_step.main(["--start", kind]) == 0
        out = capsys.readouterr().out
        chat, button, fam = out.index("チャットの文で"), out.index("ボタンの【質問】"), out.index("① 詳しさ")
        assert chat < button < fam                                           # チャットの問いが先、ボタンがあと
        line = out[chat:button]
        assert "専門にしている分野" in line and "何のために" in line and "1つのメッセージ" in line
        assert "機械工学" in line and "家庭菜園" in line                      # 答えの例は2つ（幅が分かるもの）
        assert "詳しく書くほど" in line and "一言でもよい" in line         # 背景を詳しく書くほど合わせられる、と添える（一言でも進める）
        assert "依頼文で分かる所は聞かない" in line and when in line
        assert "「聞き手の分野と目的」" in line                                # 答えの置き場
        assert "その言語に訳す" in line                                       # 日本語でない依頼は、問いも例もその言語で
        assert "「質問はせず」" in out[:chat]                                  # 質問はせず・既定で なら、どちらも聞かない
        assert "推し量って省かない" in out[button:fam]                         # 詳しさはチャットの答えがあってもボタンで聞く
        assert "聞き手の分野と目的（1の答えのまま）" in out                    # 担当への「ユーザーの答え」に入れる
        follow = out[out.index("3. 2の答えが来たら"):]                     # 聞き直しはボタンのあと、担当の起動の前
        assert out.index("① 詳しさ") < out.index("3. 2の答えが来たら") < out.index("次：")
        assert "1回だけ、3問まで" in follow and "何が変わるか" in follow
        assert "聞かずに進む" in follow and "推して埋めない" in follow and "「質問はせず」" in follow
        assert when in follow.split("\n")[0]


def test_course_next_asks_field_and_purpose_only_when_the_readme_lacks_it(tmp_path):
    """講座は最初の回だけ聞いて README に残す。README にあれば次の回では聞かず、無い講座（前の版で作った講座）だけ1回聞く。"""
    c = tmp_path / "焼き肉講座"
    c.mkdir()
    (c / "01_はじめに_スライド.pptx").write_bytes(b"")
    readme = c / "00_README.md"
    readme.write_text("# 焼き肉講座\n\n## 学習者とゴール\n\n- 聞き手の分野と目的：<学習者が専門にしている分野>\n\n## 全体の地図\n", encoding="utf-8")
    nxt = next_step.course_next(c)[1]
    assert "第2回" in nxt and "チャットの文で1回聞き" in nxt                  # 雛形のまま（<…>）は、無いのと同じ
    readme.write_text("# 焼き肉講座\n\n## 学習者とゴール\n\n- 聞き手の分野と目的：専門は特になし。週末に家族に焼くので、焼き加減の理由を知りたい\n\n## 全体の地図\n", encoding="utf-8")
    nxt = next_step.course_next(c)[1]
    assert "第2回" in nxt and "チャット" not in nxt


def test_course_folder_gives_the_lesson_step_when_in_progress(tmp_path, monkeypatch):
    """途中の回があれば、講座フォルダの next_step がその回の次の1手まで出す（メインがもう1回呼ばずに済む）。"""
    monkeypatch.chdir(tmp_path)
    c = tmp_path / "焼き肉講座"
    c.mkdir()
    (c / "00_README.md").write_text("# 焼き肉講座（全1回）\n\n## 全体の地図\n\n| 回 | 題 |\n|---|---|\n| 1 | はじめに |\n", encoding="utf-8")
    (tmp_path / "_work" / "焼き肉講座_01").mkdir(parents=True)
    _, nxt = next_step.course_next(c)
    assert nxt.startswith("焼き肉講座_01 の途中：") and "設計の担当" in nxt and "_work/焼き肉講座_01" in nxt
