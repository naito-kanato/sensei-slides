"""図 → 組む → 描く → 検査 を1回で（手順3〜5の往復を1つのコマンドに）。出力は直す所だけ。

    python <skill>/scripts/make_deck.py <work>               # 作業フォルダ（_work/<資料名>/）
    python <skill>/scripts/make_deck.py <work> --no-render   # 描かずに組むだけ（ふだんは使わない）
    python <skill>/scripts/make_deck.py <work> --no-pp       # ERROR 0 の回も PowerPoint で確かめない
    python <skill>/scripts/make_deck.py <work> --over        # 回数の上限を超えて回す（ユーザーが許したときだけ）
    python <skill>/scripts/make_deck.py <work> --main        # メインの仕上げ直し（制作の担当が戻ったあと、2回まで。許可は要らない）
    python <skill>/scripts/make_deck.py <work> --final       # 上限のあと、直したものを描いて確かめるだけの1回（段階ごとに1回。回数に数えない）

回数の上限：仕上げは4回（担当2人の回は3回）、完成後のレビューのあとの直しは2回、メインの仕上げ直しは2回（budget.py。オプション「回数の上限」で多め・なしにできる）。上限に来たら組まずに止まる。
描くのは、ふだんは PowerPoint を使わない描画（render_check_py.py。pptx だけから文字の配置を計算し、PowerPoint と同じ形の
shapes.json と画像を作る）。PowerPoint がある PC では、それで ERROR 0 になった回にだけ PowerPoint で1回描いて確かめ、
PowerPoint の結果を検査の結果にする（食い違った所は出す）。PowerPoint が無い PC（Mac・Linux など）は新しい描画だけで最後まで進む。
PowerPoint で確かめられなかったとき（サンドボックスで止められたなど）は、新しい描画の結果のまま進む（そう出す）。

やること（どれも作業フォルダの中で）
  1. figs.py が figs/ の画像より新しければ、python figs.py（図の WARN だけ出す）
  2. python build.py（WARN と、できた pptx の場所だけ出す）。組む段で止めずに直したもの（下付き・本文の行末の「。」・原稿の図の向き・
     語の途中の改行。zemi/autofix.py）は「自動で直した：…」の1行で数を出す。原稿の図の向きは notes.md の同じ枚も直す
  3. 描く（render_check_py.py）→ render/
  4. 描画の検査（check_layout.py --brief：直す所だけ）。ERROR 0 なら、PowerPoint があれば render_check.ps1 で描いて確かめ、
     PowerPoint の検査の結果を使う（PowerPoint の画像と shapes.json を render/ に置き、新しい描画の分は render/python/ に移す）
  5. 一覧の画像 render/grid-N.jpg（6枚ずつ。レビューと目視はこれで見る。1枚ずつ開かない）と、原稿の確認（check_notes.py：✘・△ だけ）。
     原稿が言う色（「赤い棒」）がその枚の図に無ければ △「原稿と図の色」（check_colors.py。標準の流れでも、この △ は直してから止める）
     原稿が流れ図を画面と逆の向きで読めば（縦の流れ図に「左から見て」）✘「原稿の流れ図の向き」（原稿の文を直す。図は描き直さない）
     途中の回（最後の回でない回）は、直す所（ERROR・✘・△「原稿と図の色」）の中身と、あとで見る所（WARN・ほかの △）の
     数だけを出す。あとで見る所の中身は、最後の回（渡す前の確認を出す回）に1回だけ出す
  6. 最後に1行：ERROR・WARN・原稿の ✘ の数と、次にやること。WARN は止めない：ERROR・✘ が0になった最初の回に、
     WARN の出た枚の画像を見て1回だけ「直す／残す（理由1行）」を決めさせる（直すならまとめて次の1回。その回の WARN は判断し直さない）
  7. 組みの記録：枚ごとの指紋を <work>/build_log.jsonl に1行足す（何枚作り直したか。build_log.py。WARN を判断させた回には印）
  8. 最後の回（ERROR・✘ が0、回数の上限の回、--final）なら、原稿HTML（notes_html.py）も作る（担当が別に走らせる1回を省く）

直すときは、出た所を全部まとめて直してから、もう一度これだけを走らせる（render_check_py・render_check・check_layout を別々に呼ばない）。
会話に載る出力を短くして、使用量を抑えるための部品。終了コード：ERROR か原稿の ✘ があれば 1。
"""
from __future__ import annotations

import io
import json
import locale
import platform
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import budget  # noqa: E402
import build_log  # noqa: E402
import check_done  # noqa: E402
import check_env  # noqa: E402
import check_layout  # noqa: E402
import check_notes  # noqa: E402
import figdraft  # noqa: E402
import grid  # noqa: E402
import render_check_py  # noqa: E402

KEEP = re.compile(r"WARN|ERROR|Error|Traceback|失敗|見つから|無い|✘|△")


