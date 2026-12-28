"""見本の原稿のページ（samples/）が、今のページの部品で作られているかと、試しに開いて止められるか。"""
import hashlib
import sys

import notes_html as nh
import pytest
from paths import REPO

sys.path.insert(0, str(REPO / "tools"))
import try_sample  # noqa: E402


@pytest.mark.parametrize("sample", ["ja", "en"])
def test_sample_page_is_current(sample):
    page = try_sample.sample_page(sample)
    text = page.read_text(encoding="utf-8")
    lang = "English" if page.stem.endswith("_script") else None
    for part in ("page.js", "style.css"):
        assert nh.localize(nh.page_part(part), lang) in text, f"{page.name} は今の {part} で作られていない"


def test_try_sample_copies_and_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(try_sample, "TRY_DIR", tmp_path / "try")
    src = try_sample.sample_page("ja")
    before = hashlib.md5(src.read_bytes()).hexdigest()
    url = try_sample.start()
    try:
        assert url.startswith("http://localhost:")
        assert try_sample.start() == url            # もう動いていれば、そのまま
        assert (tmp_path / "try" / "ja" / src.name).exists()
    finally:
        assert try_sample.stop() == [src.name]
    assert not (tmp_path / "try").exists()
    assert hashlib.md5(src.read_bytes()).hexdigest() == before   # リポジトリの見本は書き換えない
    assert not any(p.is_dir() for p in src.parent.iterdir())     # 見本の隣にコメントの置き場を作らない
