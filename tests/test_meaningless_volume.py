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
    assert [(i, j) for i, j, _ in twins] == [(3, 4)], twins   # 3・4枚目（1枚目は表紙なし。summary の順に1枚目から）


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


def test_sources_skip_general_and_work_files():
    assert scaffold.WORK_FILE.search("`高周波_輪読/00_README.md`「学習者とゴール」")
    assert scaffold.WORK_FILE.search("memo.md の3節")
    assert not scaffold.WORK_FILE.search("https://en.wikipedia.org/wiki/Josephson_voltage_standard")


def test_writer_source_line_dropped_when_script_adds_one():
    body = "原稿の文。\n※（出典）教科書 p.264 式(8.8)\n※（メモ）作り手のメモ\n"
    assert scaffold.WRITER_SRC.sub("", body) == "原稿の文。\n※（メモ）作り手のメモ\n"
    assert scaffold.SRC_LINE.search("TODO\n\n※ 出典：教科書 p.264")


def test_cover_name_has_no_folder_underscore():
    p = {"_course": ("高周波_輪読", 1), "オプション": {}}
    assert slide_profile.author(p) == "高周波 輪読"
    p = {"_course": ("ベイズ推定", 5), "オプション": {}}
    assert slide_profile.author(p) == "ベイズ推定（全5回）"
