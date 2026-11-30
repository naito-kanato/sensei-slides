"""本文の折り返しと見た目の階層（linebreak.py・scaffold の設計メモの書き方・zemi の「⇒ 帰結」）。

2026-11-30：講座のスライドが「語の途中で折れる」「事実を、でつないだ塊」「⇒ の結論が3行とも赤」で読みにくかった。
"""
import linebreak as L
import scaffold


def lines(t, lim=18):
    return L.wrap(t, lim).split("\n")


def test_no_break_inside_words_and_units():
    for t in ["動く c 電子（広いバンド）と動かない f 電子（平らなバンド）を混成 V でつなぎ、f にだけ同じ場所の反発 U",
              "上ゲートに 5 mV の交流、下ゲートに届く分が浸透容量 Cp",
              "R19,46 は約10.3 kΩ、R98,46 は約5.2 kΩ、R12,46 は逆符号。実測とほぼ一致"]:
        ls = lines(t)
        assert len(ls) >= 2
        assert L.bad_breaks(ls) == [], ls
        assert "".join(x.strip("　") for x in ls).replace(" ", "") == t.replace(" ", "")


def test_rank_examples():
    assert L.break_rank("約10.3 kΩ", 6) == -1           # 数と単位
    assert L.break_rank("動かない f 電子", 6) == -1      # 短い記号と次の語
    assert L.break_rank("R98,46", 4) == -1               # 英数の中のコンマ
    assert L.break_rank("下ゲートに届く", 4) == 0         # 助詞の前
    assert L.break_rank("下ゲートに届く", 5) == 2         # 助詞の後ろ
    assert L.break_rank("交流、下", 3) == 3               # 読点の後ろ


def test_hanging_indent():
    assert L.hang("⇒ 結論") == "　 "
    assert L.hang("⇒結論") == "　"
    assert L.hang("・項目") == "　"
    assert L.hang("読み方：左端＝帯") == "　" * 4
    ls = lines("読み方：左端＝帯絶縁体、右へ行くほど U が大きい、上の線ほどエネルギーが高い")
    assert all(x.startswith("　" * 4) for x in ls[1:])


def test_bad_breaks_finds_particle_at_line_start():
    assert L.bad_breaks(["上ゲートに 5 mV の交流、下ゲート", "に届く分が浸透容量 Cp"])
    assert L.bad_breaks(["R19,46 は約10.3 kΩ、R98,46", "は約5.2 kΩ"])
    assert not L.bad_breaks(["長さ 7.5 µm×300 nm", "10.5 µm×250 nm"])   # 行ごとの項目は数えない
    assert not L.bad_breaks(["・R19,46 約10.3 kΩ", "・R98,46 約5.2 kΩ", "⇒ 予言どおり"])   # 「・」「⇒」の行は新しい項目


def test_memo_sub_items_and_bold():
    w = lambda t: t   # noqa: E731
    assert scaffold.sub_lines("R19,46 約10.3 kΩ｜R98,46 約5.2 kΩ｜R12,46 は逆符号", w) == ["・R19,46 約10.3 kΩ", "・R98,46 約5.2 kΩ", "・R12,46 は逆符号"]
    assert scaffold.sub_lines("1つだけ", w) == ["1つだけ"]
    assert scaffold.bold("**f 電子**と**c 電子**") == "{b:f 電子}と{b:c 電子}"
    code = "\n".join(scaffold.form_code("ラベル", ["予言：R19,46 約10.3 kΩ｜R98,46 約5.2 kΩ"]))
    assert '"・R19,46 約10.3 kΩ", "・R98,46 約5.2 kΩ"' in code


def test_then_red_only_when_short_or_marked():
    import zemi

    class D:
        sp = "　"
    s = zemi.Slide.__new__(zemi.Slide)
    s.deck = D()
    assert s._then("縁が流れる") == "⇒ {r:縁が流れる}"
    long_ = "V が自明なら KI へ滑らかに、トポロジカルなら相転移を経て TKI へ"
    assert "{r:" not in s._then(long_)
    assert s._then("前置き、{r:決め手}") == "⇒ 前置き、{r:決め手}"
    assert s._then("一行目\n二行目") == "⇒ {r:一行目\n　 二行目}"
    assert L.break_rank("14 T・νf", 5) == 0   # 記号どうしの中点では折りにくく