def decode(b: bytes) -> str:
    """子のプロセスの出力。UTF-8 で読めなければ OS の既定の文字コードで読む（日本語の Windows の PowerShell は cp932 で書くので、
    「アクセスが拒否されました」などのエラーが UTF-8 では化けて、理由を見分けられなかった）。"""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode(locale.getpreferredencoding(False) or "cp932", errors="replace")


def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True)
    return r.returncode, decode(r.stdout or b"") + decode(r.stderr or b"")


def short(text, limit=12):
    lines = [l for l in text.splitlines() if KEEP.search(l)]
    return lines[:limit] + ([f"  …ほか {len(lines) - limit} 行"] if len(lines) > limit else [])


def figs_stale(work: Path) -> bool:
    fs =figdraft.fig_files(work)   # figs.py と、図の担当が2人のときの figs_1.py・figs_2.py
    if not (work / "figs.py").exists() or not fs:
        return False
    pngs = list((work / "figs").glob("*.png")) if (work / "figs").is_dir() else []
    return not pngs or max(p.stat().st_mtime for p in pngs) < max(f.stat().st_mtime for f in fs)


# render_check.ps1 の終了コード（失敗の理由）。エラーの文は OS の言語で変わるので、理由は終了コードで分ける
PP_EXIT = {
    2: ("PowerPoint があるのに開けない（アクセスが拒否された）：サンドボックスの中で動いている。make_deck だけを1行のコマンドで（ほかのコマンドと"
        "改行や ; でつなげずに）走らせる。それでも止められたら、ここで止めてメインに返す（メインがユーザーに許可を求める）"),
    3: ("PowerPoint がこの pptx を開けない：中に壊れた図形がある（大きさがマイナスの矢印・図形など）。"
        "直前に変えた枚の位置と大きさ（gap・w・h）を見直す"),
    4: "PowerPoint を起動できなかった（入っていないか、起動に失敗した）",
}
ACCESS_DENIED = "80070005"   # Windows の「アクセスが拒否されました」の番号（どの言語のエラー文にも出る）


def why_pp_failed(code: int, text: str) -> str:
    """PowerPoint で描けなかった理由。render_check.ps1 が決めた終了コード（PP_EXIT）で分ける。
    スクリプトが動く前に止められた（終了コード 1 で、文に 80070005）ときだけ、言語によらない番号で拒否と見る。"""
    if code in PP_EXIT:
        return PP_EXIT[code]
    if ACCESS_DENIED in text:
        return PP_EXIT[2]
    return f"PowerPoint で描けなかった（終了コード {code}）"


def render_py(pptx: Path, out: Path) -> tuple[bool, list[str]]:
    """PowerPoint を使わない描画（render_check_py.py）。戻り値 (成功, 失敗の行)。
    途中の出力は会話に載せないが、描けなかったときは、その最後の数行を失敗の行に添える。"""
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            render_check_py.render(pptx, out)
        return True, []
    except Exception as e:   # 描けない pptx（壊れた図形など）は種類を問わず PowerPoint・LibreOffice に代える。理由は行に出す
        return False, [f"新しい描画で描けなかった（{type(e).__name__}: {e}）"] + ["  " + l for l in buf.getvalue().strip().splitlines()[-3:]]


def render_pp(pptx: Path, out: Path) -> tuple[bool, list[str]]:
    """PowerPoint で描く（render_check.ps1）。戻り値 (成功, 失敗の行)。"""
    if platform.system() != "Windows":
        return False, ["PowerPoint で描けるのは Windows だけ"]
    try:
        code, text = run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "render_check.ps1"),
                          "-Pptx", str(pptx), "-OutDir", str(out)], pptx.parent)
    except OSError as e:   # PowerShell そのものを起動できない（サンドボックスで止められた・見つからない）
        denied = isinstance(e, PermissionError)
        return False, [(PP_EXIT[2] if denied else "PowerShell が見つからない・起動できない") + f"（{type(e).__name__}: {e}）"]
    if code == 0 and (out / "shapes.json").exists():
        return True, []
    return False, [why_pp_failed(code, text)] + short(text, 3)


def render_lo(pptx: Path, out: Path) -> tuple[bool, list[str]]:
    code, text = run([sys.executable, "-X", "utf8", str(HERE / "render_check_lo.py"), "-Pptx", str(pptx), "-OutDir", str(out)], pptx.parent)
    if code == 0 and (out / "shapes.json").exists():
        return True, []
    return False, short(text, 4)


