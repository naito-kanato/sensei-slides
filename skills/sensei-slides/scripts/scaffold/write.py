"""build.py・figs.py・notes.md・cards/ を書く（骨組み）。"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .table import col, EMPTY, items_of, placements, plan, q, qs, quiz_slices, quiz_wrapped, short_source, SKILL, TAG
from .parts import form_code, PART_CODE, table_code

# まとめの枚の赤字：まとめの答えの側（問い→答え・次の一歩の答え、前と後・選び方の右の列）の、その枚の結論の語の所を {r:…} にする。
# 描画の検査の「赤字が無い」で止まった枚の約半分がまとめの枚で、scaffold が組むまとめの答えに赤字が入っていなかった
# （まとめの決まりは「要の語を1か所赤に」：references/story.md 3節）。結論と重なる語の無い枚・長い文しか無い枚は付けない（AI が選ぶ）
RECAP_RED_MAX = 20   # 赤にする1か所の長さ（全角に直して）。赤字の決まり「決め手の短い一文なら全角20字まで」（style-guide・cards.py）と同じ


def _content_bigrams(t: str) -> set:
    """文の2字の並び（空白・句読点・かっこを除き、ひらがなだけの並びは数えない：「した」「ので」のような重なりで選ばないように）。"""
    t = re.sub(r"[\s　、。，．,.・：:；;（）()「」『』\[\]→⇒]", "", (t or "").lower())
    return {t[i:i + 2] for i in range(len(t) - 1) if not re.fullmatch(r"[ぁ-ゖ]{2}", t[i:i + 2])}


def recap_key(cands, conclusion: str):
    """候補の文（まとめの答えの側）のうち、その枚の結論（設計メモの表の結論の列）と言葉が一番重なる短い1つの番号。無ければ None。
    TODO・書式の印 { の入った文・RECAP_RED_MAX を超える文は選ばない。重なりが同じなら前の方。"""
    from linebreak import _width
    goal = _content_bigrams(conclusion)
    best = None
    for k, c in enumerate(cands):
        c = (c or "").strip()
        if not c or "TODO" in c or "{" in c or _width(c.replace("\n", "")) > RECAP_RED_MAX:
            continue
        sc = len(_content_bigrams(c) & goal)
        if sc and (best is None or sc > best[0]):
            best = (sc, k)
    return None if best is None else best[1]


def red_answer(ans: str, conclusion: str) -> str:
    """まとめの答えの一文に、結論と一番重なる句（「。」「、」で区切った1つ。かっこの途中では切らない）を {r:…} にした文。選べなければそのまま。"""
    if not ans or "{" in ans or "TODO" in ans:
        return ans
    spans = [(m.start(), m.end()) for m in re.finditer(r"[^、。，,；;]+", ans)
             if m.group(0).count("（") == m.group(0).count("）") and m.group(0).count("(") == m.group(0).count(")")]
    spans = [(a + len(ans[a:b]) - len(ans[a:b].lstrip()), b - (len(ans[a:b]) - len(ans[a:b].rstrip()))) for a, b in spans]
    k = recap_key([ans[a:b] for a, b in spans], conclusion)
    if k is None:
        return ans
    a, b = spans[k]
    return ans[:a] + "{r:" + ans[a:b] + "}" + ans[b:]


def red_pair(pairs: list, conclusion: str) -> list:
    """前と後・選び方の組 [(左, 右)] の右の列（今わかったこと・選ぶもの）のうち、結論と一番重なる1つを {r:…} にした組。"""
    if any("{r:" in a + b for a, b in pairs):
        return pairs
    k = recap_key([b for _, b in pairs], conclusion)
    return pairs if k is None else [(a, "{r:" + b + "}" if j == k else b) for j, (a, b) in enumerate(pairs)]


def figs_py(work: Path, rows, text: str) -> str:
    """標準の回の figs.py の出発点：データの棒グラフ（2列の表）は描き上げ、ほかの図は TODO の関数（下書きの雛形を埋めて描く）。"""
    import data as datamod
    import figplan
    try:
        rel = os.path.relpath(SKILL / "scripts", work).replace("\\", "/")
    except ValueError:
        rel = (SKILL / "scripts").as_posix()
    ds = datamod.datasets(text)
    place = placements(rows)
    L = ['"""図。python figs.py [名前 ...]（名前は f_ を除いた部分）。データの棒グラフは scaffold.py が設計メモの3b節から描いた。TODO の図を描く"""',
         "import sys", "from pathlib import Path", "",
         "HERE = Path(__file__).resolve().parent",
         f'sys.path.insert(0, str((HERE / "{rel}").resolve()))',
         "from figkit import COL, LW, arrow, blank, box, fig, noticks, save  # noqa: E402,F401",
         "import figlib  # noqa: E402,F401",
         "import figschema  # noqa: E402,F401", "",
         'OUT = HERE / "figs"', "OUT.mkdir(exist_ok=True)", ""]
    for r in rows:
        if (col(r, "役割") or "本文") != "本文":
            continue
        n, fig = r["#"], col(r, "図で見せるもの", "図")
        if fig in EMPTY or figplan.pptx_part(fig):
            continue
        refs = datamod.refs(fig)
        d = ds.get(refs[0]) if refs else None
        vals = None
        if d and len(d.get("head") or []) == 2:
            try:
                vals = [(r_[0], float(str(r_[1]).replace(",", "").replace("％", "").replace("%", ""))) for r_ in d["rows"]]
            except ValueError:
                vals = None
        L.append("")
        if vals:
            unit = d["fields"].get("単位", "")
            unit = (re.match(r"(?:[^\s（(／、,]|(?<=/)\([^)\s]*\))*", unit.strip()).group(0) or "").rstrip("/")   # 「cm（何の深さ）」→「cm」（ASCII の / は単位の中：zW/√Hz が「zW」になった。12-09）
            unit = "%" if unit in ("％", "%") else ("" if len(unit) > 8 else unit)
            tail = d["fields"].get("驚き", "").split("実際")[-1]   # 驚きの文で「実際」のあとに先に出る値の棒を強調（ラベルは前半にも出る）
            pos = sorted((tail.find(f"{v:g}"), i) for i, (_, v) in enumerate(vals) if tail.find(f"{v:g}") >= 0)
            hi = pos[0][1] if pos else next((i for i, (lab, _) in enumerate(vals) if lab and lab in tail), None)
            L += [f"def f_s{n:02d}():",
                  f'    """{q(fig[:80])}（データ{refs[0]}：{q(d["title"][:40])}。scaffold.py が3b節の表から描いた。強調する棒は highlight）"""',
                  "    f, ax = fig(5.6, 0.7 + 0.55 * " + str(len(vals)) + ")",
                  "    figlib.bars(ax, [" + qs([v[0] for v in vals]) + "], [" + ", ".join(f"{v[1]:g}" for v in vals) + "]"
                  + (f", highlight={hi}" if hi is not None else "") + (f', unit="{q(unit)}"' if unit else "") + ")",
                  f'    save(f, OUT / "s{n:02d}.png")', ""]
        else:
            # 描いた大きさのまま置かれるので、置き場所に入る大きさを渡す（試しで、制作の担当が zemi/・figkit.py を読みに行っていた）
            mk = "fig" if re.search(r"グラフ|棒|推移|分布|散布", fig) else "blank"
            size = (f"{mk}(6.6, 4.3)・図が主役（左に図・右に細い列の文。これより大きく描くと置くときに縮み、14pt の字が下限を割る）" if place.get(n) == "main"
                    else f"{mk}(5.6, 4.0)・左文右図（右の列。本文の右端しだいで幅 5.0〜5.8）")
            if d and d.get("rows"):   # 2列でない表（組の棒など）は描かないが、値はここに（data_N.md を開かずに描ける）
                hd = d.get("head") or []
                size += f"。データ{refs[0]}" + "の値（" + q("｜".join(hd)) + "）：" + q("／".join("｜".join(str(c) for c in r_) for r_ in d["rows"])[:300])
            import figschema
            h = figschema.hint(fig)
            L += [f"def f_s{n:02d}():",
                  f'    """TODO 図の案：{q(fig[:100])}（大きさ：{size}）',
                  *([f"    {q(h)}"] if h else []),
                  '    （figdraft.py の下書きの雛形を埋めて、ここに書き、描く）"""',
                  f'    raise NotImplementedError("s{n:02d} の図はまだ（図の案のとおりに描く）")', ""]
    L += ["", 'if __name__ == "__main__":',
          '    names = sys.argv[1:] or [n[2:] for n in list(globals()) if n.startswith("f_")]',
          "    for n in names:",
          '        globals()["f_" + n]()']
    return "\n".join(L) + "\n"


