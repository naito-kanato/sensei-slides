"""比べのお題の漏れ：スキルを比べる（同じお題で何本も作り、名前を伏せて採点する）とき、お題の問い・答え・図の言葉が
担当の読む文に載っていると、作り手が写せて比べが崩れる（過去に2回起きた）。比べのデッキの文の切れ端が出ていないかを見る。

    SENSEI_SLIDES_COMPARE_DIRS="<比べのフォルダ>;<比べのフォルダ>" python -m pytest -q tests/test_topic_leak.py

照らす元：各フォルダの */_work/*/memo.md（2節の表の青帯・本文の要点の列と、3節の表の主張の列）・script.md・outline.md。
  切れ端は、日本語は空白・記号を挟まずに8字続く並び、英語は記号を挟まない語の並び（小文字・空白1つ）の24字。
照らす先：SKILL.md・references/*.md・assets/briefs/*.md と、scripts/*.py の文字列（検査が出す文とモジュールの説明。
  関数・クラスの docstring は作り手に見えない所なので照らさない）。見本（examples/）も担当が形を見るために読むので、
  既定で照らす（外すなら -k "not examples"、関数なら find_leaks(dirs, examples=False)）。見本と同じお題なら、比べのお題のほうを変える。
一般の言い回しは当たりにしない：雛形（assets/ の .md）と見本にもともとある切れ端は除き、残った当たりも、雛形・見本に2回以上出る語
  （漢字・カタカナの2字以上の語と英数字）だけでできていて、続く長さが短ければ除く（試しで当たった原稿の決まった句
  「〜だと思いますか」「確かめられません」の類いは 8〜12字。前に漏れたお題の問いは、かなと1字の漢字だけの 16字の句だった）。
  見本を照らすときは、その見本の組の代わりに、ほかの組の見本と担当の読む文を雛形に足して除く。見本は講義の原稿そのもので
  長い言い回しも重なるので、長さでは当たりにせず、お題の語だけを見る。別のお題の見本とも1句ほどは偶然に重なる（試しで
  8字の句が1つ）ので、見本は1つの組で違う句が EX_MIN 以上当たったとき（同じお題のとき）だけ出す。
環境変数が無い・フォルダが無いときは飛ばす。お題の言葉はこのファイルに書かない（公開リポジトリに残る）。
"""
import ast
import functools
import io
import os
import re
import tokenize
from pathlib import Path

import pytest

import check_memo

ROOT = Path(__file__).resolve().parents[1]
JA_N, EN_N = 8, 24           # 切れ端の字数（日本語・英語）
JA_LONG, EN_LONG = 13, 40     # これ以上続けて同じなら、一般の語だけでも写しとみなす（担当の読む文だけ）
COMMON = 2                    # 雛形・見本にこの回数以上出る語は、一般の語
EX_MIN = 3                    # 見本は、1つの組で違う句がこの数以上当たったときだけ出す
RUN = re.compile(r"[^\W_]+")                                                 # 空白・記号を挟まない文字の並び
KANA_KANJI = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
EN = re.compile(r"[A-Za-z0-9]+(?:[ \t]+[A-Za-z0-9]+)*")                      # 記号を挟まない英数字の語の並び
WORD = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff々]{2,}|[\u30a1-\u30fa\u30fc]{2,}|[A-Za-z0-9]+")
MEMO_COLS = (("話の順番", ("青帯", "本文の要点")), ("事実と出典", ("主張",)))
STRINGS = {tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING)}


def windows(line):
    """[(始まり, 終わり, 切れ端)]：1行の切れ端。日本語は8字、英語は小文字にそろえ空白を1つにした24字。"""
    out = []
    for m in RUN.finditer(line):
        r = m.group(0)
        if len(r) >= JA_N and KANA_KANJI.search(r):
            out += [(m.start() + k, m.start() + k + JA_N, r[k:k + JA_N]) for k in range(len(r) - JA_N + 1)]
    for m in EN.finditer(line):
        pos = [p for p in range(m.start(), m.end()) if not (line[p] in " \t" and line[p - 1] in " \t")]
        t = "".join(" " if line[p] in " \t" else line[p].lower() for p in pos)
        if len(t) >= EN_N and re.search("[a-z]", t):
            out += [(pos[k], pos[k + EN_N - 1] + 1, t[k:k + EN_N]) for k in range(len(t) - EN_N + 1)]
    return out


def spans(line, keys):
    """[[始まり, 終わり, 最初の切れ端]]：keys の切れ端が重なり合って続く所。"""
    out = []
    for s, e, k in sorted(w for w in windows(line) if w[2] in keys):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e, k])
    return out


