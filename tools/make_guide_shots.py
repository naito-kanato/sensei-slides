"""使い方のページの、原稿のページのコメント機能の画面（docs/guide/*.jpg）を、今の見本の原稿のページ（samples/）から撮り直す。
見本のページを作り直したら（make_samples.py のあと）これを走らせる。playwright の Chromium を使う。

    python tools/make_guide_shots.py
    python tools/make_guide_shots.py --en   # 英語版（docs/guide/en-*.jpg。英語の見本の原稿のページから、コメントも英語で）

ふだんの形（ライブ：「● ライブ」）で撮る。見本の写しを一時のフォルダでライブで開き（try_sample.py。リポジトリの見本は書き換えない）、
撮り終えたら止める。
撮るもの：
  comment-text.jpg   原稿の文章を選んでコメントを書いているところ（発表の見本）
  comment-slide.jpg  スライドを点線で囲んでコメントを書いているところ（発表の見本）
  comment-list.jpg   コメントの一覧（発表の見本。上の2つを保存したあと）
  answer.jpg         確認問題に答えを書いているところ（講座の見本）
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import try_sample  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "guide"
VIEW = {"width": 1360, "height": 600}
SLIDE = 11          # 発表の見本で写す枚（図があり、原稿が長い枚。論文の Fig. 4 の枚）
EN_SLIDE = 12       # 英語版の発表の見本で写す枚（論文の Fig. 4 の枚）
QA_SLIDE = 15       # 講座の見本の確認問題（1-4〜1-6）の枚
EN_QA_SLIDE = 16    # 英語版の講座の見本の確認問題（1-4〜1-6）の枚
QA = "1-5"
TEXTS = {"ja": ("この図の縦軸は何の数？", "ここはなぜそう言えるの？", "題名・著者・DOI で検索して原文を開き、中身が同じかを確かめる。見つからなければ使わない。"),
         "en": ("What is the vertical axis of this figure?", "Why can we say this?",
                "Search by title, author and DOI, open the original and check it says the same. If it cannot be found, do not use it.")}


PREFIX = ""


def shot(page, name):
    name = PREFIX + name
    page.screenshot(path=str(OUT / name), type="jpeg", quality=88)
    print("saved", (OUT / name).relative_to(ROOT))


def attend(url: str):
    """AI がコメントを待っている印をサーバーに送る（撮る画面に「AI はいまコメントを待っていません」を出さない。ふだんは待ち受けが送る）"""
    try:
        urllib.request.urlopen(url + "live/hello?wait=1", timeout=3).read()
    except OSError:
        pass


def close_panel(page):
    """ライブのページは広い画面で一覧を開いて始まる。コメントを書くところは、一覧を閉じて撮る"""
    if page.locator("#cm-panel.open").count():
        page.locator("#cm-open").click()
        page.wait_for_timeout(300)


def goto(page, url: str, n: int):
    print("open", url, flush=True)
    page.goto(url + f"#s{n}")
    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_timeout(1200)       # ライブにつながるまで（「● ライブ」）
    close_panel(page)
    page.evaluate(f"document.getElementById('s{n}').scrollIntoView({{block:'start'}})")
    page.wait_for_timeout(300)


def main():
    global PREFIX, SLIDE, QA_SLIDE
    en = "--en" in sys.argv
    PREFIX = "en-" if en else ""
    SLIDE = EN_SLIDE if en else SLIDE
    QA_SLIDE = EN_QA_SLIDE if en else QA_SLIDE
    lang = "en" if en else "ja"
    try_sample.stop()                 # 前に試したコメントを残さない（写しは毎回、今の見本から）
    zemi, course = try_sample.start("talk", lang), try_sample.start("course", lang)
    t_slide, t_text, t_answer = TEXTS[lang]
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport=VIEW, device_scale_factor=1)
        page.set_default_timeout(20000)

        # 発表の見本：スライドを囲む → 原稿の文章を選ぶ → 一覧
        goto(page, zemi, SLIDE)
        page.keyboard.press("c")
        page.wait_for_timeout(200)
        img = page.locator(f"#s{SLIDE} .shot img").first
        if img.bounding_box()["y"] + img.bounding_box()["height"] > VIEW["height"]:   # 英語版では絵がその枚の頭より下にあり、画面の外に残った
            page.evaluate(f"window.scrollBy(0, document.querySelector('#s{SLIDE} .shot img').getBoundingClientRect().top - 90)")
            page.wait_for_timeout(300)
        fig = img.bounding_box()
        x0, y0 = fig["x"] + fig["width"] * 0.58, fig["y"] + fig["height"] * 0.30
        page.mouse.move(x0, y0)
        page.mouse.down()
        page.mouse.move(x0 + fig["width"] * 0.3, y0 + fig["height"] * 0.5, steps=8)
        page.mouse.up()
        page.wait_for_timeout(300)
        page.locator("#cm-pop textarea").fill(t_slide)
        shot(page, "comment-slide.jpg")
        page.keyboard.press("Control+Enter")
        page.wait_for_timeout(300)

        # 原稿の文章を選ぶ（2段落目の頭の約20字）
        page.evaluate(f"""() => {{
          const ps=[...document.querySelectorAll('#s{SLIDE} .notes p')].filter(p=>p.textContent.trim().length>30);
          const p=ps[Math.min(1,ps.length-1)], t=p.firstChild;
          const tx=t.textContent, cut={'50' if en else '20'};   // 英語は語の切れ目まで（20字だと語の途中で切れた）
          const end=tx.length<=cut?tx.length:({'true' if en else 'false'}?Math.max(tx.lastIndexOf(' ',cut),10):cut);
          const r=document.createRange(); r.setStart(t,0); r.setEnd(t,end);
          const s=getSelection(); s.removeAllRanges(); s.addRange(r);
          const b=r.getBoundingClientRect();
          p.dispatchEvent(new MouseEvent('mouseup',{{bubbles:true,clientX:b.right,clientY:b.bottom}}));
        }}""")
        page.wait_for_timeout(400)
        page.locator("#cm-pop textarea").fill(t_text)
        shot(page, "comment-text.jpg")
        page.keyboard.press("Control+Enter")
        page.wait_for_timeout(300)
        page.keyboard.press("Escape")
        attend(zemi)
        page.locator("#cm-open").click()
        page.wait_for_timeout(1500)       # 待っている印が届いて、帯が消えるまで
        shot(page, "comment-list.jpg")

        # 講座の見本：確認問題に答える
        page.set_viewport_size({"width": 1360, "height": 1000})
        goto(page, course, QA_SLIDE)
        page.add_style_tag(content="header{display:none!important}")   # 上の固定の帯が問題の枚に重なるので、この1枚では隠す
        page.evaluate(f"window.scrollTo(0, document.getElementById('s{QA_SLIDE}').getBoundingClientRect().top + window.scrollY - 10)")
        page.wait_for_timeout(200)
        page.locator(f"#s{QA_SLIDE} .qa-btn", has_text=QA).first.click()
        page.wait_for_timeout(400)
        page.locator("#cm-pop textarea").fill(t_answer)
        sec = page.locator(f"#s{QA_SLIDE}").bounding_box()
        pop = page.locator("#cm-pop").bounding_box()
        top, bottom = max(0, sec["y"] - 10), min(1000, max(sec["y"] + sec["height"], pop["y"] + pop["height"]) + 10)
        page.screenshot(path=str(OUT / f"{PREFIX}answer.jpg"), type="jpeg", quality=88,
                        clip={"x": 0, "y": top, "width": 1360, "height": bottom - top})
        print("saved", (OUT / f"{PREFIX}answer.jpg").relative_to(ROOT))
        b.close()
    try_sample.stop()


if __name__ == "__main__":
    main()
