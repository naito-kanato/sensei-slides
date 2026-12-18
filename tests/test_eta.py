"""eta.py：終わりの目安（「この担当の終わり HH:MM ごろ・渡せる HH:MM ごろ」）。
担当ごとの時間の比を、同じ _work/ の渡し終えた作業フォルダの直近10個から出し、この作業フォルダで終わった担当の実際の時間で合わせる。
記録は偽の budget_log.jsonl（時刻は PC の時計。5分単位に丸める）。"""
import json
import time

import budget
import eta
import next_step

T0 = time.mktime((2026, 12, 18, 10, 0, 0, 0, 0, -1))   # 手元の時計で 10:00
M = 60


def log(work, *rows):
    work.mkdir(parents=True, exist_ok=True)
    with (work / "budget_log.jsonl").open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def launch(ts, role):
    return {"t": "", "ts": ts, "role": role, "part": ""}


def mark(ts, kind, stage=None):
    return {"t": "", "ts": ts, "eta": kind, **({"stage": stage} if stage else {})}


def finished(root, name, start, design=10, distance=5, roots=3, make=10):
    """渡し終えた作業フォルダ（印つき）：各段の分。"""
    t = start
    rows = []
    for role, m in (("設計の担当", design), ("推論距離の担当", distance), ("根の担当", roots)):
        rows += [launch(t, role), mark(t + m * M, "end")]
        t += m * M + 2 * M   # 担当のあいだに2分（メインが次を起動するまで）は数えない
    rows += [launch(t, "制作の担当"), mark(t + make * M, "done")]
    log(root / name, *rows)


LAUNCH_DISTANCE = "推論距離の担当1人を起動（`brief.py 推論距離の担当 _work/x`）。設計の担当とは別の目で推論距離を見て、穴を書く"


def test_scales_the_ratios_to_the_time_this_folder_took(tmp_path):
    """直近の記録の比（推論距離 0.5・根 0.3・制作 1.0）を、この作業フォルダの設計の担当の実際の時間（20分）で合わせる。"""
    root = tmp_path / "_work"
    for i in range(3):
        finished(root, f"前{i}", T0 - (i + 2) * 86400)
    w = root / "今の回"
    log(w, launch(T0 - 20 * M, "設計の担当"))
    s = eta.suffix(w, LAUNCH_DISTANCE, record=True, now=T0)
    # 推論距離 0.5×20 = 10分 → 10:10。渡せる：10 + 根 0.3×20 = 6 + 制作 1.0×20 = 20 → 36分 → 10:36 → 5分単位で 10:35
    assert "推論距離の担当の終わり 10:10 ごろ・渡せる 10:35 ごろ" in s
    assert "起動の一言に、この目安をそのまま添えてユーザーに伝える" in s
    assert any(r.get("eta") == "end" for r in eta.read_rows(w / "budget_log.jsonl"))   # 設計の担当の終わりの印


def test_no_records_no_clock(tmp_path):
    """記録が無い最初の担当は時刻を出さず、いつ出るかだけを言う。"""
    w = tmp_path / "_work" / "初めて"
    w.mkdir(parents=True)
    s = eta.suffix(w, "設計の担当1人を起動（`brief.py 設計の担当 _work/初めて`）", now=T0)
    assert "設計の担当が終わると" in s and "記録がまだ無い" in s and "次に作るときは最初から" in s and "ごろ" not in s   # 理由と、次からは出ることを添える
    assert eta.start_suffix(tmp_path, "発表") == ""   # 最初の案内にも出さない


def test_first_designer_uses_the_median_of_recent_folders(tmp_path):
    root = tmp_path / "_work"
    for i, d in enumerate((8, 10, 30)):
        finished(root, f"前{i}", T0 - (i + 2) * 86400, design=d)
    w = root / "今の回"
    w.mkdir()
    s = eta.suffix(w, "設計の担当1人を起動（`brief.py 設計の担当 _work/今の回`）", now=T0)
    assert "設計の担当の終わり 10:10 ごろ" in s   # 設計の担当の中央値 10分（外れた30分に引っぱられない）
    assert "約" in eta.start_suffix(tmp_path, "発表")