def misplaced(work: Path, kind) -> str:
    """作業フォルダの置き場所の誤り（出力先 OUT は「作業ディレクトリ/_work/<名前>/」の2つ上から決めるので、ずれると出力が二重のフォルダに入る）。"""
    if kind == "answers":
        return ""
    course = re.sub(r"_\d{2}$", "", work.name)
    if kind == "memo" and work.parents[1].name == course:
        return (f"_work/ が講座フォルダ {course}/ の中にある（出力が {course}/{course}/ に入る）。"
                f"_work/ を作業ディレクトリ直下（{course}/ と並ぶ所）に移してから scaffold.py をやり直す")
    return ""


def build_py(work: Path, kind, title, rows) -> str:
    try:
        rel = os.path.relpath(SKILL / "scripts", work).replace("\\", "/")
    except ValueError:      # Windows でドライブが違う（作業フォルダが C:、スキルが D: など）ときは、絶対パスで
        rel = (SKILL / "scripts").as_posix()
    plan = work / {"memo": "memo.md", "answers": "answers.md"}.get(kind, "outline.md")
    foreign = False   # 日本語でないデッキか（設定の「言語」）
    if plan.exists():
        import language as LG
        from slide_profile import read_options
        foreign = not LG.is_japanese(read_options(plan.read_text(encoding="utf-8")).get("言語"))
        if foreign:
            title = re.sub(r"^第(\d+)回\s*", r"Lecture \1: ", title)   # 日本語でない講座：スライドの上の題も（英語の試しで「第1回」が残った）
    if kind == "memo":
        from slide_profile import load_profile
        if (load_profile(work).get("_course") or ("", None))[1] == 1:   # 全1回の講座は回の番号を付けない（表紙・各枚の上の題に「第1回」が出た。2026-12-21）
            title = re.sub(r"^(第\s*1\s*回|Lecture 1:)\s*", "", title)
    if kind == "memo":
        course = re.sub(r"_\d{2}$", "", work.name)
        num = re.search(r"_(\d{2})$", work.name)
        nn = num.group(1) if num else "01"
        short_title = q(re.sub(r"^(第\d+回|Lecture \d+:)\s*", "", title))
        out_line = f'OUT = HERE.parents[1] / "{q(course)}" / "{nn}_{short_title}{"_slides" if foreign else "_スライド"}.pptx"'
    elif kind == "answers":
        out_line = ('OUT = HERE / "TODO_answers_slides.pptx"   # same folder as the original deck: "<name>_answers_slides.pptx".' if foreign else
                    'OUT = HERE / "TODO_質問回答_スライド.pptx"   # 元のデッキと同じフォルダ・「<資料名>_質問回答_スライド.pptx」に')
    else:
        out_line = f'OUT = HERE.parents[1] / "{q(work.name)}" / "{q(work.name)}{"_slides" if foreign else "_スライド"}.pptx"   # 発表フォルダ（資料置き場と同じ）。一覧の「出力先」があれば合わせる'
    L = [f'"""{title}（{kind == "memo" and "設計メモ memo.md" or "構成案 outline.md"} の表から scaffold.py が作った骨組み。TODO を書き換える）。',
         "",
         "    python <skill>/scripts/make_deck.py <この作業フォルダ>   # 図→組む→描く→検査を1回で",
         '"""',
         "import sys",
         "from pathlib import Path",
         "",
         "HERE = Path(__file__).resolve().parent",
         f'sys.path.insert(0, str((HERE / "{rel}").resolve()))',
         "from set_notes import load_notes  # noqa: E402",
         "from slide_profile import author, deck_options, load_profile  # noqa: E402",
         "from zemi import Deck  # noqa: E402",
         "",
         f'T = "{q(title)}"',
         'FIG = HERE / "figs"',
         out_line,
         "",
         "P = load_profile(HERE)",
         'AUTHOR = author(P)   # 表紙の名前（発表は一覧の「発表者名」、無ければ空。講座は「講座名（全N回）」。仮の名前を入れない）',
         'deck = Deck(workdir=HERE / "build", **deck_options(P))   # テンプレートを選ぶなら deck_options(P, name="テンプレート2") など',
         ""]
    if any(col(r, "役割") in ("確認問題", "解答") for r in rows):
        L += ["",
              "def qa(s, items, size=22, gap=0.45):",
              '    """確認問題・解答の本文。items = [(番号, 本文)]。番号は「1-1」の形（原稿HTMLの「1-1 に答える」ボタンになる）"""',
              "    s.at(1.0, 2.0)",
              "    for j, (k, txt) in enumerate(items):",
              '        s.p("{b:" + k + "}' + ("  " if foreign else "　") + '" + txt, size=size, gap=gap if j < len(items) - 1 else 0.2)',
              ""]
    qa_slices = qa_split(work, kind, rows)
    place = placements(rows)
    ptext = plan.read_text(encoding="utf-8") if plan.exists() else ""
    quiz = quiz_slices(ptext, rows, " (slide {})" if foreign else "（{}枚目）") if kind == "memo" else {}
    import data as datamod
    dsets = datamod.datasets(ptext) if ptext else {}
    for r in rows:
        n, role = r["#"], col(r, "役割") or "本文"
        head = col(r, "●見出し")
        stitle = col(r, "タイトル") if kind == "outline" else ""
        stitle = stitle if stitle not in EMPTY and "表紙" not in stitle and "区切り" not in stitle else ""
        summary = col(r, "青帯", "結論")
        fig = col(r, "図で見せるもの", "図")
        pts = items_of(col(r, "本文の要点"))
        L.append(f"# {'-' * 64} {n} {head if head not in EMPTY else role}")
        if role == "表紙":
            lines = pts[:1] if pts and kind == "outline" else ["T"]
            first = f'["{q(lines[0])}"]' if lines != ["T"] else "[T]"
            import check_memo as _cm
            road = _cm.roadmap_of(ptext) if n == 1 else None   # 1節の「- 道筋：A → B → C」を表紙の題の下に
            road_arg = (", roadmap=[" + qs(road) + "]") if road else ""
            L.append(f"deck.title_slide({first}, author=AUTHOR{road_arg})" if n == 1 else
                     f'deck.title_slide(["TODO 題名"], subtitle="TODO")   # 論文の表紙など（{q(fig) or "表紙"}）')
        elif role == "区切り":
            L.append(f'deck.section({n}, "{q(head or "TODO 章の名前")}")')
        elif role == "想定質問":
            L.append("s = deck.slide(T)   # summary なし：帯も●も無い枚になる")
            L.append('s.heading("Expected Questions")' if foreign else 's.heading("想定質問")')
            pairs = [(k, qq, re.sub(r"\s*〔[^〕]*〕", "", a)) for k, qq, a, _ in qa_slices.get(n, [])]   # 〔出どころ〕はスライドに出さない
            L.append("s.at(1.0, 1.9)")
            L.append("s.qa_pairs([" + ", ".join(f'("{q(k)}", "{q(qq)}", "{q(a)}")' for k, qq, a in pairs)
                     + "])   # 1行25字までに \\n を入れて折る（回答は2〜3行）。戻る枚は原稿に")
        elif role == "まとめ":
            import story
            st = story.story_table(plan.read_text(encoding="utf-8")) if plan.exists() else None
            st = st or {}
            ans = (st.get("答え") or ("",))[0] or "TODO 筋の表の答えの一文"
            opn = (st.get("問い") or ("",))[0] or "TODO 最初の本文の枚の前振り（問い・見方・問題）"
            summ = q(summary) if summary not in EMPTY else q(ans)
            L.append(f's = deck.slide(T, summary="{summ}")   # まとめ：結論の一文はこの回の答え')
            L.append('s.heading("Summary")' if foreign else 's.heading("まとめ")')
            kind_ = story.recap_kind(plan.read_text(encoding="utf-8")) if plan.exists() else "問い→答え"
            pl = ", ".join(f'"{q(p)}"' for p in pts[:3]) if pts else '"TODO 持ち帰る一言1", "TODO 一言2"'
            sit = (st.get("状況") or ("",))[0] or "TODO 状況"
            comp = (st.get("複雑化") or ("",))[0] or "TODO しかし"
            note = f"   # まとめの形「{kind_}」（話の型から。合わなければ kind を変える。新しい事実は入れない。references/story.md 3節）"
            # 前と後・選び方：設計メモのまとめの行の要点に「A → B」で書いた対を、そのまま組む（無ければ筋の表の状況→答えと TODO）
            prs = [tuple(x.strip() for x in re.split(r"\s*(?:→|⇒)\s*", p, maxsplit=1)) for p in pts if re.search(r"→|⇒", p)][:3]
            # 要の語を1か所赤に（設計メモで★を付けていなければ、その枚の結論と重なる答えの側の語を）
            goal = summary if summary not in EMPTY else ans
            if not any("{r:" in p for p in pts):
                prs = red_pair(prs, goal) if kind_ in ("前と後", "選び方") else prs
                ans = red_answer(ans, goal) if kind_ in ("問い→答え", "次の一歩") else ans   # 筋は部品が答えを赤の太字にする
            pair_code = ", ".join(f'("{q(a)}", "{q(b)}")' for a, b in prs)
            if kind_ == "前と後":
                pair_code = pair_code or f'("{q(sit)}", "{q(ans)}"), ("TODO 聞く前の見方2", "TODO 今わかったこと2")'
                L.append(f's.recap(kind="前と後", pairs=[{pair_code}])' + note)
            elif kind_ == "筋":
                L.append(f's.recap(kind="筋", steps=["{q(sit)}", "{q(comp)}", "TODO だから（手段・理由）", "{q(ans)}"], points=[{pl}])' + note)
            elif kind_ == "次の一歩":
                L.append(f's.recap(kind="次の一歩", answer="{q(ans)}", actions=[{pl if pts else chr(34) + "TODO 明日からやること1" + chr(34) + ", " + chr(34) + "TODO 2" + chr(34)}])' + note)
            elif kind_ == "選び方":
                pair_code = pair_code or '("TODO こんなとき1", "TODO 選ぶもの1"), ("TODO こんなとき2", "TODO 選ぶもの2")'
                L.append(f's.recap(kind="選び方", pairs=[{pair_code}])' + note)
            else:
                L.append(f's.recap("{q(opn)}", "{q(ans)}", [{pl}])' + note)
        elif role in ("確認問題", "解答"):
            L.append("s = deck.slide(T)   # summary なし：帯も●も無い枚になる")
            if foreign and re.search(r"[ぁ-んァ-ヶ一-龥]", head or role):   # 日本語の見出しのままなら、その言語の決まった見出しに
                ids = re.findall(r"\d+-\d+", head or "")
                rng = f" ({ids[0]} to {ids[-1]})" if len(ids) >= 2 else f" ({ids[0]})" if ids else ""
                head = ("Review Questions" if role == "確認問題" else "Answers") + rng
            L.append(f's.heading("{q(head or role)}")')
            if quiz.get(n):   # 設計メモの6節から scaffold.py が入れた（長ければ短く。くわしい説明は原稿へ）
                L.append("qa(s, [" + ", ".join(f'("{q(k)}", "{q(t)}")' for k, t in quiz_wrapped(quiz)[n]) + "])")
            else:
                L.append(f'qa(s, [("TODO 番号", "TODO {role}の本文")])   # 設計メモの6節から')
        elif role != "本文":
            L.append(f's = deck.slide("{q(stitle or head or role)}")   # {role}：結論なし（帯も●も無い枚）')
            L.append('s.p("TODO")')
        else:
            first = ('"' + q(stitle) + '"') if stitle else "T"
            summ = q(summary) if summary not in EMPTY else "TODO 結論の一文"
            L.append(f's = deck.slide({first}, summary="{summ}")')
            if head not in EMPTY:
                L.append(f's.heading("{q(head)}")')
            import figplan
            ppt = figplan.pptx_part(fig) if fig not in EMPTY else None
            refs = datamod.refs(fig) if fig not in EMPTY else []
            cap = short_source(dsets[refs[0]]["fields"].get("出典", "")) if refs and refs[0] in dsets else ""
            cap_arg = f', caption="{q(cap)}"' if cap else ""
            if place.get(n) == "main":   # 図が主役：図を先に置き、文は右の細い列（1行13字前後。補足は図の読み方と言えること）
                L.append(f'if (FIG / "s{n:02d}.png").exists(): s.figure_main(FIG / "s{n:02d}.png"{cap_arg})   # 図：{fig[:60]}（図が主役の型。scaffold.py が左文右図を半分までにするため選んだ）')
            lim = 13 if place.get(n) == "main" else 13 if ppt and ppt.startswith("s.decision") else 16 if ppt and ppt.startswith("s.compare") else 19
            pname = ppt.split("（")[0].strip() if ppt else None
            if pname == "s.table":
                cc = table_code(fig, beside=len(pts) >= 2)
            else:
                cc = PART_CODE.get(pname, lambda _f: None)(fig) if ppt else None
            first_part = pname in ("s.key_message", "s.before_after")   # 帯のすぐ下に置き、本文はその下へ
            if cc and first_part:
                L.append(cc + "   # 図の案から scaffold.py が組んだ（言い方を確かめる）")
            L += form_code(col(r, "本文の形"), pts, lim)
            if ppt and not first_part or (ppt and not cc):
                L.append(cc + "   # 図の案から scaffold.py が組んだ（言い方を確かめる）" if cc else f'# TODO {fig[:60]}（画像ではなく {ppt} で組む）')
            elif fig not in EMPTY and place.get(n) != "main":
                L.append(f'if (FIG / "s{n:02d}.png").exists(): s.figure_beside(FIG / "s{n:02d}.png"{cap_arg})   # 図：{fig[:60]}（図は figs/s{n:02d}.png）')
        L.append("")
    L += ['NOTES = load_notes(HERE / "notes.md")',
          "for i, sl in enumerate(deck.slides, 1):",
          "    if i in NOTES:",
          "        sl.notes(NOTES[i])",
          "OUT.parent.mkdir(parents=True, exist_ok=True)",
          "deck.save(OUT, title=T, author=AUTHOR)"]
    return "\n".join(L) + "\n"