def render(pptx: Path, out: Path) -> tuple[bool, str, list[str]]:
    """描く。ふだんは PowerPoint を使わない描画。
    戻り値 (成功, 使った道具, 失敗の行)。新しい描画で描けないときだけ、PowerPoint（無ければ LibreOffice）に代える。"""
    ok, bad = render_py(pptx, out)
    if ok:
        return True, "新しい描画（PowerPoint を使わない）", []
    if platform.system() == "Windows" and check_env.has_powerpoint():
        ok, bad2 = render_pp(pptx, out)
        return ok, "PowerPoint" if ok else "", bad + bad2
    ok, bad2 = render_lo(pptx, out)
    return ok, "LibreOffice" if ok else "", bad + bad2


def layout_items(text: str):
    """check_layout の出力から (枚, 種類, 中身) の一覧（→ から後の直し方は除く）。"""
    items, slide = [], None
    for line in text.splitlines():
        m = re.match(r"--- slide (\d+)", line)
        if m:
            slide = int(m.group(1))
            continue
        m = re.search(r"\[(ERROR|WARN)\] (.*)", line)
        if m:
            items.append((slide, m.group(1), m.group(2).split(" → ")[0]))
    return items


FIX_ALWAYS = ("原稿と図の色",)   # 標準の流れでも直す △


def layout_brief(lay: str) -> str:
    """描画の検査の出力から、ERROR の行（とその枚の「--- slide N」）と、説明・数の行だけを残す（WARN と「←」の一覧を除く）。"""
    out, head, table = [], None, False
    for line in lay.splitlines():
        if re.match(r"--- slide \d+", line):
            head, table = line, False
            continue
        if line.startswith("目安から外れた枚"):
            table = True
            continue
        if table and re.match(r"\s+\[\d+\]", line):
            continue
        table = False
        if "[WARN]" in line:
            continue
        if "[ERROR]" in line and line.startswith(" ") and head:
            out.append(head)
            head = None
        out.append(line)
    return "\n".join(out).strip()


def check_lines(lay: str, notes: list, n_err: int, n_warn: int) -> list:
    """描画の検査と、原稿・構成案どおりかの確認の、出す行（全部の中身）。"""
    return ([lay] if n_err or n_warn or "←" in lay else []) + [f"{mk} {item}：{msg}" for mk, item, msg in notes]


def check_lines_brief(lay: str, notes: list, n_err: int, n_warn: int) -> list:
    """途中の回に出す行：直す所（ERROR・✘・△「原稿と図の色」）の中身と、あとで見る所（WARN・ほかの △）の数だけ。
    WARN は ERROR・✘ が0になるまで直さないので、毎回中身を出すと会話に積もって読み直しになる（中身は最後の回に check_lines で1回だけ）。"""
    lines = [layout_brief(lay)] if n_err else []
    fix = [(mk, item, msg) for mk, item, msg in notes if mk == "✘" or item in FIX_ALWAYS]
    lines += [f"{mk} {item}：{msg}" for mk, item, msg in fix]
    rest = len(notes) - len(fix)
    parts = ([f"WARN {n_warn}"] if n_warn else []) + ([f"△ {rest}"] if rest else [])
    if parts:
        lines.append("あとで見る所：" + "・".join(parts) + "（まだ直さない。中身は ERROR・✘ が0になった回にまとめて出し、WARN はそこで1回だけ判断する）")
    return lines


def flow_rows(pptx: Path) -> list:
    """原稿が流れ図を画面と逆の向きで読む枚（check_layout.flow_reading）を、✘ の行に。直すのは原稿の文だけ（図は描き直さない）。"""
    try:
        hits = check_layout.flow_reading(pptx)
    except Exception as e:   # 確かめられなくても組んだ結果は出す（種類を問わず。黙らずに △ で出す）
        return [("△", "原稿の流れ図の向き", f"確かめられなかった（{type(e).__name__}: {e}）")]
    if not hits:
        return []
    say = {"縦": "縦（上から下）", "横": "横（左から右）"}
    return [("✘", "原稿の流れ図の向き", "原稿が流れ図を、画面と逆の向きで読む："
             + "、".join(f"[{i}] 「{s[:40]}」→ 画面は{say[d]}" for i, s, d in hits[:6])
             + "（notes.md のその文を画面の向きに合わせて直す：縦の流れ図は「上から」、横は「左から」。図は描き直さない）")]


def run_layout(out: Path, pptx: Path) -> tuple[str, int]:
    """check_layout.py --brief を走らせる。戻り値 (出力, 終了コード)。出力は捨てずに返す（呼ぶ側が必要な行を出す）。"""
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = check_layout.main(str(out / "shapes.json"), str(pptx), brief=True)
    return buf.getvalue().strip(), code


