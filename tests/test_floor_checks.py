"""悪い回の底上げ：表紙の道筋・ゴールの話題の図・解答の理由・入口の経験（同じ版でも1本ごとに出来が揺れ、下振れの回に共通した抜け）。"""
from pptx import Presentation

from zemi import Deck

HEAD = "| # | ●見出し | 前の枚から | 青帯（結論） | 図で見せるもの | 本文の要点 | 役割 |\n|---|---|---|---|---|---|---|\n"


def memo(rows, goals=("翼が揚力を受けるしくみを言える", "乱気流で機内に起きることを説明できる"), road=None, quiz=""):
    g = "".join(f"  {i}. {x}\n" for i, x in enumerate(goals, 1))
    r = f"- 道筋：{road}\n" if road else ""
    return (f"# 設計メモ：第1回 X\n\n## 1. この回のゴールと前提\n\n- 言えるようになること（3つまで）：\n{g}{r}\n"
            f"## 2. 話の順番\n\n{HEAD}{rows}\n## 6. 確認問題と模範解答\n\n{quiz}\n## 7. 次\n")


BODY = "".join(f"| {n} | 見出し{n} | — | 青帯{n} | 違い：比較：A（a）と B（b） | 要点{n} | 本文 |\n" for n in range(2, 9))


def test_roadmap_goes_on_the_cover(tmp_path):
    d = Deck(workdir=tmp_path / "build")
    d.title_slide(["第1回 飛行機はどうやって空を飛ぶのか"], author="飛行機（全1回）",
                  roadmap=["よく聞く説明を確かめる", "空気を曲げる", "離陸と乱気流"])
    d.title_slide(["第2回 長い道筋"], author="X",
                  roadmap=["いちばん長い段の名前その一", "いちばん長い段の名前その二", "いちばん長い段の名前その三", "四"])
    d.save(tmp_path / "c.pptx")
    covers = list(Presentation(tmp_path / "c.pptx").slides)
    road = [[sh.text_frame.text for sh in s.shapes if sh.name == "道筋"] for s in covers]
    assert road[0] == ["今日の道筋", "よく聞く説明を確かめる", "空気を曲げる", "離陸と乱気流"]   # 点と線の道筋（点の下に段の名前）
    assert sum(sh.name == "道筋の点" for sh in covers[1].shapes) == 4
    assert any("\n" in t for t in road[1])                           # 段の幅に入らない名前は折る


def test_box_text_breaks_after_particles():
    """箱の文は、箱の中の幅で、助詞・語の切れ目の後ろで折る（「〜の／で入れない」にしない）。印のある文はそのまま。"""
    from zemi import fold_jp
    assert fold_jp("蒸気で破裂しうるので入れない", 3.0, 18) == "蒸気で破裂しうるので\n入れない"
    assert fold_jp("向きを変え続けて揺れる", 1.6, 18) == "向きを変え\n続けて揺れる"
    assert fold_jp("{r:赤字}を含む長い長い長い文", 1.0, 18) == "{r:赤字}を含む長い長い長い文"


