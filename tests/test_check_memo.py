"""設計メモの確認（check_memo.py）。講座の見本の memo.md を写して、本文の枚数と出典の書き方を見る。

枚数はスライドを作る前（設計メモの段階）に確かめる。作ってからでは直しにくいため。
"""
import re
import shutil

import pytest

import check_memo as cm


@pytest.fixture
def memo(root, tmp_path):
    dst = tmp_path / "memo.md"
    shutil.copy2(root / "examples" / "course" / "_work" / "AI活用講座_01" / "memo.md", dst)
    return dst


def marks(res):
    return {item: mark for mark, item, _ in res}


def keep_body_rows(memo, n):
    """2節の表の本文の行を、最初の n 行だけ残す（表紙・問題・解答の行は残す）。"""
    lines = memo.read_text(encoding="utf-8").splitlines(keepends=True)
    out, seen = [], 0
    for l in lines:
        m = re.match(r"\|\s*\d+\s*\|\s*([^|]+)\|", l)
        if m and not any(w in m.group(1) for w in ("表紙", "問題", "解答")) and "話の順番" not in l:
            seen += 1
            if seen > n:
                continue
        out.append(l)
    memo.write_text("".join(out), encoding="utf-8")


def test_example_memo_is_ready(memo, has_ref_font):
    assert cm.body_rows(memo.read_text(encoding="utf-8"))[0] == "あなたの予想"
    assert len(cm.body_rows(memo.read_text(encoding="utf-8"))) == 11    # 表紙・まとめ・確認問題・解答の行は数えない
    res = marks(cm.check(memo))
    if not has_ref_font:   # 入りの見込みは MS PGothic の字の幅で測る。無い環境では代わりの書体で広めに出る（conftest の has_ref_font）
        res = {k: v for k, v in res.items() if not k.startswith("入りの見込み")}
    assert set(res.values()) <= {"✔", "・"}   # 「・」＝レビュー前（memo_review.md を写していない）
    assert cm.main([str(memo)]) == 0


def test_short_memo_warns_before_building(memo, capsys):
    """本文が既定（10〜15枚）より少ないと ✘（理由を書けば通る。△ のときは素通りされたので、理由が無ければ止める）"""
    keep_body_rows(memo, 5)
    assert marks(cm.check(memo))["本文の枚数"] == "✘"   # 理由を書けば通る検査は、理由が無ければ ✘
    assert cm.main([str(memo)]) == 1   # 枚数の理由が無いので ✘ で止まる
    assert "✘ 本文の枚数" in capsys.readouterr().out


def test_reason_clears_the_warning(memo):
    keep_body_rows(memo, 5)
    memo.write_text(memo.read_text(encoding="utf-8").replace(
        "青帯だけを上から読む", "枚数の理由：見本なので短くした\n\n青帯だけを上から読む", 1), encoding="utf-8")
    assert marks(cm.check(memo))["本文の枚数"] == "✔"


def test_vague_source_blocks(memo):
    s = memo.read_text(encoding="utf-8").replace("| ○ |\n", "| ○ |\n| 規制の内容 | 表示できない | 厚生労働省 | ○ |\n", 1)
    memo.write_text(s, encoding="utf-8")
    assert marks(cm.check(memo))["出典"] == "✘"
    assert cm.main([str(memo)]) == 1


# ---- 推論距離（講座の既定の丁寧さは 0）


@pytest.fixture
def reviewed_memo(memo, root):
    """見本の設計メモと、設計メモのレビューの結果（memo_review.md）を同じフォルダに写す。"""
    rv = memo.with_name("memo_review.md")
    shutil.copy2(root / "examples" / "course" / "_work" / "AI活用講座_01" / "memo_review.md", rv)
    # 根の担当まで済んだ回にする（見本のレビューは根の担当の前の版。見本の設計メモは手当ての節で穴を閉じている）
    rv.write_text(rv.read_text(encoding="utf-8") + "\n## 根\n- なし（見本）\n\n## AI の問い\n- なし（見本の手当てで閉じた）\n", encoding="utf-8")
    return memo


def test_example_memo_reasoning_is_covered(reviewed_memo):
    m = marks(cm.check(reviewed_memo, require_review=True))
    assert m["前提と丁寧さ"] == "✔" and m["推論距離の手当て"] == "✔"


def test_memo_without_familiarity_blocks(memo):
    """必須の「聞き手のテーマへの詳しさ」が無いと ✘（先へ進めない）。丁寧さは、書いていなければ詳しさから決まるので無くてよい。"""
    s = memo.read_text(encoding="utf-8")
    memo.write_text(re.sub(r"^- 丁寧さ：.*\n", "", s, flags=re.M), encoding="utf-8")
    assert marks(cm.check(memo))["前提と丁寧さ"] == "✔"
    memo.write_text(re.sub(r"^- 聞き手のテーマへの詳しさ：.*\n", "", s, flags=re.M), encoding="utf-8")
    res = cm.check(memo)
    assert marks(res)["前提と丁寧さ"] == "✘"
    assert "聞き手のテーマへの詳しさ" in next(msg for _, item, msg in res if item == "前提と丁寧さ")


