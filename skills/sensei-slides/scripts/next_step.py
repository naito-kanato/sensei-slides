"""今どこまで済んでいて、次に何をするか：作業フォルダの中のファイルから決める（覚えていなくても戻れるように）。

    python <skill>/scripts/next_step.py                    # スライドを作るフォルダの一番上で：作業の一覧と、それぞれの次の手順
    python <skill>/scripts/next_step.py _work/<資料名>     # その作業フォルダの、済んだ手順と次の手順
    python <skill>/scripts/next_step.py <講座フォルダ>      # 講座：次に作る回と、その作業フォルダ（途中の回があれば、その回の次の手順）
    python <skill>/scripts/next_step.py --start 講座 [--set 項目=値 ...]   # メインが最初に1回：道具の読み替え・環境・最初の質問・設定の一覧・次の1手

会話が長くなって前半を忘れたとき、途中で止まったあと、別の AI に引き継いだときに走らせる。
判断はしない（ファイルの有無・日時と、検査のスクリプトの ✘ だけを見る）。「次」に書いた手順書の節を読んでから進める。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))

SKILL = "<skill>"


def _mtime(p: Path):
    return p.stat().st_mtime if p.exists() else None


def _newer(a: Path, b: Path) -> bool:
    """a が b より新しい（どちらも有る）。"""
    return a.exists() and b.exists() and a.stat().st_mtime >= b.stat().st_mtime - 1


def needs_final_fix(review: Path, pptx: Path) -> bool:
    """完成後のレビューの判定が「直してから渡す」なのに、そのあとデッキを作り直していない（pptx が review.md より新しくない）。
    review.md に「## 採否と直した点」（か「## 直した点」）の中身があれば直し済み：仕上げの直しの担当は組み直したあとに
    review.md へ採否を書き足すので、時刻だけで見ると review.md が新しくなり、手順9から進まなかった（英語の試しで見つけた）。"""
    if not (review.exists() and pptx.exists()):
        return False
    import re as _re
    text = review.read_text(encoding="utf-8")
    m = _re.search(r"判定\s*[:：]\s*[「『]?([^」』\n]*)", text)
    done = _re.search(r"^##\s*(?:採否と)?直した点[^\n]*\n(.*?)(?=^##\s|\Z)", text, _re.S | _re.M)
    if done and _re.search(r"^\s*[-*]\s*\S", done.group(1), _re.M):
        return False
    return bool(m and "直してから" in m.group(1)) and pptx.stat().st_mtime <= review.stat().st_mtime


def _fails(res):
    return [f"{item}：{msg[:60]}" for mark, item, msg in res if mark == "✘"]


def find_pptx(work: Path):
    """作業フォルダから作られたデッキ（check_done.find_work で作業フォルダに戻れる *_スライド.pptx）。新しいもの。"""
    import check_done
    here = sorted([*work.glob("*_スライド.pptx"), *work.glob("*_slides.pptx")], key=lambda p: p.stat().st_mtime)   # 作業フォルダの中に出したデッキ（見本など）
    if here:
        return here[-1]
    root = work.parent.parent if work.parent.name == "_work" else work.parent
    if work.name == "質問回答":
        root = work.parent.parent.parent
    hits = []
    for p in [*root.rglob("*_スライド.pptx"), *root.rglob("*_slides.pptx")]:
        rel = p.relative_to(root).parts if p.is_relative_to(root) else p.parts   # 一式の外の _work（上のフォルダの名前）は見ない
        if "_work" in rel and p.parent.name != "build" and not p.parent.samefile(work):
            continue
        try:
            w = check_done.find_work(p.resolve())
        except Exception:
            w = None
        if w is not None and w.resolve() == work.resolve():
            hits.append(p)
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def usage_line(work: Path):
    """この作業フォルダを扱った Codex の会話で、枠の％がいくつ動いたか（記録が無ければ None）。"""
    try:
        import run_record
        rows = run_record.counted_of(run_record.codex_rows(work, run_record.start_time(work), run_record.project_root(work)))
    except Exception:
        return None
    import budget
    # この作業フォルダにファイルを書いていた間だけを数える（あとで別の回の会話がこのフォルダを読んでも足さない）
    ts = [f.stat().st_mtime for f in Path(work).rglob("*") if f.is_file() and f.name not in (budget.LOG, "run_record.md", "run_record.json")]
    lo_t, hi_t = (min(ts) - 3600, max(ts) + 600) if ts else (0, float("inf"))
    used = budget.used_by_window([p for r in rows for p in r.get("limits", []) if lo_t <= p[0] <= hi_t])
    if not used:
        return None
    lims = budget.percent_limits(work)   # オプション「使用量の上限」（枠ごと）
    over = [n for n, u in used.items() if lims.get(n) is not None and u > lims[n]]
    body = "・".join(f"{n}の枠 約{u:.0f}%" + (f"（上限 {lims[n]:g}%）" if lims.get(n) is not None else "")
                     for n, u in sorted(used.items(), key=lambda x: budget.WINDOWS.index(x[0])))
    return (f"{'△' if over else '・'} この回で使った Codex の枠：{body}"
            + (f"。{'・'.join(over)}の枠が上限を超えた：続ける前にユーザーに【質問】で聞く（続ける・ここで止める）" if over else ""))


def _shown(work: Path) -> str:
    """次の手順の文に書く作業フォルダ：作業ディレクトリからの相対（担当が返答の最後の行に写し、メインがそのまま brief.py に渡す）。"""
    import os
    try:
        r = Path(os.path.relpath(Path(work).resolve(), Path.cwd()))
        return (r if not r.as_posix().startswith("..") else Path(work)).as_posix()
    except ValueError:
        return Path(work).as_posix()


def leave_outline(work: Path) -> bool:
    """オプション「構成案の確認」が「任せる」（見せずに完成まで）か。"""
    try:
        import slide_profile
        v = slide_profile.option(slide_profile.load_profile(work), "構成案の確認", "見せる") or ""
    except Exception:
        return False
    return any(k in v.lower() for k in ("任せる", "まかせる", "leave", "skip"))


RETURN_HEAD = "## 設計に戻す穴"
ROOT_ITEMS = ("推論距離の根", "推論距離の手当て", "AI の問い")   # 根の担当が直す検査の項目（設計に戻した回でも、この ✘ は根の担当へ）


def returned_holes(review: Path, plan: Path, pending: bool = True) -> list:
    """推論距離の担当が {review} の「## 設計に戻す穴」に書いた行（pending なら、設計の担当がまだ ✔ を付けていない行だけ）。
    更新時刻では決めない（根の担当は、穴のあとに根の手当てで設計メモを書き換えるので、時刻では直したかどうか分からない）。"""
    if not review.exists():
        return []
    t = review.read_text(encoding="utf-8")
    secs = re.findall(rf"^{re.escape(RETURN_HEAD)}\s*$(.*?)(?=^##\s|\Z)", t, re.S | re.M)   # 節が2つ（推論距離と根）でも全部読む
    rows = [l.strip() for s in secs for l in s.splitlines()
            if l.strip().startswith("- ") and not re.fullmatch(r"-\s*[^。：:]{0,10}?なし[。.]?(?:[（(].*[）)])?", l.strip())]   # 「- なし」「- 戻す穴はなし」だけ捨てる（「前置きなしで」を含む穴の行は残す）
    if pending:
        rows = [r for r in rows if not r.startswith(("- ✔", "- [✔"))]
    return rows


def distance_review(work: Path, kind: str) -> Path:
    """推論距離の担当・根の担当が書くレビューの結果のファイル（講座 memo_review.md、発表 outline_review.md）。"""
    return Path(work) / ("memo_review.md" if kind == "memo" else "outline_review.md")


def distance_stages(work: Path, kind: str) -> list:
    """推論距離の段を通ったか [(済みか, 段, 担当)]：推論距離の担当がレビューの結果を書いた・根の担当がそこに「## 根」の節を書いた。
    次の担当を決める standard_steps と、渡す前の確認 check_done が、この1つの定義を使う。"""
    review = distance_review(work, kind)
    has_roots = review.exists() and bool(re.search(r"^##\s*根\s*$", review.read_text(encoding="utf-8"), re.M))
    return [(review.exists(), "推論距離", "推論距離の担当"), (has_roots, "推論距離の根", "根の担当")]


def standard_steps(work: Path, kind: str):
    """講座・発表の回（担当2人）：設計の担当 → 推論距離の担当（戻す穴があれば設計の担当へ）→ 制作の担当 → 渡す前の確認。"""
    import budget
    out = []

    def add(ok, step, msg=""):
        out.append((ok, step, msg))
        return ok

    w = _shown(work)
    launched = {r.get("role") for r in budget.load(work)}
    again = "設計の担当に続けて頼む（【続けて頼む】。新しく起動しない）"
    plan = work / ("memo.md" if kind == "memo" else "outline.md")
    if not plan.exists():
        add(False, "設計", "まだ")
        if "設計の担当" in launched:
            return out, "設計の担当が書き終えるのを待つ（終わりの知らせを待つ。コマンドで様子を見ない）"
        return out, (f"設計の担当1人を起動（`brief.py 設計の担当 {w}`）。"
                     "数字・筋・事実の確かめまで1人で、検査の ✘ 0 まで")
    if kind == "memo":
        import check_memo
        import facts
        bad = _fails(check_memo.check(plan))
        _, fh, frows = facts.memo_facts(plan.read_text(encoding="utf-8"))
        i_ok = next((k for k, h in enumerate(fh) if "確認" in h), 3)
        todo = [r for r in frows if facts.unchecked(r, i_ok)]
    else:
        import check_outline
        bad, todo = _fails(check_outline.check(plan)), []
    add(not bad and not todo, "設計", "；".join(bad[:3]) + (f"（確認がまだの事実 {len(todo)} 行）" if todo else ""))
    review = distance_review(work, kind)
    holes = returned_holes(review, plan)
    if bad or todo:
        # 穴を設計の担当に戻した回は、直しで出た ✘ も設計の担当へ（推論距離の担当に行くと、設計の担当の直しを知らずに直す）
        root_only = bad and not todo and all(x.startswith(ROOT_ITEMS) for x in bad)   # 根の担当が書いた所（根・穴の行き先・AI の問い）だけの ✘
        if review.exists() and "根の担当" in launched and not (work / "build.py").exists() and (root_only or not returned_holes(review, plan, pending=False)):
            return out, ("根の担当に続けて頼む（【続けて頼む】。新しく起動しない）：" + "；".join(bad[:3])
                         + "（根の手当てと穴の行き先は `guide.py inference-distance 5`。青帯・話の筋を変えないと直らないものだけは、設計の担当に【続けて頼む】）")
        if review.exists() and "推論距離の担当" in launched and not (work / "build.py").exists() and not returned_holes(review, plan, pending=False):
            # 推論距離の担当は穴の行を書くだけ（手当ては根の担当）。穴の行の形の ✘ はこの担当が直す
            return out, ("推論距離の担当に続けて頼む（【続けて頼む】。新しく起動しない）：" + "；".join(bad[:3])
                         + "（穴の行の形は `guide.py inference-distance 4`。青帯・話の筋を変えないと直らない筋の穴だけは、設計の担当に【続けて頼む】）")
        return out, (again + "：" + "；".join(bad[:3])
                     + (f"。確認がまだの事実 {len(todo)} 行をその場で確かめる" if todo else ""))
    build = work / "build.py"
    if holes and not build.exists():   # 推論距離の担当が、事実か筋が要る穴を設計の担当に戻した
        add(False, "設計に戻す穴", f"{len(holes)} 件")
        return out, (f"{again}：{review.name} の「{RETURN_HEAD[3:]}」の {len(holes)} 件を埋める"
                     "（事実が要る穴は確かめて3節の行に足し、筋の穴は青帯・筋を直す）。埋めた行は頭を「- ✔ 」に書き換える。直したら検査の ✘ 0 まで")
    # 推論距離（スキルの要）：設計の担当とは別の目で推論距離を見て、穴を書く小さな担当（手当ては次の根の担当）（会話が短いので、設計の担当に続けて頼むより安い）
    if not build.exists():
        (has_review, _, _), (has_roots, _, _) = distance_stages(work, kind)   # 渡す前の確認（check_done）と同じ定義
        add(has_review, "推論距離", "" if has_review else "まだ")
        if not has_review:
            if "推論距離の担当" in launched:
                return out, "推論距離の担当が書き終えるのを待つ（終わりの知らせを待つ）"
            return out, (f"推論距離の担当1人を起動（`brief.py 推論距離の担当 {w}`）。設計の担当とは別の目で推論距離を見て、穴を {review.name} に書く"
                         "（手当てはしない。話の筋が切れる穴は「設計に戻す穴」へ）。戻ったら、その返答の最後の「次：」の行のとおりに（無ければ next_step をもう一度）")
        # 根（inference-distance 3a節）：穴を書いた担当とは別の目で、穴の行だけを眺めてまとめる（本文を読んだ目は、本文の説明の水準を説明済みとみなして根が浅くなる）
        add(has_roots, "推論距離の根", "" if has_roots else "まだ")
        if not has_roots:
            if "根の担当" in launched:
                return out, "根の担当が書き終えるのを待つ（終わりの知らせを待つ）"
            return out, (f"根の担当1人を起動（`brief.py 根の担当 {w}`）。推論距離の穴の行だけを本文を読まずに眺めて根をまとめ（{review.name} の「## 根」）、"
                         "根の手当てを入れ、残りの穴を1つずつ行き先（根で閉じた・本文か原稿に入れる・AI の問い（本文の枚数まで）・設計に戻す）に振り分ける。"
                         "戻ったら、その返答の最後の「次：」の行のとおりに（無ければ next_step をもう一度）")
    pptx = find_pptx(work) if build.exists() else None
    import language
    html = language.sibling(pptx, "slides", "script") if pptx else None
    done = bool(pptx) and _newer(pptx, build) and _newer(work / "render" / "shapes.json", pptx) and _newer(html, pptx)
    add(done, "制作", "" if done else "まだ")
    if not done:
        if "制作の担当" in launched:
            return out, "制作の担当が書き終えるのを待つ（終わりの知らせを待つ）。担当がもう戻っていて残っているなら、残った所を【続けて頼む】"
        if kind == "outline" and not build.exists() and not leave_outline(work):   # 発表：構成案をユーザーに見せてから組む（オプション「構成案の確認：見せる」）
            return out, ("構成案をユーザーに見せる（最初に筋の表の「対立」「それで」の2行＝問いの深め、次に outline.md の話の順番の表。オプション「構成案の確認：見せる」）。直しは設計の担当に【続けて頼む】（直した枚は script.md の原稿も）。"
                         f"OK が出たら、制作の担当1人を起動（`brief.py 制作の担当 {w}`）")
        return out, (f"制作の担当1人を起動（`brief.py 制作の担当 {w}`）。scaffold（設計メモから組む）→ 図 → 残った TODO と原稿 → make_deck（3回まで）→ 原稿HTML")
    return out, (f"手順7：制作の担当の返答に make_deck の「渡す前の確認：渡してよい」があれば、そのままユーザーに渡す（check_done は make_deck が最後の回に走らせ済み。"
                 f"返答に無いときだけ python {SKILL}/scripts/check_done.py \"{pptx.as_posix()}\"）。" + "渡す前に、メインが一覧の画像を1回見て、話の誤り・枚どうしの食い違い・読めない図があれば、自分で直して `make_deck.py <work> --main`（2回まで。steps.md 5節「メインの仕上げ直し」）。"
                 + handoff_text(work) +
                 "✘ が残ったら（制作の担当が make_deck の上限で止まったとき）も、同じ2回で直す。それでも残ったら、残った所を報告してユーザーに【質問】（越えて直す・このまま受け取る）。"
                 "越えて直すなら、制作の担当に【続けて頼む】（`make_deck.py <work> --over` で残った所だけ。"
                 "新しい担当を起動しない：起動のたびに資料と設計メモを読み直す分が丸ごと増える）")


def answer_mode(work: Path) -> str:
    """オプション「コメントへの答え」：live（ライブ。既定）／export（書き出し）／deck（スライドの回答デッキ）。
    work は回の作業フォルダか、その下の 質問回答（設定は回の作業フォルダの memo.md・outline.md）"""
    work = Path(work)
    try:
        import slide_profile
        return slide_profile.answer_mode(slide_profile.load_profile(work.parent if work.name == "質問回答" else work))
    except Exception:
        return "live"


def deck_answers_chosen(work: Path) -> bool:
    """オプション「コメントへの答え」が「スライドの回答デッキ」か（回の作業フォルダの設定。既定はライブで原稿に差し込む）。"""
    return answer_mode(work) == "deck"


def ai_questions(work: Path) -> int:
    """根の担当が書いた AI の問い（レビューの「## AI の問い」）の数"""
    import precomments
    rv = precomments.review_of(work)
    return len(precomments.parse(rv.read_text(encoding="utf-8"))[0]) if rv else 0


