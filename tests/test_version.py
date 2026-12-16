"""版の番号と日付は、CHANGELOG.md のいちばん上の版（「## 0.11.0（2026-12-07）」）を正とし、README（日英）の冒頭と
CITATION.cff がそれとそろっているかを見る。版を手で書く所が4つあり、CITATION.cff の直し忘れが2回あった。"""
import re
from pathlib import Path
from paths import REPO, SKILL

ROOT = REPO


def latest():
    """CHANGELOG.md のいちばん上の版の (番号, 日付)。「まだ版にしていない直し」の節は飛ばす。"""
    m = re.search(r"^##\s*(\d+\.\d+\.\d+)（(\d{4}-\d{2}-\d{2})）", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert m, "CHANGELOG.md に「## 番号（日付）」の版の見出しが無い"
    return m.group(1), m.group(2)


def test_versions_match_changelog():
    ver, date = latest()
    found = {
        "README.ja.md": re.search(r"版 (\d+\.\d+\.\d+)（(\d{4}-\d{2}-\d{2})）", (ROOT / "README.ja.md").read_text(encoding="utf-8")),
        "README.md": re.search(r"Version (\d+\.\d+\.\d+) \((\d{4}-\d{2}-\d{2})\)", (ROOT / "README.md").read_text(encoding="utf-8")),
    }
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    v, d = re.search(r"^version:\s*(\S+)", cff, re.M), re.search(r"^date-released:\s*(\S+)", cff, re.M)
    bad = [f"{name}：版の行が無い" for name, m in found.items() if not m]
    bad += [f"{name}：{m.group(1)}（{m.group(2)}）" for name, m in found.items() if m and (m.group(1), m.group(2)) != (ver, date)]
    if not (v and d):
        bad.append("CITATION.cff：version・date-released の行が無い")
    elif (v.group(1), d.group(1)) != (ver, date):
        bad.append(f"CITATION.cff：{v.group(1)}（{d.group(1)}）")
    assert not bad, f"CHANGELOG.md の版 {ver}（{date}）とそろっていない：" + "、".join(bad)


def test_skill_license_is_the_repo_license():
    """スキルのフォルダの LICENSE は、リポジトリの LICENSE の写し（`npx skills add` で入るのはスキルのフォルダだけなので、
    MIT の著作権表示と許諾の文をいっしょに届ける）。片方だけ直したら止まる。"""
    assert (SKILL / "LICENSE").read_text(encoding="utf-8") == (REPO / "LICENSE").read_text(encoding="utf-8")
