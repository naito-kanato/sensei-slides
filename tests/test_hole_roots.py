"""推論距離の根（inference-distance.md 3節の最後・5節）：check_outline の roots / root_care。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_outline as co  # noqa: E402

REVIEW = """## 推論距離
[3] 「A ⇒ B」｜論拠｜筋｜補う前提：…｜使う所：3｜架け方：…
[5] 「C ⇒ D」｜論拠｜筋｜補う前提：…｜使う所：5｜架け方：…

## 根
- R1 山を越える速さが温度で決まる｜仕組み｜穴：[3]・[5]・[9]｜芯：「温度が上がると山を越える回数が指数で増える」
"""


def marks(res, item="推論距離の根"):
    return [m for m, i, _ in res if i == item]


def test_roots_are_read():
    rs = co.roots(REVIEW)
    assert rs == [("R1", "山を越える速さが温度で決まる", [3, 5, 9], True)]


def test_no_roots_is_fine():
    res = co.root_care("## 推論距離\n[3] 「A ⇒ B」｜論拠｜筋｜補う前提：…｜使う所：3｜架け方：…\n", "")
    assert marks(res) == ["・"]


def test_root_without_care_is_error():
    res = co.root_care(REVIEW, "## 9. 引っかかりへの手当て\n- [3] 穴 → 原稿で一言\n")
    assert "✘" in marks(res)


def test_root_returned_to_design_counts():
    rv = REVIEW + "\n## 設計に戻す穴\n- [3] 根R1：山越えの像を先に1枚\n"
    res = co.root_care(rv, "")
    assert "✘" not in marks(res)


def test_two_return_sections_are_both_read(tmp_path):
    """推論距離の担当と根の担当が別々に「## 設計に戻す穴」を書いても、両方の行を読む。"""
    import next_step
    rv = REVIEW.replace("## 根", "## 設計に戻す穴\n- [5] 事実：係数の値\n\n## 根") + "\n## 設計に戻す穴\n- [3] 根R1：山越えの像を先に1枚\n"
    assert "✘" not in marks(co.root_care(rv, ""))
    review, plan = tmp_path / "memo_review.md", tmp_path / "memo.md"
    review.write_text(rv, encoding="utf-8")
    plan.write_text("x", encoding="utf-8")
    assert len(next_step.returned_holes(review, plan)) == 2


def test_later_slides_need_restating():
    plan = "## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n- [5] 根R1 の言い直し：「山越えは温度で指数に増える」（原稿）\n"
    res = co.root_care(REVIEW, plan)
    assert "△" in marks(res) and "✘" not in marks(res)
    plan += "- [9] 根R1 の言い直し：「冷やすと待ち時間が延びるのは、越える回数が減るから」（原稿）\n"
    assert marks(co.root_care(REVIEW, plan)) == ["✔"]


def test_too_many_and_thin_roots():
    rv = "## 根\n" + "".join(f"- R{i} 像{i}｜地図｜穴：[{i}]・[{i + 1}]｜芯：「…」\n" for i in range(1, 5))
    assert "✘" in marks(co.root_care(rv, ""))
    thin = "## 根\n- R1 像｜読み方｜穴：[4]｜芯：「…」\n"
    assert "△" in marks(co.root_care(thin, "## 引っかかりへの手当て\n- [4] 根R1 → …\n"))


def test_r1_does_not_match_r10():
    rv = "## 根\n- R1 像｜地図｜穴：[2]・[3]｜芯：「…」\n"
    res = co.root_care(rv, "## 引っかかりへの手当て\n- [2] 根R10 → …\n")
    assert "✘" in marks(res)


def test_ladder_line_is_not_a_root():
    rv = REVIEW.rstrip("\n") + "\n  - 梯子：下 個々の穴 → 中 まとめ → 上 回の多くに効く像\n"
    assert co.roots(rv) == co.roots(REVIEW)