def memo_cells(text):
    """設計メモの2節の表の青帯・本文の要点の列と、3節の表の主張の列。"""
    out = []
    for section, heads in MEMO_COLS:
        rows = check_memo.table_rows(text, section) or [[]]
        cols = [i for i, h in enumerate(rows[0]) if h.startswith(heads)]
        out += [r[i] for r in rows[1:] for i in cols if i < len(r)]
    return out


def sources(dirs):
    """{切れ端: 出どころ}：比べのデッキの照らす元（出どころは、比べのフォルダの親からの道）。"""
    src = {}
    for d in dirs:
        texts = [(f, "\n".join(memo_cells(f.read_text(encoding="utf-8")))) for f in sorted(d.glob("*/_work/*/memo.md"))]
        texts += [(f, f.read_text(encoding="utf-8")) for pat in ("*/_work/*/script.md", "*/_work/*/outline.md")
                  for f in sorted(d.glob(pat))]
        for f, text in texts:
            for line in text.split("\n"):
                for _, _, k in windows(line):
                    src.setdefault(k, f.relative_to(d.parent).as_posix())
    return src


def text_lines(path):
    return list(enumerate(path.read_text(encoding="utf-8").split("\n"), 1))


def py_strings(path):
    """[(行, 文)]：.py の文字列の行（関数・クラスの docstring は除く。エスケープは空白に）。"""
    src = path.read_text(encoding="utf-8")
    docs = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and ast.get_docstring(n, clean=False) is not None:
            docs |= set(range(n.body[0].lineno, n.body[0].end_lineno + 1))
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in STRINGS and tok.start[0] not in docs:
            out += [(tok.start[0] + k, s) for k, s in enumerate(re.sub(r"\\.", " ", tok.string).split("\n"))]
    return out


@functools.lru_cache(maxsize=4)
def context(dirs, root):
    """照らす元と、スキルの文（担当の読む文・雛形・見本の組）。ファイルごとに、そこに出る照らす元の切れ端と、小文字にした文。"""
    src = sources(dirs)
    worker = [(p, text_lines(p)) for p in [root / "SKILL.md", *sorted((root / "references").glob("*.md")),
                                           *sorted((root / "assets" / "briefs").glob("*.md"))]]
    worker += [(p, py_strings(p)) for p in sorted((root / "scripts").rglob("*.py"))]
    templates = [(p, text_lines(p)) for p in sorted((root / "assets").glob("*/*.md")) if p.parent.name not in ("briefs", "claude")]
    groups = {}                                       # 見本は .md・.py をまるごと（担当が形を見るために読む）。言語違い（zemi と zemi_en）は1つの組
    for p in sorted((root / "examples").rglob("*")):
        if p.suffix in (".md", ".py") and p.is_file():
            groups.setdefault(re.sub(r"_en$", "", p.relative_to(root / "examples").parts[0]), []).append((p, text_lines(p)))
    files = worker + templates + [f for fs in groups.values() for f in fs]
    found = {p: {k for _, line in lines for _, _, k in windows(line) if k in src} for p, lines in files}
    low = {p: "\n".join(line for _, line in lines).lower() for p, lines in files}
    return src, worker, templates, groups, found, low


def check(ctx, targets, background, by_length=True):
    """[(ファイル, 行, 切れ端, お題の語, 出どころ)]：targets の中で、background に無い照らす元の切れ端が続く所のうち、
    background に COMMON 回より少なくしか出ない語（お題の語）を含む所と、by_length なら JA_LONG・EN_LONG 字以上続く所。"""
    src, _, _, _, found, low = ctx
    keys = src.keys() - set().union(*(found[p] for p, _ in background))
    counts, out = {}, []

    def rare(w):
        if w not in counts:
            counts[w] = sum(low[q].count(w) for q, _ in background)
        return counts[w] < COMMON

    for p, lines in targets:
        for i, line in lines:
            for s, e, k in spans(line, keys):
                words = [w for w in WORD.findall(line[s:e]) if rare(w.lower())]
                long = e - s >= (JA_LONG if KANA_KANJI.search(line[s:e]) else EN_LONG)
                if words or (by_length and long):
                    out.append((p, i, line[s:e], words, src[k]))
    return out


def find_leaks(dirs, root=ROOT, examples=True, worker=True):
    """比べのデッキの切れ端が、担当の読む文（examples=True なら見本も）に出た所。"""
    ctx = context(tuple(dirs), root)
    _, texts, templates, groups, _, _ = ctx
    hits = check(ctx, texts, templates + [f for fs in groups.values() for f in fs]) if worker else []
    if examples:
        for g, fs in groups.items():
            found = check(ctx, fs, templates + texts + [f for h, other in groups.items() if h != g for f in other], by_length=False)
            if len({frag for _, _, frag, _, _ in found}) >= EX_MIN:
                hits += found
    return hits


