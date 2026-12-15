"""根の担当が「## 根」を書いた直後（手当ての前）に、根の行だけを検査する。

芯が手当てで何枚にも写される前に、芯の1行で直せるうちに止める
（芯の無い根・根の数。芯の範囲を限る言い切りの語は △ で並べる）。

使い方: python check_roots.py <作業フォルダ>
  講座は memo_review.md、発表は outline_review.md の「## 根」を見る。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_outline as co  # noqa: E402

REVIEWS = ("memo_review.md", "outline_review.md")


def find_review(work: Path):
    for name in REVIEWS:
        p = work / name
        if p.exists():
            return p
    return None


def main(argv=None):
    import report
    argv, full = report.take_all(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print(__doc__)
        return 2
    work = Path(argv[0]).resolve()
    rv = find_review(work)
    if rv is None:
        print(f"[ERROR] {work} に {' か '.join(REVIEWS)} が無い")
        return 1
    res = co.root_check(rv.read_text(encoding="utf-8"))
    report.show(res, full)
    bad = sum(m == "✘" for m, _, _ in res)
    print("\n" + (f"✘ が {bad} 件。「## 根」の行だけを直して、もう一度走らせる" if bad
                  else "根の行はよい。手当て（②）へ（測るだけの回は③の検査へ）") + f"（{rv.name}）")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