def test_root_worker_comes_after_the_audit(tmp_path):
    """根は別の目で：推論距離の担当のあと、根の担当が「## 根」を書くまで制作へ進まない。"""
    import shutil
    import brief
    import next_step
    root = Path(__file__).resolve().parents[1]
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    for f in ("outline.md", "data_1.md", "outline_review.md"):
        shutil.copy(root / "examples" / "zemi" / f, w / f)
    rv = w / "outline_review.md"
    base = rv.read_text(encoding="utf-8")
    brief.build("推論距離の担当", str(w), count=True)
    assert next_step.steps_for(w)[1].startswith("根の担当1人を起動")
    d = brief.build("根の担当", str(w), count=True)
    assert "outline_review.md" in d and "## 4. 出力の形" in d and "抽象の梯子" in d and "聞き手の行（詳しさ・前提知識・着地点）も読まない" in d
    assert next_step.steps_for(w)[1].startswith("根の担当が書き終えるのを待つ")
    rv.write_text(base + "\n## 根\n- なし（穴が同じ像を通らない）\n", encoding="utf-8")
    nxt = next_step.steps_for(w)[1]
    assert nxt.startswith("根の担当に続けて頼む") and "AI の問い" in nxt   # 根のあと、穴の行き先（AI の問いの節）まで書く
    rv.write_text(base + "\n## 根\n- なし（穴が同じ像を通らない）\n\n## AI の問い\n- なし（見本の手当てで閉じた）\n", encoding="utf-8")
    nxt = next_step.steps_for(w)[1]
    assert "根の担当" not in nxt and "制作の担当" in nxt


def test_reasoning_worker_no_longer_writes_roots(tmp_path):
    import brief
    w = tmp_path / "_work" / "ゼミ"
    w.mkdir(parents=True)
    (w / "outline.md").write_text("# x\n", encoding="utf-8")
    d = brief.build("推論距離の担当", str(w))
    assert "根はまとめない" in d and "根の全部" not in d


def test_restating_the_core_verbatim_is_flagged():
    """言い直しは芯の文をそのまま繰り返さず、その枚に当てはめる（試し講座で同じ文が3回出た）。"""
    core = "温度が上がると山を越える回数が指数で増える"
    plan = ("## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n"
            f"- [5] 根R1 の言い直し：「{core}」（原稿）\n- [9] 根R1 の言い直し：「{core}」（原稿）\n")
    res = co.root_care(REVIEW, plan)
    assert any(m == "✘" and "ほぼ同じ文" in msg for m, _, msg in res)
    plan2 = ("## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n"
             "- [5] 根R1 の言い直し：「5枚目の速さの差も、山を越える回数の差」（原稿）\n"
             "- [9] 根R1 の言い直し：「冷やすと待ち時間が延びるのは、越える回数が減るから」（原稿）\n")
    res2 = co.root_care(REVIEW, plan2)
    assert not any("ほぼ同じ文" in msg for _, _, msg in res2)


def test_leaf_care_under_a_root_is_replaced_not_added():
    """引き算：根がつないだ穴の葉の手当ては根に置き換える。両方残ると △（試し講座で原稿が膨らんだ）。"""
    base = ("## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n"
            "- [5] 根R1 の言い直し：「5枚目の速さの差も、山を越える回数の差」（原稿）\n"
            "- [9] 根R1 の言い直し：「冷やすと待ち時間が延びるのは、越える回数が減るから」（原稿）\n")
    doubled = base + "- [5] 穴 → 原稿で一言「速いのは温度が高いから」\n"
    assert any("葉の手当ても残っている" in msg and "[5]" in msg for _, _, msg in co.root_care(REVIEW, doubled))
    replaced = base + "- [5] 穴 → 根R1 に置き換え\n"
    assert not any("葉の手当ても残っている" in msg for _, _, msg in co.root_care(REVIEW, replaced))
    # 同じ枚に根と関係ない穴がもう1つあり、その葉の手当てだけが残るのはよい
    rv2 = REVIEW.replace("## 根", "[5] 「E ⇒ F」｜用語｜語｜補う前提：…｜使う所：5｜架け方：…\n\n## 根")
    other = base + "- [5] 穴 → 根R1 に置き換え\n- [5] 別の語 → 括弧で一言\n"
    assert not any("葉の手当ても残っている" in msg for _, _, msg in co.root_care(rv2, other))


def test_core_overclaim_is_listed_unless_the_source_says_so():
    """芯に範囲を限る言い切りの語（だけ・必ず など）は △（止めない。語だけでは範囲を限るかが決まらず、「雑音だけで偶然そろう」でも当たり、
    ✘ で止めて2回とも誤りだった）。資料がそう言うなら「（資料：…）」で出さない。"""
    over = REVIEW.replace("指数で増える」", "指数で増えるのは山が1つのときだけ」")
    assert co.overclaims(over) == ["R1（だけ）"]
    assert any(m == "△" and "言い切り" in msg for m, _, msg in co.root_check(over))
    assert not any(m == "✘" for m, _, _ in co.root_check(over))
    assert not any(m == "✘" and "言い切り" in msg for m, _, msg in co.root_care(over, ""))
    ok = over.replace("のときだけ」", "のときだけ」（資料：3節の事実2）")
    assert co.overclaims(ok) == []
    # 「どれだけ」「だけでなく」は限定ではない
    assert co.overclaims(REVIEW.replace("指数で増える」", "どれだけ増えるかは指数で決まり、速さだけでなく待ち時間も変わる」")) == []
    # 測るだけの回は記録なので △
    assert any(m == "△" and "言い切り" in msg for m, _, msg in co.root_care(over, "", measure=True))