def handoff_text(work: Path) -> str:
    """1回（発表・講座の回）を渡すときの、メインの手順と一言（references/answer-deck.md「渡すとき」）。既定はライブ"""
    work = Path(work)
    w = _shown(work)
    n_ai = ai_questions(work)
    if n_ai:   # AI の問いは渡したあとで答える：コメントを待たずに回答の担当を起こす（paper-live-diagram と同じ）
        start = (live_start_text(w) if answer_mode(work) == "live" else
                 f"回答の担当1人を起動（`brief.py 回答の担当 {w}` の1行の下に「ファイルで書ける形：自分で待って答える。待つ：30分」）。"
                 "担当が `live_wait.py` で AI の問いに1件ずつ答え、そのあとコメントを待つ")
        return (_handoff(work, w) + f"。AI の問いが {n_ai} 件入っている：一言に「聞き手がつまずきそうな所に AI の問いを {n_ai} 件入れてあり、これから順に答えます。"
                "コメントを書けば、そちらに先に答えます」を足し、伝えたら、コメントを待たずに " + start)
    return _handoff(work, w)


def _handoff(work: Path, w: str) -> str:
    course = bool(re.search(r"_\d{2}$", work.name))
    nxt_round = "次の回は、新しい会話で『次の回を作って』。" if course else ""
    if answer_mode(work) != "live":
        return (f"渡す前に、ページをファイルで書ける形にする：`python {SKILL}/scripts/live_server.py {w} --no-live`。"
                "渡すときは原稿のページのファイルの場所を伝え、「コメントを書いたら、新しい会話で『コメントに答えて』と頼んでください"
                "（Chrome・Edge は最初の保存で出る案内の「OK」から、ダウンロードの中の専用フォルダを選ぶ。Firefox・Safari は『書き出し』）」と一言添える"
                + (f"（{nxt_round[:-1]}）" if course else ""))
    return (f"渡す前に、ライブのサーバーを切り離して起動：`python {SKILL}/scripts/live_server.py {w} --detach`（番地 http://localhost:… が出る）。"
            "渡すときは番地と原稿のページのファイルの場所を並べ、「アドレス（URL）を開いてコメントを書いたら『コメントに答えて』と言ってください（新しい会話でも、この会話でも。"
            "ページを開いたまま答えが出ます）。ファイルで開いたページは読むだけです。" + nxt_round + "」と一言添える。"
            "サーバーが立たない（✘・サンドボックスで止められた）ときは `--no-live` でファイルで書ける形にして、ファイルの場所を渡す（answer-deck.md「ライブにできないとき」）")