def test_waits_between_roles_are_not_counted(tmp_path):
    """終わりの印から次の起動までの待ち（ユーザーの確認・中断）は、担当の時間に入れない。
    地図の担当は作業フォルダの外で動くので、地図のあとの確認待ちは記録に入らない。"""
    root = tmp_path / "_work"
    w = root / "待った回"
    log(w, launch(T0, "設計の担当"), mark(T0 + 12 * M, "end"), launch(T0 + 300 * M, "推論距離の担当"),
        mark(T0 + 306 * M, "end"), launch(T0 + 310 * M, "根の担当"), mark(T0 + 313 * M, "end"),
        launch(T0 + 900 * M, "制作の担当"), mark(T0 + 912 * M, "done"))
    done, fin = eta.folder_record(w)
    assert round(done["設計"]) == 12 and round(done["推論距離"]) == 6 and round(done["制作"]) == 12


def test_map_confirmation_line_gives_a_length_not_a_clock(tmp_path):
    """地図に OK が出てから起動する行は、確認を待つので時刻ではなく長さで。"""
    root = tmp_path / "_work"
    finished(root, "前", T0 - 86400)
    nxt = "第1回：ユーザーが 00_README.md の地図に OK を出したら、設計の担当を起動（`brief.py 設計の担当 _work/X_01`）"
    s = eta.suffix(root / "X_01", nxt, now=T0)
    assert "起動から、渡せるまで約" in s and "ごろ" not in s
    one = "第1回：設計の担当を起動（`brief.py 設計の担当 _work/X_01`）（全1回の講座なので、地図はユーザーに見せずに進む）"
    assert "ごろ" in eta.suffix(root / "X_01", one, now=T0)   # 地図を見せない全1回の講座は、すぐ起動する


def test_return_to_design_adds_the_returned_part(tmp_path):
    """設計に戻す穴で設計の担当に戻ったら、戻った分を足し直す（戻りの印を付け、渡せる時刻がのびる）。"""
    root = tmp_path / "_work"
    w = root / "戻す回"
    log(w, launch(T0 - 30 * M, "設計の担当"), mark(T0 - 10 * M, "end"), launch(T0 - 8 * M, "推論距離の担当"))
    plain = eta.plan(w, "根", T0, hist=[])
    back = "設計の担当に続けて頼む（【続けて頼む】。新しく起動しない）：memo_review.md の「設計に戻す穴」の 2 件を埋める"
    s = eta.suffix(w, back, record=True, now=T0)
    rows = eta.read_rows(w / "budget_log.jsonl")
    assert rows[-1] == {**rows[-1], "eta": "start", "stage": eta.RETURN}
    assert "設計の担当（戻した穴）の終わり" in s
    with_back = eta.plan(w, None, T0, hist=[])
    assert with_back[-1][1] > plain[-1][1]   # 戻った分だけ、渡せる時刻がのびる
    # 戻りが終わって根の担当を起動するとき、戻りは終わった担当として数える（もう足さない）
    later = T0 + 6 * M
    eta.suffix(w, "根の担当1人を起動（`brief.py 根の担当 _work/戻す回`）", record=True, now=later)
    done, _ = eta.durations(eta.events(w))
    assert eta.RETURN in done


def test_only_the_ten_most_recent_folders_count(tmp_path):
    root = tmp_path / "_work"
    for i in range(2):   # 古い2つ：制作がとても長い
        finished(root, f"古い{i}", T0 - (30 - i) * 86400, make=100)
    for i in range(10):
        finished(root, f"新しい{i}", T0 - (20 - i) * 86400, make=10)
    hist = eta.history(root / "今の回")
    assert len(hist) == 12
    assert eta.ratios(hist, "設計", eta.DEFAULT_RATIOS)["制作"] == 1.0   # 直近10個（制作 10分／設計 10分）だけ


