"""数式（matplotlib mathtext, Computer Modern で PNG 化）。"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


# ---- 数式（matplotlib mathtext, Computer Modern で PNG 化） -------------------------
@dataclass
class Eq:
    latex: str
    color: str | None = None
    size: float | None = None


EQ_SCALE = 1.1  # 同じptでもCMはArialより小さく見えるので少し大きめに


def render_eq(latex: str, size: float, color: str, outdir: Path, dpi: int = 600):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import mathtext, rcParams
    from matplotlib.font_manager import FontProperties
    # Computer Modern（LaTeX風）。ただし cm の \oint は崩れるので STIX に切り替える
    rcParams["mathtext.fontset"] = "stix" if r"\oint" in latex else "cm"
    outdir.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"{latex}|{size}|{color}|{dpi}|{rcParams['mathtext.fontset']}".encode()).hexdigest()[:12]
    path = outdir / f"eq_{key}.png"
    if not path.exists():
        mathtext.math_to_image(f"${latex}$", str(path), prop=FontProperties(size=size),
                               dpi=dpi, format="png", color="#" + color)
    with Image.open(path) as im:
        w, h = im.size
    return path, w / dpi, h / dpi