def live_start_text(w: str) -> str:
    """コメントへの答えをライブで始める手順（references/answer-deck.md「ライブ」）"""
    return (f"ライブで答える：`python {SKILL}/scripts/live_server.py {w} --detach`（動いていれば「すでに動いています」）→ "
            f"回答の担当1人を起動（`brief.py 回答の担当 {w}` の1行の下に「ライブ：自分で待って答える。待つ：30分」。終わりの知らせが来ない道具は「待つ：2時間」）。担当が `live_wait.py` で自分で待ち、来たコメントに答え続ける。"
            "担当が戻ったら、知らせが来る道具は `live_wait.py` を【知らせを待つ】で待ち、来たら同じ担当に【続けて頼む】（references/answer-deck.md「担当が待って答える」）。"
            "メインは待たない（起動したら「ページにコメントすると、そのまま右に答えが出ます」と一言で終える）。"
            "サーバーが立たない・ユーザーが「ライブじゃなくて」と言ったときは `live_server.py <W> --no-live`（ファイルで書ける形。回答の担当が comments_read.py で窓口のコメントを正本へ重ねて読む）")


def inline_answer_steps(work: Path):
    """既定の答え方：コメントへの答えを原稿のページの右のサイドバーに入れる（references/answer-deck.md）。回答の担当1人 → 渡す。"""
    import answers_add
    out = []

    def add(ok, step, msg=""):
        out.append((ok, step, msg))
        return ok

    w = _shown(work)
    live = answer_mode(work) == "live"
    import livelib
    store = livelib.qa_work(work)   # コメントの置き場（コメント/<ページの名前>/。前の置き場の中身は写す）
    start = (f"回答の担当1人を起動（`brief.py 回答の担当 {w}`）。コメントを読む（comments_read.py）→ 答えの下書き（answers_add.json。"
             "目安2〜5文・要るときだけ図1枚）→ answers_add.py で原稿のページのサイドバーに入れる → つまずき一覧")
    if live:
        start = live_start_text(w)
    try:
        data = answers_add.load_comments(store)
        answers = answers_add.load_answers(store)
    except livelib.Unreadable as e:   # 空とみなすと「まだ読んでいない・まだ答えていない」に見え、答え直して前の答えを消しうる
        add(False, "読めないファイル", str(e))
        return out, ("止めてユーザーに伝える：コメントか答えのファイルが、あるのに読めない（壊れた・同期の途中）。"
                     "同期の途中なら終わってから、壊れていれば前の版（同期の履歴・衝突でできた写し）に戻してから next_step をもう一度。"
                     "作り直したり空から答え直したりしない（前の答えが消える）")
    if not add(bool(data), f"コメントを読む（{_shown(store)}/comments/comments.json）", "" if data else "まだ読んでいない"):
        return out, start
    comments = data.get("comments", [])
    left = answers_add.todo_labels(comments, answers)   # 追加のコメント（#3-1）も数える
    add(not left, "答え（answers.json）", "" if not left else f"まだ {len(left)} 件：" + "・".join(left[:12]))
    html = answers_add.html_of(store, data)
    missing = set(answers) - (answers_add.page_ids(html) if html else set())
    add(bool(html) and not missing, "原稿のページに入れた（サイドバー）",
        "原稿のページが見つからない" if not html else f"ページに無い答え {len(missing)} 件" if missing else "")
    try:
        import budget
        launched = {r.get("role") for r in budget.load(work)}
    except Exception:
        launched = set()
    if left:
        if "回答の担当" in launched and (store / answers_add.DRAFT).exists() and (store / answers_add.DRAFT).read_text(encoding="utf-8").strip() not in ("", "{}"):
            return out, f"回答の担当が書き終えるのを待つ。担当がもう戻っていて残っているなら、回答の担当に【続けて頼む】（`answers_add.py {w}` の ✘ を直して取りこむ）"
        return out, start if "回答の担当" not in launched else (
            f"まだ答えていないコメントが残っている（{'・'.join(left[:12])}）。回答の担当に【続けて頼む】（戻っていれば新しく起動：`brief.py 回答の担当 {w}`）"
            + (f"。ライブなら、`live_wait.py {w}` の出力を添えて" if live else ""))
    if not html or missing:
        return out, f"python {SKILL}/scripts/answers_add.py {w}（答えを原稿のページに入れ直す。ページが見つからなければ --html で指定）"
    if live:
        return out, ("ユーザーに伝える（ライブ）：答えはライブのページにもう出ている（ファイルのページは開き直すと出る）。答えた内容を1件1行、資料外で答えた所・元の原稿の誤りを伝える。"
                     f"続けて `python {SKILL}/scripts/live_wait.py {w}` で次を待つ（【知らせを待つ】か `--timeout 480` のくり返し）。"
                     f"待ちを終えるときは `live_wait.py {w} --off`（サーバーは動かしたままでよい。止めるなら `live_server.py {w} --stop`）。"
                     "もっと詳しく聞きたいコメントは「スライドで答えて」と言えば回答デッキにできる")
    return out, ("ユーザーに渡す：原稿のページを開き直すと、右のサイドバーにコメントと答えが1組で出る（本文の印は緑＝答えあり・青＝未読）。"
                 "何件答えたか・資料外で答えた所・元の原稿の誤りがあればそれを1〜2行で伝える。"
                 "もっと詳しく聞きたいコメントは「スライドで答えて」と言えば回答デッキにできる")


