"""発表の構成案の確認（check_outline.py）。ゼミの見本の outline.md を写して、本文の枚数を発表時間と比べる。

枚数は中身を作る前（構成案の段階）に確かめる。下限は発表時間÷2分、上限はゆるめに÷1.2分。
"""
import re
import shutil

import pytest

import check_outline as co


@pytest.fixture
def outline(root, tmp_path):
    dst = tmp_path / "outline.md"
    shutil.copy2(root / "examples" / "zemi" / "outline.md", dst)
    return dst


def set_minutes(p, t):
    s = p.read_text(encoding="utf-8")
    s, n = re.subn(r"(\|\s*発表時間\s*\|\s*)[^|]*\|", rf"\g<1>{t} |", s, count=1)
    assert n == 1
    p.write_text(s, encoding="utf-8")


def mark(p):
    return co.check(p)[0][0]


def test_example_outline_is_ready(outline):
    body = co.body_rows(outline.read_text(encoding="utf-8"))
    assert len(body) == 11                      # 表紙（●見出しが「—」）と、役割が本文でない枚（まとめ・想定質問）は数えない
    assert body[0] == "小さすぎる伸び"
    assert co.minutes(outline.read_text(encoding="utf-8")) == 20
    assert mark(outline) == "✔"
    assert co.main([str(outline)]) == 0


def test_bounds():
    assert co.bounds(20) == (10, 16)            # 下限 20÷2、上限はゆるめに 20÷1.2
    assert co.bounds(15) == (7, 12)


def test_too_few_for_the_time_warns(outline, capsys):
    set_minutes(outline, "40分")                # 40分で本文11枚は、下限 20枚を下回る
    assert mark(outline) == "✘"   # 枚数の理由が無ければ ✘
    assert co.main([str(outline)]) == 1          # 枚数の理由が無いので ✘ で止まる
    assert "下限 20枚" in capsys.readouterr().out


def test_upper_bound_is_loose(outline):
    set_minutes(outline, "16分")                # 16分で11枚は目安（8〜10枚）を超えるが、ゆるめの上限 13枚の内
    assert mark(outline) == "✔"
    set_minutes(outline, "10分")                # 10分で11枚は上限 8枚を超える
    assert mark(outline) == "✘"   # 枚数の理由が無ければ ✘


def test_reason_and_missing_time(outline):
    set_minutes(outline, "40分")
    outline.write_text(outline.read_text(encoding="utf-8") + "\n枚数の理由：主要な結果に絞った\n", encoding="utf-8")
    assert mark(outline) == "✔"
    set_minutes(outline, "")                    # ひとりゼミなど、発表時間が無いときは数えない
    assert "数えない" in co.check(outline)[0][2]


def marks(p, **kw):
    return {item: m for m, item, _ in co.check(p, **kw)}


@pytest.fixture
def reviewed(outline, root):
    """見本の構成案と、構成案のレビューの結果（outline_review.md）を同じフォルダに写す。"""
    rv = outline.with_name("outline_review.md")
    shutil.copy2(root / "examples" / "zemi" / "outline_review.md", rv)
    # 根の担当まで済んだ回にする（見本のレビューは根の担当の前の版。見本の構成案は手当ての節で穴を閉じている）
    rv.write_text(rv.read_text(encoding="utf-8") + "\n## 根\n- なし（見本）\n\n## AI の問い\n- なし（見本の手当てで閉じた）\n", encoding="utf-8")
    return outline


def test_example_reasoning_is_covered(reviewed):
    m = marks(reviewed, require_review=True)
    assert m["前提と丁寧さ"] == "✔" and m["推論距離の手当て"] == "✔"
    rv = reviewed.with_name("outline_review.md").read_text(encoding="utf-8")
    hs = co.holes(rv)
    assert any(kind == "用語" and need == "語" for _, kind, need in hs[12])
    assert co.need_care(hs, 1) == [2, 3, 4, 5, 7, 8, 10, 11, 12]
    # 見本には深の行・あと1つだけの枚が無いので、穴の無い9枚目に1行足して見る
    deep = co.holes(rv + "\n[9] 「X ⇒ Y」｜論拠｜深｜補う前提：前提｜使う所：なし｜架け方：x\n")
    assert 9 in deep and 9 not in co.need_care(deep, 0)                            # 深の行はあるが数えない
    later = co.holes(rv + "\n[9] 「X ⇒ Y」｜論拠｜あと｜補う前提：前提｜使う所：13｜架け方：x\n")
    assert 9 in co.need_care(later, 0) and 9 not in co.need_care(later, 1)         # 要3 が1つだけの枚は、丁寧さ 0 でだけ手当て


