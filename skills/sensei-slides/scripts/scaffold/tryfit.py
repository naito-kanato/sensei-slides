"""組む前の確かめ：--try（1枚だけ組む）・入りの見込み（fit_estimate・fit_marks）・--merge（parts/ を戻す）。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from .table import col, EMPTY, placements, plan
from .write import blocks, build_py, MARK, note_sections

def _flat(t: str) -> str:
    return re.sub(r"\{[rubi]:([^{}]*)\}", r"\1", t)


def geometry_marks(prs, check_layout):
    """描かなくても枠の位置で分かること（--try 用）：文の塊の数と、右・下のはみ出し。
    比べの試しで、仕上げ役の最初の make_deck に、図を右に置きすぎたはみ出しと塊の多さの ERROR が並び、直しの往復が増えた。
    文字の実際の高さは描かないと分からないので、文字の箱の下のはみ出しは △（枠で測った目安）にする。"""
    EMU = 12700   # → pt（check_layout と同じ単位）
    sl = prs.slides[0]
    W, H = prs.slide_width / EMU, prs.slide_height / EMU
    items, pn_top = [], None
    for sh in sl.shapes:
        size = None
        if sh.has_text_frame:
            size = next((r.font.size.pt for p in sh.text_frame.paragraphs for r in p.runs if r.font.size), None)
        ph = sh.placeholder_format.type if sh.is_placeholder else None
        d = {"name": sh.name, "type": int(sh.shape_type) if sh.shape_type is not None else None,
             "left": sh.left / EMU, "top": sh.top / EMU, "width": sh.width / EMU, "height": sh.height / EMU,
             "ph": int(ph) if ph is not None else None, "text": sh.text_frame.text if sh.has_text_frame else "", "size": size}
        if (sh.is_placeholder and sh.placeholder_format.idx == 12) or "Slide Number" in sh.name:
            pn_top = d["top"]
        items.append(d)
    out = []
    n = 0 if check_layout.is_qa_slide(items) or check_layout.is_cover_slide(items) else check_layout.text_units(items)   # 確認問題・解答・表紙は数えない（描画の検査と同じ）
    if n >= check_layout.UNITS_MAX:
        out.append(("✘", "文の塊", f"{n} つ（2つまで、多くて3つ）。結論に要る塊だけ残し、ほかは原稿へ"))
    elif n >= check_layout.UNITS_WARN:
        out.append(("△", "文の塊", f"{n} つ（目安は2つまで）。3つ目は結論に要るか"))
    right = W - check_layout.PAGE_MARGIN + 0.2 * 72   # 0.2 in の遊び（描画の検査は図の描いた範囲で測るので、枠だけで少し越えるのは通る）
    bottom = (pn_top if pn_top is not None else H - 0.48 * 72) + 1
    shown = [d for d in items if d["ph"] is None and not d["name"].endswith("の地")]   # 区切りの枚の全面の地は除く
    wide = [d for d in shown if d["left"] + d["width"] > right]
    if wide:
        hard = [d for d in wide if d["type"] != 17]   # 文字の箱（17）は、折り返さないと枠が文字より広い
        out.append(("✘" if hard else "△", "右のはみ出し", "・".join(f"{d['name'][:12]}（右端 {(d['left'] + d['width']) / 72:.2f} in）" for d in wide[:3])
                    + f" → 右の余白 0.4 in（{(W - check_layout.PAGE_MARGIN) / 72:.2f} in まで）に収める。図は fig_x から描いた幅のまま置く"))
    low = [d for d in shown if d["top"] + d["height"] > bottom]
    if low:
        hard = [d for d in low if not d["text"]]
        out.append(("✘" if hard else "△", "下のはみ出し", "・".join(f"{d['name'][:12]}（下端 {(d['top'] + d['height']) / 72:.2f} in）" for d in low[:3])
                    + " → ページ番号より上に" + ("" if hard else "（文字の箱は枠で測った目安。描くと収まることもある）")))
    return out


FIT_FIG = {"beside": (5.2, 3.8), "main": (6.6, 4.3)}   # 見積もりで置く図の大きさ（in）：figs_py が渡す大きさの中ほど（左文右図は 5.0〜5.8 in 幅）
FIT_BIG = 0.3   # これより大きい超え（in）を先に出す（zemi が自分で詰めるのは 0.3 in まで）


def fit_estimate(work: Path) -> list:
    """設計メモ（memo.md）・構成案（outline.md）の各枚を、骨組み（build_py）と同じ部品・同じ幅・同じ折り返しで組んでみて
    （描かない。図はまだ無いので、figs_py が渡す大きさの白い画像を置く）、zemi/ が組む時点に出す知らせを集める。
    戻り値 [(枚, 超え in, 文)]：本文の場所に入らない枚（超えの大きい順）と、列・図の横に入らず折り返した要点（超え 0）。
    見積もり：要点の言い方は制作の担当が変えるので、外れることがある（check_memo は △ で出す）。"""
    import contextlib
    import io
    import tempfile
    import figplan
    from PIL import Image
    kind, title, rows, _ = plan(work)
    code = build_py(work, kind, title, rows)
    place = placements(rows)
    out = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "figs").mkdir()
        for r in rows:
            fig = col(r, "図で見せるもの", "図")
            if (col(r, "役割") or "本文") == "本文" and fig not in EMPTY and not figplan.pptx_part(fig):
                w, h = FIT_FIG["main" if place.get(r["#"]) == "main" else "beside"]
                Image.new("RGB", (int(w * 220), int(h * 220)), "white").save(td / "figs" / f"s{r['#']:02d}.png", dpi=(220, 220))
        code = code.replace('FIG = HERE / "figs"', f'FIG = Path(r"{td / "figs"}")')
        code = code.replace('deck = Deck(workdir=HERE / "build"', f'deck = Deck(workdir=Path(r"{td / "build"}")')
        code = code[:code.index('NOTES = load_notes(')]
        g = {"__file__": str(work / "build.py"), "__name__": "__fit__"}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, str(work / "build.py"), "exec"), g)   # noqa: S102  骨組みのコード（scaffold が設計メモから作ったもの）
            deck = g["deck"]
            report = deck.fit_report()
    nums = [r["#"] for r in rows]
    row_of = lambda i: nums[i - 1] if 0 < i <= len(nums) else i   # noqa: E731  枚の順 → 表の番号（1行が1枚）
    lim = {r["#"]: (13 if place.get(r["#"]) == "main" else 13 if (figplan.pptx_part(col(r, "図で見せるもの", "図") or "") or "").startswith("s.decision")
                    else 16 if (figplan.pptx_part(col(r, "図で見せるもの", "図") or "") or "").startswith("s.compare") else 19) for r in rows}
    import re as _re
    for i, msg in report:
        n = row_of(i)
        r_ = _re.search(r"^(.+?)の右端 [\d.]+ in、限り [\d.]+ in（([\d.]+) in 超え", msg)
        g_ = _re.search(r"と(.+?)の間 (-?[\d.]+) in < ([\d.]+) in", msg)
        if r_:
            out.append((n, float(r_.group(2)), f"{n}枚目：右に {float(r_.group(2)):.1f} in 入らない見込み（{r_.group(1)[:8]}）→ 文・箱を短く"))
        elif g_:   # 図との間（0.4 in）だけの不足は出さない（図の幅は図の担当が本文に合わせて 5.0〜5.8 in で描く）
            pass
        elif "に重なる（文の右端" in msg:
            o_ = _re.search(r"文の右端 ([\d.]+) in、図の左端 ([\d.]+) in", msg)
            ov = float(o_.group(1)) - float(o_.group(2)) if o_ else 0.5
            out.append((n, ov, f"{n}枚目：文が図に {ov:.1f} in 重なる見込み → 図の横の要点を短く（展開は左右とも短く）か、図を下に置く型に"))
        m = _re.search(r"^(.+?)の下端 [\d.]+ in、限り [\d.]+ in（([\d.]+) in 超え", msg)
        if not m:
            continue
        over = float(m.group(2))
        part = m.group(1)
        k = max(1, int(-(-over // (22 * 1.2 / 72))))
        what = {"比較": f"比較の各列は1行{lim.get(n, 16)}字まで・各列3行のまま", "カード": "カードの説明は短く・カードの数はそのまま",
                "表": "表のセルは短く", "図": "図の高さ"}.get(part, f"本文は1行{lim.get(n, 19)}字まで")
        out.append((n, over, f"{n}枚目：要点が {over:.1f} in 入らない見込み（{what}。あと{k}行ほど多い）→ 要点を1つ減らすか短く"))
    # 列・図の横の1行に入らない要点は、組むときに zemi が折り返す（それで高さが足りなくなった枚は上の「入らない見込み」に出る）ので、ここでは出さない
    out.sort(key=lambda x: (-x[1], x[0]))
    return out


def fit_marks(work: Path) -> list:
    """check_memo・check_outline の △ の行（入りの見込み）。見積もれなければ空。"""
    try:
        est = fit_estimate(work)
    except Exception:   # noqa: BLE001  骨組みが組めない設計（読めない図の案など）は、ほかの確認が ✘ で出す
        return []
    if not est:
        return [("✔", "入りの見込み", "骨組みと同じ部品・幅で組むと、どの枚も本文の場所に入る")]
    big = [m for _, o, m in est if o > FIT_BIG]
    rest = [m for _, o, m in est if o <= FIT_BIG]
    shown = (big + rest)[:6]
    return [("△", "入りの見込み", "；".join(shown) + (f"；ほか {len(est) - len(shown)} 件" if len(est) > len(shown) else "")
             + "（骨組みと同じ部品・幅で、塊の間を詰めたうえで組んだ見積もり。要点の言い方が変わると外れることもある）")]


TRY_TYPES = {}   # --try all：枚 → (スライドの型, 本文の枚か)。左文右図が本文の半分を超えないかを、組む前に見る


def try_part(work: Path, n: int) -> int:
    """parts/NN.py の1枚だけを組んで、構成案どおりか（本文の形・図・結論）と字数を短く出す。描かない。
    書き手が部品のソースや検査のスクリプトを読みに行かずに、自分の1枚を確かめるための道具。"""
    import subprocess
    part = work / "parts" / f"{n:02d}.py"
    b = (work / "build.py").read_text(encoding="utf-8")
    bl = blocks(b)
    if not bl:
        print("✘ build.py に枚の印（# ---- N）が無い")
        return 1
    if not part.exists() and n not in bl:
        print(f"✘ {part} が無い")
        return 1
    head = b[:min(a for a, _ in bl.values())]
    if part.exists():
        code = MARK.sub("", part.read_text(encoding="utf-8")).strip("\n")
    else:   # parts を使わない回（標準）：build.py のその枚
        x0, y0 = bl[n]
        code = MARK.sub("", b[x0:y0]).strip("\n")
    tmp = work / f"_try_{n:02d}.py"
    out = work / "build" / f"_try_{n:02d}.pptx"
    tmp.write_text(head + "\n" + code + "\n\n(HERE / \"build\").mkdir(exist_ok=True)\n"
                   f"deck.save(HERE / \"build\" / \"{out.name}\", title=T, author=AUTHOR)\n", encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", tmp.name], cwd=work, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    finally:
        tmp.unlink(missing_ok=True)
    if r.returncode or not out.exists():
        err = [l for l in (r.stderr or r.stdout).strip().splitlines() if l.strip()][-4:]
        if re.search(r"(FileNotFoundError|No such file|見つから).*figs|figs.*(FileNotFoundError|No such file|見つから)", " ".join(err)):
            print(f"△ parts/{part.name}：図の画像がまだ無い（図の担当が描いている）。この枚は確かめずに次の枚へ")
            return 0
        print(f"✘ parts/{part.name} が組めない：\n  " + "\n  ".join(err))
        return 1
    import figplan
    import structures
    from pptx import Presentation
    import check_layout
    prs = Presentation(str(out))
    tm = check_layout.text_marks(out).get(1, {})   # 仕上げの描画の検査と同じ見方を、書いたその場で（仕上げの組み直しを減らす）
    out.unlink(missing_ok=True)
    kind = "memo" if (work / "memo.md").exists() else "answers" if (work / "answers.md").exists() else "outline"
    text = (work / {"memo": "memo.md", "answers": "answers.md"}.get(kind, "outline.md")).read_text(encoding="utf-8")
    rows_ = []
    fp = structures.plan_forms(text, kind) or {}
    if n in fp:
        bad = structures.mismatches(prs, {1: fp[n]})
        rows_.append(("✘" if bad else "✔", "本文の形", bad[0][1] if bad else "・".join(k for k in fp[n] if isinstance(k, str)) + " の部品がある"))
    pl = figplan.plan_from_text(text, kind) or {}
    if pl.get(n):
        bad = figplan.mismatches(prs, {1: pl[n]})
        rows_.append(("✘" if bad else "✔", "図", bad[0][1] if bad else f"案（{pl[n][:20]}）どおり"))
    roles = structures.plan_roles(text, kind) or {}
    if roles.get(n) == "本文":
        bad = structures.role_mismatches(prs, {1: "本文"})
        rows_.append(("✘" if bad else "✔", "結論の一文", bad[0][1] if bad else "ある"))
    rows_ += geometry_marks(prs, check_layout)
    for ln in (r.stdout or "").splitlines():   # 組む時点の知らせ（zemi/：本文の場所に入るか・図との間・構造の決まり）
        if "[WARN]" in ln and "1枚目：" in ln:
            rows_.append(("△", "組む時点", ln.split("1枚目：", 1)[1].strip()))
    TRY_TYPES[n] = (figplan.slide_type(prs.slides[0], prs.slide_width, prs.slide_height), roles.get(n) == "本文")
    lines = []
    for sh in prs.slides[0].shapes:
        tx = sh.has_text_frame and sh.text_frame.text.strip()
        if tx and not sh.is_placeholder and sh.name != "見出し":   # 上の帯・ページ番号・青帯は数えない
            lines += [l.strip() for l in sh.text_frame.text.splitlines() if l.strip()]
    import language as LG
    from slide_profile import read_options
    lang = read_options(text).get("言語")
    size = (lambda l: len(_flat(l))) if LG.is_japanese(lang) else (lambda l: round(LG.measure(_flat(l), lang)))   # 日本語でなければ全角に直した幅
    chars = sum(size(l) for l in lines)
    long_ = [l for l in lines if size(l) > 20]
    rows_.append(("△" if long_ else "✔", "1行20字", "超える行：" + "／".join(l[:24] for l in long_[:3]) if long_ else "すべて20字まで"))
    if tm.get("notes"):
        rows_.append(("△", "出どころの断り", "／".join(x[:28] for x in tm["notes"][:3]) + " → スライドから外し、原稿の ※ 行へ"
                      "（残してよいのは図の「（概略）」と「（講師の解釈）」〔発表は「（発表者の解釈）」〕だけ）"))
    if tm.get("subs"):
        rows_.append(("△", "下付き", "・".join(dict.fromkeys(tm["subs"])) + " → 下付きは `_{p}` で書く（例 \"x²_{n}\"）"))
    rows_.append(("・", "本文の字数", f"{chars}字（図の代わりの部品の文字も含む参考値。字数の合否は仕上げ役の make_deck が見る）"))
    for mk, item, msg in rows_:
        print(f"{mk} {item}：{msg}")
    print("（描画の検査は仕上げ役の make_deck が見る。これ以上は確かめずに次の枚へ）")
    return 1 if any(mk == "✘" for mk, _, _ in rows_) else 0


def merge(work: Path):
    """parts/NN.py・parts/NN.md を build.py・notes.md の N 枚目に戻す。(戻した番号, 青帯が構成案と違って戻さなかった番号) を返す。"""
    parts = work / "parts"
    bp, npth = work / "build.py", work / "notes.md"
    b, nt = bp.read_text(encoding="utf-8"), npth.read_text(encoding="utf-8")
    done, refused = [], []
    _, _, rows, _ = plan(work)
    want = {r["#"]: col(r, "青帯", "結論") for r in rows}
    for f in sorted(parts.glob("[0-9][0-9].py"), key=lambda p: -int(p.stem)):   # 後ろの枚から（前の位置がずれない）
        n = int(f.stem)
        m = re.search(r'summary\s*=\s*"((?:[^"\\]|\\.)*)"', f.read_text(encoding="utf-8"))
        if m and want.get(n) not in EMPTY and m.group(1).replace('\\"', '"') != want.get(n):
            print(f"✘ parts/{f.name}：青帯が構成案と違う（「{m.group(1)}」≠「{want.get(n)}」）。戻さなかった。"
                  "上の段で決めたことは変えない：変えるなら先に構成案（設計メモ）を直してから書き直す")
            refused.append(n)
            continue
        bl = blocks(b)
        if n not in bl:
            print(f"・parts/{f.name}：build.py に {n} 枚目の印（# ---- {n}）が無い。戻さなかった")
            continue
        a, e = bl[n]
        body = MARK.sub("", f.read_text(encoding="utf-8")).strip("\n") + "\n\n"
        b = b[:a] + body + b[e:]
        done.append(n)
    for f in sorted(parts.glob("[0-9][0-9].md"), key=lambda p: -int(p.stem)):
        n = int(f.stem)
        sec = note_sections(nt)
        if n not in sec:
            print(f"・parts/{f.name}：notes.md に「## {n}」が無い。戻さなかった")
            continue
        a, e = sec[n]
        body = re.sub(r"^##\s*\d+\s*\n", "", f.read_text(encoding="utf-8").lstrip()).strip("\n") + "\n\n"
        nt = nt[:a] + body + nt[e:]
        done.append(n)
    bp.write_text(b, encoding="utf-8")
    npth.write_text(nt, encoding="utf-8")
    return sorted(set(done)), refused