def test_root_check_right_after_writing_roots(tmp_path):
    """根を書いた直後の check_roots：節が無い・芯が無いは ✘、よければ ✔。"""
    import subprocess
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_roots.py"
    run = lambda: subprocess.run([sys.executable, str(script), str(tmp_path)], capture_output=True,
                                 text=True, encoding="utf-8", env={**__import__("os").environ, "PYTHONUTF8": "1"})
    (tmp_path / "memo_review.md").write_text("## 推論距離\n[3] 「A ⇒ B」｜論拠｜筋｜補う前提：…｜使う所：3｜架け方：…\n", encoding="utf-8")
    r = run()
    assert r.returncode == 1 and "## 根" in r.stdout
    (tmp_path / "memo_review.md").write_text(REVIEW.replace("｜芯：「温度が上がると山を越える回数が指数で増える」", ""), encoding="utf-8")
    r = run()
    assert r.returncode == 1 and "芯" in r.stdout
    (tmp_path / "memo_review.md").write_text(REVIEW, encoding="utf-8")
    r = run()
    assert r.returncode == 0 and "手当て（②）へ" in r.stdout
    (tmp_path / "memo_review.md").write_text("## 推論距離\n\n## 根\n- なし（穴が同じ像を通らない）\n", encoding="utf-8")
    assert run().returncode == 0


def test_long_restatement_is_stopped():
    """言い直しの1文が70字を超えたら ✘（聞いて追えない）。短い2文はよい。"""
    long1 = "5枚目で速さが温度とともに急に上がって見えたのも、山を越える回数が温度で指数のように増えるからで、待ち時間はその逆数でどんどん縮むと見れば説明がつきます"
    plan = ("## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n"
            f"- [5] 根R1 の言い直し：「{long1}」（原稿）\n"
            "- [9] 根R1 の言い直し：「冷やすと待ち時間が延びるのは、越える回数が減るから」（原稿）\n")
    assert any(m == "✘" and "長い" in msg for m, _, msg in co.root_care(REVIEW, plan))
    plan2 = plan.replace(long1, "5枚目の急な上がりも、山越えの回数の話です。温度で回数が指数に増えます")
    assert not any("長い" in msg for _, _, msg in co.root_care(REVIEW, plan2))


def test_leaf_line_marked_separate_is_not_double():
    """根と別の穴への手当ては「（根と別）」で残せる。"""
    base = ("## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n"
            "- [5] 根R1 の言い直し：「5枚目の速さの差も、山を越える回数の差」（原稿）\n"
            "- [9] 根R1 の言い直し：「冷やすと待ち時間が延びるのは、越える回数が減るから」（原稿）\n")
    assert any("葉の手当ても残っている" in msg for _, _, msg in co.root_care(REVIEW, base + "- [5] 単位 → 括弧で一言\n"))
    assert not any("葉の手当ても残っている" in msg for _, _, msg in co.root_care(REVIEW, base + "- [5] 単位 → 括弧で一言（根と別）\n"))


def test_restatement_must_reach_the_script():
    """根の言い直し（`「…」（原稿）` の形）が原稿に入ったかを check_notes が照らす。"""
    import check_notes as cn
    plan = ("## 9. 引っかかりへの手当て\n- [3] 根R1 → 3枚目の最初に図で\n"
            "- [5] 根R1 の言い直し：「5枚目の速さの差も、山を越える回数の差」（原稿）\n")
    items = cn.care_items(plan)
    assert [(n, say) for n, say, _, _ in items if n == 5] == [(5, ["5枚目の速さの差も、山を越える回数の差"])]
    assert cn.missing_care(plan, {5: "ここでは別の話をします。"}) == [(5, "「5枚目の速さの差も、山を越える回数の差」")]
    assert cn.missing_care(plan, {5: "5枚目の速さの差も、山を越える回数の差です。"}) == []
