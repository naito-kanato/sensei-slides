import hashlib
import json
import sys

import pytest

from paths import REPO, SKILL

sys.path.insert(0, str(REPO / "tools"))
import try_sample  # noqa: E402
import notes_html as nh  # noqa: E402


@pytest.mark.parametrize("key", sorted(try_sample.SAMPLES))
def test_sample_page_is_current(key):
    page = try_sample.sample_page(*key)
    assert page.exists(), f"{page.name} が無い（python tools/make_samples.py）"
    text = page.read_text(encoding="utf-8")
    ja = key[1] == "ja"
    lang = None if ja else "English"
    for part in ("page.js", "style.css"):
        assert nh.localize(nh.page_part(part), lang) in text, f"{page.name} は今の {part} で作られていない（python tools/make_samples.py）"
    assert json.dumps(nh.WORDS_JA if ja else nh.WORDS_EN, ensure_ascii=False) in text, f"{page.name} の画面の言葉が古い"
    assert 'data-mode=""' in text            # ふだんの形（ライブで書き、ファイルで開くと読むだけ）


def test_try_sample_copies_and_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(try_sample, "TRY_DIR", tmp_path / "try")
    src = try_sample.sample_page("talk", "ja")
    before = hashlib.md5(src.read_bytes()).hexdigest()
    url = try_sample.start("talk", "ja")
    try:
        assert url.startswith("http://localhost:")
        assert try_sample.start("talk", "ja") == url            # もう動いていれば、そのまま
        copy = tmp_path / "try" / "talk-ja" / src.name
        assert copy.exists()
    finally:
        assert try_sample.stop() == ["talk-ja"]
    assert not (tmp_path / "try").exists()
    assert hashlib.md5(src.read_bytes()).hexdigest() == before   # リポジトリの見本は書き換えない
    assert not any(p.is_dir() for p in src.parent.iterdir())     # 見本の隣にコメントの置き場を作らない