def test_course_default_level_is_zero(memo):
    """丁寧さ 0：用語以外の「要」が1つでもあれば手当てが要る（ゼミの既定 1 なら要らない）。「深」は数えない。"""
    s = memo.read_text(encoding="utf-8")
    s = re.sub(r"^- 丁寧さ：.*\n", "", s, flags=re.M)
    s = re.sub(r"^## 9\..*", "## 9. 引っかかりへの手当て\n", s, flags=re.M | re.S)
    memo.write_text(s, encoding="utf-8")
    memo.with_name("memo_review.md").write_text(
        "[2] 「前提 ⇒ 結論」｜論拠｜要｜補う前提：なぜそうなるか｜使う所：2｜架け方：原稿で1文\n"
        "[3] 「図 ⇒ 結論」｜根拠｜深｜補う前提：出典｜使う所：なし｜架け方：※で出典\n"
        "\n## 根\n- なし（試し）\n\n## AI の問い\n- なし（試し）\n", encoding="utf-8")
    res = cm.check(memo)
    assert marks(res)["推論距離の手当て"] == "✘"
    msg = next(msg for _, item, msg in res if item == "推論距離の手当て")
    assert "[2]" in msg and "[3]" not in msg     # 深（3枚目）は手当てを求めない


def test_memo_review_required_only_at_the_end(memo):
    assert marks(cm.check(memo))["推論距離の手当て"] == "・"
    assert marks(cm.check(memo, require_review=True))["推論距離の手当て"] == "✘"


def test_numeric_points_need_sources(memo):
    text = memo.read_text(encoding="utf-8")
    memo.write_text(text.replace("1750億個の数、2020年〔事実6〕", "1750億個の数、2020年", 1), encoding="utf-8")
    assert marks(cm.check(memo))["要点の出どころ"] == "△"


def test_course_needs_a_recap_slide(memo, monkeypatch):
    """本文6枚以上の講座は、最後にまとめの枚（役割「まとめ」）。睡眠の比べで、まとめの枚が無いと採点者2人が減点した"""
    monkeypatch.delenv("SENSEI_SKIP_EXAMPLE_COPY", raising=False)
    t = memo.read_text(encoding="utf-8")
    no = re.sub(r"^\| 13 \| まとめ \|.*\n", "", t, count=1, flags=re.M)   # 見本のまとめの枚を外し、あとの枚を詰める
    no = re.sub(r"^\| (1[4-7]) \|", lambda m: f"| {int(m.group(1)) - 1} |", no, flags=re.M)
    assert no != t
    memo.write_text(no, encoding="utf-8")
    assert marks(cm.check(memo))["まとめの枚"] == "✘"
    memo.write_text(t, encoding="utf-8")
    assert len(cm.body_rows(t)) == 11   # まとめの枚は本文に数えない
    assert marks(cm.check(memo))["まとめの枚"] == "✔"


def test_thin_slides_are_stopped():
    """本文の量：講座は 40字未満で ✘・80字未満で △、発表は 30字未満だけ ✘。大きな数字・図が主役の枚は数えない。"""
    head = ["#", "●見出し", "図で見せるもの", "本文の要点", "本文の形", "役割"]
    row = lambda n, pts, fig="仕組み：模式図：x", form="ラベル": [str(n), "見出し", fig, pts, form, "本文"]
    long_ = "温度：4 K で抵抗が飽和し、表面の伝導が残る〔事実1〕 / 理由：内部に隙間が開き、縁だけが流れる〔事実2〕 / 例：同じ試料で 10 K では金属のふるまい、磁場をかけても縁の伝導は残る〔事実3〕 / 限り：薄い試料だけで確かめた〔事実4〕"
    MID = "格子のずれ：7%、周期 約5 nm で電子が重くなる〔事実3〕 / W 層：軽い正孔の広い帯で、電場で上下に動かせる〔事実4〕"
    assert cm.thin_amount([head, row(2, long_)])[0] == "✔"
    assert cm.thin_amount([head, row(2, long_), row(3, MID)])[0] == "△"
    assert cm.thin_amount([head, row(2, long_), row(3, "格子：7% / W 層：広い帯")])[0] == "✘"
    assert cm.thin_amount([head, row(2, long_), row(3, "17%", fig="比べる：大きな数字：17%")])[0] == "✔"
    assert cm.thin_amount([head, row(2, MID)], talk=True)[0] == "✔"
    assert cm.thin_amount([head, row(2, "格子：7% / 広い帯")], talk=True)[0] == "✘"


def test_layout_uses_course_amount_only_for_courses():
    """check_layout：確認問題の枚があるデッキ（講座）は目安 100〜150字、ほかは 80〜120字。同じ処理で前のデッキの値を残さない。"""
    import check_layout as cl
    quiz = [{"slide": 2, "name": "見出し", "text": "●確認問題"}]
    assert cl.is_course_deck(quiz, 2) and not cl.is_course_deck([{"slide": 1, "name": "見出し", "text": "●背景"}], 1)
    assert cl.COURSE_AMOUNT["TEXT_AIM"] == "100〜150字" and cl.TALK_AMOUNT["TEXT_AIM"] == "80〜120字"
