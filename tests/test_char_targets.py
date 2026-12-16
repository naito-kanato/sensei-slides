"""字数の目安の一致：本文の字数の目安（発表・講座の1枚の「N〜M字」）は、check_layout/settings.py の定数（TALK_AMOUNT・COURSE_AMOUNT の
TEXT_AIM）を正とする。目安は SKILL.md・references・依頼文・雛形・検査の文の何か所にも書いてあり、何度か変えたので、
書いた所が定数とずれていないかを見る。

拾うのは「N〜M字」のうち、同じ文のその前に「本文」「1枚」「文字量」「目安」などがある所だけ（1行・青帯・見出し・原稿・1文・
実測・前の値などの字数の話は拾わない）。発表か講座かは、近くの「講座」の語と置き場所（assets/course）で分け、質問回答デッキは
「質問」「回答」の語・見出し・置き場所で分ける。質問回答デッキの目安は定数が無いので、書いた所どうしがそろっているかだけを見る。
scripts/*.py は文字列だけを見る（関数・クラスの docstring とコメントは見ない。定数そのものの行は前に何も無いので拾わない）。
CHANGELOG.md は経緯なので見ない。
"""
import ast
import io
import re
import tokenize
from pathlib import Path

import check_layout
from paths import REPO, SKILL

ROOT = SKILL
RANGE = re.compile(r"(\d+)\s*[〜～~]\s*(\d+)\s*字")
BODY = ("本文", "1枚", "文字量", "目安", "講座は", "発表の")             # 本文の字数の話の印（同じ文のその前）
NOT = ("1行", "全角", "青帯", "●見出し", "トピック", "原稿", "読み上げ", "1文", "実測", "中央値", "前は",
       "日本語で", "英語で", "長さ", "およそ", "notes", "言い直")              # ほかの字数の話の印
KINDS = ("発表", "講座", "質問", "回答")    # 同じ文の続きで種類だけを言い替える所（「本文 80〜120字・講座 …字」）
STRINGS = {tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING)}


def aim(text):
    """「80〜120字」→ (80, 120)"""
    m = RANGE.search(text)
    return int(m.group(1)), int(m.group(2))


def md_lines(path):
    return [(i, line, None) for i, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1)]


def py_lines(path):
    """[(行, 文, 関数)]：.py の文字列の行（関数・クラスの docstring は除く）。関数は見出しの効く範囲に使う。"""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    docs, funcs = set(), []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            funcs.append((n.lineno, n.end_lineno))
            if ast.get_docstring(n, clean=False) is not None:
                docs |= set(range(n.body[0].lineno, n.body[0].end_lineno + 1))
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in STRINGS and tok.start[0] not in docs:
            for k, s in enumerate(tok.string.split("\n")):
                i = tok.start[0] + k
                out.append((i, s, max((f for f in funcs if f[0] <= i <= f[1]), default=None)))
    return out


def owner(line, pos):
    """pos を囲む括弧の前の12字（「本文（1行は18〜20字）」の「本文」）。括弧の外なら空。"""
    depth = 0
    for j in range(pos - 1, -1, -1):
        if line[j] in "）)":
            depth += 1
        elif line[j] in "（(":
            if depth == 0:
                return line[max(0, j - 12):j]
            depth -= 1
    return ""


def right(line, end):
    """すぐ後ろの括弧の中身（「80〜100字（質問の行が上にあるので…）」）。中に別の字数があれば空。"""
    m = re.match(r"\s*[（(]([^（）()]*)[）)]", line[end:])
    return m.group(1) if m and not RANGE.search(m.group(1)) else ""