def qa_split(work: Path, kind, rows):
    """{想定質問の枚の番号: [(番号, 質問, 回答, 戻る枚), …]}：構成案の「## 想定質問」の表を、役割「想定質問」の枚に2組ずつ割り振る。"""
    if kind != "outline":
        return {}
    import structures
    items = structures.expected_qa((work / "outline.md").read_text(encoding="utf-8")) or []
    slides = [r["#"] for r in rows if col(r, "役割") == "想定質問"]
    k = structures.QA_PER_SLIDE
    return {n: items[i * k:(i + 1) * k] for i, n in enumerate(slides)}


# 出典の列に、作り手の確かめのメモ（「検索の抜粋で確認」「強さは原稿で…と断る」「本文は未読」など）が括弧で入ることがある。
# 原稿の ※ の行は講師が読む所なので、書名・URL・頁や図の場所だけを残す（試しで、採点者に「読み上げにくい・作り手のメモが混ざる」と言われた）
MAKER_NOTE = re.compile(r"確認|確か|未読|未開封|未取得|未参照|取得|検索|担当|メイン側|原稿|断る|断定|スライド|載せ|載る|書く|本文で|頁は|ページは|一致|資料外|記載|割れる|写した")


def clean_source(src: str) -> str:
    """出典の文から、作り手のメモの括弧と「検索で確かめた」の前置きを外す。"""
    t = re.sub(r"[（(]([^（）()]*)[）)]", lambda m: "" if MAKER_NOTE.search(m.group(1)) else m.group(0), src)
    t = re.sub(r"^(?:ウェブ|Web|web)?(?:検索で|で)?確かめた", "", t.strip())
    head, *rest = re.split(r"(?<=。)", t)   # 2文目からの作り手のメモ（「一次資料は未確認」など）も外す
    t = head + "".join(x for x in rest if not MAKER_NOTE.search(x))
    return re.sub(r"\s{2,}", " ", t).strip(" 、，,。")


