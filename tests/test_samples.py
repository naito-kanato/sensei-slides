"""見本の原稿のページ（samples/）と、それを試す道具（tools/try_sample.py）・見本を組む道具（scripts/build_example.py）。

- samples/ に、README が指す見本のページ（日英の発表・講座）がそろい、今のページの部品（page.js・style.css・画面の言葉）で作られている
  （部品を直したのに作り直し忘れると、README から開く見本が古い画面のまま。直したら python tools/make_samples.py）
- try_sample.py は、見本を一時のフォルダに写してライブで開き、止められる。リポジトリの見本は書き換えない
- build_example.py は、スキルのフォルダの中には組まない
"""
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


def test_build_example_refuses_inside_skill():
    sys.path.insert(0, str(SKILL / "scripts"))
    import build_example
    with pytest.raises(SystemExit) as e:
        build_example.main(["zemi", "--out", str(SKILL / "examples" / "x")])
    assert "スキルのフォルダの中" in str(e.value)