def test_folder_counts_as_soon_as_it_is_handed_over(tmp_path):
    """渡す前の確認が ✘ 0 で付ける「渡した」の印で、その作業フォルダが次の見積もりに入る。2回目の確認では動かない。"""
    root = tmp_path / "_work"
    w = root / "回"
    log(w, launch(T0, "設計の担当"), mark(T0 + 10 * M, "end"), launch(T0 + 11 * M, "制作の担当"))
    assert eta.history(root / "次") == []
    eta.mark(w, "done", ts=T0 + 30 * M)   # 時刻を渡す（今の時計に頼ると、T0 より前に走る CI で落ちる）
    eta.mark(w, "done", ts=T0 + 40 * M)
    assert sum(r.get("eta") == "done" for r in eta.read_rows(w / "budget_log.jsonl")) == 1
    assert len(eta.history(root / "次")) == 1


def test_old_names_and_old_flows(tmp_path):
    """前の版の名前（軽量の設計の担当など）は今の担当として数える。今の流れに無い担当がいる作業フォルダ（前の版の流れ）は数えない。"""
    root = tmp_path / "_work"
    log(root / "名前が古い", launch(T0 - 86400, "軽量の設計の担当"), launch(T0 - 86400 + 12 * M, "推論距離の担当"),
        launch(T0 - 86400 + 18 * M, "軽量の制作の担当"), mark(T0 - 86400 + 30 * M, "done"))
    log(root / "流れが古い", launch(T0 - 86400, "設計の担当"), launch(T0 - 86400 + 5 * M, "裏取りの担当"),
        launch(T0 - 86400 + 9 * M, "制作役"), mark(T0 - 86400 + 30 * M, "done"))
    hist = eta.history(root / "今")
    assert hist == [{"設計": 12.0, "推論距離": 6.0, "制作": 12.0}]


def test_unmarked_records_end_the_making_at_the_last_build_in_a_row(tmp_path):
    """印の無い前の版の記録：制作の終わりは make_deck の組み直しが続いた所まで（そのあとの手直しは入れない）。"""
    w = tmp_path / "_work" / "前の版"
    log(w, launch(T0, "軽量の設計の担当"), launch(T0 + 10 * M, "軽量の制作の担当"))
    fmt = lambda ts: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))   # noqa: E731
    (w / "build_log.jsonl").write_text("\n".join(json.dumps({"t": fmt(T0 + m * M)}) for m in (18, 21, 24, 120)) + "\n",
                                       encoding="utf-8")
    done, _ = eta.folder_record(w)
    assert round(done["制作"]) == 14


def test_marks_do_not_count_as_launches(tmp_path):
    w = tmp_path / "_work" / "回"
    log(w, launch(T0, "設計の担当"))
    eta.mark(w, "end")
    eta.mark(w, "start", eta.RETURN)
    assert budget.count(w, "設計の担当") == 1


def test_only_launch_lines_get_an_estimate(tmp_path):
    w = tmp_path / "_work" / "回"
    log(w, launch(T0 - 10 * M, "設計の担当"))
    for nxt in ("制作の担当が書き終えるのを待つ（終わりの知らせを待つ）",
                "根の担当に続けて頼む（【続けて頼む】。新しく起動しない）：推論距離の根",
                "制作役1人（`brief.py 制作役 <work>`）がカードを1枚ずつ読んで"):
        assert eta.suffix(w, nxt, record=True, now=T0) == ""
    assert not any("eta" in r for r in eta.read_rows(w / "budget_log.jsonl"))   # 起動の行でなければ印も付けない


def test_next_line_carries_the_estimate(tmp_path):
    """次の手の行（担当の検査と next_step --short が出す1か所）の終わりに目安が付く。"""
    w = tmp_path / "_work" / "論文"
    w.mkdir(parents=True)
    line = next_step.next_line(w)
    assert line.startswith("次：設計の担当1人を起動") and "目安" in line
