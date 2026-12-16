"""図の下書き：自分で描く図（模式図・グラフ）を、コードを書く前に短い文で決め、描いたあと1回だけ見て肉付けする。

    python <skill>/scripts/figdraft.py <work>            # 描く図ごとの下書きの雛形（グラフはデータの「驚き」入り）を出す
    python <skill>/scripts/figdraft.py <work> --check    # figs.py の図の関数に下書きがあるか、模式図が箱と矢印だけでないか、資料の図を切り出したか
    （図の担当が2人のときは、どちらにも --part 1/2・--part 2/2 を付ける。自分の分の枚だけを出し・確かめる。図は figs_1.py・figs_2.py に描く）

図の関数（figs.py の def f_…）の説明（docstring）の頭に、次の行を書いてから描く：

    模式図：実物：<描く物（原子の並び・容器と液面・光路など。箱に文字を入れた物ではなく実物）>
            気づく：<見た人が気づく1点（左は規則的・右は乱れている、など）>
            配置：<左右で比べる・前後・断面・斜めから など>
            ラベル：<名詞だけ、3つまで>
    グラフ：気づく：<目立たせる差（データの「驚き」）。その棒・点を強調の色にし、引き出し線で一言>

資料の図（教科書・論文の図をそのまま見せる枚）は、図の担当が資料の頁の画像（<work>/src/pNN.png）から切り出す：
    python <skill>/scripts/pdf_pages.py crop <work>/src/p05.png <work>/figs/s07.png --box x0 y0 x1 y1
話すパネル・部分だけを切り出す（図全体を小さく置くと、図の中の文字が読めない）。出典は figs/sources.md に1枚1行。
注目点の赤い輪・矢印は画像に描き込まず、制作役がスライドで重ねる（s.oval・s.pointer・s.note）。
英語の論文紹介の見本で、図を切り出す担当がおらず、仕上げ役が組む段で画像が無くて止まった。また、論文の Fig. 3 を全体のまま
元の大きさで置き、図の中の文字が約 8pt で読めなかった（check_layout が画像から測る。12pt 未満で WARN）。

弱いモデルの模式図が箱と矢印と名札だけになるのは、何に気づかせる図かを決めずにコードから書き始めるため。
描いたら figgrid.py の一覧を1回だけ見て、下書きと比べて足りない所（比べの相手・強調の色・引き出し線）を直す（見るのは1回まで）。
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SEP = "\x1f"   # 構成の表の「図で見せる」と、図の案の表の「何をどう描く」の区切り
GRAPH_KINDS = ("棒グラフ", "折れ線", "概略グラフ", "帯グラフ", "年表")
SCHEMATIC_KEYS = ("実物", "気づく", "配置", "ラベル")
GRAPH_KEYS = ("気づく",)
# 模式図の関数で、これだけしか呼んでいなければ「箱と矢印だけ」（実物を描く線・点・図形が無い）
PLAIN_CALLS = {"blank", "save", "box", "arrow", "callout", "text", "annotate", "set_xlim", "set_ylim",
               "noticks", "axis", "set_axis_off", "Path", "print", "range", "enumerate", "zip", "len", "dict", "list"}


def plan_cells(work: Path):
    """(kind, {スライド番号: 図の案}, 設計メモの本文)。講座は「図の案」の表と、構成の表の「図で見せる」列を合わせる。"""
    import figplan
    import structures
    work = Path(work)
    kind = "memo" if (work / "memo.md").exists() else "outline"
    p = work / ("memo.md" if kind == "memo" else "outline.md")
    if not p.exists() and (work / "answers.md").exists():   # 質問回答のデッキ：answers.md の「## 構成」の表（構成案と同じ「図で見せるもの」の列）
        p = work / "answers.md"
    if not p.exists():
        return kind, {}, ""
    text = p.read_text(encoding="utf-8")
    cells = dict(figplan.plan_from_text(text, kind) or {})
    if kind == "memo":
        rows = structures._plan_table(text, "memo") or []
        i_fig = next((k for k, h in enumerate(rows[0]) if "図で見せる" in h), None) if rows else None
        for r in rows[1:] if i_fig is not None else []:
            if r and r[0].strip().isdigit() and len(r) > i_fig and r[i_fig].strip() not in ("", "—", "-"):
                n = int(r[0])
                if r[i_fig] not in cells.get(n, ""):
                    cells[n] = (r[i_fig] + SEP + cells[n]) if n in cells else r[i_fig]
    return kind, cells, text


def drawn(cells: dict) -> dict:
    """自分で描く図の枚だけ：{番号: (種類, 図の案)}。種類は「模式図」かグラフの名前。"""
    import figplan
    out = {}
    for n, c in sorted(cells.items()):
        parts = [x for x in c.split(SEP) if x.strip()]
        lead = next((x for x in parts if figplan.parse_fig(x)[0]), parts[0] if parts else "")   # 「目的：種類：中身」の形を優先
        if figplan.pptx_part(lead) is not None:
            continue
        _, k = figplan.parse_fig(lead)
        if k == "模式図" or k in GRAPH_KINDS:
            out[n] = (k, " ／ ".join(x.strip() for x in parts))
    return out


SOURCES = "sources.md"   # 切り出した資料の図の出典（figs/sources.md。1枚1行「sNN.png ← 資料名 p.N Fig.M（切り出しのほかの変更）」）
BESIDE_W = 5.5           # 横に置く図の幅の目安（in）。切り出した図の文字の大きさをこの幅で見積もる
FONT_MIN = 12.0          # check_layout.RASTER_FONT_MIN と同じ


def sourced(cells: dict) -> dict:
    """資料の図の枚：{番号: 図の案}（「目的：資料の図：中身」か、論文 Fig・教科書の図などと書いた枚）。"""
    import figplan
    out = {}
    for n, c in sorted(cells.items()):
        parts = [x for x in c.split(SEP) if x.strip()]
        if any(figplan.parse_fig(x)[1] == "資料の図" for x in parts):
            out[n] = " ／ ".join(x.strip() for x in parts)
    return out


PANEL_FIG = re.compile(r"(?:ED\s*|Extended Data\s*|拡張データ図\s*)?(?:Fig(?:ure)?\.?|図)\s*(\d+)")
PANEL_LET = re.compile(r"^\s*(\(?[a-h]\)?(?![A-Za-z])(?:\s*(?:[,、・]|–|-|〜|~|と|and)\s*\(?[a-h]\)?(?![A-Za-z])|\s*\([a-h]\))*)")   # 裸の字の続きは区切りが要る（「(a) c 軸」の c は数えない）
PANEL_WORD = re.compile(r"([2-9２-９]|二|三|四)\s*(?:パネル|コマ|つの図|枚の図|panels)")
PANELS_MAX = 1   # 資料の図を1枚に並べてよい数の目安（2つ以上並べると、図の中の字が投影で読める大きさに届かないことが多い）


def _panel_letters(s: str) -> list:
    out, prev, rng = [], None, False
    for tok in re.findall(r"[a-h]|–|-|〜|~", s):
        if tok in "–-〜~":
            rng = True
            continue
        if rng and prev:
            out += [chr(c) for c in range(ord(prev) + 1, ord(tok.lower()) + 1)]
        else:
            out.append(tok.lower())
        prev, rng = tok.lower(), False
    return out


def panel_count(cell: str) -> int:
    """図の案の欄から、1枚に並べる資料の図（パネル）の数。図の番号の直後の字だけを数える（説明の全角の括弧の中の (c) などは数えない）。
    同じ図とパネルを2回書いた欄（「／」でつないだ欄）は重ねない。「Nパネル」と書いてあればその数も見る。手持ちの図（.png）も1つと数える。"""
    head, prev = cell or "", None
    while prev != head:
        prev, head = head, re.sub(r"（[^（）]*）", " ", head)
    figs = []
    for m in PANEL_FIG.finditer(head):
        rest = head[m.end():]
        lm = PANEL_LET.match(rest)
        ls = _panel_letters(lm.group(1)) if lm and lm.group(1).strip() else []
        tail = rest[lm.end() if lm else 0:]
        mm = re.match(r"\s*(?:と|、|・|,)\s*\(([a-h])\)", tail)   # 「Fig.5(a) と (f)」
        if mm:
            ls.append(mm.group(1))
        figs.append((m.group(1), ls))
        mm2 = re.match(r"\s*(?:[・、,]|と)\s*(\d+)\s*\(?([a-h])\)?(?![A-Za-z])", tail)   # 「Fig.3a・3b」
        if mm2:
            figs.append((mm2.group(1), [mm2.group(2)]))
    lettered = {(f, l) for f, ls in figs for l in ls}
    bare = {f for f, ls in figs if not ls} - {f for f, _ in lettered}
    n = len(lettered) + len(bare)
    own = set(re.findall(r"[\w./-]+\.png", head)) or ({"手持ち"} if "手持ちの図" in head else set())
    if n and own:
        n += len(own)
    w = PANEL_WORD.search(cell or "")
    if w:
        k = w.group(1)
        n = max(n, {"二": 2, "三": 3, "四": 4}.get(k) or int(k.translate(str.maketrans("２３４５６７８９", "23456789"))))
    return n


def font_marks(work: Path) -> list:
    """check_memo・check_outline の △ の行（図の字の見込み）：資料の図を2つ以上1枚に並べる枚。読めなければ空。"""
    try:
        many = [(n, k) for n, c in sourced(plan_cells(work)[1]).items() if (k := panel_count(c)) > PANELS_MAX]
    except Exception:   # noqa: BLE001  読めない図の案は、ほかの確認が出す
        return []
    if not many:
        return []
    shown = "；".join(f"[{n}] {k}つ" for n, k in many[:6]) + (f"；ほか {len(many) - 6} 枚" if len(many) > 6 else "")
    return [("△", "図の字の見込み", f"資料の図を1枚に並べる枚：{shown}。論文の図を2つ以上並べると、図の中の字が投影で読める大きさに届かないことが多い"
             " → 図の案を1枚1図にするか、話すパネルを1つ選ぶ（外したパネルは本文か原稿で言う）。並べることが話の要なら「- 残す△：図の字の見込み（理由）」")]


URL = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^\s`'\"「」『』（）()、，,*|<>]*")   # 出典の欄の Web の場所（https://…/x.pdf など）
PDF_NAME = re.compile(r"[^\s`'\"「」『』（）()、，,：:*|]+\.pdf", re.I)


def pdf_names(text: str) -> list:
    """文に書いてある PDF の名前（手元のファイルの候補）。Web の場所（URL）は先に外す。
    「https://host/a/b.pdf」は「:」で切れて「//host/a/b.pdf」になり、Windows はこれを共有フォルダ（\\\\host\\a\\b.pdf）として
    ネットワークへ探しに行く。設計メモの3節の出典に PDF への URL がある講座で、ここで OSError（WinError 1920）になり図の下書きが止まった。"""
    return PDF_NAME.findall(URL.sub(" ", text or ""))


def is_local_file(p) -> bool:
    """手元にあるファイルか。開けない場所（つながらない共有フォルダ・使えない名前）は、無いのと同じに扱う（止めない）。"""
    try:
        return Path(p).is_file()
    except (OSError, ValueError):
        return False


def source_pdf(work) -> str:
    """切り出す資料の PDF：設計メモ・構成案・講座の README（「資料の扱い」の行）に書いてある .pdf。見つからなければ「<資料.pdf>」。
    名前を空けたままだと、制作の担当が前の講座や別のフォルダまで PDF を探し回った（12-03 の講座で制作の約24%）。
    出典の URL の PDF は手元のファイルではないので見ない（pdf_names）。"""
    work = Path(work)
    root = work.parent.parent
    files = [work / "memo.md", work / "outline.md", root / re.sub(r"_\d{2}$", "", work.name) / "00_README.md"]
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        lines = sorted(text.splitlines(), key=lambda ln: "資料" not in ln)   # 「資料」の行を先に見る
        for ln in lines:
            for name in pdf_names(ln):
                for cand in (Path(name), root / name, root.parent / name):
                    if is_local_file(cand):
                        try:
                            return cand.resolve().relative_to(root.resolve()).as_posix()
                        except ValueError:
                            return cand.resolve().as_posix()
    return "<資料.pdf>"


def crop_lines(work, src: dict) -> str:
    """切り出す図の指示（図の担当への出力）。"""
    if not src:
        return ""
    w = Path(work).as_posix()
    L = ["切り出す図（資料の図の枚。図の担当が2人なら1人目が切り出す）：",
         f"`{w}/src/` の頁の画像（無ければ `pdf_pages.py extract {source_pdf(work)} {w}/src`）で図の場所を見て、話すパネル・部分だけを切り出す。"
         "**軸・目盛りの数字・軸の名前・凡例は残す**（グラフの途中で切ると、何の量か・どれくらいかが読めない）。"
         f"横に置くなら幅 {BESIDE_W:g} in で図の中の文字が {FONT_MIN:g}pt 以上になる大きさまで（crop が「{FONT_MIN:g}pt にするには幅 約 X in」と出す。置く部品が読める幅まで自動で広げるので、dpi で大きさを合わせない）。"
         "要らない凡例・別のパネル・図の番号は入れない。注目点の赤い輪・矢印は画像に描き込まない（制作役がスライドで s.oval・s.pointer で重ねる）。"]
    for n, cell in src.items():
        L.append(f"- {n}枚目：{cell}\n  → `python <skill>/scripts/pdf_pages.py crop {w}/src/pNN.png {w}/figs/s{n:02d}.png --box x0 y0 x1 y1`"
                 f"（カラーの図は --no-clean）。`{w}/figs/{SOURCES}` に「s{n:02d}.png ← 資料名 p.N Fig.M（切り出しのほかの変更）」を1行")
    return "\n".join(L)


def check_sources(work, src: dict) -> list:
    """資料の図を切り出したか・出典を書いたか・文字が読める大きさか。"""
    res = []
    work = Path(work)
    srcs = (work / "figs" / SOURCES).read_text(encoding="utf-8") if (work / "figs" / SOURCES).exists() else ""
    for n in src:
        png = work / "figs" / f"s{n:02d}.png"
        if not png.exists():
            res.append(("✘", "資料の図", f"{n}枚目：figs/s{n:02d}.png がまだ無い（資料の頁の画像から pdf_pages.py crop で、話すパネルだけを切り出す）"))
            continue
        if f"s{n:02d}.png" not in srcs:
            res.append(("✘", "資料の図", f"{n}枚目：figs/{SOURCES} に s{n:02d}.png の出典の行が無い（資料名・頁・図の番号・切り出しのほかの変更）"))
            continue
        try:
            import check_layout
            from PIL import Image
            with Image.open(png) as im:
                w, h = im.size
            pt = check_layout.glyph_pt(png.read_bytes(), BESIDE_W * h / w)
        except Exception:
            pt = None
        if pt is not None and pt < FONT_MIN:
            need = BESIDE_W * FONT_MIN / pt
            res.append(("△", "資料の図", f"{n}枚目：幅 {BESIDE_W:g} in に置くと図の中の文字が約 {pt:.0f}pt（{FONT_MIN:g}pt には幅 {need:.1f} in 要る）"
                        "→ 話すパネル・部分だけに切り出し直す。広くて大きくできないなら、その部分を figkit で描き直す"))
            continue
        res.append(("✔", "資料の図", f"{n}枚目：切り出しと出典あり" + (f"（幅 {BESIDE_W:g} in で文字 約 {pt:.0f}pt）" if pt else "")))
    return res


def template(n: int, kind: str, cell: str, text: str) -> str:
    """1枚の下書きの雛形（docstring の頭に書く行）。"""
    import data
    lines = [f"### {n}枚目（figs/s{n:02d}.png）：{cell}"]
    if kind == "模式図":
        lines += ["    実物：（描く物。箱に文字を入れた物ではなく、原子・粒子・容器・光路・装置の形）",
                  "    気づく：（見た人が気づく1点。比べるなら、比べの相手も同じ図に描く）",
                  "    配置：（左右で比べる／前後／断面／斜めから）",
                  "    ラベル：（名詞だけ、3つまで）"]
        import figschema
        h = figschema.hint(cell)
        if h:
            lines.append("    " + h + "（ラベルを図の案の言葉に替えて呼ぶ。足りない所だけ figkit で描き足す）")
    else:
        ds = data.datasets(text)
        surprise = [ds[d]["fields"].get("驚き", "") for d in data.refs(cell) if d in ds]
        lines.append(f"    気づく：{surprise[0] if surprise and surprise[0] else '（目立たせる差。その棒・点を強調の色にし、引き出し線で一言）'}")
        if surprise:
            lines.append("    （データの「驚き」をそのまま下書きにした。その差の棒・点を強調の色にし、引き出し線で一言。ほかは灰色）")
    return "\n".join(lines)


def _text_of(node) -> str:
    """文字列と f 文字列（f"s{7:02d}.png" など、中身が定数のもの）を文字にする。変数の所は {}。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = ""
        for v in node.values:
            if isinstance(v, ast.Constant):
                out += str(v.value)
            elif isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Constant):
                spec = "".join(x.value for x in getattr(v.format_spec, "values", []) if isinstance(x, ast.Constant))
                try:
                    out += format(v.value.value, spec)
                except (ValueError, TypeError):
                    out += "{}"
            else:
                out += "{}"
        return out
    return ""