# 原稿に入れる決まり文句（日本語の回は日本語、ほかの言語の回は英語。英語のデッキに日本語の行が残っていた）
NOTE_PHRASES = {
    "ja": {"src": "※ 出典：{}", "quiz": "確認問題です。まず自分で答えを考えてから、次の枚の解答と比べてください。", "q": "{}。{}",
           "back": "（{}枚目）", "sep": "・", "ans": "{}{}は、{}。",
           "need": "決め手は{}です。", "two": "{}と{}", "n": "", "quote": "「{}」", "list": "、"},
    "en": {"src": "※ Source: {}", "quiz": "Review questions. Think of your own answer first, then compare it with the answers on the next slide.",
           "q": "{}. {}", "back": " (slide {})", "sep": " and ", "ans": "{}{}: {}.",
           "need": " Key points: {}.", "two": "{} and {}", "n": "", "quote": "\u201c{}\u201d", "list": ", "},
}


def note_phrases(text: str = "") -> dict:
    """原稿の決まり文句（設計メモ・構成案のオプションの言語から。日本語でなければ英語）。"""
    try:
        import language as LG
        from slide_profile import read_options
        return NOTE_PHRASES["ja" if LG.is_japanese(read_options(text).get("言語")) else "en"]
    except Exception:
        return NOTE_PHRASES["ja"]


