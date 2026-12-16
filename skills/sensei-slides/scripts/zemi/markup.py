"""文字の簡易マークアップ（{r:赤字} など）を Run の並びに。"""
from __future__ import annotations

from dataclasses import dataclass

from .dims import C


# 色は C の名前で持ち、読むときに引く（テンプレートの色 apply_template_colors が {r:} にも効くように）。{a:} は主色（見出し・カードの見出し）
FLAG_STYLES = {"r": ("color", "RED"), "c": ("color", "BLUE"), "u": ("u", True),
               "b": ("b", True), "i": ("i", True), "g": ("color", "GRAY"), "a": ("color", "BAND")}


# ---- マークアップ解析 ------------------------------------------------------------
@dataclass
class Run:
    text: str
    color: str | None = None
    u: bool = False
    b: bool = False
    i: bool = False
    baseline: int = 0  # 30000=上付き, -25000=下付き


def parse_markup(s: str, base: Run | None = None) -> list[Run]:
    """'{r:赤}^{3}He' のような文字列を Run のリストにする（入れ子可）。"""
    base = base or Run("")
    out: list[Run] = []
    buf = []

    def flush(style):
        if buf:
            out.append(Run("".join(buf), style.color, style.u, style.b, style.i, style.baseline))
            buf.clear()

    def find_close(k):
        depth = 0
        while k < len(s):
            ch = s[k]
            if ch == "\\":
                k += 2
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                if depth == 0:
                    return k
                depth -= 1
            k += 1
        raise ValueError(f"閉じ括弧 }} が足りません: {s!r}")

    k = 0
    while k < len(s):
        ch = s[k]
        if ch == "\\" and k + 1 < len(s):
            buf.append(s[k + 1]); k += 2; continue
        if ch in "^_" and k + 1 < len(s) and s[k + 1] == "{":
            end = find_close(k + 2)
            flush(base)
            st = Run("", base.color, base.u, base.b, base.i, 30000 if ch == "^" else -25000)
            out.extend(parse_markup(s[k + 2:end], st))
            k = end + 1; continue
        if ch == "{":
            colon = s.find(":", k)
            flags = s[k + 1:colon] if colon > 0 else ""
            if colon > 0 and flags and all(f in FLAG_STYLES for f in flags):
                end = find_close(colon + 1)
                flush(base)
                st = Run("", base.color, base.u, base.b, base.i, base.baseline)
                for f in flags:
                    attr, val = FLAG_STYLES[f]
                    setattr(st, attr, getattr(C, val) if attr == "color" else val)
                out.extend(parse_markup(s[colon + 1:end], st))
                k = end + 1; continue
        buf.append(ch); k += 1
    flush(base)
    return out


def split_lines(runs: list[Run]) -> list[list[Run]]:
    lines: list[list[Run]] = [[]]
    for r in runs:
        parts = r.text.split("\n")
        for j, part in enumerate(parts):
            if j > 0:
                lines.append([])
            if part:
                lines[-1].append(Run(part, r.color, r.u, r.b, r.i, r.baseline))
    return lines