def all_functions(figs: Path) -> list:
    """figs.py の図の関数 [(関数名, docstring, 呼んだ名前の集合, 枚の番号の集合)]。番号は関数の中の「sNN」の文字列（と関数名）から。"""
    if not figs.exists():
        return []
    try:
        tree = ast.parse(figs.read_text(encoding="utf-8"))
    except SyntaxError:
        return []
    out = []
    for fn in [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name.startswith("f_")]:
        strs = " ".join(_text_of(c) for c in ast.walk(fn) if isinstance(c, (ast.Constant, ast.JoinedStr)))
        nums = {int(m) for m in re.findall(r"(?<![A-Za-z0-9])s(\d{2})(?:_[a-z])?(?:\.png)?", strs + " " + fn.name)}
        calls = set()
        for c in ast.walk(fn):
            if isinstance(c, ast.Call):
                f = c.func
                calls.add(f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else "")
        out.append((fn.name, ast.get_docstring(fn) or "", calls - {""}, nums))
    return out


def functions(figs: Path) -> dict:
    """figs.py の {スライド番号: [(関数名, docstring, 呼んだ名前の集合)]}。"""
    out: dict[int, list] = {}
    for name, doc, calls, nums in all_functions(figs):
        for n in nums:
            out.setdefault(n, []).append((name, doc, calls))
    return out


