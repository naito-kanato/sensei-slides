"""テストが使う場所（定義はここだけ）。スキル（入れる人に届く物）は skills/sensei-slides/ に、
README・CHANGELOG・docs・tools・tests はリポジトリの一番上にある。"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills" / "sensei-slides"