WORK_FILE = re.compile(r"(?<![A-Za-z0-9_.])(?:00_README|memo|script|notes|outline|data_\d+|memo_review)\.md\b")   # 作業用のファイル（URL は先に外して見る）
URL = re.compile(r"\S*(?:://|www\.)\S*")


def note_sources(text: str, cells: str) -> list:
    """本文の要点・図の案の〔事実N〕〔データN〕から、3節・3b節の出典の「※ 出典：…」の行（スクリプトが原稿に入れる）。"""
    out = []
    try:
        import facts
        _, fh, frows = facts.memo_facts(text)
        i_src = next((k for k, h in enumerate(fh) if "出典" in h), 2)
    except BaseException:
        frows, i_src = [], 2
    import data as datamod
    ds = datamod.datasets(text)
    refs = []
    for tag in re.findall(r"〔([^〕]*)〕", cells):   # 〔事実3・11〕〔データ1〕
        for kind_, nums in re.findall(r"(事実|データ)\s*([0-9・、,\s]+)", tag):
            refs += [(kind_, int(x)) for x in re.findall(r"\d+", nums)]
    for kind_, n in refs:
        if kind_ == "事実" and 1 <= n <= len(frows) and len(frows[n - 1]) > i_src:
            src = frows[n - 1][i_src]
        elif kind_ == "データ" and n in ds:
            src = ds[n]["fields"].get("出典", "")
        else:
            continue
        src = clean_source(src)
        if not src or src.strip("「」 ") in ("一般", "general", "—", "-") or WORK_FILE.search(URL.sub(" ", src)):
            continue   # 「一般」（確かめの欄の値）と作業用のファイル名（`00_README.md` など）は出典の行にしない（12-09 の輪読版の原稿に出た）
        line = note_phrases(text)["src"].format(src)
        if line not in out:
            out.append(line)
    toks = [(x, set(re.findall(r"[^\s、，,。・／/「」（）()]+", x))) for x in out]
    # ほかの行に語が全部入っている短い行（「教科書 p.264」と「教科書 8.3節…p.264…」）は外す（同じ出典が2行に出た。12-09）
    return [x for x, t in toks if not any(y != x and t and t < u for y, u in toks)]