def test_need_tiers():
    """要1（この枚の結論のなぜ）と要2（名前の付いた知らない語）は丁寧さによらず手当て。丁寧さは1枚あたりの要3の数にだけ効く。"""
    t = ("[3] 「A ⇒ B」｜論拠｜要1｜補う前提：なぜ｜使う所：3｜架け方：x\n"
         "[4] 「C ⇒ D」｜用語｜要2｜補う前提：意味｜使う所：4｜架け方：x\n"
         "[5] 「E ⇒ F」｜論拠｜要3｜補う前提：前提｜使う所：8｜架け方：x\n"
         "[6] 「G ⇒ H」｜論拠｜要3｜補う前提：前提｜使う所：8｜架け方：x\n[6] 「I ⇒ J」｜比較｜要3｜補う前提：前提｜使う所：9｜架け方：x\n"
         "[7] 「K ⇒ L」｜根拠｜深｜補う前提：出典｜使う所：なし｜架け方：x\n")
    hs = co.holes(t)
    assert co.need_care(hs, 0) == [3, 4, 5, 6]
    assert co.need_care(hs, 1) == [3, 4, 6]
    assert co.need_care(hs, 2) == [3, 4]


def test_need_multi_labels_and_unsure():
    """要否は当たるもの全部（要1・要4 など）。要4（動作の語の像のずれ）は丁寧さによらず手当て。要と深の両方の行は迷いで、数えない。"""
    t = ("[3] 「A ⇒ B」｜論拠｜要1・要4｜補う前提：なぜ｜使う所：3｜架け方：x\n"
         "[4] 「C ⇒ D」｜用語｜要2・深｜補う前提：意味｜使う所：4｜架け方：x\n"
         "[5] 「E ⇒ F」｜出どころ｜要4｜補う前提：像：切る → 実際は入るだけ｜使う所：5｜架け方：x\n"
         "[6] 「G ⇒ H」｜論拠｜要3・深｜補う前提：前提｜使う所：8｜架け方：x\n"
         "[8] 「I ⇒ J」｜論拠｜要1・要3｜補う前提：前提｜使う所：8｜架け方：x\n")
    hs = co.holes(t)
    assert len(hs) == 5 and hs[3][0][2] == "要1・要4"
    assert co.labels("要1・要4") == {"要1", "要4"} and co.unsure("要3・深") and not co.unsure("要1・要3")
    assert co.need_care(hs, 0) == [3, 5, 8]
    assert co.need_care(hs, 2) == [3, 5, 8]


def test_hole_form_checks():
    """種類が6つでない・要否が読めない行は ✘（数えていない）。要4 の補う前提が「像：」でなければ △。全部の枚が1穴ずつなら △。"""
    t = "".join(f"[{n}] 「A ⇒ B」｜{k}｜{need}｜補う前提：{pre}｜使う所：{n}｜架け方：x\n"
                for n, k, need, pre in [(2, "理由", "要1", "なぜ"), (3, "飛躍", "要4", "跳ぶ"), (4, "用語", "要4", "像：切る → 実際は入るだけ"),
                                        (5, "論拠", "要4", "結論のなぜ"), (6, "用語（呼び名の揺れ）", "要3", "同じもの"), (7, "論拠", "要1", "なぜ")])
    m = {item: (mark, d) for mark, item, d in co.hole_form(t)}
    assert m["推論距離の行の形"][0] == "✘" and "[2] 理由" in m["推論距離の行の形"][1] and "[6]" not in m["推論距離の行の形"][1]
    assert m["推論距離の像"][0] == "△" and "[3]" in m["推論距離の像"][1] and "[5]" in m["推論距離の像"][1] and "[4]" not in m["推論距離の像"][1]
    assert m["推論距離の数"][0] == "△"                                              # 6枚が全部1穴
    assert 6 in co.holes(t)                                                         # 「用語（呼び名の揺れ）」も用語として数える
    t2 = t + "[7] 「C ⇒ D」｜比較｜要3｜補う前提：基準｜使う所：9｜架け方：x\n"
    assert "推論距離の数" not in {item for _, item, _ in co.hole_form(t2)}           # 2穴の枚があれば、そろっていない


def test_unsure_rows_are_listed(reviewed):
    rv = reviewed.with_name("outline_review.md")
    rv.write_text(rv.read_text(encoding="utf-8") + "\n[9] 「X ⇒ Y」｜論拠｜あと・深｜補う前提：前提｜使う所：9｜架け方：x\n", encoding="utf-8")   # 9枚目は穴も手当ても無い
    res = co.reasoning(reviewed, reviewed.read_text(encoding="utf-8"))
    m = {item: mark for mark, item, _ in res}
    assert m["推論距離の手当て"] == "✔" and m["推論距離の迷い"] == "・"
    assert "[9]" in next(d for _, item, d in res if item == "推論距離の迷い")