def steps_for(work: Path):
    """[(済んだか, 手順, 説明)] と 次の手順の文。"""
    work = Path(work)
    if work.name == "質問回答" and not (work / "answers.md").exists():
        import livelib
        if deck_answers_chosen(work) and not (livelib.qa_work(work) / "answers.json").exists():
            return [(False, "回答の方針（answers.md）", "オプション「コメントへの答え：スライドの回答デッキ」")], (
                "スライドの回答デッキ（references/answer-deck.md「オプション：スライドの回答デッキ」）：comments_read.py でコメントを読み、"
                "answers.md（回答の方針）を書いてから next_step をもう一度")
        return inline_answer_steps(work)
    kind = "answers" if (work / "answers.md").exists() else "memo" if (work / "memo.md").exists() else "outline"
    if kind != "answers":
        if kind == "outline" and re.search(r"_\d{2}$", work.name):
            kind = "memo"   # 講座の回（設計メモはまだ）
        return standard_steps(work, kind)
    # ここから下は質問回答のデッキ（references/answer-deck.md）：制作役（と図の担当）→ 仕上げ役 → 完成後のレビュー → 仕上げの直し
    out = []

    def add(ok, step, msg=""):
        out.append((ok, step, msg))
        return ok

    nxt = None
    add((work / "answers.md").exists(), "答えの下書き（answers.md）")
    # 2. 図
    figs = work / "figs.py"
    pngs = list((work / "figs").glob("*.png")) if (work / "figs").is_dir() else []
    import brief
    import figdraft
    fsrc = figdraft.fig_files(work)   # figs.py と、図の担当が2人のときの figs_1.py・figs_2.py
    need = figdraft.needs_figs(work)   # 図が s.flow・表など PowerPoint の部品だけなら、figs.py が無い・空でも図は済み（check_done と同じ判定）
    fig_ok = not need or (figs.exists() and pngs and max(p.stat().st_mtime for p in pngs) >= max(f.stat().st_mtime for f in fsrc) - 1)
    nums = brief.card_numbers(work)
    nc = len(nums)
    try:   # もう起動していれば、起動し直させずに待たせる（図の担当がまだ描いている間など）
        import budget
        launched = {r.get("role") for r in budget.load(work)}
    except Exception:
        launched = set()
    unwritten = (not nums and not (work / "build.py").exists()) or any(not (work / "parts" / f"{n:02d}.py").exists() for n in nums)
    fig_msg = ("描く図なし（図は PowerPoint の部品だけ。figs.py は要らない）" if not need else "" if fig_ok else
               "figs.py が無い" if not figs.exists() else "figs.py を直したあと描き直していない")
    if (add(bool(fig_ok), "図（figs.py → figs/）", fig_msg) is False or (not need and unwritten and "制作役" not in launched)) and not nxt:
        nf = len(figdraft.drawn(figdraft.plan_cells(work)[1])) if nc >= brief.SPLIT_AT else 0
        who = (f"カードが {nc} 枚なので、制作役2人を同時に起動（`brief.py 制作役 <work> --part 1/2` は前半、`--part 2/2` は後半。"
               "描く図は無い（PowerPoint の部品だけ）ので図の担当は起動しない。merge は仕上げ役が最初にする）"
               if not need and nc >= brief.SPLIT_AT else
               "制作役1人（`brief.py 制作役 <work>`）がカードを1枚ずつ読んで parts/NN.py・parts/NN.md、scaffold.py <work> --merge で戻す（描く図は無い）"
               if not need else
               f"カードが {nc} 枚・自分で描く図が {nf} 枚なので、制作役2人と図の担当2人の4人を同時に起動（`brief.py 制作役 <work> --part 1/2` は前半、"
               "`--part 2/2` は後半、`brief.py 図の担当 <work> --part 1/2`・`--part 2/2` は図を半分ずつ figs_1.py・figs_2.py に。merge は仕上げ役が最初にする）"
               if nf >= figdraft.FIG_SPLIT_AT else
               f"カードが {nc} 枚なので、制作役2人と図の担当1人の3人を同時に起動（`brief.py 制作役 <work> --part 1/2` は前半、`--part 2/2` は後半、"
               "`brief.py 図の担当 <work>` は図。merge は仕上げ役が最初にする）" if nc >= brief.SPLIT_AT else
               "制作役1人（`brief.py 制作役 <work>`）が figs.py で図、カードを1枚ずつ読んで parts/NN.py・parts/NN.md、scaffold.py <work> --merge で戻す")
        nxt = ("手順3〜5（SKILL.md「手順と担当」）：" + ("" if nc else "python <skill>/scripts/scaffold.py <work> で骨組みとカード（cards/）を作り、") + who +
               "。そのあと仕上げ役1人が python <skill>/scripts/make_deck.py <work> で組んで検査して直し、原稿HTMLまで")
        if need and nc and launched & {"制作役", "図の担当"} and not (launched & {"仕上げ役"}):
            nxt = ("手順3〜4：制作役・図の担当が書き終えるのを待つ（図：" + ("figs.py がまだ" if not figs.exists() else "描き直しがまだ")
                   + "）。担当がもう戻っていて残っているなら、図の担当を新しく起動する")
    # 3. ビルド
    build = work / "build.py"
    notes = work / "notes.md"
    pptx = find_pptx(work) if build.exists() else None
    add(build.exists(), "build.py")
    add(notes.exists(), "原稿（notes.md）")
    if pptx is None:
        add(False, "スライド（*_スライド.pptx）", "まだ組んでいない")
        if not nxt:
            import brief
            nums = brief.card_numbers(work)
            left = [n for n in nums if not (work / "parts" / f"{n:02d}.py").exists()]
            if nums and not left:   # 制作役（と図の担当）が書き終えた：組むのは仕上げ役（merge から）
                nxt = "手順5：仕上げ役を起動（`brief.py 仕上げ役 <work>`。scaffold.py --merge → make_deck.py → 原稿HTML）"
            elif nums:
                nxt = (f"手順3〜4：制作役（と図の担当）が書き終えるのを待つ（parts がまだの枚：{'・'.join(map(str, left[:10]))}{'…' if len(left) > 10 else ''}）。"
                       "担当がもう戻っていて残っているなら、その枚だけを新しい制作役に頼む")
            else:
                nxt = ("手順4：python <skill>/scripts/scaffold.py <work> で骨組みとカード（cards/）を作り、カードを読んで parts/NN.py・parts/NN.md を書き、"
                       "scaffold.py <work> --merge で戻して、python <skill>/scripts/make_deck.py <work> で組んで検査する（`guide.py steps 4`）")
        return out, nxt
    add(_newer(pptx, build) and (not notes.exists() or _newer(pptx, notes)), "スライド", f"{pptx.name}" + ("" if _newer(pptx, build) else "（build.py より古い。組み直す）"))
    # 4. 描画の検査
    shapes = work / "render" / "shapes.json"
    rend = _newer(shapes, pptx)
    if add(rend, "描画（render/shapes.json）", "" if rend else "今の pptx をまだ描いていない") is False and not nxt:
        nxt = f"手順5（仕上げ役）：python {SKILL}/scripts/make_deck.py {work.as_posix()} を走らせ、出た所をまとめて直す"
    # 5. 完成後のレビュー
    review = work / "review.md"
    if add(review.exists(), "完成後のレビュー（review.md）") is False and not nxt:
        nxt = "手順5b：一覧の画像（render/grid-*.jpg）を空の会話の【別のエージェント】に、final-review.md の「指摘の型」とあわせてレビューさせ、review.md に判定・指摘と採否・直した点を書く（references/final-review.md）"
    if not nxt and needs_final_fix(review, pptx):   # 判定が「直してから渡す」なら、渡す前の確認より先に直す（SKILL.md 9）
        nxt = (f"手順9：仕上げの直しの担当を新しく起動（`brief.py 仕上げの直しの担当 {work.as_posix()}`）。review.md の採否を決めて直し、"
               "make_deck と notes_html をやり直す。そのあと手順7（check_done.py）")
    # 6. 原稿のページ
    import language
    html = language.sibling(pptx, "slides", "script")
    if add(_newer(html, pptx), "原稿のページ（*_原稿.html）", "" if _newer(html, pptx) else ("無い" if not html.exists() else "pptx より古い")) is False and not nxt:
        nxt = f"手順6：python {SKILL}/scripts/notes_html.py で原稿のページを作る（`guide.py steps 6`）"
    # 7. 渡す前の確認
    if not nxt:
        nxt = f"手順7：python {SKILL}/scripts/check_done.py \"{pptx.as_posix()}\" を走らせる。「渡してよい」が出たらユーザーに渡す（✘ があれば直す）"
    return out, nxt


