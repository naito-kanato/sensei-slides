"""run_record：数えるのは、この回の会話だけ（スキルが起動した担当と、それを起動した・brief.py を走らせたメイン）。
作業フォルダを読んだだけの会話は数えず、「数えていない」として表に出す。コメントへの答えの担当は上限の外。"""
import os

import brief
import budget
import run_record
from test_review_record import _claude_dir, _use, _work, _write, iso


def _usage(entry, n, cwd=None):
    entry["cwd"] = str(cwd) if cwd else None
    entry["message"]["usage"] = {"input_tokens": 1, "cache_read_input_tokens": n, "output_tokens": 1}
    entry["message"]["id"] = f"m{n}"
    return entry


def _brief(work, role, n, cwd):
    """メインが担当を起こす1行（Agent の依頼文に brief.py と作業フォルダ）"""
    e = {"type": "assistant", "timestamp": iso(),
         "message": {"model": "model-x", "content": [{"type": "tool_use", "name": "Agent", "input": {
             "prompt": f'`python "S/scripts/brief.py" {role} _work/{work.name}` を走らせ、出た依頼のとおりに進める'}}]}}
    return _usage(e, n, cwd)


def _head(role):
    """担当の会話の頭（brief.py の依頼文）"""
    return {"type": "user", "message": {"content": f"あなたは sensei-slides スキルの「{role}」です（発表）。"}}


def test_other_main_in_same_folder_is_not_counted(tmp_path):
    w = _work(tmp_path)
    d = _claude_dir(w)
    _write(d / "run.jsonl", [_brief(w, "設計の担当", 100, w.parents[1])])                                   # この回のメイン
    _write(d / "run" / "subagents" / "agent-a1.jsonl", [_head("設計の担当"), _usage(_use("Read", w / "outline.md"), 50, w.parents[1])])
    _write(d / "other.jsonl", [_usage(_use("Read", w / "outline.md"), 9999, w.parents[1])])              # あとで読んだだけの別の会話
    rows = run_record.collect(w)
    assert [r["name"] for r in run_record.counted_of(rows) if r["kind"] == "メイン"] == ["run"]
    other = [r for r in rows if r["name"] == "other"]
    assert other and not other[0]["counted"] and "brief.py" in other[0]["why"]
    t = run_record.table(w, rows)
    assert "数えていない会話" in t and "other" in t.split("数えていない会話")[1]


def test_unrelated_agent_is_listed_but_not_counted(tmp_path):
    # 作業フォルダを読んだだけの担当（別の開発の担当が試しに読んだなど）は、この回の量にも上限にも入れない（12-16 の実例：約980万が入った）
    w = _work(tmp_path)
    d = _claude_dir(w)
    _write(d / "run.jsonl", [_brief(w, "設計の担当", 100, w.parents[1])])
    _write(d / "run" / "subagents" / "agent-a1.jsonl", [_head("設計の担当"), _usage(_use("Read", w / "outline.md"), 50, w.parents[1])])
    _write(d / "dev.jsonl", [_usage(_use("Read", w.parents[1] / "README.md"), 7, w.parents[1])])
    _write(d / "dev" / "subagents" / "agent-b1.jsonl", [_usage(_use("Read", w / "outline.md"), 999999, w.parents[1])])
    rows = run_record.collect(w)
    names = {r["name"]: r["counted"] for r in rows}
    assert names == {"run": True, "agent-a1": True, "agent-b1": False}   # dev のメインは作業フォルダに触れていないので出ない
    used = budget.token_usage(w)
    assert round(used["Claude Code"]) == round(100 * 0.1 + 2 + 50 * 0.1 + 2)
    assert "数えていない会話 1" in run_record.short(rows)


def test_main_only_run_is_still_counted(tmp_path):
    # 1人で回すとき：メインが brief.py で依頼文を受け取る（記録が残る）
    w = _work(tmp_path)
    d = _claude_dir(w)
    _write(d / "solo.jsonl", [_brief(w, "設計の担当", 100, w.parents[1])])
    assert [(r["kind"], r["counted"]) for r in run_record.collect(w)] == [("メイン", True)]


def test_main_without_brief_is_not_counted(tmp_path):
    w = _work(tmp_path)
    d = _claude_dir(w)
    _write(d / "look.jsonl", [_usage(_use("Bash", w / "outline.md"), 100, w.parents[1])])
    rows = run_record.collect(w)
    assert [(r["kind"], r["counted"]) for r in rows] == [("メイン", False)]
    assert budget.token_usage(w) == {}


def test_brief_with_absolute_path_counts(tmp_path):
    w = _work(tmp_path)
    d = _claude_dir(w)
    e = _use("Bash", w / "outline.md")
    e["message"]["content"][0]["input"] = {"command": f'python "C:/s/scripts/brief.py" 設計の担当 "{w}"'}
    _write(d / "abs.jsonl", [_usage(e, 100, w.parents[1])])
    assert run_record.collect(w)[0]["counted"]


def test_main_counts_only_from_first_touch_of_work(tmp_path):
    # 長い会話（スキルを直していた会話など）から担当を起動しても、作業フォルダに触れる前の分は数えない
    w = _work(tmp_path)
    d = _claude_dir(w)
    before = _usage(_use("Read", w.parents[1] / "other.md"), 9999, w.parents[1])   # この回より前の、別の作業
    _write(d / "long.jsonl", [before, _brief(w, "設計の担当", 100, w.parents[1])])
    _write(d / "long" / "subagents" / "agent-a1.jsonl", [_head("設計の担当"), _usage(_use("Read", w / "outline.md"), 50, w.parents[1])])
    main = [r for r in run_record.collect(w) if r["kind"] == "メイン"]
    assert len(main) == 1 and main[0]["cache_read"] == 100 and main[0]["calls"] == 1


def test_answer_agent_is_outside_the_caps(tmp_path):
    # コメントへの答えは上限で止めない（本人「コメント機能はその制限から外して」）。使った量は別の行
    w = _work(tmp_path)
    d = _claude_dir(w)
    _write(d / "run.jsonl", [_brief(w, "回答の担当", 100, w.parents[1])])
    _write(d / "run" / "subagents" / "agent-q1.jsonl", [_head("回答の担当"), _usage(_use("Read", w / "outline.md"), 10 ** 9, w.parents[1])])
    budget.set_tokens(w, "Claude Code 1万")
    assert budget.check_tokens(w) is None            # 回答の担当の 1億 は数えない（メインの分だけ）
    assert budget.role_over(w) == []
    assert "コメントへの答え（上限の外" in budget.token_line(w)
    cwd = os.getcwd()
    os.chdir(w.parents[1])
    try:
        budget.set_tokens(w / "質問回答", "Claude Code 1")       # 上限を越えていても、回答の担当の依頼文は止めずに出す
        t = brief.build("回答の担当", f"_work/{w.name}/質問回答", count=True)
        assert "「回答の担当」" in t
        assert any(r.get("role") == "回答の担当" for r in budget.load(w / "質問回答"))   # 起動の記録は残る
    finally:
        os.chdir(cwd)