def line_diffs(a: Path, b: Path, limit: int = 6) -> list[str]:
    """2つの shapes.json（a：PowerPoint、b：新しい描画）で、行数が違う図形。"""
    try:
        A = json.loads(a.read_text(encoding="utf-8-sig"))["shapes"]
        B = json.loads(b.read_text(encoding="utf-8-sig"))["shapes"]
    except (OSError, ValueError, KeyError) as e:
        return [f"行数を比べられなかった（{type(e).__name__}: {e}）"]
    out = []
    for x, y in zip(A, B):
        if x.get("slide") == y.get("slide") and x.get("name") == y.get("name") and (x.get("text") or y.get("text")) \
                and x.get("lines") != y.get("lines"):
            out.append(f"スライド {x['slide']}「{x['name']}」の行数：PowerPoint {x.get('lines')}行・新しい描画 {y.get('lines')}行")
    return out[:limit] + ([f"…ほか {len(out) - limit} 個"] if len(out) > limit else [])


def verify_and_swap_to_powerpoint(pptx: Path, out: Path, lay_py: str) -> tuple[str | None, int | None, list[str]]:
    """新しい描画で ERROR 0 の回に、PowerPoint で1回描いて確かめ、render/ の中身を PowerPoint の描画に入れ替える（ファイルを動かす・消す）。
    描けたら、PowerPoint の画像と shapes.json を render/ に置き（新しい描画の分は render/python/ へ移す）、
    戻り値 (PowerPoint の検査の出力, 終了コード, 食い違いの行)。描けなければ render/ はそのままで (None, None, 理由の行)。"""
    tmp = out / "powerpoint"
    shutil.rmtree(tmp, ignore_errors=True)
    ok, bad = render_pp(pptx, tmp)
    if not ok:
        shutil.rmtree(tmp, ignore_errors=True)
        return None, None, bad
    keep = out / "python"
    shutil.rmtree(keep, ignore_errors=True)
    keep.mkdir(parents=True, exist_ok=True)
    for f in list(out.glob("slide-*.png")) + [out / "shapes.json"]:
        if f.exists():
            shutil.move(str(f), str(keep / f.name))
    for f in tmp.iterdir():
        shutil.move(str(f), str(out / f.name))
    shutil.rmtree(tmp, ignore_errors=True)
    lay_pp, code = run_layout(out, pptx)
    a, b = Counter(layout_items(lay_pp)), Counter(layout_items(lay_py))
    diffs = [f"PowerPoint だけ：スライド {s_} [{k}] {m[:100]}" for s_, k, m in (a - b).elements()]
    diffs += [f"新しい描画だけ：スライド {s_} [{k}] {m[:100]}" for s_, k, m in (b - a).elements()]
    diffs += line_diffs(out / "shapes.json", keep / "shapes.json")
    return lay_pp, code, diffs


def second_final_ok(work: Path) -> bool:
    """最後の確かめ（--final）を1回使い、そこで ERROR が1〜2個だけ（原稿と構成案どおりかの ✘ は無し）なら、
    その ERROR だけを直したあとの確かめをもう1回許す（聞かずに）。試しで、上限まで直して ERROR 1つで止まった。"""
    fin = [r for r in build_log.load(work) if r.get("final")]
    return len(fin) == 1 and 1 <= (fin[0].get("error") or 0) <= 2 and not fin[0].get("x")


def review_started(work: Path) -> str:
    """完成後のレビューが始まった時刻（build_log の "t" と比べる形）。review.md があるときだけ呼ぶ。
    直しの担当が末尾に「採否と直した点」を書き足すと review.md の更新時刻が後ろにずれるので、それは使わない：
    完成後のレビュー担当を起動した時刻があればそれ、無ければ review.md を作った時刻。"""
    st = (Path(work) / "review.md").stat()
    launched = [r.get("ts") for r in budget.load(work) if r.get("role") == "完成後のレビュー担当" and r.get("ts")]
    born = launched[0] if launched else getattr(st, "st_birthtime", st.st_ctime if platform.system() == "Windows" else st.st_mtime)
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(born))


def final_used(work: Path, stage: str) -> bool:
    """この段階で、最後の確かめ（--final）をもう使ったか。"""
    recs = [r for r in build_log.load(work) if r.get("final")]
    if stage == "仕上げ":
        return bool(recs) and not (Path(work) / "review.md").exists()
    t0 = review_started(work)
    return any(r.get("t", "") >= t0 for r in recs)


def run_budget(work: Path, main_fix: bool = False) -> tuple[str, int, int]:
    """(段階の名前, この段階で回した回数, 上限)。review.md ができたあとは、そのあとに回した回数を数える。
    main_fix＝メインの仕上げ直し（--main）：担当の回とは別に数える。"""
    work = Path(work)
    recs = build_log.load(work)
    if main_fix:
        stage, used = budget.MAIN_FIX, sum(1 for i, r in enumerate(recs) if r.get("main") and not build_log.same_as_before(recs, i))
    elif (work / "review.md").exists():
        t0 = review_started(work)
        stage, used = "完成後のレビューのあとの直し", sum(1 for i, r in enumerate(recs)
                                                    if r.get("t", "") >= t0 and not r.get("final") and not r.get("main") and not build_log.same_as_before(recs, i))
    else:
        stage, used = "仕上げ", sum(1 for i, r in enumerate(recs) if not r.get("final") and not r.get("main") and not build_log.same_as_before(recs, i))
    # 中身が前の回とまったく同じ回（何も直さずにもう一度回した）は数えない。Codex の試しで、仕上げの4回のうち2回がこれだった
    base = budget.STANDARD_MAKE_DECK if stage == "仕上げ" and budget.standard_flow(work) else budget.MAKE_DECK_CAPS[stage]
    c = budget.cap(work, base)   # オプション「回数の上限」（標準・多め・なし）
    return stage, used, (10 ** 6 if c is None else c)