def has_key(doc: str, key: str) -> bool:
    return re.search(rf"(?m)^\s*{key}\s*[：:]\s*\S", doc) is not None or re.search(rf"{key}\s*[：:]\s*[^（(\s]", doc) is not None


FIG_SPLIT_AT = 8   # 自分で描く図がこの枚数以上で、制作役が2人なら、図の担当も2人（figs_1.py・figs_2.py）。
# 論文から作った講座の試しで、制作役2人が書き終えたあとも図の担当1人が描き続け、制作の段が図を待っていた
RUNNER = '''"""図の担当が2人で描いた figs_1.py・figs_2.py を順に動かす（brief.py が置いた。図を直すときは figs_N.py を直す）。"""
import runpy
from pathlib import Path

for p in sorted(Path(__file__).resolve().parent.glob("figs_[0-9].py")):
    runpy.run_path(str(p), run_name="__main__")
'''


def fig_files(work: Path) -> list:
    """図を描くスクリプト：figs.py と、図の担当が2人のときの figs_1.py・figs_2.py（あるものだけ）。"""
    work = Path(work)
    return [p for p in [work / "figs.py", *sorted(work.glob("figs_[0-9].py"))] if p.exists()]


DRAW_CALL = re.compile(r"\bsave\s*\(|\bsavefig\b|\bImageDraw\b|\bimsave\b")
FIG_READ = re.compile(r"\bFIG\s*/|\bfigs/[^\s\"']+\.(?:png|jpe?g)\b", re.I)   # build.py・parts が図のファイルを読む所（`FIG = HERE / "figs"` の定義の行は当たらない）