def eta_suffix(work: Path, nxt: str, record: bool = False) -> str:
    """「次：」の文に足す終わりの目安（担当を起動する・設計に戻すときだけ。eta.py）。目安が出せなくても次の手は出す。
    record：前の担当が今終わった所で出す行（その担当の最後の検査・メインの --short）。担当の終わりの印を付ける"""
    try:
        import eta
        return eta.suffix(Path(work), nxt, record=record)
    except Exception:
        return ""


def next_line(work: Path, record: bool = False) -> str:
    """「次：」の行（終わりの目安つき）。担当の検査（check_memo・check_outline）と next_step --short が出す1か所"""
    nxt = steps_for(work)[1]
    return f"次：{nxt}{eta_suffix(work, nxt, record)}"


def course_next(course: Path):
    """講座フォルダ：作った回と、次に作る回の作業フォルダ。"""
    made = sorted({p.name[:2] + "_" for p in [*course.glob("[0-9][0-9]_*_スライド.pptx"), *course.glob("[0-9][0-9]_*_slides.pptx")]})   # 回の番号ごとに1つ（題名を変える前の古い版を数えない）
    readme = course / "00_README.md"
    root = course.parent / "_work"
    works = sorted(root.glob(f"{course.name}_[0-9][0-9]")) if root.is_dir() else []
    lines = [f"講座フォルダ：{course.name}（作った回 {len(made)}：{'・'.join(m[:2] for m in made) or 'なし'}）"]
    if not readme.exists():
        return lines, "references/course.md 手順1〜3：ヒアリング → 00_README.md（全体の地図）を作る"
    unfinished = [w for w in works if not any(m.startswith(w.name[-2:] + "_") for m in made)]
    if unfinished:
        w = unfinished[0]
        nxt = steps_for(root / w.name)[1]
        return lines, f"{w.name} の途中：{nxt}{eta_suffix(root / w.name, nxt)}"   # その回の次の1手まで（メインが next_step をもう1回呼ばずに済む）
    n = max(int(m[:2]) for m in made) + 1 if made else 1
    w = f"_work/{course.name}_{n:02d}"
    first = f"設計の担当を起動（`brief.py 設計の担当 {w}`）。数字・筋・事実の確かめまで1人で {w}/memo.md を書く"
    t = readme.read_text(encoding="utf-8")
    if made:
        # 聞き手の分野と目的は最初の回だけ聞いて README に残す。その行が無い講座（前の版で作った講座）は、次の回の前に1回だけ聞く
        ask = "" if re.search(r"^-\s*聞き手の分野と目的\s*[:：]\s*[^<\s]", t, re.M) else (
            "。その前に、README に「聞き手の分野と目的」が無いので、ユーザーにチャットの文で1回聞き（問いと例は `next_step.py --start 講座` の1）、"
            "答えを設計の担当の依頼の下に「ユーザーの答え：…」で渡す（設計の担当が README に書き足す）")
        nxt = f"第{n}回：{first}。設計の前に、前の回のコメント・答え（00_README.md のつまずき一覧）を読む{ask}"
        return lines, nxt + eta_suffix(course.parent / w, nxt)
    m = re.search(r"全\s*(\d+)\s*回", t)
    total = int(m.group(1)) if m else len(re.findall(r"^\|\s*\d+\s*\|", t, re.M))
    if total == 1:   # 全1回の講座：地図は見せずに進む（1回分の題とゴールは、ヒアリングの答えでもう決まっている）
        nxt = f"第1回：{first}（全1回の講座なので、地図はユーザーに見せずに進む）"
    else:
        nxt = f"第1回：ユーザーが 00_README.md の地図に OK を出したら、{first}"
    return lines, nxt + eta_suffix(course.parent / w, nxt)


