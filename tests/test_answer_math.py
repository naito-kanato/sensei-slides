"""答えの式・#番号のリンク・一覧の幅と文字の大きさ・コメントの目次（原稿のページ。references/answer-deck.md「答えの書き方」）。

答えの文の `[式]` の行と `$…$` は、ページ（assets/notes_page/page.js の ansMath）が MathML に組む（外の部品は読みこまない）。
answers_add.py は、ページが組めない式（$ や { } が対でない・知らない命令）を ✘ で止め、文字で並べた式を WARN にする。
"""
import json
import re
import shutil
import subprocess

import pytest

import answers_add as aa
import notes_html as nh
from test_inline_answers import ITEMS, comment, draft, page_answers, setup


def page_js(lang=None):
    page = nh.build_html("Deck", ITEMS, ["", "", ""], lang=lang)
    return page, re.findall(r"<script>(.*?)</script>", page, re.S)[-1]


def test_math_errors_stop_the_import(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1), comment(2), comment(3)])
    draft(w, {"#1": "速さは $v_{max}$ に近づく。$a+b のまま", "#2": "[式] \\frac{a}{b", "#3": "式は $\\foo{x}$ で書く。"})
    assert aa.main([str(w)]) == 1
    out = capsys.readouterr().out
    assert "#1：$ の数が合わない" in out and "#2：式の { } が閉じていない" in out and "#3：ページが組めない式の命令 \\foo" in out
    assert "何も取りこんでいない" in out and page_answers(html) == {}


def test_good_math_passes_and_plain_math_warns(tmp_path, capsys):
    w, html = setup(tmp_path, [comment(1), comment(2)])
    good = ("周期は長さで決まる。\n[式] T = 2\\pi \\sqrt{\\frac{L}{g}}\n"
            "$\\hat{\\rho}$・$\\dot{f}$・$\\mathcal{M}$・$M_\\odot$・$0.2\\,\\mathrm{mM}$ も組める。")
    draft(w, {"#1": good, "#2": "E = mc² になる。\n※出典：https://example.org/?a=1"})
    assert aa.main([str(w)]) == 0
    out = capsys.readouterr().out
    assert "WARN #2：式が文字で書いてある" in out and "WARN #1" not in out
    assert page_answers(html)["c1"]["text"] == good


def test_formula_lines_do_not_count_as_sentences():
    text = "一。\n[式] a = \\frac{b}{c}\n二。$\\frac{V_{max}[S]}{K_m + [S]}$ の形。"
    assert aa.sentences(text) == 3
    assert "frac" not in aa.prose(text) and "[式]" not in aa.prose(text)


def test_page_knows_the_same_commands_as_the_check():
    """answers_add.py の MATH_CMD と、ページの ansMath が組める命令が同じ（片方だけに足さない）"""
    _, js = page_js()
    known = set()
    for name in ("MSYM", "MOP", "MACC"):
        body = re.search(r"const %s=\{(.*?)\};" % name, js, re.S).group(1)
        known |= set(re.findall(r"(\w+):'", body))
    known |= set(re.findall(r"'(\w+)'", re.search(r"const MFN=new Set\(\[(.*?)\]\)", js).group(1)))
    known |= set(re.search(r"\\\\\((text\|mathrm\|mathit\|mathbf\|operatorname)\)", js).group(1).split("|"))
    known |= set(re.search(r"\\\\\(\?:(mathcal\|mathscr)\)", js).group(1).split("|"))
    for v in re.findall(r"v==='(\w+)'", js):
        known.add(v)
    assert known == aa.MATH_CMD


def test_page_typesets_math_and_links_numbers():
    """式は MathML に組み、#41・#3-1 は押せるリンクになる（node で、ページの関数をそのまま動かす）"""
    page, js = page_js()
    assert "<script src" not in page and "<link" not in page   # 外の部品は読みこまない（オフラインで開ける）
    if not shutil.which("node"):
        pytest.skip("node が無い")
    a, b = js.index("（MATH-BEGIN）"), js.index("（MATH-END）")
    part = js[js.rindex("/*", 0, a):js.index("*/", b) + 2]
    code = ("const L={ref_t:'go'};function esc(s){return String(s).replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]))}"
            + part + ";console.log(JSON.stringify([ansLine(process.argv[1]),ansInl(process.argv[2]),ansPlain(process.argv[1])]))")
    fx = "[式] v = \\frac{v_{max}[S]}{K + [S]} \\\\ x^2"
    inl = "#41 と #3-1 の $\\hat{\\rho}$・$M_\\odot$・$\\mathcal{M}$・$\\dot{f}$・x₀"
    r = subprocess.run(["node", "-e", code, fx, inl], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    line, inline, plain = json.loads(r.stdout)
    assert line.startswith('<div class="fx">') and line.count('<div class="fxl">') == 2
    assert "<mfrac>" in line and '<math display="block">' in line
    assert "<msub><mi>v</mi><mrow><mi>max</mi>" in line   # 添え字の max は1つの組（msub が割れない）
    assert '<a class="rf" data-ref="41"' in inline and '<a class="rf" data-ref="3-1"' in inline
    assert '<mover accent="true"><mi>ρ</mi>' in inline and "⊙" in inline and "ℳ" in inline and "˙" in inline
    assert inline.endswith("・x₀")   # $…$ の外は文字のまま（式に組むのは $…$ と [式] の行だけ。answers_add.py が WARN にする）
    assert "\\frac" not in plain and "[式]" not in plain


def test_page_has_ref_jump_list_size_and_comment_toc(tmp_path):
    page, js = page_js()
    # #番号のリンク：押すと、そのコメントへ（一覧の組と本文の印。#3-1 は、その追加のコメントへ）
    assert re.search(r"document\.addEventListener\('click',e=>\{const rf=tgt\(e\)\.closest\('a\.rf'\).*?showItem\(\(f\.r\|\|f\.c\)\.id\)\},true\);", js, re.S)
    assert "function showItem(id,inList)" in js and ".map(ansLine).join('')" in js
    # 一覧の幅（左の縁のドラッグ）と文字の大きさ（A− A＋）。ブラウザが覚える
    assert 'id="cm-grip"' in page and 'id="cm-fs-dn"' in page and 'id="cm-fs-up"' in page
    assert "LWKEY='zemi-listw',LSKEY='zemi-listfs'" in js and "setProperty('--listw'" in js and "setProperty('--ls'" in js
    assert "width:min(var(--listw),92vw)" in page and "margin-right:var(--listw)" in page and "calc(13.5px*var(--ls))" in page
    # コメントの目次：一覧を開いているあいだ、上の枚の番号の列の代わりに
    assert 'id="snav"' in page and 'id="ctoc" class="ctoc" hidden' in page and 'id="toc-sw"' in page
    assert re.search(r"renderList\(\);renderAnswers\(\);renderCtoc\(\);", js)
    assert re.search(r"function setPanel\(v,remember\)\{.*?updateToc\(\)\}", js, re.S)
    if shutil.which("node"):   # ページのスクリプトが文として通る
        f = tmp_path / "page.js"
        f.write_text(js, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr


def test_english_page_words():
    page, js = page_js(lang="英語")
    words = json.loads(re.search(r"const L=(\{.*?\});", page).group(1))
    for k in ("ref_t", "ref_none", "answered", "toc_s", "toc_c", "fs_dn", "fs_up", "grip_t"):
        assert k in words and not re.search(r"[ぁ-んァ-ヶ一-龥]", words[k])
    assert "<b>Comments</b>" in page and '<span class="c">Close list</span></button>' in page