@dataclass
class Round:
    """1回の make_deck の材料と結果（gate → build_and_render → collect_checks → report → finish の順に埋まる）。"""
    work: Path
    argv: list
    stage: str
    used: int
    cap: int
    final: bool
    pptx: Path | None = None
    out: Path | None = None
    tool: str = ""
    lay: str = ""
    lay_code: int = 0
    pp_note: list = field(default_factory=list)
    sheets: list = field(default_factory=list)
    n_err: int = 0
    n_warn: int = 0
    notes: list = field(default_factory=list)
    n_x: int = 0
    color_todo: bool = False
    stop_at_pass: bool = False
    todo: bool = False
    judge: bool = False   # この回に WARN を1回だけ判断させる（ERROR・✘ が0になった最初の回）
    last: bool = False


def gate(work: Path, argv: list):
    """組む前に止める所（回数の上限・トークンの上限・--final の使い済み・build.py が無い・担当を起動せずに組んだ）。
    止めるなら終わりの番号（int）、進むなら Round。"""
    main_fix = "--main" in argv
    stage, used, cap = run_budget(work, main_fix)
    if main_fix and ("--final" in argv or not budget.standard_flow(work) or not build_log.load(work)):
        print("✘ --main は、制作の担当が組み終えたあとに、メインが仕上げを直すときだけ（質問回答のデッキ・まだ組んでいない回では使わない。--final とは一緒に使わない）")
        return 1
    tok, tok_note = budget.tokens_guard(work, "--over" in argv)
    if tok:
        print(tok)
        return 1
    if tok_note:
        print(tok_note)
    final = "--final" in argv
    if final and final_used(work, stage) and not second_final_ok(work):
        print(f"✘ 最後の確かめ（--final）は、{stage}で1回だけ。もう使った。残った所を返答に書いて終える")
        return 1
    if main_fix and used >= cap and "--over" not in argv:
        print(f"✘ make_deck の上限：{stage}は {cap} 回まで（もう {used} 回回した）。ここで止め、残った所を報告してユーザーに【質問】（越えて直す・このまま受け取る）。"
              "越えるのは、ユーザーが許したときだけ（--main --over）")
        return 1
    if used >= cap and "--over" not in argv and not final:
        standard = budget.standard_flow(work)
        print(f"✘ make_deck の上限：{stage}は {cap} 回まで（もう {used} 回回した）。ここで止める。"
              + ("残った ERROR・WARN・✘ を返答に書いて終える（残りはメインが --main で2回まで直す。担当は --main を使わない。ユーザーが越えてよいと言ったら、メインがあなたに続けて頼む。"
                 "そのときは --over を付けて、残った所だけ直す）。" if standard else
                 "残った ERROR・WARN・✘ を返答に書いて終える（完成後のレビューが、直すかを決める）。")
              + ("完成後のレビューのあとの直しには、これとは別に回数がある（許可は要らない）。" if stage == "仕上げ" and not standard else "")
              + "上限のあとに直した所があるなら、確かめるだけの1回（--final）は許可なしで回せる。"
              + "続けるのは、ユーザーが許したときだけ（--over を付ける）" + "（依頼に「質問はせず」とあっても、上限は越えない。止まるのは正しい動き。残った所を報告して終える。越えるのは、ユーザーが上限を越えてよいと言ったときだけ）")
        return 1
    if not (work / "build.py").exists():
        print(f"✘ {work / 'build.py'} が無い（手順4で build.py を書く）")
        return 1
    # 担当を起動せずにメインが組んでいたら止める（仕上げは仕上げ役、レビューのあとは仕上げの直しの担当が走らせる）
    solo = budget.solo_problem(work, "仕上げ役|仕上げの直しの担当|制作の担当")
    if solo and "--over" not in argv:
        print(solo)
        return 1
    return Round(work=work, argv=argv, stage=stage, used=used, cap=cap, final=final)


