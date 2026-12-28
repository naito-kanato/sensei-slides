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