def overview(top: Path):
    """スライドを作るフォルダの一番上：作業フォルダと講座フォルダの一覧と、それぞれの次。"""
    out = []
    root = top / "_work"
    for course in sorted(p for p in top.iterdir() if p.is_dir() and (p / "00_README.md").exists()):
        _, nxt = course_next(course)
        out.append(f"・講座 {course.name}：{nxt}")
    if root.is_dir():
        for w in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
            if not any((w / f).exists() for f in ("outline.md", "memo.md", "build.py")):
                continue
            _, nxt = steps_for(w)
            out.append(f"・{w.name}：{nxt}")
    return out


def tool_lines() -> list:
    """references/agents.md「道具」の表を、道具ごとの1行にする（メインが表を丸ごと読まずに、自分の道具の行だけ見る）。"""
    import guide
    t = guide.section("agents", "道具") or ""
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in t.splitlines() if ln.startswith("|")]
    if len(rows) < 3:
        return []
    head, body = rows[0], [r for r in rows[2:] if len(r) == len(rows[0])]
    return [f"- {tool}：" + "／".join(f"{r[0]}＝{r[j]}" for r in body) for j, tool in enumerate(head[2:], start=2)]


# 最初にチャットの文で聞く問い（ボタンにしない）。説明の着地点（「分かった」とされる水準）は、聞き手の専門の分野と、学ぶ（聞く）状況・目的で決まる。
# 同じ分野の聞き手に同じ分野の話なら AI は相場を知っているが、分野がずれる・仕事の文脈がある・一般の聞き手で目的が決めるときは、聞かないと分からない
# （前は専門を任意で勧めるだけで、目的はどこでも聞かず、着地点の「おまかせ」を設計の担当が推測で埋めていた）。答えは設定の「聞き手の分野と目的」
START_CHAT = ("聞き手（{who}）が専門にしている分野（ざっくりでよい）と、どういう状況で何のために{verb}のかを、1つのメッセージで聞く。"
              "「一言でもよいが、背景（どんな仕事・研究か、何に使うか、どこでつまずいてきたか）を詳しく書くほど、説明の深さと言い換えをその人に合わせられる」と一言添え、答えの例を2つ添えて返しやすくする：例「機械工学。工場で設備の保守をしていて、新しく入るセンサーの仕組みを、後輩に説明できるようになりたい」"
              "／例「専門は特になし（高校の理科まで）。趣味の家庭菜園で、肥料がどう効くのかを知りたい」（日本語でなければ、問いも例もその言語に訳す）。"
              "依頼文で分かる所は聞かない（分野も状況・目的も分かれば、1を飛ばして2へ）。答えはユーザーの言葉のまま、設定の「聞き手の分野と目的」に。")
