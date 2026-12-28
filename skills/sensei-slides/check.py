"""描いて（PowerPoint があれば PowerPoint で）、壊れた所（✘）と、画像を見て決める所（△）を出す。

    python check.py <pptx> <画像のフォルダ> [--page]      --page：一人で読む原稿のページ（HTML）も作る

△ は追いかけない。画像で読めていれば、そのままでよい。
"""
import json
import re
import os
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
S = Path(__file__).resolve().parent / "scripts"
sys.path.insert(0, str(S))
import render as M  # noqa: E402
from pptx import Presentation  # noqa: E402

# 部品で組むデッキの寸法に合わせた目安。自由に置いた枚では壊れとは限らない
LOOK = re.compile(r"青帯にかかっている|余白が狭い|間隔が狭い|タイトルが|図の文字が小さい|の図」と言うが|重なり: .*Connector")

# 良し悪しの目安は、ここでは決めない
TASTE = re.compile(r"本文が少ない|赤字が無い|文字量|文の塊|箱が小さい|箱の図のまわり|文章調|文の形の行")

LOCK = Path(tempfile.gettempdir()) / "sensei_slides_ppt.txt"


def errors(lay):
    """check_layout の出力から、直す所だけ。"""
    rows, n = [], "?"
    for line in lay.splitlines():
        m = re.match(r"--- slide (\d+)", line)
        if m:
            n = m[1]
        elif "[ERROR]" in line and not TASTE.search(line):
            rows.append(f"[{n}枚目] " + line.split("[ERROR]", 1)[1].strip())
    return rows


def render(p, out):
    """PowerPoint は同時に1つしか使えないので、ほかの作業が描き終わるまで待ってから描く。"""
    end = time.time() + 1800
    while True:
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):
            try:
                if time.time() - LOCK.stat().st_mtime > 600:   # 途中で止まった作業の残り
                    LOCK.unlink()
                    continue
            except OSError:
                pass
            if time.time() > end:
                return False, "", ["PowerPoint が30分空かない"]
            time.sleep(3)
    try:
        return M.render(p, out)
    finally:
        LOCK.unlink(missing_ok=True)


def inside(prs, no, row):
    """重なりの2つのうち、片方がもう片方の中にすっぽり入っているか（箱の中の文字・図の上の札）。"""
    m = re.search(r"重なり: (.+?) × (.+?)(?:「|\s*\()", row)
    if not m:
        return False
    find = lambda n: [s for s in prs.slides[no - 1].shapes if s.name.strip() == n.split("「")[0].strip()]
    t = 45720   # 0.05 in
    holds = lambda a, b: (a.left - t <= b.left and a.top - t <= b.top and b.left + b.width <= a.left + a.width + t
                          and b.top + b.height <= a.top + a.height + t)
    return any(holds(a, b) or holds(b, a) for a in find(m[1]) for b in find(m[2]))


def main():
    p, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("slide-*.png"):
        f.unlink()
    ok, tool, bad = render(p, out)
    if not ok:
        sys.exit("\n".join(bad))
    prs, broken, look = Presentation(str(p)), [], defaultdict(set)
    for r in errors(M.run_layout(out, p)[0]):
        no = int(re.match(r"\[(\d+)", r)[1]) if re.match(r"\[\d+", r) else 0
        if LOOK.search(r):
            look[re.split(r"[（(:：「]", r.split("] ", 1)[1])[0].strip()].add(no)
        elif not (no and inside(prs, no, r)):
            broken.append(r)
    for i, s in enumerate(prs.slides, 1):
        if not (s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip()):
            broken.append(f"[{i}枚目] ノート欄に原稿が無い")
    for s in json.loads((out / "shapes.json").read_text(encoding="utf-8-sig"))["shapes"]:
        if s["type"] == 1 and s.get("text") and s.get("th", 0) > s["height"] + 4:   # 図形の箱から、文字が上下にあふれている
            broken.append(f"[{s['slide']}枚目] 箱から文字があふれている（文字の高さ {s['th']:.0f}pt > 箱 {s['height']:.0f}pt）: 「{s['text'][:16]}」")
    print(f"{len(prs.slides)}枚。{tool}で描いた。画像：{out}")
    if bad:
        print("\n".join("  " + b for b in bad))
    print("\n".join("✘ " + r for r in broken) if broken else "壊れた所なし")
    for k, v in look.items():
        print(f"△ {k}：{'・'.join(map(str, sorted(v)))}枚目（画像で見て、読めていればそのまま）")
    if "--page" in sys.argv:
        r = subprocess.run([sys.executable, "-X", "utf8", str(S / "notes_html.py"), str(p)], capture_output=True)
        print(M.decode(r.stdout).strip()[-300:] if r.returncode == 0 else "✘ 原稿のページ：" + M.decode(r.stderr)[-800:])
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