def targets(path, lines):
    """[(行, "N〜M字", 種類)]：本文の字数の目安。種類は talk（発表）・course（講座）・answer（質問回答デッキ）。"""
    out, head, scope = [], "", None
    for i, line, sc in lines:
        if sc != scope:
            head, scope = "", sc
        if re.match(r"\s*[rRbBuUfF]*[\"']*#", line):
            head = line
        prev = 0
        for m in RANGE.finditer(line):
            sentence = line[:m.start()][line[:m.start()].rfind("。") + 1:]
            left = line[prev:m.start()]                    # 1つ前の字数からここまで（「本文 80〜120字・講座 …字」の「・講座 」）
            left, prev = left[left.rfind("。") + 1:], m.end()
            body = any(k in left for k in BODY) or (any(k in left for k in KINDS) and any(k in sentence for k in BODY))
            if not body or any(k in left + owner(line, m.start()) for k in NOT):
                continue
            near = left + right(line, m.end())
            if any(k in near + head for k in ("質問", "回答")) or path.name == "answer-deck.md" or path.parent.name == "answers":
                kind = "answer"
            elif "講座" in near or path.parent.name == "course":
                kind = "course"
            else:
                kind = "talk"
            out.append((i, m.group(0), kind))
    return out


def all_targets(root=ROOT):
    """{種類: [(ファイル, 行, "N〜M字")]}：スキルの文の中の本文の字数の目安。"""
    files = [root / "SKILL.md", REPO / "README.md", REPO / "README.ja.md", *sorted((REPO / "docs").glob("*.md")),   # README・docs はスキルの外（リポジトリの一番上）
             *sorted((root / "references").glob("*.md")), *sorted((root / "assets").rglob("*.md"))]
    found = {"talk": [], "course": [], "answer": []}
    for p in [f for f in files if f.is_file()] + sorted((root / "scripts").rglob("*.py")):
        for i, text, kind in targets(p, py_lines(p) if p.suffix == ".py" else md_lines(p)):
            found[kind].append((p.relative_to(REPO).as_posix(), i, text))
    return found


def test_text_targets_match_constants():
    found = all_targets()
    want = {"talk": check_layout.TALK_AMOUNT["TEXT_AIM"], "course": check_layout.COURSE_AMOUNT["TEXT_AIM"]}
    assert found["talk"] and found["course"], f"本文の字数の目安が見つからない（拾い方が壊れた？）：{found}"
    bad = [f"{p}:{i}: {text}（{'発表' if kind == 'talk' else '講座'}の目安は定数 TEXT_AIM＝{want[kind]}）"
           for kind in want for p, i, text in found[kind] if aim(text) != aim(want[kind])]
    answers = {aim(text) for _, _, text in found["answer"]}
    if len(answers) > 1:
        bad += [f"{p}:{i}: {text}（質問回答デッキの目安が、書いた所でそろっていない）" for p, i, text in found["answer"]]
    assert not bad, "本文の字数の目安が check_layout/settings.py の定数とずれている：\n" + "\n".join(bad)


def test_amount_constants_in_order():
    """定数どうしの大小：図が主役の枚の下限 ≤ 下限 ≤ 目安の下端（＝TEXT_FULL_CHARS）< 目安の上端 < 目安超え < 上限。
    行数は目安超え < 上限。講座の目安は発表の目安より小さくしない。"""
    for name, a in (("TALK_AMOUNT", check_layout.TALK_AMOUNT), ("COURSE_AMOUNT", check_layout.COURSE_AMOUNT)):
        lo, hi = aim(a["TEXT_AIM"])
        assert a["TEXT_MIN_CHARS_FIG"] <= a["TEXT_MIN_CHARS"] <= a["TEXT_FULL_CHARS"] == lo, name
        assert lo < hi < a["TEXT_TARGET_CHARS"] < a["TEXT_MAX_CHARS"], name
        assert a["TEXT_TARGET_LINES"] < a["TEXT_MAX_LINES"], name
    talk, course = aim(check_layout.TALK_AMOUNT["TEXT_AIM"]), aim(check_layout.COURSE_AMOUNT["TEXT_AIM"])
    assert talk[0] <= course[0] and talk[1] <= course[1]


# 講座の原稿（script.md・notes.md）の1枚の字数の目安は check_memo.SCRIPT_AIM を正とする（依頼文は brief.py が {script_aim} で埋める）。
# 前は依頼文（設計 300〜400字・制作 250〜300字）・scaffold の notes.md のコメント（400字前後）・steps.md（400字前後）・check_notes（380字）で食い違った。
# 拾うのは本文の字数の目安より大きい「N〜M字」（N が 200 以上）と、講座の原稿の「N字前後」「N字を切らない」。実測・見本の値の話は拾わない
SCRIPT_RANGE_MIN = 200
MEASURED = ("見本", "中央値", "実測", "比べ", "前は", "最大")


