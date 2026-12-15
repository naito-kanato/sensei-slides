"""描画の検査の入口（コマンドの形は前と同じ）：

    python check_layout.py render/shapes.json [deck.pptx] [--template 自分のテンプレート.pptx] [--brief]

中身は check_layout/（同じ名前のフォルダ。import check_layout はフォルダのほうを読む）。説明は check_layout/__init__.py の冒頭。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_layout  # noqa: E402  フォルダ（パッケージ）のほう

if __name__ == "__main__":
    sys.exit(check_layout.cli(sys.argv[1:]))
