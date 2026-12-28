"""デッキを画像に描く・描いた結果を調べる（check.py が使う）。

描くのは、Windows に PowerPoint があれば PowerPoint（render_check.ps1）。無い・開けないときは、PowerPoint を使わない描画
（render_check_py.py）、それでも描けなければ LibreOffice（render_check_lo.py）。どれも slide-NN.png と shapes.json を同じ形で書く。
"""
from __future__ import annotations

import io
import locale
import platform
import re
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_env  # noqa: E402
import check_layout  # noqa: E402
import render_check_py  # noqa: E402

KEEP = re.compile(r"WARN|ERROR|Error|Traceback|失敗|見つから|無い|✘|△")


def decode(b: bytes) -> str:
    """子のプロセスの出力。UTF-8 で読めなければ OS の既定の文字コードで読む（日本語の Windows の PowerShell は cp932 で書くので、
    「アクセスが拒否されました」などのエラーが UTF-8 では化けて、理由を見分けられなかった）。"""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode(locale.getpreferredencoding(False) or "cp932", errors="replace")


def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True)
    return r.returncode, decode(r.stdout or b"") + decode(r.stderr or b"")


def short(text, limit=12):
    lines = [l for l in text.splitlines() if KEEP.search(l)]
    return lines[:limit] + ([f"  …ほか {len(lines) - limit} 行"] if len(lines) > limit else [])


# render_check.ps1 の終了コード（失敗の理由）。エラーの文は OS の言語で変わるので、理由は終了コードで分ける
PP_EXIT = {
    2: ("PowerPoint があるのに開けない（アクセスが拒否された）：サンドボックスの中で動いている。check.py だけを1行のコマンドで（ほかのコマンドと"
        "改行や ; でつなげずに）走らせる。それでも止められたら、利用者に許可を求める"),
    3: ("PowerPoint がこの pptx を開けない：中に壊れた図形がある（大きさがマイナスの矢印・図形など）。"
        "直前に変えた枚の位置と大きさ（gap・w・h）を見直す"),
    4: "PowerPoint を起動できなかった（入っていないか、起動に失敗した）",
}
ACCESS_DENIED = "80070005"   # Windows の「アクセスが拒否されました」の番号（どの言語のエラー文にも出る）


def why_pp_failed(code: int, text: str) -> str:
    """PowerPoint で描けなかった理由。render_check.ps1 が決めた終了コード（PP_EXIT）で分ける。
    スクリプトが動く前に止められた（終了コード 1 で、文に 80070005）ときだけ、言語によらない番号で拒否と見る。"""
    if code in PP_EXIT:
        return PP_EXIT[code]
    if ACCESS_DENIED in text:
        return PP_EXIT[2]
    return f"PowerPoint で描けなかった（終了コード {code}）"


def render_py(pptx: Path, out: Path) -> tuple[bool, list[str]]:
    """PowerPoint を使わない描画（render_check_py.py）。戻り値 (成功, 失敗の行)。
    途中の出力は会話に載せないが、描けなかったときは、その最後の数行を失敗の行に添える。"""
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            render_check_py.render(pptx, out)
        return True, []
    except Exception as e:   # 描けない pptx（壊れた図形など）は種類を問わず PowerPoint・LibreOffice に代える。理由は行に出す
        return False, [f"新しい描画で描けなかった（{type(e).__name__}: {e}）"] + ["  " + l for l in buf.getvalue().strip().splitlines()[-3:]]


def render_pp(pptx: Path, out: Path) -> tuple[bool, list[str]]:
    """PowerPoint で描く（render_check.ps1）。戻り値 (成功, 失敗の行)。"""
    if platform.system() != "Windows":
        return False, ["PowerPoint で描けるのは Windows だけ"]
    try:
        code, text = run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "render_check.ps1"),
                          "-Pptx", str(pptx), "-OutDir", str(out)], pptx.parent)
    except OSError as e:   # PowerShell そのものを起動できない（サンドボックスで止められた・見つからない）
        denied = isinstance(e, PermissionError)
        return False, [(PP_EXIT[2] if denied else "PowerShell が見つからない・起動できない") + f"（{type(e).__name__}: {e}）"]
    if code == 0 and (out / "shapes.json").exists():
        return True, []
    return False, [why_pp_failed(code, text)] + short(text, 3)


def render_lo(pptx: Path, out: Path) -> tuple[bool, list[str]]:
    code, text = run([sys.executable, "-X", "utf8", str(HERE / "render_check_lo.py"), "-Pptx", str(pptx), "-OutDir", str(out)], pptx.parent)
    if code == 0 and (out / "shapes.json").exists():
        return True, []
    return False, short(text, 4)


def render(pptx: Path, out: Path) -> tuple[bool, str, list[str]]:
    """描く。戻り値 (成功, 使った道具, 失敗の行)。"""
    bad = []
    if platform.system() == "Windows" and check_env.has_powerpoint():
        ok, bad = render_pp(pptx, out)
        if ok:
            return True, "PowerPoint", []
    ok, bad2 = render_py(pptx, out)
    if ok:
        return True, "PowerPoint を使わない描画（文字の幅が少し違うことがある）", bad
    ok, bad3 = render_lo(pptx, out)
    return ok, "LibreOffice" if ok else "", bad + bad2 + bad3


def run_layout(out: Path, pptx: Path) -> tuple[str, int]:
    """check_layout.py --brief を走らせる。戻り値 (出力, 終了コード)。出力は捨てずに返す（呼ぶ側が必要な行を出す）。"""
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = check_layout.main(str(out / "shapes.json"), str(pptx), brief=True)
    return buf.getvalue().strip(), code
