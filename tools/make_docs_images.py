"""README と使い方のページに載せる見本の縮小画像（docs/*-slides-*.jpg と、型の見本帳の docs/structures.jpg）を、見本の描画結果（render/slide-NN.png）から作り直す。
原稿のページの画面（docs/*-notes.jpg）は、見本のページ（samples/）をライブで開いて playwright の Chromium で写し、見出しの帯と3枚目を切り出す。
見本を組み直したら（make_deck.py と tools/make_samples.py のあと）これを走らせる。

    python tools/make_docs_images.py
    python tools/make_docs_images.py --en   # 英語の README と使い方のページの画像だけ（英語版の見本 examples/zemi_en・course_en の描画と原稿のページから）
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "skills" / "sensei-slides" / "examples"   # 見本はスキルの中、docs はリポジトリの一番上
COURSE = EXAMPLES / "course" / "_work" / "AI活用講座_01" / "render"
ZEMI = EXAMPLES / "zemi" / "render"
STRUCT = EXAMPLES / "structures" / "render"
# 型の見本帳から載せる枚（スライド番号, 名前）
STRUCT_TILES = [(2, "前提 ⇒ 帰結"), (3, "ラベル＋説明"), (4, "横の矢印で展開"), (5, "条件の場合分け"), (6, "問い → 答え"), (7, "番号の手順"),
                (8, "縦の矢印で結論へ"), (10, "並列カード"), (11, "段違いの順序"), (12, "循環"), (14, "前後"), (15, "2つ並べた図"),
                (-2, "図が主役"), (-1, "想定質問の図")]   # 負の番号は後ろから（漸進表示の枚数によらず、最後の2枚）
# 英語版の型の見本帳（examples/structures/build_en.py。同じ番号の枚）。使い方のページの英語版で使う
EN_STRUCT = EXAMPLES / "structures" / "render_en"
EN_STRUCT_NAMES = ["Premise ⇒ consequence", "Label + explanation", "Side arrows", "Case split", "Question → answer", "Steps",
                   "Down arrow to the conclusion", "Parallel cards", "Staggered order", "Cycle", "Before and after",
                   "Two figures side by side", "Figure first", "Expected questions with a figure"]
PAD, GAP = 15, 14
JOBS = [  # (出力, 描画のフォルダ, スライド番号, 列の数, 全体の幅)
    ("course-slides-1.jpg", COURSE, range(1, 5), 2, 1648),
    ("course-slides-2.jpg", COURSE, range(5, 18), 3, 1654),
    ("zemi-slides-1.jpg", ZEMI, range(1, 5), 2, 1648),
    ("zemi-slides-2.jpg", ZEMI, range(5, 16), 3, 1654),
]
# README の一番上の動く画像（講座と発表の見本を交互に）：(描画のフォルダ, スライド番号, 上の帯の文字)
EN_COURSE = EXAMPLES / "course_en" / "_work" / "AI_Literacy_01" / "render"
EN_ZEMI = EXAMPLES / "zemi_en" / "render"
EN_JOBS = [
    ("en-course-slides-1.jpg", EN_COURSE, range(1, 5), 2, 1648),
    ("en-course-slides-2.jpg", EN_COURSE, range(5, 19), 3, 1654),
    ("en-zemi-slides-1.jpg", EN_ZEMI, range(1, 5), 2, 1648),
    ("en-zemi-slides-2.jpg", EN_ZEMI, range(5, 19), 3, 1654),
]
def tile(folder: Path, nums, cols: int, width: int) -> Image.Image:
    cw = (width - 2 * PAD - (cols - 1) * GAP) // cols
    ch = round(cw * 9 / 16)
    rows = math.ceil(len(nums) / cols)
    im = Image.new("RGB", (width, 2 * PAD + rows * ch + (rows - 1) * GAP), "white")
    d = ImageDraw.Draw(im)
    for k, n in enumerate(nums):
        src = Image.open(folder / f"slide-{n:02d}.png").convert("RGB").resize((cw, ch), Image.LANCZOS)
        x, y = PAD + (k % cols) * (cw + GAP), PAD + (k // cols) * (ch + GAP)
        im.paste(src, (x, y))
        d.rectangle((x - 1, y - 1, x + cw, y + ch), outline=(200, 200, 200))
    return im


def labeled(folder: Path, tiles, cols: int = 3, width: int = 1654, label_h: int = 44) -> Image.Image:
    """名前つきの一覧（型の見本帳）。各枚の上に型の名前を太字で。"""
    cw = (width - 2 * PAD - (cols - 1) * GAP) // cols
    ch = round(cw * 9 / 16)
    rows = math.ceil(len(tiles) / cols)
    cell = label_h + ch
    im = Image.new("RGB", (width, 2 * PAD + rows * cell + (rows - 1) * GAP), "white")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/YuGothB.ttc", 30)
    except OSError:
        font = ImageFont.load_default()
    last = len(list(folder.glob("slide-*.png")))
    for k, (n, name) in enumerate(tiles):
        n = n if n > 0 else last + 1 + n
        x, y = PAD + (k % cols) * (cw + GAP), PAD + (k // cols) * (cell + GAP)
        d.text((x, y + 2), name, font=font, fill=(30, 30, 30))
        src = Image.open(folder / f"slide-{n:02d}.png").convert("RGB").resize((cw, ch), Image.LANCZOS)
        im.paste(src, (x, y + label_h))
        d.rectangle((x - 1, y + label_h - 1, x + cw, y + label_h + ch), outline=(200, 200, 200))
    return im


# 原稿のページの画面（README の一番上の表）：(出力, 見本の種類, 言語)。見本のページは samples/（tools/make_samples.py が作る）
NOTES = [("course-notes.jpg", "course", "ja"), ("zemi-notes.jpg", "talk", "ja")]
EN_NOTES = [("en-course-notes.jpg", "course", "en"), ("en-zemi-notes.jpg", "talk", "en")]


def card_spans(im, x: int = 16, head: int = 100):
    """原稿のページの画面で、カード（枠の付いた1枚ぶん）の上下 [(上, 下), …]。左の縁の列が背景より濃い所を続けて数える。"""
    spans, start = [], None
    for y in range(head, im.height):
        dark = sum(im.getpixel((x, y))) < 3 * 245
        if dark and start is None:
            start = y
        elif not dark and start is not None:
            if y - start > 100:
                spans.append((start, y))
            start = None
    return spans


def notes_shots(jobs=None):
    """原稿のページを、ふだんの形（ライブ：「● ライブ」）で 1360×2800 に写し、上の帯と3枚目のカードをつなぐ。
    見本の写しを一時のフォルダでライブで開いて（tools/try_sample.py。リポジトリの見本は書き換えない）、playwright の Chromium で写す。
    一覧は閉じて写す（ライブのページは広い画面で一覧を開いて始まる）。カードの上下は、左の縁の色から探す
    （決め打ちの位置だと、ページの作りが変わったときに前の枚の残りが入り、3枚目の下が切れた）。"""
    import io
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import try_sample
    from playwright.sync_api import sync_playwright

    try_sample.stop()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for name, kind, lang in jobs or NOTES:
                if not try_sample.sample_page(kind, lang).exists():
                    print(f"（{try_sample.sample_page(kind, lang).name} が無い。先に tools/make_samples.py で作る）")
                    continue
                url = try_sample.start(kind, lang)
                shots = []
                for height in (2800, 1700):     # 上の帯は 1700 の高さで写す（3枚目へ送って、番号の印を3に付ける）
                    page = b.new_page(viewport={"width": 1360, "height": height}, device_scale_factor=1)
                    page.goto(url)
                    page.evaluate("localStorage.clear()")
                    page.reload()
                    page.wait_for_timeout(1500)
                    if page.locator("#cm-panel.open").count():
                        page.locator("#cm-open").click()
                        page.wait_for_timeout(600)
                    page.mouse.move(0, height - 1)
                    if height == 1700:   # 上の帯は、切り出す3枚目に番号の印が付いた形で写す（一覧を閉じたあとに送る。帯の中の文字の下までを使い、送った中身は白で消す）
                        page.evaluate("go(2)")
                        page.wait_for_timeout(1200)
                        head_h = int(page.evaluate("Math.ceil(Math.max(...[...document.querySelector('header').children].map(e=>e.getBoundingClientRect().bottom)))")) + 6
                    shots.append(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))
                    page.close()
                im, top_im = shots
                cards = card_spans(im)
                if len(cards) < 3:
                    print(f"（{name} の3枚目のカードが見つからなかった）")
                    continue
                (y0, y1), top = cards[2], cards[0][0]
                head = Image.new("RGB", (im.width, top - 12), "white")
                head.paste(top_im.crop((0, 0, im.width, min(head_h, top - 12))), (0, 0))
                card = im.crop((0, y0 - 12, im.width, min(im.height, y1 + 14)))
                out = Image.new("RGB", (im.width, head.height + card.height), "white")
                out.paste(head, (0, 0))
                out.paste(card, (0, head.height))
                out.save(ROOT / "docs" / name, quality=88)
                print(Path("docs") / name)
            b.close()
    finally:
        try_sample.stop()


def english():
    """英語の README の画像（docs/en-*.jpg）。英語版の見本を描画したあとに：python tools/make_docs_images.py --en"""
    for name, folder, nums, cols, width in EN_JOBS:
        out = ROOT / "docs" / name
        tile(folder, list(nums), cols, width).save(out, quality=88)
        print(out.relative_to(ROOT))
    if EN_STRUCT.exists():
        out = ROOT / "docs" / "en-structures.jpg"
        labeled(EN_STRUCT, [(n, name) for (n, _), name in zip(STRUCT_TILES, EN_STRUCT_NAMES)]).save(out, quality=88)
        print(out.relative_to(ROOT))
    notes_shots(EN_NOTES)


def main():
    if "--en" in sys.argv:
        english()
        return
    for name, folder, nums, cols, width in JOBS:
        out = ROOT / "docs" / name
        tile(folder, list(nums), cols, width).save(out, quality=88)
        print(out.relative_to(ROOT))
    out = ROOT / "docs" / "structures.jpg"
    labeled(STRUCT, STRUCT_TILES).save(out, quality=88)
    print(out.relative_to(ROOT))
    notes_shots()


if __name__ == "__main__":
    main()
