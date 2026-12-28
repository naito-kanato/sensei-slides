"""配布用の一式（tools/make_starter.py）：スキルが2か所に入り、Codex の決まりと準備のファイルがそろう。"""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from paths import REPO

ROOT = REPO
sys.path.insert(0, str(ROOT / "tools"))

pytestmark = pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="git のリポジトリでない")


def _in_head(path):
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"HEAD:{path}"], capture_output=True).returncode == 0


def test_starter_zip_has_everything(tmp_path):
    if not (_in_head("tools/make_starter.py") and _in_head("skills/sensei-slides/assets/starter/準備.bat") and _in_head("how_to_use.html")):
        pytest.skip("一式の部品がまだコミットされていない")
    import make_starter
    z = zipfile.ZipFile(make_starter.build(tmp_path))
    names = set(z.namelist())
    assert not any("スライド作業フォルダ" in n for n in names)              # フォルダで包まない（解凍で二重にならない）
    for d in (".agents/skills", ".claude/skills"):
        assert f"{d}/sensei-slides/SKILL.md" in names
        assert f"{d}/sensei-slides/scripts/zemi/__init__.py" in names
        assert f"{d}/sensei-slides/枠/枠.pptx" in names and f"{d}/sensei-slides/check.py" in names
        assert f"{d}/sensei-slides/LICENSE" in names
        for x in ("tools/", "tests/", "docs/", "README.md", "CHANGELOG.md", ".github/"):   # スキルの外（リポジトリの一番上）は入れない
            assert not any(n.startswith(f"{d}/sensei-slides/{x}") for n in names), x
    assert f".codex/rules/sensei-slides.rules" in names
    for f in (".setup/準備.bat", ".setup/setup.ps1", ".setup/準備.sh", "how_to_use.html"):
        assert f in names
    assert {n.split("/")[0] for n in names} == {".agents", ".claude", ".codex", ".setup", "how_to_use.html"}   # 一番上に見えるのは使い方だけ
    bat = z.read(".setup/準備.bat")
    assert b"\r\n" in bat                                           # bat は CRLF
    bat.decode("ascii")                                               # bat は英数字だけ（chcp 65001 のあと、cmd が日本語の行を読み違えて動かなかった）
    assert b"setup.ps1" in bat and b'cd /d "%~dp0.."' in bat
    ps1 = z.read(".setup/setup.ps1")
    assert ps1.startswith(b"\xef\xbb\xbf")                         # BOM 付き（Windows PowerShell 5.1 が日本語を読める）
    ps1 = ps1.decode("utf-8-sig")
    assert "Split-Path -Parent $PSScriptRoot" in ps1                  # .setup の一つ上で動く
    for p in (r".agents\skills\sensei-slides\requirements.txt", r".agents\skills\sensei-slides\scripts\check_env.py"):
        assert p in ps1 and p.replace("\\", "/") in names
    assert (z.getinfo(".setup/準備.sh").external_attr >> 16) & 0o111   # sh は実行できる
    # 一番上の使い方のページは、画像をページの中に埋めこむ（docs はスキルに入れない）
    guide = z.read("how_to_use.html").decode("utf-8")
    assert 'src="docs/' not in guide and 'src="data:image/jpeg;base64,' in guide
    assert "how_to_use.html" in ps1                                   # 準備のあとに開く