# 聞き直し（2026-12-18）：重い作業の前に、答えで中身が変わるのに分からない所を一言確かめる。推測で埋めない（資料の中の学習者の説明からも推さない）
START_FOLLOW = ("2の答えが来たら、依頼・1と2の答え・（あれば）資料の目次を見て、答えで{what}の中身が変わるのに分からない所があれば、"
                "チャットの文で1回だけ、3問まで聞き直す（例：AI の知らない言葉・目的のあいまいな所（自分で使うのか、人に説明するのか）・テーマのどこまでを既に学んだか）。"
                "問いごとに、答えで何が変わるかを一言添える（例「例をどの工程から取るかが変わります」）。"
                "分からない所が無ければ聞かずに進む（聞くこと自体は決まりにしない）。資料の中の学習者の説明などから推して埋めない（気になれば、この問いで確かめる）。"
                "答えはユーザーの言葉のまま「聞き手の分野と目的」の答えに足す。依頼に「質問はせず」「既定で」とあれば聞かない。{when}")
START_CHAT_KIND = {
    "講座": ("学ぶ本人", "学ぶ", "講座は最初の回だけ聞く（地図の担当が README の「聞き手の分野と目的」に書き、次の回からは聞かない）。テーマが依頼文に無ければ、同じ文で先に聞く"),
    "発表": ("発表を聞く人", "聞く", "発表は新しい発表ごとに聞く"),
}
START_ASK = {
    "講座": ("① 詳しさ（必須）：初学者／多少知っている／かなり知っている（ボタンに段の像を一言：高校までと日常の知識／分野の入門の授業まで／その分野が専門）（問いに「学習者が自分でない（後輩・受講者など）ときは、その他にどんな人かを書く」と添える）"
            "　② 回数：3回／5回／おまかせ　③ 資料：テーマだけ／手元の PDF を土台に／あとで決める。"
            "受講者が本人だけでない・手元の資料を橋渡しに使うときだけ `guide.py course 1`"),
    "発表": ("① 詳しさ（必須）：初学者／多少知っている／かなり知っている（ボタンに段の像を一言：高校までと日常の知識／分野の入門の授業まで／その分野が専門）　② 発表時間：15分／30分／決まっていない　③ 構成案：見せる（おすすめ）／任せる。"
            "資料は、フォルダの一番上を `materials.py --scan <フォルダ>` で見て、同じ質問の中で使うかを確かめる。細部は `guide.py steps 0`"),
}
START_NEXT = {
    "講座": ("答えがそろったら（聞かない回はすぐ）、地図の担当を【別のエージェント】で起動：依頼は「`python <skill>/scripts/brief.py 地図の担当 <講座名>` を走らせ、出た依頼のとおりに進める」の1行と、"
            "その下の「ユーザーの答え：…」（テーマ・聞き手の分野と目的（1の答えのまま）・詳しさ・回数・資料・ゴール。講座名は講座フォルダの名前になる）。"),
    "発表": ("答えがそろったら（聞かない回はすぐ）、設計の担当を【別のエージェント】で起動：依頼は「`python <skill>/scripts/brief.py 設計の担当 _work/<資料名>` を走らせ、出た依頼のとおりに進める」の1行と、"
            "その下の「ユーザーの答え：…」（聞き手の分野と目的（1の答えのまま）・詳しさ（段か聞き手の説明）・発表時間・構成案・資料の場所）。"),
}


