"""説明の画像を、見本の原稿のページ（samples/）から作り直す。見本を差し替えたら走らせる（playwright の Chromium を使う）。

    python tools/make_docs_images.py

    docs/sample-slides-1.jpg   見本のスライド（1〜4枚目）
    docs/sample-slides-2.jpg   残りのスライド
    docs/sample-notes.jpg      原稿のページ（スライドと原稿と、コメントの答え）

英語の見本は上の名前、日本語の見本は `.ja.jpg`（sample-slides-1.ja.jpg など）。
"""
from __future__ import annotations

import base64
import io
import math
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import try_sample  # noqa: E402

DOCS = Path(__file__).resolve().parents[1] / "docs"
PAD, GAP = 15, 14


def slides(html: Path) -> list:
    """ページに入っているスライドの画像を、枚の順に。"""
    found = re.findall(r'<div class="shot"><img src="data:image/\w+;base64,([^"]+)"', html.read_text(encoding="utf-8"))
    return [Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB") for x in found]


def tile(images: list, cols: int, width: int = 1654) -> Image.Image:
    cw = (width - 2 * PAD - (cols - 1) * GAP) // cols
    ch = round(cw * 9 / 16)
    rows = math.ceil(len(images) / cols)
    im = Image.new("RGB", (width, 2 * PAD + rows * ch + (rows - 1) * GAP), "white")
    d = ImageDraw.Draw(im)
    for k, src in enumerate(images):
        x, y = PAD + (k % cols) * (cw + GAP), PAD + (k // cols) * (ch + GAP)
        im.paste(src.resize((cw, ch), Image.LANCZOS), (x, y))
        d.rectangle((x - 1, y - 1, x + cw, y + ch), outline=(200, 200, 200))
    return im


def notes_shot(html: Path, out: Path):
    """最初の答えのある枚を、一覧を開いて写す。答えが無ければ3枚目。"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1500, "height": 860})
        page.goto(html.as_uri())
        page.wait_for_timeout(1200)
        n = page.evaluate("(()=>{const s=document.querySelector('.notes mark.cm-hl')?.closest('section');return s?+s.id.slice(1):3})()")
        page.evaluate(f"go({n - 1})")
        page.wait_for_timeout(3000)          # なめらかに送り終わるまで
        page.screenshot(path=str(out), type="jpeg", quality=88)
        b.close()


def main() -> int:
    for lang, ext in (("en", ".jpg"), ("ja", ".ja.jpg")):
        html = try_sample.sample_page(lang)
        ims = slides(html)
        tile(ims[:4], 2).save(DOCS / f"sample-slides-1{ext}", quality=86)
        tile(ims[4:], 3).save(DOCS / f"sample-slides-2{ext}", quality=84)
        notes_shot(html, DOCS / f"sample-notes{ext}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
