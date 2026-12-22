"""AI の問い（事前のコメント）：スライドの手当ては根だけにし、根で閉じなかった穴は、根の担当がレビューの「## AI の問い」に書き、
precomments.py が原稿のページの置き場に入れ、渡したあとで答える（inference-distance.md 5節4。paper-live-diagram の事前のコメントと同じ形・印・順）。"""
import json
import subprocess
import sys
from pathlib import Path
from paths import SKILL

ROOT = SKILL
sys.path.insert(0, str(ROOT / "scripts"))
import answers_add  # noqa: E402
import precomments as pc  # noqa: E402

REVIEW = """## 推論距離

- [3] 「温度を上げる ⇒ 待ち時間が縮む」｜論拠｜筋｜補う前提：山を越える回数が増える｜使う所：3｜架け方：原稿で1文
- [5] 「τ が縮む ⇒ 速く緩和」｜論拠｜筋｜補う前提：越える回数が増えると待ちが減る｜使う所：5｜架け方：原稿で1文
- [6] 「単位 meV ⇒ 温度」｜用語｜語｜補う前提：1 meV は約 12 K｜使う所：6｜架け方：括弧

## 根

- R1 山を越える速さが温度で決まる｜仕組み｜穴：[3]・[5]｜芯：「温度が上がると山を越える回数が指数で増え、待つ時間はその逆で縮む」

## AI の問い

- [3] 根R1｜引用：「山を越える」｜問い：温度で、何がどう変わるの？
- [5] 穴「τ が縮む ⇒ 速く緩和」｜根：R1｜引用：「待ち時間」｜問い：待ち時間が短いと、どうして速く緩和するの？
- [6] 穴「単位 meV ⇒ 温度」｜根：なし｜引用：「meV」｜問い：meV は温度でいうとどれくらい？
"""
TEXTS = {3: "粒子は山を越えるたびに動きます。", 5: "待ち時間は温度で変わります。", 6: "エネルギーは 10 meV ほどです。"}
NOTES = ["表紙", "", "粒子は山を越えるたびに動きます。", "", "待ち時間は温度で変わります。", "エネルギーは 10 meV ほどです。"]


def marks(res):
    return {item: (m, msg) for m, item, msg in res}


def test_lines_are_read_and_checked():
    qs, bad = pc.parse(REVIEW)
    assert not bad and [q["slide"] for q in qs] == [3, 5, 6]
    assert qs[0]["root"] and qs[0]["rid"] == "R1" and qs[1]["rid"] == "R1" and qs[2]["rid"] == ""
    assert marks(pc.lines_check(REVIEW, TEXTS))["AI の問い"][0] == "✔"
    # 根の問いの無い根・無い穴・原稿に無い引用・形の崩れた行は ✘
    no_root_q = REVIEW.replace("- [3] 根R1｜引用：「山を越える」｜問い：温度で、何がどう変わるの？\n", "")
    assert "根の問いが無い根：R1" in marks(pc.lines_check(no_root_q, TEXTS))["AI の問い"][1]
    stray = REVIEW.replace("穴「単位 meV ⇒ 温度」", "穴「無い穴」")
    assert "穴の行に無い穴" in marks(pc.lines_check(stray, TEXTS))["AI の問い"][1]
    assert "引用がその枚の原稿に無い" in marks(pc.lines_check(REVIEW, {**TEXTS, 6: "別の文"}))["AI の問い"][1]
    broken = REVIEW + "- [7] 穴「x ⇒ y」｜問い：引用が無い\n"
    assert "形の崩れた行" in marks(pc.lines_check(broken, TEXTS))["AI の問い"][1]
    # 根の段の前は何も言わない。根のあとで節が無ければ ✘（無いときも `- なし（理由）`）
    assert pc.lines_check(REVIEW.split("## 根")[0], TEXTS) == []
    assert marks(pc.lines_check(REVIEW.split("## AI の問い")[0], TEXTS))["AI の問い"][0] == "✘"
    assert marks(pc.lines_check(REVIEW.split("## AI の問い")[0] + "## AI の問い\n- なし（根で全部閉じた）\n", TEXTS))["AI の問い"][1].startswith("根の問いが無い根")