def draws(text: str) -> bool:
    """図のスクリプトが図を描くか：図の関数（def）か、保存・描画の呼び出しがある。
    説明と import だけの figs.py（描く図が無いデッキに置いたもの）は描かない。読めない（構文の誤り）なら描くとみる。"""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return True
    if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree)):
        return True
    return bool(DRAW_CALL.search(text))


def needs_figs(work: Path) -> bool:
    """このデッキに figs.py で描く図があるか。next_step（図の手順が済んだか）と check_done（図の検査）が同じ判定を使う。
    1. 図のスクリプト（figs.py・figs_N.py）が図を描いていれば、ある
    2. build.py・parts/NN.py があれば、そこで図のファイル（FIG / …・figs/….png）を読むときだけ、ある
    3. まだ組む前なら、構成の表（設計メモ・構成案・answers.md）に自分で描く図（模式図・グラフ）があるときだけ、ある
    図が s.flow・s.table など PowerPoint の部品だけのデッキ（質問回答の流れ図など）は、figs.py が無い・空でも図は済み。"""
    work = Path(work)
    if any(draws(f.read_text(encoding="utf-8", errors="replace")) for f in fig_files(work)):
        return True
    srcs = [p for p in [work / "build.py", *sorted((work / "parts").glob("*.py"))] if p.exists()]
    if srcs:
        return any(FIG_READ.search(p.read_text(encoding="utf-8", errors="replace")) for p in srcs)
    return bool(drawn(plan_cells(work)[1]))