def notes_md(kind, rows, care, minutes=None, text: str = "") -> str:
    """原稿の骨組み。確認問題・解答の枚は設計メモの6節から原稿を書き、本文の枚には出典の行（※）を入れる（スクリプトで書ける所は書く）。"""
    body = [r for r in rows if (col(r, "役割") or "本文") == "本文"]
    quiz = quiz_slices(text, rows) if text and kind == "memo" else {}
    try:
        import structures
        qi = structures.quiz_items(text) if text and kind == "memo" else {}
    except Exception:
        qi = {}
    import check_memo   # 講座の目安は check_memo.SCRIPT_AIM の1か所から
    per = (f"{minutes * 300 / max(len(body), 1):.0f}字前後" if minutes
           else check_memo.SCRIPT_AIM if kind == "memo" else "400字前後")
    P = note_phrases(text)
    L = []
    for r in rows:
        n, role = r["#"], col(r, "役割") or "本文"
        note = col(r, "ノートへ", "ノート")
        hint = [f"目安 {per}（導入・図の読み方・根拠・例か間違いやすい所・次へのつなぎ）" if role == "本文" else f"{role}の枚"]
        link = col(r, "前の枚から")
        if role == "本文" and link not in EMPTY:
            hint.append(f"前の枚から：{link}（1文目でこの語のつながりを言う）")
        if note not in EMPTY:
            hint.append(f"ノートへ：{note}")
        for c in care.get(n, []):
            hint.append(f"手当て：{c}")
        if role == "確認問題" and quiz.get(n):
            text_ = P["quiz"] + "\n\n" + "\n\n".join(P["q"].format(k, t) for k, t in quiz[n])
            L += [f"## {n}", "", text_, ""]
            continue
        if role == "解答" and quiz.get(n):
            parts = []
            for k, t in quiz[n]:
                it = qi.get(k, ("", "", "", "", []))
                el = [TAG.sub("", e).strip() for e in (it[4] or []) if e.strip()]
                basis = (re.findall(r"(\d+)\s*枚", it[2] or "") if isinstance(it[2], str) else [str(it[2])] if isinstance(it[2], int)
                         else [str(x) for x in (it[2] or [])])
                back = P["back"].format(P["sep"].join(basis)) if basis else ""
                q_ = [P["quote"].format(e) for e in el]
                need = P["two"].format(P["list"].join(q_[:-1]), q_[-1]) if len(q_) >= 2 else (q_[0] if q_ else "")
                if len(q_) >= 2 and P["n"]:
                    need += P["n"].format(len(q_))
                parts.append(P["ans"].format(k, back, t.rstrip("。.").rstrip())
                             + (P["need"].format(need) if el else ""))
            L += [f"## {n}", "", "\n\n".join(parts), ""]
            continue
        src = note_sources(text, col(r, "本文の要点") + " " + col(r, "図で見せるもの", "図")) if text and role == "本文" else []
        L += [f"## {n}", "<!-- " + " ／ ".join(hint).replace("--", "—") + " -->", "", "TODO"] + ([""] + src if src else []) + [""]
    return "\n".join(L)