def test_questions_are_capped_by_body_slides():
    """問いの総数は本文の枚数まで。超えたら ✘（問いに回しすぎて本文が粗くなった）。枚数が分からないときは数えない。"""
    assert marks(pc.lines_check(REVIEW, TEXTS, body_n=3))["AI の問い"][0] == "✔"
    m, msg = marks(pc.lines_check(REVIEW, TEXTS, body_n=2))["AI の問い"]
    assert m == "✘" and "3 件" in msg and "2 枚" in msg and "本文・原稿に中身を入れる" in msg
    assert marks(pc.lines_check(REVIEW, TEXTS))["AI の問い"][0] == "✔"


def test_cap_counts_body_slides_of_the_memo_and_care_in_the_script_is_a_destination(tmp_path):
    """設計メモの表の本文の枚（表紙・まとめは除く）で数える。原稿に入れた穴の行も行き先になる。"""
    import check_outline as co
    import check_memo
    head = "- 聞き手のテーマへの詳しさ：多少知っている\n\n## 2. 話の順番\n\n| # | ●見出し | 青帯 |\n|---|---|---|\n| 1 | 表紙 | — |\n"
    care = "\n## 9. 引っかかりへの手当て\n- [3] 根R1 → 原稿の最初に\n- [5] 根R1 の言い直し：「待ちが減るのは越える回数が増えるから」（原稿）\n"
    two = head + "| 3 | 山を越える | a |\n| 5 | 待ち時間 | b |\n| 7 | まとめ | c |\n" + care
    assert len(check_memo.body_rows(two)) == 2
    rv = tmp_path / "memo_review.md"
    rv.write_text(REVIEW, encoding="utf-8")

    def run(text):
        return co.reasoning(tmp_path / "memo.md", text, review="memo_review.md", default_level=0, what="設計メモ")
    assert any(m == "✘" and "本文の 2 枚より多い" in msg for m, _, msg in run(two))
    rv.write_text(REVIEW.replace("- [6] 穴「単位 meV ⇒ 温度」｜根：なし｜引用：「meV」｜問い：meV は温度でいうとどれくらい？\n", ""), encoding="utf-8")
    assert any(m == "✘" and "[6]" in msg for m, item, msg in run(two) if item == "推論距離の手当て")
    ok = run(two + "- [6] 穴 → 本文に「1 meV は約 12 K」（根と別）\n")
    assert {m for m, item, _ in ok if item in ("AI の問い", "推論距離の手当て")} == {"✔"}


def test_items_have_the_paper_shape_and_order(tmp_path):
    """読む人のコメントと同じ形（kind text・引用の位置）に "by":"ai"、根の問いは "root":true。番号はスライドの順。"""
    ai, err = pc.build(REVIEW, NOTES)
    assert not err and len(ai) == 3 and all(c["by"] == "ai" and c["kind"] == "text" for c in ai)
    root = next(c for c in ai if c.get("root"))
    assert root["core"].startswith("温度が上がると") and root["name"].startswith("山を越える")
    leaf = next(c for c in ai if c["slide"] == 5)
    assert leaf["rid"] == "R1" and leaf["gap"] == "越える回数が増えると待ちが減る" and NOTES[4][leaf["start"]:leaf["end"]] == "待ち時間"
    # 置き場に読む人のコメントがあれば残し、番号はそのあとから（答えの番号とも重ならない）
    store = tmp_path / "store"
    (store / "comments").mkdir(parents=True)
    user = {"id": "u1", "n": 1, "slide": 2, "kind": "region", "rect": [0, 0, .5, .5], "comment": "ここは？"}
    (store / "comments" / "live.json").write_text(json.dumps({"format": "zemi-comments", "version": 1, "comments": [user]}), encoding="utf-8")
    added, err = pc.insert(store, tmp_path / "x_原稿.html", REVIEW, NOTES)
    assert added == 3 and not err
    cs = json.loads((store / "comments" / "live.json").read_text(encoding="utf-8"))["comments"]
    assert [c["n"] for c in cs] == [1, 2, 3, 4] and cs[0]["id"] == "u1" and any(c.get("root") for c in cs)
    # 番号はスライドの順（一覧の並びと同じ）。根の問いでも先にしない（答える順は answers_add.pick が根の印で決める）
    assert [(c["slide"], c["start"]) for c in cs[1:]] == sorted((c["slide"], c["start"]) for c in cs[1:])
    # 作り直しても同じ id は足さない（答えと食い違わない）。行の順を変えても id は同じ
    head, sec = REVIEW.split("## AI の問い")
    assert pc.insert(store, tmp_path / "x_原稿.html", REVIEW, NOTES)[0] == 0
    assert {pc.qid(q) for q in pc.parse(head + "## AI の問い\n" + "\n".join(reversed(sec.splitlines())))[0]} == {c["id"] for c in cs[1:]}
    assert pc.missing_in_store(tmp_path, store) == []      # レビューが無い作業フォルダは何も求めない
    # 引用がページの原稿に無ければ、1件も入れない
    store2 = tmp_path / "store2"
    store2.mkdir()
    added, err = pc.insert(store2, tmp_path / "x_原稿.html", REVIEW, NOTES[:5] + ["別の文"])
    assert added == 0 and err and "meV" in err[0] and not (store2 / "comments" / "live.json").exists()


