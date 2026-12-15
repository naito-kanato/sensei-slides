"""構成案（outline.md）・設計メモ（memo.md）の表から、build.py と notes.md の骨組みを作る。決まった形の部分を AI が書かずに済ませる
（書いた量は読む量の約8倍の重さで使用量に数えられる）。

    python <skill>/scripts/scaffold.py <work>           # <work>/build.py と <work>/notes.md を作る（すでにあれば作らない）
    python <skill>/scripts/scaffold.py <work> --force   # 上書きする（書きかけを捨てるので、ふつうは使わない）
    python <skill>/scripts/scaffold.py <work> --merge   # 書き手が書いた parts/NN.py・parts/NN.md を build.py・notes.md の N 枚目に戻す
    python <skill>/scripts/scaffold.py <work> --try NN  # parts/NN.py の1枚だけを組み、本文の形・図・結論・字数を短く出す（描かない）
    python <skill>/scripts/scaffold.py <work> --source <資料.pdf|.txt>   # カードに入れる抜き出しの資料（省くと 資料/ に1つだけある PDF・テキスト）

骨組みに入るもの
  build.py：スキルの読み込み、Deck、表紙、枚ごとに deck.slide(タイトル, summary=青帯) と s.heading(●見出し)、
            本文の形の列に合った部品の呼び出し（本文の要点の列の語を入れておく）、図の行（図で見せるものの列。コメントにしてある）、
            確認問題・解答の枚（役割の列）。「TODO」の所を中身に書き換える
  notes.md：枚ごとの「## 番号」と、その枚の目安（字数・ノートへの列・原稿に回した手当て）をコメントで
  cards/NN.md：本文の枚ごとのカード。その枚を書くのに要るものだけ（筋の問いと答え・前とこの枚と次の青帯・前の枚からの語と書き方・
            見出し・本文の形・要点・図・ノートへ・手当て・資料の範囲とその抜き出し（excerpt.py）・使う部品の書き方・目安・骨組みのコード）。書き手はカードとその範囲の資料だけを見て、
            1枚ずつ parts/NN.py（build.py のその枚の所）と parts/NN.md（原稿）を書く。全ページを一度に書かない（SKILL.md 手順4）
骨組みのあと：figs.py に図を描き、build.py の TODO と図の行、notes.md を書いて、make_deck.py で組んで検査する。
"""
# 中身の置き場（どれも import scaffold のあと scaffold.名前 で使える。前の scaffold.py 1つのファイルと同じ名前。コマンドは前と同じ scripts/scaffold.py から）:
#   table.py   表を読む（列・要点・確認問題）とスキルの場所
#   parts.py   図の部品のコード（比べる・流れ図・判定・前後・カード・大きな数字・表）
#   write.py   build.py・figs.py・notes.md・cards/ を書く
#   tryfit.py  --try・入りの見込み・--merge
#   todo.py    原稿の TODO・--fill-notes・図を指す文・用語
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from .table import HERE, SKILL  # noqa: E402