def part_of(nums, part: str) -> list:
    """図の枚の番号を、part（"1/2"）の分だけ。前から順に、なるべく同じ数に分ける。"""
    k, n = (int(x) for x in part.split("/"))
    ns = sorted(nums)
    size = -(-len(ns) // n)
    return ns[(k - 1) * size:k * size]


def ensure_runner(work: Path) -> None:
    """図の担当が2人のとき、figs.py を、figs_1.py・figs_2.py を動かすだけのものにする（無ければ置く）。"""
    f = Path(work) / "figs.py"
    if not f.exists():
        f.write_text(RUNNER, encoding="utf-8")


def check(work: Path, part: str = "") -> list:
    work = Path(work)
    _, cells, _ = plan_cells(work)
    src = sourced(cells) if not part or part.startswith("1/") else {}   # 切り出しは1人目
    return check_sources(work, src) + check_drawn(work, cells, part)


def check_drawn(work: Path, cells: dict, part: str = "") -> list:
    want = drawn(cells)
    if part:
        mine = set(part_of(want, part))
        want = {n: v for n, v in want.items() if n in mine}
    if not want:
        return [("・", "図の下書き", "自分で描く模式図・グラフの枚が図の案に無い")]
    files = fig_files(work)
    every = [x for f in files for x in all_functions(f)]
    if not every:
        return [("・", "図の下書き", "figs.py に図の関数（def f_…）がまだ無い（描いたら確かめる）")]
    fns: dict[int, list] = {}
    for f in files:
        for n, v in functions(f).items():
            fns.setdefault(n, []).extend(v)
    res, ok = [], []
    # 番号の読めない関数（ファイル名を変数で組んでいる など）も、少なくとも「気づく」の行は見る
    for name, doc, _, nums in every:
        if not nums and not has_key(doc, "気づく"):
            res.append(("✘", "図の下書き", f"{name}：説明に「気づく」の行が無い（`python <skill>/scripts/figdraft.py <work>` の雛形を埋める。"
                        "保存の名前は OUT / \"sNN.png\" と番号を書くと、どの枚の図か確かめられる）"))
    for n, (kind, _) in want.items():
        if n not in fns:
            res.append(("△", "図の下書き", f"{n}枚目（{kind}）：figs/s{n:02d}.png を書く図の関数が figs.py に見つからない（保存の名前に s{n:02d} を書く）"))
            continue
        name, doc, calls = fns[n][0]
        keys = SCHEMATIC_KEYS if kind == "模式図" else GRAPH_KEYS
        miss = [k for k in keys if not has_key(doc, k)]
        if miss:
            res.append(("✘", "図の下書き", f"{n}枚目 {name}（{kind}）：説明に「{'・'.join(miss)}」の行が無い"
                        f"（`python <skill>/scripts/figdraft.py <work>` の雛形を埋めてから描き直す）"))
            continue
        thing = re.search(r"実物\s*[：:]\s*(.*)", doc)
        if kind == "模式図" and not (calls - PLAIN_CALLS) and "箱" not in (thing.group(1) if thing else ""):   # 箱そのものが実物（トークンの箱など）なら除く
            res.append(("△", "図の下書き", f"{n}枚目 {name}：箱と矢印と文字だけの模式図。下書きの「実物」"
                        "（粒子・容器・光路など）を、線・点・図形（plot・particles・draw_disks・cylinder・Rectangle など）で描く"))
            continue
        ok.append(n)
    if ok:
        res.append(("✔", "図の下書き", "・".join(f"{n}枚目" for n in ok)))
    return res


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 0
    work = Path(argv[0])
    part = argv[argv.index("--part") + 1] if "--part" in argv and argv.index("--part") + 1 < len(argv) else ""
    if "--check" in argv:
        import report
        res = check(work, part)
        report.show(res, "--all" in argv)
        return 1 if any(m == "✘" for m, _, _ in res) else 0
    _, cells, text = plan_cells(work)
    want = drawn(cells)
    if part:
        mine = set(part_of(want, part))
        want = {n: v for n, v in want.items() if n in mine}
    crops = crop_lines(work, sourced(cells) if not part or part.startswith("1/") else {})
    if crops:
        print(crops + "\n")
    if not want:
        print("自分で描く模式図・グラフの枚は、図の案に無い")
        return 0
    print("図の関数（def f_…）の説明の頭に、次の行を埋めて書いてから描く。描いたら figgrid.py の一覧を1回だけ見て、下書きと比べて直す。\n")
    print("\n\n".join(template(n, k, c, text) for n, (k, c) in want.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