def script_targets(root=ROOT):
    """[(ファイル, 行, 見つけた文, 種類)]：種類は aim（「N〜M字」）・single（講座の原稿の「N字前後」）・floor（講座の原稿の「N字を切らない」）。"""
    files = [root / "SKILL.md", REPO / "README.md", REPO / "README.ja.md", *sorted((REPO / "docs").glob("*.md")),   # README・docs はスキルの外（リポジトリの一番上）
             *sorted((root / "references").glob("*.md")), *sorted((root / "assets").rglob("*.md"))]
    out = []
    for p in [f for f in files if f.is_file()] + sorted((root / "scripts").rglob("*.py")):
        for i, line, _ in (py_lines(p) if p.suffix == ".py" else md_lines(p)):
            for m in re.finditer(r"(\d+)\s*[〜～~]\s*(\d+)\s*字|(\d{3})\s*字(前後|を切らない)", line):
                sentence = line[:m.end()][line[:m.start()].rfind("。") + 1:]
                if any(k in sentence for k in MEASURED):
                    continue
                if m.group(1):
                    if int(m.group(1)) >= SCRIPT_RANGE_MIN:
                        out.append((p.relative_to(REPO).as_posix(), i, m.group(0), "aim"))
                elif "講座" in sentence and any(k in sentence for k in ("原稿", "1枚", "本文の枚")):
                    out.append((p.relative_to(REPO).as_posix(), i, m.group(0), "single" if m.group(4) == "前後" else "floor"))
    return out


def test_script_targets_match_constant():
    import check_memo
    import check_notes
    found = script_targets()
    assert any(k == "aim" for *_, k in found), f"講座の原稿の字数の目安が見つからない（拾い方が壊れた？）：{found}"
    bad = []
    for p, i, text, kind in found:
        if kind == "aim" and aim(text) != aim(check_memo.SCRIPT_AIM):
            bad.append(f"{p}:{i}: {text}（講座の原稿の目安は check_memo.SCRIPT_AIM＝{check_memo.SCRIPT_AIM}）")
        elif kind == "single":
            bad.append(f"{p}:{i}: {text}（講座の原稿の目安は幅で書く：check_memo.SCRIPT_AIM＝{check_memo.SCRIPT_AIM}）")
        elif kind == "floor" and int(re.match(r"\d+", text).group(0)) != check_notes.NOTE_MIN_COURSE:
            bad.append(f"{p}:{i}: {text}（講座の原稿の床は check_notes.NOTE_MIN_COURSE＝{check_notes.NOTE_MIN_COURSE}）")
    assert not bad, "講座の原稿の1枚の字数が定数とずれている：\n" + "\n".join(bad)


def test_script_constants_in_order():
    """床 NOTE_MIN_COURSE < △ の下限 SCRIPT_MIN ≤ 目安の下端 < 上端 ≤ △ の上限 SCRIPT_MAX。"""
    import check_memo
    import check_notes
    lo, hi = aim(check_memo.SCRIPT_AIM)
    assert check_notes.NOTE_MIN_COURSE < check_memo.SCRIPT_MIN <= lo < hi <= check_memo.SCRIPT_MAX


def test_script_aim_reaches_briefs_and_notes(tmp_path):
    """依頼文の {script_aim} と、scaffold が notes.md のコメントに書く目安が、定数の値になる。"""
    import check_memo
    import scaffold
    for name in ("設計の担当.md", "制作の担当.md"):
        assert "{script_aim}" in (ROOT / "assets" / "briefs" / name).read_text(encoding="utf-8"), name
    rows = [{"#": 1, "役割": "表紙"}, {"#": 2, "役割": "本文"}]
    assert f"目安 {check_memo.SCRIPT_AIM}（" in scaffold.notes_md("memo", rows, {})