sys.path.insert(0, str(HERE))
from .table import HERE, SKILL, EMPTY, q, items_of, bold, SUB, sub_lines, AUTO_RED, underline, red, plan, col, qs, BREAK_AFTER, PARTICLES, _vis, wrap_jp, TAG, placements, quiz_slices, answer_text, quiz_wrapped, short_source  # noqa: E402,F401
from .parts import form_code, compare_code, _fold, flow_code, decision_code, _fig_body, _top_split, _head_inner, before_after_code, cards_code, _KM_NUM, _KM_UNIT, _KM_PRE, _KM_CORE, _KM_QUAL, KEY_NUMBER, key_number, key_message_code, LABEL_CUT, split_label, CELL_CUT, fold_cell, table_code, PART_CODE, PART_FORMS, part_name, unbuildable  # noqa: E402,F401
from .write import figs_py, misplaced, build_py, qa_split, MAKER_NOTE, clean_source, NOTE_PHRASES, note_phrases, WORK_FILE, URL, note_sources, notes_md, MARK, blocks, note_sections, cards  # noqa: E402,F401
from .tryfit import _flat, geometry_marks, FIT_FIG, FIT_BIG, fit_estimate, fit_marks, TRY_TYPES, try_part, merge  # noqa: E402,F401
from .todo import NOTE_SEC, TODO_LINE, notes_todo, figs_todo, NOTE_TAG, MEMO_LINE, SRC_TAG, spoken, _TN, _TPART, TALK_CUES, TALK_OTHER, TALK_LOOK, TALK_ABBR, TALK_MAX, TALK_WIDTH, TALK_LINES, talk_sentences, _clip, figure_sentences, PART_LINE, drawn_slides, figure_talk, SRC_LINE, KEY_REF, same_source, WRITER_SRC, fill_notes, terms_to_readme  # noqa: E402,F401


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 1
    work = Path(argv[0]).resolve()
    force = "--force" in argv
    if "--try" in argv:
        which = argv[argv.index("--try") + 1]
        if which != "all":
            return try_part(work, int(which))
        import contextlib
        import io
        bad = 0
        nums = sorted(int(f.stem) for f in (work / "parts").glob("[0-9][0-9].py"))
        if not nums and (work / "build.py").exists():   # parts を使わない回（標準）：build.py の本文の枚
            nums = [k for k in sorted(blocks((work / "build.py").read_text(encoding="utf-8"))) if k > 1]
        for k in nums:   # 全部の枚：直す所がある枚だけ中身を出す
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = try_part(work, k)
            rows = [l for l in buf.getvalue().splitlines() if l[:1] in ("✘", "△")]
            bad += code
            print(f"[{k:02d}] " + ("✔" if not rows else "\n  " + "\n  ".join(rows)))
        import figplan
        body = [t for t, is_body in TRY_TYPES.values() if is_body]
        side = sum(t == "左文右図" for t in body)
        if body and side > figplan.MAX_SHARE * len(body):   # 渡す前の確認の「左に文・右に図の数」と同じ基準（試しで、標準の回が10枚中9枚になった）
            print(f"[型] ✘ 左に文・右に図が本文 {len(body)} 枚のうち {side} 枚（半分まで）。図そのものを読ませる枚は s.figure_main、"
                  "横長の図は下に、並べる中身はカード、比べるなら比較にする（組む前に直す。渡す前の確認が ✘ にする）")
            bad += 1
        import budget   # 担当ごとのトークンの上限（制作役が最後に走らせる所で見る）
        g = budget.role_guard(work)
        if g:
            print(g)
            return 1
        import figdraft   # 図の下書き（模式図は実物・気づく・配置・ラベル、グラフは気づく）
        fig_rows = [r for r in figdraft.check(work) if r[0] in ("✘", "△")]
        if fig_rows:
            print("[図]\n  " + "\n  ".join(f"{m} {msg}" for m, _, msg in fig_rows))
        bad += any(m == "✘" for m, _, _ in fig_rows)
        print(f"\n✘ のある枚：{bad}。✘ と「1行20字」「出どころの断り」「下付き」の △ を直してから渡す（字数の値は参考）")
        return 1 if bad else 0
    if "--prep" in argv:   # 制作の担当の準備を1回の呼び出しで（呼ぶたびに会話を読み直すので、続けてよいものはまとめる）
        import subprocess
        py = [sys.executable, "-X", "utf8"]
        if not (work / "build.py").exists():
            code = main([str(work)])
            if code:
                return code
        main([str(work), "--figs"])
        for title, cmd in (("図の下書きの雛形", py + [str(HERE / "figdraft.py"), str(work)]),
                           ("設計メモの話の順番・事実と出典", py + [str(HERE / "guide.py"), str(work / "memo.md"), "2", "3"])):   # 確認問題（6節）はもう build.py・notes.md に入れた
            if title.startswith("設計メモ") and not (work / "memo.md").exists():
                cmd = py + [str(HERE / "guide.py"), str(work / "outline.md"), "2"]
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            print(f"\n===== {title}\n" + (r.stdout or r.stderr).strip())
        btxt = (work / "build.py").read_text(encoding="utf-8")
        b = btxt.splitlines()
        todo = [f"{i}: {l.strip()[:120]}" for i, l in enumerate(b, 1) if "TODO" in l and not l.startswith('"""')]
        print("\n===== build.py に残った TODO\n" + ("\n".join(todo) or "なし"))
        # notes.md・figs.py の TODO も、ここに並べる（担当がファイルを全文で開かなくて済むように。コミュニケーション講座の試しで、
        # 制作の担当が build.py・figs.py・notes.md を cat して、その約4万字を以後の毎回読み直していた）
        print("\n===== notes.md の TODO の枚（原稿を書く枚と、その枚の目安）\n" + ("\n".join(notes_todo(work)) or "なし")
              + f"\n→ 原稿は「## N」の見出しごとに1つのファイルに書き、`python \"{HERE.as_posix()}/scaffold.py\" {work.as_posix()} --fill-notes <そのファイル>` で"
              "入れる（notes.md は開かない。TODO の所だけ置き換わり、※ の行・確認問題の原稿は残る）")
        print("\n===== figs.py の TODO の図\n" + ("\n".join(figs_todo(work)) or "なし"))
        try:   # 図を描く枚の原稿が、図について言っていること（描く前に目の前に。比べで原稿の指す図と描いた図が食い違い続けた）
            talk = figure_talk(work)
        except Exception as e:   # noqa: BLE001  知らせの節なので、止まっても準備の出力は続ける
            talk = [f"（出せなかった：{type(e).__name__}。スキルの不具合。続けてよい）"]
        if talk:
            print("\n===== 図を描く前に：原稿は図についてこう言う（図を描く・組む枚の script.md から、図を指す文を1枚3つまで）\n" + "\n".join(talk))
        common = work / "cards" / "00_共通.md"
        if common.exists():
            print("\n===== 書き方の共通の決まり（cards/00_共通.md）\n" + common.read_text(encoding="utf-8").strip())
        # TODO の枚の部品の書き方（カードの節）を、同じ行は1回だけにまとめて出す（枚ごとに出すと s.block などが7回並んだ）
        uses, seen, ks = [], set(), []
        for k, (x0, y0) in sorted(blocks(btxt).items()):
            card = work / "cards" / f"{k:02d}.md"
            if "TODO" in btxt[x0:y0] and card.exists():
                m = re.search(r"^## 使う部品の書き方.*?(?=^## |\Z)", card.read_text(encoding="utf-8"), re.S | re.M)
                if m:
                    ks.append(k)
                    for line in m.group(0).strip().splitlines()[1:]:
                        if line.strip() and line not in seen:
                            seen.add(line)
                            uses.append(line)
        if uses:
            print(f"\n===== TODO の枚（{'・'.join(map(str, ks))}）で使う部品の書き方（これ以上の説明は要るときだけ `guide.py structures`）\n"
                  + "\n".join(uses))
        return 0
    if "--fill-notes" in argv:
        k = argv.index("--fill-notes")
        if k + 1 >= len(argv):
            print("✘ --fill-notes <「## N」ごとに原稿を書いたファイル>")
            return 1
        done, left = fill_notes(work, Path(argv[k + 1]))
        print(f"入れた：{'・'.join(map(str, done)) or 'なし'}" + (f"。まだ TODO の枚：{'・'.join(map(str, left))}" if left else "。notes.md の TODO は無い"))
        return 0
    if "--figs" in argv:   # 標準の回：figs.py の出発点（データの棒グラフは描き上げ、ほかは TODO）。もうあれば書かない
        fp = work / "figs.py"
        if fp.exists():
            print("figs.py はもうある（書き換えない）")
            return 0
        _, _, rows_, _ = plan(work)
        kind_ = "memo" if (work / "memo.md").exists() else "outline"
        fp.write_text(figs_py(work, rows_, (work / f"{kind_}.md").read_text(encoding="utf-8")), encoding="utf-8")
        t = fp.read_text(encoding="utf-8")
        print(f"figs.py を作った：描き上げた図 {t.count('scaffold.py が3b節の表から描いた')}・TODO の図 {t.count('raise NotImplementedError')}")
        return 0
    if "--merge" in argv:
        done, refused = merge(work)
        b = (work / "build.py").read_text(encoding="utf-8")
        left = [n for n, (x, y) in sorted(blocks(b).items()) if "TODO" in b[x:y]]
        print(f"戻した：{'・'.join(map(str, done)) or 'なし'}" + (f"。build.py に TODO が残る枚：{'・'.join(map(str, left))}" if left else "")
              + ("。次は make_deck.py" if not refused else ""))
        return 1 if refused else 0
    kind, title, rows, care = plan(work)
    bad = misplaced(work, kind)
    if bad:
        print(f"✘ {bad}")
        return 1
    if work.parent.name != "_work" and kind != "answers":
        print(f"△ 作業フォルダ {work.name} が _work/ の直下に無い（出力先 OUT は2つ上のフォルダから決まる。ずれたら build.py の OUT を直す）")
    import check_notes
    minutes = check_notes.talk_minutes((work / {"memo": "memo.md", "answers": "answers.md"}.get(kind, "outline.md")).read_text(encoding="utf-8"))
    made = []
    cd = work / "cards"
    if force or not cd.exists():
        cd.mkdir(exist_ok=True)
        import excerpt
        src = Path(argv[argv.index("--source") + 1]).resolve() if "--source" in argv else excerpt.find_source(work)
        for n, text in cards(work, kind, rows, care, minutes, src).items():
            (cd / (f"{n:02d}.md" if isinstance(n, int) else n)).write_text(text, encoding="utf-8")
        (work / "parts").mkdir(exist_ok=True)
        made.append(f"cards/（本文 {len(list(cd.glob('[0-9][0-9].md')))}枚" + (f"、{src.name} の抜き出しつき）" if src else "。資料の抜き出しなし：--source で渡せる）"))
    for name, text in (("build.py", build_py(work, "outline" if kind == "answers" else kind, title, rows) if kind != "answers"
                         else build_py(work, kind, title, rows)), ("notes.md", notes_md(kind, rows, care, minutes, (work / {"memo": "memo.md", "answers": "answers.md"}.get(kind, "outline.md")).read_text(encoding="utf-8") if (work / {"memo": "memo.md", "answers": "answers.md"}.get(kind, "outline.md")).exists() else ""))):
        p = work / name
        if p.exists() and not force:
            print(f"・{name} はもうある（作らなかった。作り直すなら --force）")
            continue
        p.write_text(text, encoding="utf-8")
        made.append(name)
    script = work / "script.md"   # 設計の担当が書いた原稿（標準の回。講座も発表も）：notes.md の TODO の枚に入れる（制作の担当は書き直さない）
    if "notes.md" in made and script.exists():
        done, left = fill_notes(work, script)
        made.append(f"原稿を script.md から {len(done)} 枚入れた" + (f"（まだ TODO：{'・'.join(map(str, left))}）" if left else ""))
    if "build.py" in made and kind == "memo":
        note = terms_to_readme(work)
        if note:
            made.append(note)
    if made:
        print(f"作った：{'・'.join(made)}（{len(rows)}枚）。確認問題・解答・図の置き方・比較は設計メモから入れた。残った TODO を書き換えてから make_deck.py")
    return 0