def test_missing_questions_are_reported(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    (work / "outline_review.md").write_text(REVIEW, encoding="utf-8")
    store = tmp_path / "s"
    store.mkdir()
    assert pc.missing_in_store(work, store) == ["[3]", "[5]", "[6]"]
    pc.insert(store, tmp_path / "x_原稿.html", REVIEW, NOTES)
    assert pc.missing_in_store(work, store) == []


def test_reader_comments_first_then_one_ai_question():
    """答える順：読む人のコメント（追加のコメントも）が先。なければ AI の問いを1件、根の問いが先（paper の livelib.pick と同じ）。"""
    leaf = {"id": "a2", "n": 2, "by": "ai", "comment": "葉"}
    root = {"id": "a3", "n": 3, "by": "ai", "root": True, "comment": "根"}
    user = {"id": "u5", "n": 5, "comment": "読む人"}
    es = answers_add.todo_entries([leaf, root, user], {})
    assert [e[1]["id"] for e in answers_add.pick(es)] == ["u5"]
    es = answers_add.todo_entries([leaf, root], {})
    assert [e[1]["id"] for e in answers_add.pick(es)] == ["a3"]
    es = answers_add.todo_entries([leaf], {})
    assert [e[1]["id"] for e in answers_add.pick(es)] == ["a2"]
    # AI の問いへの、読む人の追加のコメントは読む人の物
    leaf_r = dict(leaf, replies=[{"id": "r1", "n": 1, "comment": "もう少し"}])
    es = answers_add.todo_entries([leaf_r, root], {"a2": {"comment": "葉"}})
    assert [(e[1]["id"], e[2] and e[2]["id"]) for e in answers_add.pick(es)] == [("a2", "r1")]


def test_comments_read_shows_one_question_with_its_memo(tmp_path):
    store = tmp_path / "store"
    (store / "comments").mkdir(parents=True)
    pc.insert(store, tmp_path / "x_原稿.html", REVIEW, NOTES)
    lp = store / "comments" / "live.json"
    run = lambda: subprocess.run([sys.executable, str(ROOT / "scripts" / "comments_read.py"), str(lp), "--out", str(store / "comments"), "--no-move"],
                                 capture_output=True, text=True, encoding="utf-8").stdout
    out = run()
    assert out.count("【AI の事前のコメント") == 1 and "【AI の事前のコメント・根の問い】" in out and "芯：「温度が上がると" in out
    assert "AI の問いはあと 2 件" in out
    # 根の問いに答えると、次は葉。根の問いの番号を指す
    (store / "answers.json").write_text(json.dumps({"answers": [{"id": pc.qid(pc.parse(REVIEW)[0][0]), "n": 1, "slide": 3,
                                                                 "comment": "温度で、何がどう変わるの？", "text": "答え"}]}), encoding="utf-8")
    out = run()
    assert out.count("【AI の事前のコメント】") == 1 and "根の問い #1 の答え" in out and "補う前提：越える回数" in out
    # 読む人のコメントが来れば、そちらだけ
    d = json.loads(lp.read_text(encoding="utf-8"))
    d["comments"].append({"id": "u9", "n": 9, "slide": 2, "kind": "region", "rect": [0, 0, .5, .5], "comment": "読む人の質問"})
    lp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    out = run()
    assert "読む人の質問" in out and "【AI の事前のコメント" not in out


def test_numbers_follow_slide_order_not_root_first():
    """根の問いが後ろの枚にあっても、番号はスライドの順（ページの一覧はスライドの順に並ぶので、根から振ると #4 が #1 より上に出た。2026-12-21）"""
    ai = [{"id": "q5", "slide": 5, "start": 0, "root": True}, {"id": "q2", "slide": 2, "start": 9}, {"id": "q2a", "slide": 2, "start": 1}]
    d, added = pc.merge(None, ai, {}, {})
    assert added == 3 and [(c["id"], c["n"]) for c in d["comments"]] == [("q2a", 1), ("q2", 2), ("q5", 3)]