def autofixed(work: Path, text: str) -> list:
    """build.py の出力の「自動で直した：…」の行（zemi/autofix.py。組む段で止めずに直した数）。原稿の図の向きを pptx で直した枚は、
    元の notes.md の同じ枚（## N）にも同じ直しを入れ、直した枚を1行に添える（次の回も、人が notes.md を読むときも、図の位置と合うように）。"""
    head = next((l.strip() for l in text.splitlines() if l.startswith("自動で直した：")), None)
    if not head:
        return []
    from zemi import autofix
    hits = [(int(n), a, b) for n, a, b in autofix.DIRECTION_RE.findall(text)]
    f = work / "notes.md"
    done = []
    if hits and f.exists():
        with f.open(encoding="utf-8", newline="") as fh:   # 改行の形（LF・CRLF）はそのまま
            src = fh.read()
        new = src
        for n, a, b in hits:
            sec = re.search(rf"^##\s*{n}\s*$(.*?)(?=^##\s*\d+\s*$|\Z)", new, flags=re.S | re.M)   # set_notes.load_notes と同じ枚の区切り
            if sec:
                body = autofix.redirect(sec.group(1), a, b)
                if body != sec.group(1):
                    new = new[:sec.start(1)] + body + new[sec.end(1):]
                    done.append(f"[{n}] {a}→{b}")
        if new != src:
            with f.open("w", encoding="utf-8", newline="") as fh:
                fh.write(new)
    return [head] + ([f"  原稿の図の向きは notes.md も直した：{'・'.join(done)}"] if done else [])


def build_and_render(r: Round):
    """1. 図 → 2. 組む → 3. 描く。止めるなら終わりの番号、進むなら None（r.pptx・r.out・r.tool を埋める）。"""
    work = r.work
    # 1. 図
    if figs_stale(work):
        code, text = run([sys.executable, "-X", "utf8", "figs.py"], work)
        lines = short(text)
        print(f"図：{'✘ figs.py が失敗' if code else '描き直した'}" + ("" if not lines else "\n  " + "\n  ".join(lines)))
        if code:
            return 1
    # 2. 組む
    code, text = run([sys.executable, "-X", "utf8", "build.py"], work)
    m = re.findall(r"saved (.+?\.pptx) \((\d+) slides\)", text)
    lines = short(text)
    if code or not m:
        if re.search(r"PermissionError.*\.pptx|Permission denied.*\.pptx", text):   # PowerPoint などで開いたまま（OneDrive の同期中のことも）
            print("✘ pptx に書けない：PowerPoint などでこのスライドを開いたまま（か、OneDrive が同期中）。"
                  "ユーザーにスライドを閉じてもらってから、もう一度 make_deck.py（この1回は回数に数えない）。build.py は直さない")
            return 1
        print("✘ build.py が失敗\n  " + "\n  ".join(lines or text.strip().splitlines()[-8:]))
        return 1
    pptx = Path(m[-1][0])
    print(f"組んだ：{pptx.name}（{m[-1][1]}枚）" + ("" if not lines else "\n  " + "\n  ".join(lines)))
    for line in autofixed(work, text):
        print(line)
    if "--no-render" in r.argv:
        build_log.append(work, pptx)
        print("描画は省いた（--no-render）。描けるようになったら、もう一度これを走らせる")
        return 0
    # 3. 描く
    out = work / "render"
    if (out / "python").exists():   # 前の回の PowerPoint の確かめで移した新しい描画の分（この回は描き直す）
        shutil.rmtree(out / "python", ignore_errors=True)
    ok, tool, bad = render(pptx, out)
    if not ok:
        print("✘ 描けなかった。" + "\n  ".join(bad or ["check_env.py で確かめる"]))
        return 1
    r.pptx, r.out, r.tool = pptx, out, tool
    return None