def report(hits, root=ROOT):
    return "\n".join(f"{p.relative_to(root).as_posix()}:{i}: 「{frag}」（"
                     + (f"雛形・見本に無い語：{'・'.join(words)}" if words else f"{len(frag)}字続く") + f"／比べ：{where}）"
                     for p, i, frag, words, where in hits)


def compare_dirs():
    """環境変数 SENSEI_SLIDES_COMPARE_DIRS の比べのフォルダ（; 区切り）。無ければ飛ばす。"""
    dirs = [Path(p.strip().strip('"')) for p in os.environ.get("SENSEI_SLIDES_COMPARE_DIRS", "").split(";") if p.strip()]
    if not dirs:
        pytest.skip("SENSEI_SLIDES_COMPARE_DIRS が無い（比べのフォルダを ; で区切って渡す）")
    missing = [str(d) for d in dirs if not d.is_dir()]
    if missing:
        pytest.skip("比べのフォルダが無い：" + "；".join(missing))
    if not any(any(d.glob(f"*/_work/*/{n}")) for d in dirs for n in ("memo.md", "script.md", "outline.md")):
        pytest.skip("比べのフォルダに */_work/*/ の memo.md・script.md・outline.md が無い")
    return dirs


def test_compare_topic_not_in_worker_text():
    hits = find_leaks(compare_dirs(), examples=False)
    assert not hits, "比べのお題の言葉が、担当の読む文に出ている（例はお題によらない言い方にする）：\n" + report(hits)


def test_compare_topic_not_in_examples():
    hits = find_leaks(compare_dirs(), worker=False)
    assert not hits, "比べのお題の言葉が、見本に出ている（見本と同じお題なら、比べのお題のほうを変える）：\n" + report(hits)


def test_leak_check_finds_copied_text(tmp_path):
    """しくみの確かめ（環境変数なしでも走る）：作り物のスキルと比べのデッキで、お題の語を含む写しと長い写しは当たり、
    一般の語だけの短い句・雛形の文・関数の docstring は当たらない。見本は同じお題（3句）の組だけが当たり、偶然の1句の組は
    当たらない。examples=False で見本は外れる。語は作り物（十干十二支）。"""
    def put(rel, text):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    leak, other = "甲乙装置は丙丁の段で戊己を返す", "庚辛の器に壬癸を入れて混ぜる"     # お題の語を含む
    same = ["子丑の板を寅卯の台に並べて置く", "辰巳の粉は午未の液で溶けて固まる", other]  # 同じお題の見本の3句
    lone = "申酉の札は戌亥の箱に入る"                                         # 別のお題の見本と偶然重なる1句
    plain, frame, long = "確認問題で確かめます", "この回のまとめと確認問題です", "それはまだここではいえないのです"
    put("cmp/一/_work/題_01/memo.md", f"## 2. 話の順番\n\n| # | ●見出し | 青帯（結論） | 本文の要点 |\n|---|---|---|---|\n"
                                    f"| 2 | 甲 | {leak} | {other} |\n\n## 3. 事実と出典\n\n| 主張 | 値 |\n|---|---|\n| {leak} | — |\n")
    put("cmp/一/_work/題_01/script.md", f"## 2\n\n{plain}。{frame}。{long}。{same[0]}。{same[1]}。{lone}。\n")
    root = tmp_path / "skill"
    put("skill/SKILL.md", "使い方\n")
    put("skill/references/guide.md", f"例：{leak}\n句（「{plain}」）\n{frame}\n{long}\n")
    put("skill/assets/briefs/担当.md", "依頼文\n")
    put("skill/assets/course/memo.md", f"{frame}\n確認問題の解答\n")
    put("skill/scripts/tool.py", f'def f():\n    """{leak}"""\n    return "検査の文：{leak}"\n')
    put("skill/examples/demo/script.md", "\n".join(same) + "\n")
    put("skill/examples/other/script.md", f"{lone}\n")
    hits = {(p.relative_to(root).as_posix(), i) for p, i, *_ in find_leaks([tmp_path / "cmp"], root)}
    assert hits == {("references/guide.md", 1), ("references/guide.md", 4), ("scripts/tool.py", 3),
                    ("examples/demo/script.md", 1), ("examples/demo/script.md", 2), ("examples/demo/script.md", 3)}
    assert {p.parts[-2] for p, *_ in find_leaks([tmp_path / "cmp"], root, examples=False)} == {"references", "scripts"}
