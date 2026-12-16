"""見本の原稿のページ（samples/*.html）を、見本のデッキ（examples の pptx）と今のページの部品から作り直す。
README の「見本」から開く完成品で、スキルには入れない（npx skills add で入る量を増やさない）。

    python tools/make_samples.py

見本を組み直したとき（make_deck.py・build.py のあと）と、原稿のページの部品（assets/notes_page・notes_html.py）を直したときに走らせる。
ページは一時のフォルダに作ってから写す（コメントの置き場を見本のフォルダやリポジトリに作らない）。スライドの画像は notes_html.py と
同じ（Windows の PowerPoint、無ければ LibreOffice、無ければ PowerPoint を使わない描画）。
古いまま残っていないかは tests/test_samples.py が見る（今の page.js・style.css で作られたか）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from try_sample import SAMPLES, SAMPLES_DIR, SCRIPTS  # noqa: E402


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    SAMPLES_DIR.mkdir(exist_ok=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        for name, pptx in SAMPLES.values():
            if not pptx.exists():
                print(f"✘ {pptx} が無い。先に見本を組む（そのフォルダの build.py）")
                bad += 1
                continue
            out = Path(td) / name
            r = subprocess.run([sys.executable, str(SCRIPTS / "notes_html.py"), str(pptx), "-o", str(out)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
            if r.returncode != 0 or not out.exists():
                print(f"✘ {name} を作れなかった\n{r.stdout}{r.stderr}")
                bad += 1
                continue
            shutil.copyfile(out, SAMPLES_DIR / name)
            print(f"samples/{name} ({out.stat().st_size // 1024} KB)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
