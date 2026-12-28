from pptx import Presentation

from zemi import Deck


def test_cards_can_carry_a_big_value(tmp_path):
    d = Deck(workdir=tmp_path / "build")
    s = d.slide("型", summary="カード")
    s.heading("カード")
    box = s.cards([("質量", "合体の前と後", "36+29 → 62"), ("距離", "約 13億光年", "410 Mpc")])
    vals = [sh for sh in s.slide.shapes if sh.name.startswith("カードの値")]
    assert len(vals) == 2 and all(box.y < v.top / 914400 < box.bottom for v in vals)


def test_compare_below_two_blocks_fits_above_the_page_number(tmp_path):
    # ベンチプレス講座の7枚目：塊2つの下に3行ずつの比較を置くと、ページ番号にかかっていた
    d = Deck(workdir=tmp_path / "build")
    d.title_slide(["比較の高さ"])
    s = d.slide("型", summary="握りを広げると肩の力が増えた")
    s.heading("広げすぎの壁")
    s.block("比べた握り：", ["肩峰間距離の1・1.5・2倍"])
    s.block("肩の力：", ["広いほど増加、最大は1.5→2倍"])
    bottoms = s.compare(("握り1.5倍", ["握り幅は肩峰間の1.5倍", "肩関節の力は基準", "肩鎖関節の力は基準"]),
                        ("握り2倍", ["握り幅は2倍", "肩関節の力が増える", "肩鎖関節の力が増える"]), y=s.cur_y + 0.3)
    texts = [b for k, b in s.boxes if k == "text"]
    assert max(b.bottom for b in texts) <= d.content_bottom
