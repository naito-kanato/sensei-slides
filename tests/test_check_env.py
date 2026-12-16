"""環境の確かめ（check_env.py）の、Claude Code の担当の型の案内：どの入れ方でも、Claude Code が読む所にあれば案内する。"""
import os
import sys

import pytest

import check_env


def _link(link, target):
    """フォルダへのリンク（Windows で symlink の権限が無ければジャンクション。`npx skills add` も Windows はジャンクション）。"""
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(target, link, target_is_directory=True)
        return
    except OSError:
        pass
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
        return
    pytest.skip("フォルダへのリンクを作れない")


def _skill(base):
    base.mkdir(parents=True)
    return base


def test_worker_hint_follows_where_claude_code_reads(tmp_path):
    # zip（と手で置いた）形：.claude/skills/<名前>/ に本体
    assert check_env.worker_agent(_skill(tmp_path / "a" / ".claude" / "skills" / "sensei-slides"))[0] is True
    # npx skills add の形：本体は .agents に、.claude/skills/<名前> はそこへのリンク
    body = _skill(tmp_path / "b" / ".agents" / "skills" / "sensei-slides")
    _link(tmp_path / "b" / ".claude" / "skills" / "sensei-slides", body)
    assert check_env.worker_agent(body)[0] is True
    # Codex だけ（.claude が無い）・.claude に別の写しがある（zip の .agents 側）は、そのスキルを Claude Code は読まない
    assert check_env.worker_agent(_skill(tmp_path / "c" / ".agents" / "skills" / "sensei-slides"))[0] is False
    other = _skill(tmp_path / "d" / ".agents" / "skills" / "sensei-slides")
    _skill(tmp_path / "d" / ".claude" / "skills" / "sensei-slides")
    assert check_env.worker_agent(other)[0] is False
