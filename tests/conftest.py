"""テストの共通設定。scripts/ を import できるようにし、リポジトリの場所を渡す。

PowerPoint は使わない（描画検査 render_check.ps1 と原稿ページの PDF 書き出しはテストの外）。
"""
import sys
from pathlib import Path

import pytest
from paths import SKILL  # noqa: E402

ROOT = SKILL
sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # 画面のない環境（CI）でも図を描けるように


@pytest.fixture(autouse=True)
def no_agent_records(tmp_path_factory, monkeypatch):
    """AI の道具の会話の記録を、空のフォルダに向ける。手元の記録を読まない・テストを遅くしない。"""
    home = tmp_path_factory.mktemp("records")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / "claude"))
    monkeypatch.setenv("CODEX_HOME", str(home / "codex"))
    monkeypatch.setenv("LIVE_DOWNLOADS", str(home / "downloads"))   # ライブが立たないときの窓口：手元のダウンロードに作らない


@pytest.fixture
def root():
    return ROOT


@pytest.fixture(scope="session")
def has_ref_font():
    """同梱のテンプレートの和文の書体（MS PGothic）があるか。

    入るか・はみ出すかの判定は、この書体の字の幅で PowerPoint と突き合わせて決めた。無い環境（Linux の CI など）では
    代わりの書体（Noto Sans CJK など。かなが全角の幅で、MS PGothic より広い）で測るので、見本も「入らない見込み」に寄る。
    その環境では、PowerPoint と同じ結果になるかの確かめだけを飛ばし、ほかの確かめは同じように行う。"""
    import render_check_py as rp
    try:
        return rp.find_face("ms pgothic", False, False) is not None
    except Exception:   # noqa: BLE001
        return False


@pytest.fixture
def frame():
    """標準の枠（枠/frame.py の Frame）"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("waku_frame", ROOT / "枠" / "frame.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.Frame


@pytest.fixture
def two_slides(frame, tmp_path):
    f = frame()
    f.notes(f.cover(["題の1行目", "題の2行目"]), "表紙の原稿。")
    f.notes(f.slide("段", "この枚で言うこと")[0], "2枚目の原稿。")
    f.save(tmp_path / "二枚.pptx")
    return tmp_path / "二枚.pptx"
