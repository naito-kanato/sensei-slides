"""大きな数字（範囲・単位・限定まで）と、原稿から読み上げない物を外す所。"""
import pytest
from pptx import Presentation

from zemi import Deck


def test_key_message_falls_back_to_number_and_unit_when_too_wide(tmp_path):
    """全体が横の場所に入らないときだけ、数字＋単位を大きく出し、全体は説明の頭に回す（限定を落とさない）。"""
    d = Deck(workdir=tmp_path / "build")
    d.title_slide(["大きな数字"])
    s = d.slide("型", summary="入る"); s.heading("入る"); s.key_message("60〜90%程度以上", "南海トラフ", short="60〜90%")
    long_ = "約1,234,567,890,123億円程度以上"
    s = d.slide("型", summary="入らない"); s.heading("入らない"); s.key_message(long_, "例", short="1,234,567,890,123億円")
    out = tmp_path / "km.pptx"
    d.save(out)
    slides = list(Presentation(out).slides)[1:]
    texts = [{sh.name: sh.text_frame.text for sh in sl.shapes if sh.has_text_frame} for sl in slides]
    assert texts[0]["大きな数字"] == "60〜90%程度以上" and texts[0]["大きな数字の説明"] == "南海トラフ"
    assert texts[1]["大きな数字"] == "1,234,567,890,123億円" and texts[1]["大きな数字の説明"].startswith(long_)