MARK = re.compile(r"^# -{64} (\d+)\b.*$", re.M)


def blocks(build_text: str):
    """build.py の枚ごとの所 {番号: (始め, 終わり)}（印の行の次から、次の印か NOTES = の前まで）。"""
    marks = list(MARK.finditer(build_text))
    end_all = build_text.find("\nNOTES = ")
    end_all = len(build_text) if end_all < 0 else end_all + 1
    out = {}
    for k, m in enumerate(marks):
        a = m.end() + 1
        b = marks[k + 1].start() if k + 1 < len(marks) else end_all
        out[int(m.group(1))] = (a, b)
    return out


def note_sections(text: str):
    """notes.md の {番号: (始め, 終わり)}（「## N」の次の行から、次の「## 」の前まで）。"""
    heads = list(re.finditer(r"^##\s*(\d+)\s*$", text, re.M))
    return {int(h.group(1)): (h.end() + 1, heads[k + 1].start() if k + 1 < len(heads) else len(text))
            for k, h in enumerate(heads)}


def cards(work: Path, kind, rows, care, minutes=None, source=None):
    """本文の枚ごとの書き手のカード（cards.py の writer）。{番号: カード} と {"資料N.md": 抜き出し}。"""
    import cards as cardmod
    return cardmod.writer(work, kind, rows, care, minutes, source)
