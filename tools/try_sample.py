"""見本の原稿のページ（samples/）を、ライブで試す。リポジトリの見本は書き換えない（一時のフォルダに写してから開く）。

    python tools/try_sample.py            # 発表の見本（日本語）をライブで開く（ブラウザが開く）。止めるのは、この画面で Ctrl+C
    python tools/try_sample.py --course   # 講座の見本
    python tools/try_sample.py --en       # 英語の見本（--course と合わせてもよい）
    python tools/try_sample.py --no-open  # ブラウザを開かない（アドレスだけ出す）

画面に出すのは3行（アドレス・止め方・写しの場所）だけ。サーバーの出力（AI 向けの案内）は、写しの中の記録 live_server.log へ。
開いたページでコメントを書くと、写しの隣の「コメント」フォルダに保存される（AI はつながっていないので、答えは付かない）。
サーバーはスキルの live_server.py（標準の Python だけで動く。部品を入れなくてよい）。paper-live-diagram の tools/try_sample.py と同じ形。
start()・stop() は、画面を撮る道具（make_docs_images.py・make_guide_shots.py）が使う（切り離して起動し、あとで止める）。
見本の一覧（SAMPLES）は、見本のページを作り直す道具（make_samples.py）も使う。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "sensei-slides"
SCRIPTS = SKILL / "scripts"
EXAMPLES = SKILL / "examples"
SAMPLES_DIR = ROOT / "samples"
LIVE = SCRIPTS / "live_server.py"
TRY_DIR = Path(tempfile.gettempdir()) / "sensei-slides-try"   # 写しの置き場（リポジトリの外）

# (種類, 言語) → (samples/ の中のページ, そのページを作る見本のデッキ)
SAMPLES = {
    ("talk", "ja"): ("Abbott2016_PRL116_061102_原稿.html", EXAMPLES / "zemi" / "Abbott2016_PRL116_061102_スライド.pptx"),
    ("course", "ja"): ("01_生成AIは何をしているか_原稿.html", EXAMPLES / "course" / "AI活用講座" / "01_生成AIは何をしているか_スライド.pptx"),
    ("talk", "en"): ("Gravitational_Waves_script.html", EXAMPLES / "zemi_en" / "Gravitational_Waves_slides.pptx"),
    ("course", "en"): ("01_What Generative AI Actually Computes_script.html",
                       EXAMPLES / "course_en" / "AI_Literacy" / "01_What Generative AI Actually Computes_slides.pptx"),
}

sys.path.insert(0, str(SCRIPTS))


def sample_page(kind: str = "talk", lang: str = "ja") -> Path:
    return SAMPLES_DIR / SAMPLES[(kind, lang)][0]


def _env():
    return dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")


def _running(html: Path):
    """写しのページのライブが動いていれば、そのアドレス。動いていなければ None"""
    import live_server
    import livelib
    store = livelib.store_dir(html)
    port = (livelib.server_info(store) or {}).get("port")
    if html.exists() and port and live_server.same_live(live_server.hello(int(port)), store, html):
        return f"http://localhost:{port}/"
    return None


def start(kind: str = "talk", lang: str = "ja") -> str:
    """見本のページを一時のフォルダに写して、ライブで開く（もう動いていれば、そのまま）。アドレスを返す"""
    import livelib
    name = SAMPLES[(kind, lang)][0]
    src = SAMPLES_DIR / name
    if not src.exists():
        sys.exit(f"✘ 見本のページが見つかりません：{src}")
    base = TRY_DIR / f"{kind}-{lang}"
    html = base / name
    url = _running(html)
    if url:
        return url
    if base.exists():
        _stop_one(html)
        shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, html)                 # 写しは毎回、今の見本から（前に試したコメントは残さない）
    store = livelib.store_dir(html)
    r = subprocess.run([sys.executable, str(LIVE), str(store), "--html", str(html), "--detach"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env())
    m = re.search(r"http://localhost:\d+/", r.stdout)
    if r.returncode != 0 or not m:
        sys.exit(f"✘ ライブを始められませんでした。\n{r.stdout}{r.stderr}")
    return m.group(0)


def _stop_one(html: Path) -> bool:
    import livelib
    store = livelib.store_dir(html)
    if not store.exists():
        return False
    r = subprocess.run([sys.executable, str(LIVE), str(store), "--html", str(html), "--stop"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env())
    return "止めました" in r.stdout


def stop() -> list:
    """試しのライブを全部止め、写しを片づける。止めた見本（"talk-ja" など）を返す"""
    done = []
    if TRY_DIR.exists():
        for html in sorted(TRY_DIR.glob("*/*.html")):
            if _stop_one(html):
                done.append(html.parent.name)
        shutil.rmtree(TRY_DIR, ignore_errors=True)
    return done


def _free_port(start: int) -> int:
    import livelib
    import socket
    for i in range(livelib.PORTS):
        port = livelib.PORT0 + (start - livelib.PORT0 + i) % livelib.PORTS
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    sys.exit(f"✘ {livelib.PORT0}〜{livelib.PORT0 + livelib.PORTS - 1} のポートが全部ふさがっています")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="見本の原稿のページを一時のフォルダに写して、ライブで開く（Ctrl+C で止める）")
    ap.add_argument("--course", action="store_true", help="講座の見本（既定は発表の見本）")
    ap.add_argument("--en", action="store_true", help="英語の見本")
    ap.add_argument("--no-open", action="store_true", help="ブラウザを開かない（アドレスだけ出す）")
    a = ap.parse_args(argv)
    import live_server
    import livelib
    kind, lang = ("course" if a.course else "talk"), ("en" if a.en else "ja")
    name = SAMPLES[(kind, lang)][0]
    src = SAMPLES_DIR / name
    if not src.exists():
        sys.exit(f"✘ 見本のページが見つかりません：{src}")
    dst = Path(tempfile.mkdtemp(prefix="sensei-slides-sample-"))
    html = dst / name
    shutil.copy2(src, html)
    store = livelib.store_dir(html)
    store.mkdir(parents=True, exist_ok=True)
    port = _free_port(livelib.default_port(store, html))
    url = f"http://localhost:{port}/"
    log = dst / "live_server.log"
    with open(log, "wb") as out:      # サーバーの出力（AI 向けの案内）は画面に出さず、写しの中の記録へ
        p = subprocess.Popen([sys.executable, str(LIVE), str(store), "--html", str(html), "--port", str(port)],
                             stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=_env(), cwd=str(dst))
    t0 = time.monotonic()
    while time.monotonic() - t0 < 30 and p.poll() is None and not live_server.same_live(live_server.hello(port), store, html):
        time.sleep(0.3)
    if p.poll() is not None:
        print(log.read_text(encoding="utf-8", errors="replace").strip())
        print(f"✘ ライブを始められませんでした（記録：{log}）")
        return 1
    if a.en:
        print(f"  Address: {url} (open it in Chrome or Edge)")
        print("  To stop: press Ctrl+C in this window")
        print(f"  Copy: {dst} (the sample in the repository is not changed; no AI is connected, so comments get no answers)")
    else:
        print(f"  アドレス：{url}（Chrome か Edge で開く）")
        print("  止める：この画面で Ctrl+C")
        print(f"  写し：{dst}（リポジトリの見本は書き換えません。AI はつながっていないので、書いたコメントに答えは付きません）")
    sys.stdout.flush()
    if not a.no_open:
        webbrowser.open(url)
    try:
        return p.wait()
    except KeyboardInterrupt:
        try:
            p.wait(timeout=10)        # Ctrl+C はサーバーにも届く。止まりきる（ページに入れ残さない）のを待つ
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            p.kill()
        print("止めました。" if not a.en else "Stopped.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
