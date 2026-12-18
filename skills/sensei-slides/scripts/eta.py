"""終わりの目安：担当ごとの時間の比と、この作業フォルダで終わった担当の実際の時間から、
「この担当の終わり HH:MM ごろ・渡せる HH:MM ごろ」を出す（時刻は PC の時計）。幅のある見積もりで、外れても止めない・検査にしない。

    python <skill>/scripts/eta.py <work>     # 今の目安と、使った記録（終わった作業フォルダの直近10個）

出す所：次の担当を起動する「次：」の行の終わり（next_step.next_line。check_memo・check_outline・next_step --short が使う）と、
next_step の一覧（担当が動いている途中の目安）。メインは、起動の一言にその目安をそのまま添えてユーザーに伝える（「次：」の行に書いてある）。

比：担当ごとの時間を、設計の担当を1とした比で持つ。同じ `_work/` の下の、渡し終えた作業フォルダの直近10個の記録から、
出すたびに計算し直す（モデル・流れが変わっても追いつくように、古い記録は使わない）。記録が無い担当だけ、下の DEFAULT_RATIOS。
合わせ方：この作業フォルダで終わった担当の実際の時間 ÷ その比の和 ＝ 設計の担当1つ分の時間。まだ何も終わっていなければ、
直近の記録の設計の担当の時間（中央値）。どちらも無ければ時刻は出さず「設計の担当が終わると目安が出ます」。

記録（budget_log.jsonl。brief.py の起動の行に、このファイルの印の行を足す。印の行には "role" が無いので、回数の数えには入らない）：
  - 起動：brief.py の行（"role"）
  - 終わり：{"eta": "end"}（担当の検査が通って「次：」の行を最初に出したとき。その担当の終わり。担当の起動の間の、ユーザーの確認待ち・中断を数えない。
    最初の1つだけ：あとで続きからメインが next_step を走らせても、その時刻で担当の時間をのばさない）
  - 設計に戻す：{"eta": "start", "stage": "設計の戻り"}（brief.py を通らずに【続けて頼む】ので、ここで印を付ける）
  - 渡した：{"eta": "done"}（渡す前の確認が ✘ 0 のとき。制作の終わり。この作業フォルダが次の見積もりの記録に入る）
  印の無い前の版の記録は、次の起動までを担当の時間とし、制作の終わりは build_log.jsonl の行（組み直しが続いた所まで）で取る。

上半分（「写して使える部分」）は標準ライブラリだけで、ほかのスキルにもそのまま写して使える（段の名前と既定の比は呼ぶ側が渡す）。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ===== 写して使える部分（標準ライブラリだけ。段の名前・既定の比は呼ぶ側が渡す） =====

RECENT = 10   # 比と1つ分の時間に使う記録：終わった作業の直近この数だけ（古い記録は、モデル・流れが変わると合わない）


def read_rows(path) -> list:
    """JSON Lines を読む（壊れた行は飛ばす）。"""
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def append_row(path, row: dict, ts: float | None = None):
    ts = time.time() if ts is None else ts
    row = {"t": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)), "ts": ts, **row}
    with Path(path).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    k = len(xs) // 2
    return xs[k] if len(xs) % 2 else (xs[k - 1] + xs[k]) / 2


def durations(events, done_at=None):
    """events：[(ts, 種類, 段)]（種類は "start"・"end"・"done"、段は start のときだけ）。
    → ({段: 分}（終わった段。同じ段が2回あれば足す）, (動いている段, 始めの ts) か None)。
    段の終わり：次の start までの最後の end。無ければ次の start（印の無い記録）。最後の段は、そのあとの最初の done か最後の end。
    done_at：最後の段の終わりを外から渡す（印の無い記録の制作の終わりなど）。"""
    ev = sorted(events, key=lambda e: e[0])
    starts = [i for i, e in enumerate(ev) if e[1] == "start"]
    done, running = {}, None
    for n, i in enumerate(starts):
        t0, _, stage = ev[i]
        nxt = starts[n + 1] if n + 1 < len(starts) else None
        between = ev[i + 1:nxt] if nxt is not None else ev[i + 1:]
        fin = next((e[0] for e in between if e[1] == "done"), None)
        ends = [e[0] for e in between if e[1] in ("end", "done")]
        if fin is None and ends:
            fin = ends[-1]
        if fin is None and nxt is None and done_at and done_at > t0:
            fin = done_at
        if fin is None and nxt is not None:
            fin = ev[nxt][0]
        if fin is None:
            running = (stage, t0)
            continue
        done[stage] = done.get(stage, 0.0) + max(0.0, fin - t0) / 60
    return done, running


def ratios(history, base: str, defaults: dict) -> dict:
    """history：終わった作業の [{段: 分}]（古い順）。直近 RECENT 個で、段ごとに base を1とした比の中央値。記録の無い段は defaults。"""
    recent = history[-RECENT:]
    out = dict(defaults)
    for stage in set(defaults) | {s for h in recent for s in h}:
        if stage == base:
            continue
        rs = [h[stage] / h[base] for h in recent if h.get(stage) and h.get(base)]
        if rs:
            out[stage] = median(rs)
    out[base] = 1.0
    return out


def unit(done: dict, rat: dict, history, base: str):
    """設計の段1つ分の時間（分）：終わった段の実際の時間で合わせる。何も終わっていなければ直近の記録の base の中央値。無ければ None。"""
    have = [(m, rat[s]) for s, m in done.items() if s in rat and m > 0]
    if have and sum(r for _, r in have) > 0:
        return sum(m for m, _ in have) / sum(r for _, r in have)
    return median([h[base] for h in history[-RECENT:] if h.get(base)])


def forecast(now: float, running, todo, rat: dict, u: float) -> list:
    """running：(段, 始めの ts) か None、todo：まだ始めていない段（順に）。→ [(段, 終わりの ts)]。"""
    out, t = [], now
    if running:
        stage, t0 = running
        t = max(now, t0 + rat.get(stage, 1.0) * u * 60)
        out.append((stage, t))
    for s in todo:
        t += rat.get(s, 1.0) * u * 60
        out.append((s, t))
    return out


def clock(ts: float, now: float | None = None) -> str:
    """5分単位に丸めた時刻（PC の時計）。日が違えば日付も。"""
    ts = round(ts / 300) * 300
    lt, ln = time.localtime(ts), time.localtime(time.time() if now is None else now)
    hm = f"{lt.tm_hour}:{lt.tm_min:02d}"
    return hm if lt[:3] == ln[:3] else f"{lt.tm_mon}/{lt.tm_mday} {hm}"


def minutes_text(m: float) -> str:
    return f"約{max(5, int(round(m / 5) * 5))}分"


# ===== ここから sensei-slides の流れ =====

LOG = "budget_log.jsonl"
BASE = "設計"
FLOW = ("設計", "推論距離", "根", "制作")   # 講座の回・発表（地図の担当は作業フォルダの外で動き、そのあとユーザーの確認を待つので数えない）
RETURN = "設計の戻り"   # 推論距離・根の担当が「設計に戻す穴」を書いたとき、設計の担当に続けて頼む分
ROLE_STAGE = {"設計の担当": "設計", "推論距離の担当": "推論距離", "根の担当": "根", "制作の担当": "制作"}
IGNORED_ROLES = {None, "回答の担当"}   # 回答の担当は渡したあと（コメントへの答えは終わりが決まらないので見積もらない）
# 既定の比（設計の担当を1）。同じ _work/ の下に渡し終えた記録が無い段だけに使う。記録があれば、そちらで出すたびに計算し直す
DEFAULT_RATIOS = {"設計": 1.0, "推論距離": 0.5, "根": 0.3, RETURN: 0.3, "制作": 1.0}
BUILD_GAP = 15 * 60   # 印の無い記録の制作の終わり：make_deck の組み直しがこれより空いたら、そこで渡した（あとは手直し）とみなす。AI が決めた線


def _stage(role):
    import budget   # 前の版の担当の名前（軽量の設計の担当など）は今の名前に（budget.role_name の1か所）
    return ROLE_STAGE.get(budget.role_name(role))


def events(work: Path):
    """budget_log.jsonl → [(ts, 種類, 段)]。今の流れに無い担当（前の版の流れの担当）があれば None。"""
    out = []
    for r in read_rows(Path(work) / LOG):
        ts = r.get("ts")
        if not isinstance(ts, (int, float)):
            continue
        if "eta" in r:
            out.append((ts, "start", r.get("stage")) if r["eta"] == "start" else (ts, r["eta"], None))
            continue
        role = r.get("role")
        if role in IGNORED_ROLES:
            continue
        s = _stage(role)
        if s is None:
            return None
        out.append((ts, "start", s))
    return out


def build_end(work: Path, after: float):
    """印の無い記録の制作の終わり：制作の担当の起動のあとの make_deck の行のうち、組み直しが続いた所の最後。"""
    ts = []
    for r in read_rows(Path(work) / "build_log.jsonl"):
        try:
            t = time.mktime(time.strptime(r.get("t", ""), "%Y-%m-%d %H:%M:%S"))
        except (TypeError, ValueError):
            continue
        if t > after:
            ts.append(t)
    end = None
    for t in sorted(ts):
        if end is not None and t - end > BUILD_GAP:
            break
        end = t
    return end


def folder_record(work: Path):
    """渡し終えた作業フォルダの {段: 分} と、渡した時刻。まだ・流れが違う・記録が無いなら None。"""
    ev = events(work)
    if not ev or not any(e[1] == "start" and e[2] == "制作" for e in ev):
        return None
    t_make = max(e[0] for e in ev if e[1] == "start" and e[2] == "制作")
    fin = next((e[0] for e in sorted(ev) if e[1] == "done" and e[0] > t_make), None) or build_end(work, t_make)
    if fin is None:
        return None
    done, running = durations(ev, done_at=fin)
    if running or not done.get(BASE) or not done.get("制作"):
        return None
    return done, fin


def history(work: Path) -> list:
    """同じ _work/ の下の、ほかの渡し終えた作業フォルダの {段: 分}（渡した時刻の古い順）。"""
    root = Path(work).parent if Path(work).parent.name == "_work" else Path(work)
    rows = []
    if not root.is_dir():
        return rows
    for p in root.glob(f"*/{LOG}"):
        if p.parent.resolve() == Path(work).resolve():
            continue
        try:
            rec = folder_record(p.parent)
        except Exception:
            rec = None
        if rec:
            rows.append(rec)
    return [d for d, _ in sorted(rows, key=lambda x: x[1])]


def todo_stages(ev, first: str | None = None) -> list:
    started = {e[2] for e in ev if e[1] == "start"}
    rest = [s for s in FLOW if s not in started and s != first]
    return ([first] if first else []) + rest


def plan(work: Path, first: str | None = None, now: float | None = None, hist=None):
    """[(段, 終わりの ts)]（first：これから起動する段。None なら動いている段から）。目安を出せなければ None。"""
    now = time.time() if now is None else now
    ev = events(work) or []
    done, running = durations(ev)
    if first and running:   # 起動の行を出すのは、前の担当が終わったとき（終わりの印が無くても、今を終わりとみなす）
        done[running[0]] = done.get(running[0], 0.0) + max(0.0, now - running[1]) / 60
        running = None
    hist = history(work) if hist is None else hist
    rat = ratios(hist, BASE, DEFAULT_RATIOS)
    u = unit(done, rat, hist, BASE)
    if not u:
        return None
    return forecast(now, running, todo_stages(ev, first), rat, u)


def mark(work: Path, kind: str, stage: str | None = None, ts: float | None = None):
    """印の行を足す（作業フォルダが _work/ の直下にあるときだけ）。同じ印が続くなら足さない。"""
    work = Path(work)
    if work.parent.name != "_work" or not work.is_dir():
        return
    rows = read_rows(work / LOG)
    last = rows[-1] if rows else {}
    if kind in ("end", "done") and any(r.get("eta") == kind for r in rows[_last_start(rows):]):
        return   # 最初の印のまま（渡したあとの手直しで確認を回し直した・あとでメインが next_step を走らせた時刻で、担当の時間をのばさない）
    if kind == "start" and last.get("eta") == "start" and last.get("stage") == stage:
        return
    append_row(work / LOG, {"eta": kind, **({"stage": stage} if stage else {})}, ts)


def _last_start(rows) -> int:
    return max((i for i, r in enumerate(rows) if r.get("role") or r.get("eta") == "start"), default=0)


def what_next(nxt: str):
    """「次：」の文 → (段, ユーザーの確認を待つか) か None（担当の起動・設計に戻すときだけ）。"""
    import re
    if nxt.startswith("設計の担当に続けて頼む") and "「設計に戻す穴」の" in nxt:
        return RETURN, False
    m = re.search("(" + "|".join(ROLE_STAGE) + r")(?:1人)?を(?:【別のエージェント】で)?起動", nxt)
    if not m:
        return None
    stage = ROLE_STAGE[m.group(1)]
    return stage, bool(re.search(r"ユーザーに見せる|ユーザーにチャットの文で|OK が出たら|OK を出したら|答えがそろったら", nxt))   # 起動の前にユーザーの答え・確認を待つ行


NAMES = {"設計": "設計の担当", "推論距離": "推論距離の担当", "根": "根の担当", "制作": "制作の担当", RETURN: "設計の担当（戻した穴）"}
TELL = "起動の一言に、この目安をそのまま添えてユーザーに伝える"


def suffix(work: Path, nxt: str, record: bool = False, now: float | None = None) -> str:
    """「次：」の文の終わりに足す目安（担当の起動・設計に戻すときだけ。ほかは ""）。
    record：前の担当が今終わった（その担当の最後の検査・メインの next_step --short）。終わりの印を付けてから見積もる。"""
    w = what_next(nxt)
    if not w:
        return ""
    stage, wait = w
    work = Path(work)
    now = time.time() if now is None else now
    if record:
        mark(work, "end", ts=now)
        if stage == RETURN:
            mark(work, "start", RETURN, ts=now)
    try:
        pl = plan(work, None if stage == RETURN and record else stage, now)
    except Exception:
        return ""
    if not pl:
        return f"（目安：渡し終えた記録がまだ無いので、{NAMES[BASE]}が終わると、終わりの時刻の目安が出ます（記録は作業フォルダに残り、同じ置き場で次に作るときは最初から出ます）。{TELL}）" if stage == BASE else ""
    if wait:   # 起動の前にユーザーの確認を待つ：時刻ではなく、起動からの長さで
        return f"（目安：起動から、渡せるまで{minutes_text((pl[-1][1] - now) / 60)}。{TELL}）"
    return f"（目安：{times_text(pl, now)}。{TELL}）"


def times_text(pl, now: float) -> str:
    """[(段, 終わりの ts)] → 「〇〇の終わり HH:MM ごろ・渡せる HH:MM ごろ」（最後の段なら「〇〇の終わり＝渡せる HH:MM ごろ」）。"""
    (stage, end_s), end_all = pl[0], pl[-1][1]
    if len(pl) == 1:
        return f"{NAMES.get(stage, stage)}の終わり＝渡せる {clock(end_all, now)} ごろ"
    return f"{NAMES.get(stage, stage)}の終わり {clock(end_s, now)} ごろ・渡せる {clock(end_all, now)} ごろ"


def status_line(work: Path, now: float | None = None) -> str | None:
    """担当が動いている途中の目安（next_step の一覧）。動いている担当が無い・出せなければ None。"""
    now = time.time() if now is None else now
    ev = events(Path(work)) or []
    if any(e[1] == "done" for e in ev) or folder_record(Path(work)):   # もう渡した（印の無い前の版の記録は、組み直しの行で見る）
        return None
    if not durations(ev)[1]:
        return None
    pl = plan(Path(work), None, now)
    return f"・ 目安：{times_text(pl, now)}" if pl else None


def start_suffix(work_root: Path, kind: str) -> str:
    """最初（作業フォルダの前）：同じ _work/ の直近の記録から、設計の担当の起動から渡せるまでの長さ。記録が無ければ ""。"""
    hist = history(Path(work_root) / "_work" / "_")
    if not hist:
        return ""
    rat = ratios(hist, BASE, DEFAULT_RATIOS)
    u = unit({}, rat, hist, BASE)
    if not u:
        return ""
    total = sum(rat.get(s, 1.0) for s in FLOW) * u
    head = "地図の担当のあと、" if kind == "講座" else ""
    return f"目安：{head}設計の担当の起動から、渡せるまで{minutes_text(total)}（この PC の直近の記録から）。起動の一言に、この目安をそのまま添えてユーザーに伝える"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    work = Path(argv[0]).resolve()
    hist = history(work)
    rat = ratios(hist, BASE, DEFAULT_RATIOS)
    print(f"記録：渡し終えた作業フォルダ {len(hist)} 個（直近 {min(len(hist), RECENT)} 個を使う）")
    print("比（設計の担当を1）：" + "・".join(f"{NAMES[s]} {rat[s]:.2f}" for s in (*FLOW, RETURN)))
    done, running = durations(events(work) or [])
    if done:
        print("この作業フォルダで終わった担当：" + "・".join(f"{NAMES.get(s, s)} {m:.0f}分" for s, m in done.items()))
    print(status_line(work) or "目安：動いている担当が無い（起動するときは「次：」の行に出る）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
