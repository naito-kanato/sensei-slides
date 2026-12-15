"""意味のない分量の検査と直し（12-09 の輪読版で見つかった所）：近い枚の言い直し・同じ枚を問う確認問題・下線のままの添字・
二重の出典・作業用の名前の出典・表紙のフォルダ名。"""
from pptx import Presentation

import check_layout
import scaffold
import slide_profile
import structures
from zemi import Deck


def _deck(tmp_path, summaries):
    d = Deck(workdir=tmp_path / "build")
    for k, sm in enumerate(summaries, 2):
        s = d.slide("t", summary=sm)
        s.heading(f"見出し{k}")
        s.text(1.0, 2.0, "本文")
    d.save(tmp_path / "d.pptx")
    return Presentation(tmp_path / "d.pptx")


def test_similar_bands_catch_restatement_only(tmp_path):
    prs = _deck(tmp_path, ["熱は I₀ の下がりとして読む", "曲がった I-V は交流を直流のずれに変える",
                           "3つの使い方は、高周波が直流特性に残す跡を読む", "高周波そのものでなく、直流特性に残る跡を読む"])
    twins = structures.similar_bands(prs)
    assert [(i, j) for i, j, _ in twins] == [(3, 4)], twins   # 隣どうしで 0.32（summary の順に1枚目から）
    far = _deck(tmp_path, ["計算するのは正しさでなく、続きのもっともらしさ", "a", "b", "正しさでなく次の言葉のもっともらしさを計算し、選び足している"])
    assert structures.similar_bands(far) == []                # 間が3枚で 0.34：まとめで大事な点をわざと繰り返す（同梱の見本）
    same = _deck(tmp_path, ["3役はどれも、高周波で変わる I-V を直流で読む", "x", "3役はどれも、高周波で変わる I-V を直流で読む"])
    assert [(i, j) for i, j, _ in structures.similar_bands(same)] == [(1, 3)]
    en = _deck(tmp_path, ["The gap closes at the surface", "The gap opens at the edge"])
    assert structures.similar_bands(en) == []                 # 英語は the・at などを除いて比べる


def test_quiz_on_same_slide_is_flagged():
    memo = ("## 1. ゴール\n\n- 言えるようになること（3つまで）：\n  1. A\n  2. B\n\n## 6. 確認問題\n\n### 問題\n"
            "1-1. 式の意味は。〔ゴール1・7枚目〕\n1-2. 同じ式を当てはめると。〔ゴール2・7枚目〕\n1-3. 冒頭の問いに答えよ。〔題の問い〕〔ゴール1・15枚目〕\n"
            "1-4. まとめの意味は。〔ゴール2・15枚目〕\n\n### 解答\n1-1. a〔要素：x／y〕\n1-2. b〔要素：x／z〕\n1-3. c〔要素：p／q〕\n1-4. d〔要素：p／r〕\n")
    msg = " ".join(m for _, _, m in structures.quiz_links(memo))
    assert "1-1・1-2（7枚目）" in msg and "15枚目" not in msg.split("根拠の枚が同じ問題")[1].split("。")[0]


def test_raw_underscore_subscript_is_flagged():
    found = check_layout.RAW_SUB.findall("I₀ のすぐ上の I_b でバイアス、V_D と ν_J、T_m 54 K")
    assert found == ["I_b", "V_D", "ν_J", "T_m"]
    assert check_layout.RAW_SUB.findall("x_{n} と snake_case_name と file_01.md") == []
    assert check_layout.RAW_SUB.findall("電流I_bを流し、V_Dは小さく、ΔR_H が出る") == ["I_b", "V_D", "R_H"]   # 漢字・かなに挟まれても（レビュー）


def test_sources_skip_general_and_work_files():
    hit = lambda t: scaffold.WORK_FILE.search(scaffold.URL.sub(" ", t))   # noqa: E731
    assert hit("`高周波_輪読/00_README.md`「学習者とゴール」") and hit("高周波_輪読/00_README.md") and hit("設計メモmemo.md の3節")
    assert not hit("https://en.wikipedia.org/wiki/Josephson_voltage_standard") and not hit("`教科書.pdf` p.264")
    assert not hit("https://example.org/memo.md")


def test_writer_source_line_dropped_only_when_same(tmp_path):
    (tmp_path / "notes.md").write_text("## 4\nTODO\n\n※ 出典：教科書 p.264 式(8.8)／Dubos, P. et al. PRB 63（2001）\n\n## 5\nTODO\n", encoding="utf-8")
    (tmp_path / "script.md").write_text("## 4\n原稿の文。\n※（出典）教科書 p.264 式(8.8)、しみ出しの長さは Dubos ら\n※（出典）Kittel 固体物理 8版 p.30\n"
                                        "\n## 5\n次の文。\n※（出典）教科書 p.265\n", encoding="utf-8")
    done, left = scaffold.fill_notes(tmp_path, tmp_path / "script.md")
    t = (tmp_path / "notes.md").read_text(encoding="utf-8")
    assert "しみ出しの長さは" not in t          # スクリプトの行と同じ出典 → 外す
    assert "Kittel" in t                       # 表に無い出典 → 残す
    assert "※（出典）教科書 p.265" in t        # スクリプトの行が無い枚 → 残す
    assert done == [4, 5] and not left


def test_cover_name_has_no_folder_underscore():
    p = {"_course": ("高周波_輪読", 1), "オプション": {}}
    assert slide_profile.author(p) == "高周波 輪読"
    p = {"_course": ("ベイズ推定", 5), "オプション": {}}
    assert slide_profile.author(p) == "ベイズ推定（全5回）"


def test_source_line_inside_another_is_dropped():
    memo = ("## 2. 話の順番\n\n## 3. 事実と出典\n\n| # | 事実 | 出典 | 確認 |\n|---|---|---|---|\n"
            "| 1 | a | 教科書 p.264 | 済 |\n| 2 | b | 教科書 8.3節 p.264／Kokkoniemi 2019 | 済 |\n| 3 | c | 一般 | 一般 |\n")
    out = scaffold.note_sources(memo, "要点〔事実1・2・3〕")
    assert len(out) == 1 and "Kokkoniemi" in out[0], out


def test_unit_keeps_slash_units():
    import re
    pick = lambda u: (re.match(r"(?:[^\s（(／、,]|(?<=/)\([^)\s]*\))*", u.strip()).group(0) or "").rstrip("/")   # noqa: E731  scaffold と同じ
    assert pick("zW/√Hz（1 zW＝10⁻²¹ W）") == "zW/√Hz" and pick("W/(m·K)") == "W/(m·K)" and pick("cm（深さ）") == "cm" and pick("km/h") == "km/h"
    import inspect
    assert r"(?<=/)\([^)\s]*\)" in inspect.getsource(scaffold.write)   # build.py を書く所（scaffold/write.py）
