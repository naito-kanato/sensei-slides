"""骨組みの入口（コマンドの形は前と同じ）：

    python <skill>/scripts/scaffold.py <work> [--force | --merge | --try NN | --source <資料> | ...]

中身は scaffold/（同じ名前のフォルダ。import scaffold はフォルダのほうを読む）。使い方は scaffold/__init__.py の冒頭（引数なしで出る）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scaffold  # noqa: E402  フォルダ（パッケージ）のほう

if __name__ == "__main__":
    sys.exit(scaffold.main())
