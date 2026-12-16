"""同梱の見本（examples/）を、スキルのフォルダの外で組む（組んだ物がスキルの中にできないように）。人が試すための道具。

    python <skill>/scripts/build_example.py zemi           # 発表の見本（ほかに course・zemi_en・course_en）
    python <skill>/scripts/build_example.py zemi --out D   # 出力先を変える（既定は、今のフォルダの sensei-slides-example/<見本>/）

スキルの scripts・assets と見本を出力先に写し、見本の figs.py・build.py を、この Python（仮想環境の Python で走らせれば、その部品）で走らせる。
最後に、できたスライド（.pptx）の場所を出す。前に組んだ出力先は、この道具が作ったもの（印のファイルがある）だけを消して作り直す。
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
WORKS = {"zemi": "zemi", "course": "course/_work/AI活用講座_01", "zemi_en": "zemi_en", "course_en": "course_en/_work/AI_Literacy_01"}
MARK = ".sensei-slides-example"
OUTPUTS = shutil.ignore_patterns("build", "render", "figs", "*.pptx", "*_原稿.html", "*_script.html", "コメント", "comments", "__pycache__")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="同梱の見本を、スキルのフォルダの外で組む")
    ap.add_argument("example", choices=list(WORKS), help="見本の名前")
    ap.add_argument("--out", help="出力先（既定は、今のフォルダの sensei-slides-example/<見本>/）")
    a = ap.parse_args(argv)
    out = Path(a.out) if a.out else Path.cwd() / "sensei-slides-example" / a.example
    out = out.resolve()
    if out == SKILL or SKILL in out.parents:
        sys.exit(f"✘ 出力先がスキルのフォルダの中です：{out}")
    if out.exists() and any(out.iterdir()):
        if not (out / MARK).exists():
            sys.exit(f"✘ {out} にほかのファイルがあります。空のフォルダか、--out で別の場所を指定してください")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARK).write_text("build_example.py が作ったフォルダ（作り直すと消える）\n", encoding="utf-8")
    shutil.copytree(SKILL / "scripts", out / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(SKILL / "assets", out / "assets")
    top = WORKS[a.example].split("/")[0]
    shutil.copytree(SKILL / "examples" / top, out / "examples" / top, ignore=OUTPUTS)
    work = out / "examples" / WORKS[a.example]
    for script in ("figs.py", "build.py"):
        if not (work / script).exists():
            continue
        print(f"{script} を走らせています…", flush=True)
        r = subprocess.run([sys.executable, "-X", "utf8", script], cwd=work)
        if r.returncode != 0:
            print(f"✘ {script} が止まりました（上の出力）。足りない部品は：python -m pip install -r \"{SKILL / 'requirements.txt'}\"")
            return 1
    decks = sorted((out / "examples" / top).rglob("*.pptx"), key=lambda p: p.stat().st_mtime)
    if not decks:
        print("✘ スライドができませんでした（上の出力）")
        return 1
    print(f"できました：{decks[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