def start_text(kind: str, sets: dict) -> str:
    """メインが最初に1回だけ走らせる：道具の読み替え・環境・最初に聞くこと（チャットの問い → ボタンの【質問】）・設定の一覧・次の1手（guide.py agents・course 1・slide_profile を別に呼ばない）。"""
    import io
    from contextlib import redirect_stdout
    import slide_profile
    kind = "講座" if "講" in kind else "発表"
    out = [f"## 始める（{kind}。この出力で足りる。guide.py agents・course 1・steps 0・slide_profile を別に走らせない）", "",
           "道具の読み替え（【】の言葉を、使っている道具の行で読む。表に無い道具・細部は `guide.py agents 道具`）："]
    out += tool_lines()
    try:
        import check_env
        buf = io.StringIO()
        with redirect_stdout(buf):
            check_env.main()
        bad = [ln for ln in buf.getvalue().splitlines() if ln[:1] in ("✘", "△")]
        out += ["", "環境：" + ("そろっている" if not bad else "足りない所がある（`check_env.py` の表を見せ、`guide.py steps 0` のとおりに）")] + bad
    except Exception:
        pass
    who, verb, when = START_CHAT_KIND[kind]
    out += ["", "最初に聞く（1→2の順。依頼に「質問はせず」「既定で」とあれば、どちらも聞かずに既定で進める。言語は聞かない：依頼文の言語）：",
            "1. チャットの文で（ボタンにしない）：" + START_CHAT.format(who=who, verb=verb) + when + "。聞いたら応答を終えて答えを待つ",
            "2. 1の答えが来たら、同じ応答でボタンの【質問】（1回・3問・各3択。依頼文で分かる問いは省く。"
            "①詳しさは、1の答えから推し量って省かない：省くのは、依頼文に詳しさ（段か、聞き手がどこまで習ったか）がはっきり書いてあるときだけ）：",
            START_ASK[kind],
            "3. " + START_FOLLOW.format(what="講座" if kind == "講座" else "発表", when="講座は最初の回だけ" if kind == "講座" else "発表は新しい発表ごと"), "",
            "設定の一覧（ユーザーへの文に、そのまま貼る。答えで値が変わったら `slide_profile.py --table"
            + (" --kind 講座" if kind == "講座" else "") + " --set 項目=値` で出し直す）：",
            slide_profile.language_line(None, sets), "",
            slide_profile.options_table(None, sets, "講座" if kind == "講座" else "ゼミ"), "",
            "次：" + START_NEXT[kind] + "起動と同じ応答の文に設定の一覧を貼り「この設定で進めます。変えたい所があれば言ってください」と添え、"
            "様子を見ずに担当を待つ（知らせが届く道具は応答を一言で終えて知らせを、届かない道具は同じ応答で長めの待ちを1回。sleep・ls・next_step で様子を見ない）。担当の返答の最後の「次：」の行のとおりに、次の担当を起動する"]
    try:   # 終わりの目安（同じ _work/ の直近の記録があるときだけ。eta.py）
        import eta
        e = eta.start_suffix(Path.cwd(), kind)
        if e:
            out.append(e)
    except Exception:
        pass
    return "\n".join(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--start":
        kind = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else "講座"
        sets = dict(argv[i + 1].split("=", 1) for i, a in enumerate(argv) if a == "--set" and i + 1 < len(argv) and "=" in argv[i + 1])
        print(start_text(kind, sets))
        return 0
    p = Path(argv[0]) if argv else Path.cwd()
    if not p.exists() and p.name == "質問回答" and p.parent.exists():   # コメントへの答えの作業フォルダは、回答の担当が作る
        if answer_mode(p) == "live":
            print(f"次：{live_start_text(_shown(p))}")
        else:
            print(f"次：回答の担当1人を起動（`brief.py 回答の担当 {_shown(p)}`）。コメントを読み、答えを原稿のページのサイドバーに入れる")
        return 0
    if not p.exists():
        print(f"{p} が無い")
        return 1
    if (p / "00_README.md").exists() and not any((p / f).exists() for f in ("outline.md", "memo.md")):
        lines, nxt = course_next(p)
        print("\n".join(lines))
        print(f"\n次：{nxt}")
        return 0
    short = "--short" in argv
    if any((p / f).exists() for f in ("outline.md", "memo.md", "answers.md", "build.py")) or p.parent.name == "_work" or p.name == "質問回答":
        if short:   # メイン用：止める理由と次の1手だけ（メインは担当が戻るたびに走らせるので、会話を太らせない）
            try:
                import budget
                solo = budget.solo_problem(p.resolve())
                t = budget.token_line(p.resolve())
                web = budget.main_web_problem(p.resolve())
            except Exception:
                solo, t, web = None, None, None
            for line in [solo, web, (t if t and t.startswith("△") else None)]:
                if line:
                    print(line)
            print(next_line(p, record=True))
            return 0
        steps, nxt = steps_for(p)
        print(f"作業フォルダ：{p.name}")
        try:
            import budget
            solo = budget.solo_problem(p.resolve())
            web = budget.main_web_problem(p.resolve())
        except Exception:
            solo, web = None, None
        for line in (solo, web):
            if line:
                print(line)
        for ok, step, msg in steps:
            print(f"  {'✔' if ok else '・'} {step}{'：' + msg if msg else ''}")
        u = usage_line(p.resolve())
        if u:
            print(u)
        try:
            import budget
            print("・ " + budget.summary(p.resolve()))
            t = budget.token_line(p.resolve())
            if t:
                hint = ("budget.py <work> --allow-role <会話のID>（止めた文に出ている ID。全員なら --allow-role all）" if "担当ごとの上限を超えた" in t
                        else "budget.py <work> --allow-tokens")
                print(t + (f"。上限を超えた：続ける前にユーザーに【質問】で聞く。続けるなら {hint}" if t.startswith("△") else ""))
        except Exception:
            pass
        try:
            import eta
            e = eta.status_line(p.resolve())   # 担当が動いている途中の目安（「まだかな」に答えるとき）
            if e:
                print(e)
        except Exception:
            pass
        print(f"\n次：{nxt}{eta_suffix(p, nxt)}")
        return 0
    items = overview(p)
    print("\n".join(items) if items else "作業フォルダも講座フォルダもまだ無い。\n\n次：手順0（聞き手と設定の一覧）から。SKILL.md の「まず決める：発表か講座か」")
    return 0


if __name__ == "__main__":
    sys.exit(main())
