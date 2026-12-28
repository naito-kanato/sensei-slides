"""意味のない分量の検査と直し（12-09 の輪読版で見つかった所）：近い枚の言い直し・同じ枚を問う確認問題・下線のままの添字・
二重の出典・作業用の名前の出典・表紙のフォルダ名。"""
from pptx import Presentation

import check_layout
from zemi import Deck


def _deck(tmp_path, summaries):
    d = Deck(workdir=tmp_path / "build")
    for k, sm in enumerate(summaries, 2):
        s = d.slide("t", summary=sm)
        s.heading(f"見出し{k}")
        s.text(1.0, 2.0, "本文")
    d.save(tmp_path / "d.pptx")
    return Presentation(tmp_path / "d.pptx")


def test_raw_underscore_subscript_is_flagged():
    found = check_layout.RAW_SUB.findall("I₀ のすぐ上の I_b でバイアス、V_D と ν_J、T_m 54 K")
    assert found == ["I_b", "V_D", "ν_J", "T_m"]
    assert check_layout.RAW_SUB.findall("x_{n} と snake_case_name と file_01.md") == []
    assert check_layout.RAW_SUB.findall("電流I_bを流し、V_Dは小さく、ΔR_H が出る") == ["I_b", "V_D", "R_H"]   # 漢字・かなに挟まれても（レビュー）