def collect_checks(r: Round):
    """4. 描画の検査（新しい描画で ERROR 0 なら PowerPoint で1回描いて確かめる）・5. 一覧の画像・原稿の確認・構成案どおりか。
    出すのは report（先に全部を確かめてから出す）。"""
    pptx, out = r.pptx, r.out
    lay, lay_code = run_layout(out, pptx)
    pp_note = []
    if r.tool.startswith("新しい描画") and not re.search(r"\[ERROR\]", lay) and "--no-pp" not in r.argv \
            and platform.system() == "Windows" and check_env.has_powerpoint():
        lay_pp, code_pp, diffs = verify_and_swap_to_powerpoint(pptx, out, lay)
        if lay_pp is None:
            pp_note = ["△ PowerPoint で確かめられなかった（新しい描画の結果のまま進める）：" + " / ".join(diffs[:2])]
        else:
            lay, lay_code = lay_pp, code_pp
            r.tool = "新しい描画で ERROR 0 → PowerPoint で確かめた"
            pp_note = (["PowerPoint と新しい描画が食い違った所（検査は PowerPoint の結果を使う）："] + ["  " + d for d in diffs]) if diffs \
                else ["PowerPoint で確かめた：新しい描画と同じ判定"]
    # 5. 一覧の画像（PowerPoint で確かめた回は、PowerPoint の画像で）
    with redirect_stdout(io.StringIO()):   # 出すのは画像の名前だけ（下の行で出す）。失敗は例外のまま見える
        grid.main(str(out), str(out / "grid"), cols=2, per=6, tw=800)
    r.sheets = sorted(out.glob("grid-*.jpg"))
    r.lay, r.lay_code, r.pp_note = lay, lay_code, pp_note
    r.n_err = len(re.findall(r"\[ERROR\]", lay))
    r.n_warn = len(re.findall(r"\[WARN\]", lay))
    # 先に全部を確かめてから出す（途中の回は、直す所の中身とあとで見る所の数だけを出すので、最後の回かを先に決める）
    try:
        texts, unread = check_notes.slide_texts(pptx), []
    except check_notes.UNREADABLE as e:   # 本文の手当ての確かめは黙って省かない：省いたと △ で出す
        texts, unread = None, [("△", "本文の手当て", f"pptx の文字を読めず、確かめなかった（{type(e).__name__}: {e}）")]
    notes = [(mk, item, msg) for mk, item, msg in check_notes.check(r.work, slide_texts=texts) if mk in ("✘", "△")] + unread
    notes += flow_rows(pptx)
    # 構成案・設計メモどおりに組んだか（渡す前の確認と同じ項目。仕上げの1周目で気づけるように）
    PLAN_ITEMS = ("役割と結論", "図の案どおりか", "図の無いスライド", "本文の形", "流れ図の数", "スライドの型",
                  "原稿と図の色", "青帯の言い直し")   # 原稿の「赤い棒」が画面では青い、を組んだその場で直せるように（check_colors.py）
    try:
        plan_rows = [(mk, item, msg) for mk, item, msg in check_done.check(pptx, r.work, record=False)
                     if item in PLAN_ITEMS and mk in ("✘", "△")]
    except Exception as e:   # 確認が動かなくても組んだ結果は出す（種類を問わず。黙らずに △ で出す）
        plan_rows = [("△", "構成案どおりか", f"確かめられなかった（{type(e).__name__}: {e}）")]
    notes += plan_rows
    r.notes = notes
    r.n_x = sum(mk == "✘" for mk, _, _ in notes)


def report(r: Round):
    """組みの記録に1行足し、最後の回かを決めて、検査の結果を出す（途中の回は直す所の中身とあとで見る所の数だけ）。"""
    work, lay = r.work, r.lay
    # 講座・発表（担当2人）は ERROR 0・✘ 0 で止める。質問回答のデッキは、そのあと完成後のレビューへ
    r.stop_at_pass = r.stage == "仕上げ" and budget.standard_flow(work)
    # 原稿の色と図の色の食い違い（△）は直す：原稿の1語か図の色1つで直り、伏せた採点では2人とも減点した
    r.color_todo = any(item == "原稿と図の色" and mk == "△" for mk, item, _ in r.notes)
    r.todo = bool(r.n_err or r.n_x or r.color_todo)
    # WARN は止めない。ERROR・✘ が0になった最初の回に、画像を見て1回だけ「直す／残す（理由）」を決めさせる（steps.md 5節）。
    # 並べるだけだと手付かずのまま渡り、WARN を追わせると組み直しが重なって新しい ERROR・✘ を生んだので、判断は1回にする（メインの仕上げ直しでは求めない：担当がもう判断した）
    judged = r.stage == budget.MAIN_FIX or any(x.get("judge") for x in build_log.load(work))
    r.judge = not r.todo and bool(r.n_warn) and not judged and not r.final
    runs = build_log.append(work, r.pptx, r.n_err, r.n_warn, r.n_x, final=r.final, judge=r.judge,
                            main=r.stage == budget.MAIN_FIX)
    recs = build_log.load(work)
    same = bool(recs) and build_log.same_as_before(recs, len(recs) - 1)
    changed = []
    if len(recs) >= 2 and not same and recs[-1].get("sig") and recs[-2].get("sig"):
        a, b = recs[-2]["sig"], recs[-1]["sig"]
        changed = [k + 1 for k in range(max(len(a), len(b))) if k >= len(a) or k >= len(b) or a[k] != b[k]]
    if same:
        r.used -= 1   # 下の「n 回目」の表示も数えない
    r.last = r.final or not r.todo or r.used + 1 >= r.cap
    print(f"描いた（{r.tool}）：一覧の画像 {len(r.sheets)}枚（{', '.join(s.name for s in r.sheets)}）")
    for line in r.pp_note:
        print(line)
    # 途中の回（直すのは ERROR・✘・△「原稿と図の色」だけ）は、WARN・ほかの △ を数だけにする。中身は最後の回に1回だけ
    for line in (check_lines if r.last else check_lines_brief)(lay, r.notes, r.n_err, r.n_warn):
        print(line)
    if changed:   # 画像はこの枚だけを見る（一覧の grid を毎回開くと、開いた画像が会話に残って読み直される）
        print("前の回から変わった枚：" + "・".join(map(str, changed))
              + "（見るのは " + "・".join(f"render/slide-{n:02d}.png" for n in changed[:6]) + ("…" if len(changed) > 6 else "") + " だけ）")
    if same:
        print("（前の回とスライドの中身がまったく同じ：何も直していない。回数には数えないが、直してから回す）")
    if r.final:
        print("（最後の確かめ：回数に数えない。ここで直したら、もう確かめられない。残った所は返答に書く）")
    if runs > 6 and (r.n_err or r.n_warn or r.n_x):
        print(f"△ make_deck は {runs} 回目。出た所を1回で全部直す（直す前に、上の一覧を全部読んでから手を付ける）。"
              "同じ枚が何度も出るなら、本文を削るか図を小さくするなど、形を変える")