def test_missing_prior_knowledge_blocks(reviewed):
    s = reviewed.read_text(encoding="utf-8")
    s = re.sub(r"\|\s*聞き手の前提知識\s*\|[^\n]*\n", "", s)
    reviewed.write_text(s, encoding="utf-8")
    assert marks(reviewed)["前提と丁寧さ"] == "✘"


def test_uncared_hole_blocks(reviewed):
    """レビューで丁寧さを超えたスライドが「引っかかりへの手当て」に無いと ✘"""
    s = reviewed.read_text(encoding="utf-8")
    s = re.sub(r"^- \[12\][^\n]*\n", "", s, flags=re.M)
    reviewed.write_text(s, encoding="utf-8")
    res = co.check(reviewed)
    assert marks(reviewed)["推論距離の手当て"] == "✘"
    assert "[12]" in next(msg for _, item, msg in res if item == "推論距離の手当て")


def test_review_file_required_only_at_the_end(outline):
    """レビューの前（outline_review.md が無い）は数えない。渡す前の確認（require_review）では ✘"""
    assert marks(outline)["推論距離の手当て"] == "・"
    assert marks(outline, require_review=True)["推論距離の手当て"] == "✘"


def test_familiarity_level_and_image(reviewed):
    """詳しさの行は段の名前と像の一言。前の版の「初学者・多少知っている」は多少知っているとして読み、そう知らせる。"""
    msg = {item: m for _, item, m in co.check(reviewed)}["前提と丁寧さ"]
    assert "詳しさ 多少知っている・" in msg and "前の版" not in msg
    s = reviewed.read_text(encoding="utf-8")
    t, n = re.subn(r"(\|\s*聞き手のテーマへの詳しさ\s*\|)[^|\n]*\|", r"\g<1> 初学者・多少知っている |", s, count=1)
    assert n == 1
    reviewed.write_text(t, encoding="utf-8")
    assert "詳しさ 多少知っている（前の版" in {item: m for _, item, m in co.check(reviewed)}["前提と丁寧さ"]
    for val, fam in (("初学者（高校までと日常の知識）", "初学者"), ("多少知っている（物理の学部の授業まで）", "多少知っている"),
                     ("かなり知っている（その分野が専門）", "かなり知っている")):
        t, n = re.subn(r"(\|\s*聞き手のテーマへの詳しさ\s*\|)[^|\n]*\|", rf"\g<1> {val} |", s, count=1)
        assert n == 1
        reviewed.write_text(t, encoding="utf-8")
        assert co.familiarity(t) == fam
        r = {item: (mk, m) for mk, item, m in co.check(reviewed)}["前提と丁寧さ"]
        assert r[0] == "✔" and f"詳しさ {fam}・" in r[1] and "前の版" not in r[1]


def test_missing_familiarity_blocks(reviewed):
    """必須の「聞き手のテーマへの詳しさ」が無いと、小さな依頼でも ✘（先へ進めない）。"""
    s = reviewed.read_text(encoding="utf-8")
    s = re.sub(r"\|\s*聞き手のテーマへの詳しさ\s*\|[^\n]*\n", "", s)
    reviewed.write_text(s, encoding="utf-8")
    res = co.check(reviewed)
    assert marks(reviewed)["前提と丁寧さ"] == "✘"
    assert "聞き手のテーマへの詳しさ" in next(msg for _, item, msg in res if item == "前提と丁寧さ")

def test_a_stopped_check_is_shown(outline, monkeypatch):
    """構成案の検査の途中で例外が出たら、check_memo と同じく「・ 検査が途中で止まった」の行を出す（前は4か所で黙って [] を返し、
    見ていないのに通ったように見えた）。"""
    import check_memo
    import figdraft
    import scaffold

    def broken(*a, **k):
        raise RuntimeError("壊れた")

    for mod, name in ((check_memo, "example_copy"), (scaffold, "fit_marks"), (figdraft, "font_marks"), (scaffold, "plan")):
        monkeypatch.setattr(mod, name, broken)
    dots = {item: msg for m, item, msg in co.check(outline) if m == "・"}
    for item in ("見本の写し", "入りの見込み", "図の字の見込み", "原稿"):
        assert check_memo.STOPPED in dots[item] and "RuntimeError: 壊れた" in dots[item], item