def finish(r: Round) -> int:
    """最後の回なら原稿HTML（notes_html.py）と渡す前の確認まで。最後に1行（数と次にやること）。終わりの番号を返す。"""
    pptx, lay = r.pptx, r.lay
    if r.last:
        code, text = run([sys.executable, "-X", "utf8", str(HERE / "notes_html.py"), str(pptx)], pptx.parent)
        saved = re.findall(r"saved (.+?\.html)", text)
        if code == 0 and saved:   # 原稿HTMLができたら、渡す前の確認まで続けて（担当が別に呼ぶ1回を省く）
            try:
                rows = check_done.check(pptx, r.work, record=True)
                bad_ = [(mk, item, msg) for mk, item, msg in rows if mk == "✘"]
                for mk, item, msg in bad_[:6]:
                    print(f"渡す前の確認 ✘ {item}：{msg[:160]}")
                print("渡す前の確認：" + ("渡してよい" if not bad_ else f"✘ が {len(bad_)} 件"))
            except Exception as e:   # 原稿HTMLまでできた結果は出す（種類を問わず。黙らずに出す）
                print(f"渡す前の確認：走らせられなかった（{type(e).__name__}: {e}）。check_done.py を単独で")
        print(f"原稿HTML：作った（{Path(saved[-1]).name}）" if code == 0 and saved
              else "✘ 原稿HTMLが作れなかった：" + " / ".join(short(text, 3) or text.strip().splitlines()[-3:])
              + f"（python {HERE.as_posix()}/notes_html.py \"{pptx.name}\" を単独で走らせる）")
    after = ("できあがり。ここで止めて返答を書く" if r.stop_at_pass or r.stage != "仕上げ" else
             "完成後のレビュー（手順5b。レビュー担当には render/grid-*.jpg を見せる）")
    if r.todo:
        nxt = ("上に出た ERROR・✘" + ("・△「原稿と図の色」" if r.color_todo else "")
               + " を**全部**直してから、もう一度だけ make_deck.py（1か所ずつ回さない。WARN はまだ直さない：ERROR・✘ が0になった回に1回だけ判断する）")
    elif r.judge:
        warned = sorted({n for n, lvl, _ in layout_items(lay) if lvl == "WARN" and n})
        pngs = "・".join(f"render/slide-{n:02d}.png" for n in warned[:8]) + ("…" if len(warned) > 8 else "")
        nxt = ("WARN を1回だけ判断する。WARN の出た枚の画像" + (f"（{pngs}）" if pngs else "") + "を見て、上の WARN を1件ずつ"
               "「直す」（画面で読みにくい・見にくい）か「残す」（画面では問題ない。理由1行）に決める。"
               "直すものがあれば全部まとめて直し、もう1回だけ make_deck.py" + ("（上限の回なので --final）" if r.used + 1 >= r.cap else "")
               + "。その回に出た WARN は判断し直さない（ERROR・✘ だけ直す）。直すものが無ければ、ここで終わり"
               + ("" if after.startswith("できあがり") else "（そのあと完成後のレビュー）") + "。返答に「残した WARN：枚・種類・理由」を1行ずつ")
    elif r.n_warn:
        nxt = after + "（WARN は判断し直さない。残した WARN は、判断で決めた理由を添えて返答に1行ずつ並べる）"
    else:
        nxt = after
    print(f"\n=> ERROR {r.n_err}・WARN {r.n_warn}・原稿と構成案どおりか ✘ {r.n_x}・△ {len(r.notes) - r.n_x}（{r.stage} {r.used + 1}/{r.cap} 回目"
          + ("。完成後のレビューのあとの直しは別に数える" if r.stage == "仕上げ" else "") + f"）。次：{nxt}")
    return 1 if (r.n_err or r.n_x or r.lay_code) else 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 1
    r = gate(Path(argv[0]).resolve(), argv)
    if isinstance(r, int):
        return r
    code = build_and_render(r)
    if code is not None:
        return code
    collect_checks(r)
    report(r)
    return finish(r)


if __name__ == "__main__":
    sys.exit(main())
