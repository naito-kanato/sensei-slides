"""ゼミスライド生成ライブラリ（python-pptx）

テンプレート（既定は同梱の assets/templates/テンプレート1.pptx）のマスターをそのまま使い、
同じ見た目の部品（●見出し・本文・赤字強調・数式・矢印・図・下部の青帯まとめ）を置いていく。

最小例:
    import sys; sys.path.insert(0, r"<skill>/scripts")
    from zemi import Deck, Eq

    deck = Deck(workdir="build")                     # 数式PNGなどの中間ファイル置き場
    deck.title_slide(["3.2 熱力学温度"], author="発表者名")

    s = deck.slide("3.2 熱力学温度", summary="熱力学温度はカルノー・サイクルの熱量比で定義")
    s.heading("熱力学温度（ケルビン目盛）")
    s.at(1.0, 1.95)                                   # ここから下へ流し込み
    s.p("理想熱機関（カルノー・サイクル）で出入りする熱量に基づく")
    s.peq(r"\\frac{T_1}{T_2}=\\frac{Q_1}{Q_2}")
    s.p("{r:作業物質によらない}温度目盛")
    s.image("figs/carnot.png", x=7.6, y=1.3, w=5.0)
    s.notes("話す内容…")
    deck.save("out.pptx")

テキストの簡易マークアップ（入れ子可）:
    {r:赤字}  {u:下線}  {b:太字}  {i:イタリック(変数用, Times)}  {c:青字}  {ru:赤＋下線}
    ^{上付き}  _{下付き}      例: "^{3}He-^{4}He混合液", "pH_{2}", "{i:T}_{c}"
    改行 \\n で段落を分ける（元スライドと同じく1行=1段落、折り返しは自分で入れる）
    リテラルの { } ^ _ は \\{ \\} \\^ \\_ で書く

そのほかの部品:
    s.oval(x, y, w, h)                       図の注目点に重ねる赤い輪（塗りなし。過去の輪読のデッキの形）
    s.defs(x, y, [("γ", "表面張力"), ("ρ", "液体の密度")])   数式の右に変数の定義を縦に（過去の輪読のデッキの形）
    deck.title_slide([英題1行目, 英題2行目], subtitle="和訳", author="著者名", bold=False)   論文の表紙（過去の論文紹介のデッキの形）

本文の形の部品（references/structures.md。構成案の「本文の形」の列で枚ごとに選ぶ）:
    s.lead(["前提1", "前提2"], "帰結")            前提 ⇒ 帰結（最後の行が「⇒ 赤字」）
    s.block("アトキンス効果：", ["説明1", "説明2"], then=None)   ラベル＋字下げの説明
    s.develop("臨界速度以下：\\n抵抗なし", "{r:輸送率は一定}")    横の太矢印で展開（左＝条件・前、右＝結果・次）
    s.lead_down("背景・問題", "目的・結論")         縦の矢印で結論へ（結論は淡い橙の囲み）
    s.cases([("T > T_λ", "説明"), ("T < T_λ", "説明")])  条件の場合分け（灰色の囲み）
    s.ask("〜ではないのか？", "〜により否定")       問い → 答え
    s.numbered(["手順1", "手順2"])                 番号の手順
図解の型の部品:
    s.cards([("見出し", "説明"), ...], layout="row"|"grid"|"steps"|"cycle")   並列カード・格子・段違いの順序・循環
    s.tree("大分類", ["小分類1", "小分類2"])        ツリー（分類・階層）
    s.before_after(("従来", [...]), ("この研究", [...]), value="誤差 1/3")   前後を並べ、差を1つの数で
    s.pair("figs/a.png", "figs/b.png", labels=["条件 A", "条件 B"], values=["誤差 2.0", "誤差 6.8"])
    s.callout((点のx, 点のy), (箱のx, 箱のy), "解釈")   図の注目点への吹き出し
    deck.section(2, "結果")                         区切りの枚（全面の色）
    deck.build_up(title, heading, items)            項目を1つずつ足していく枚（漸進表示）

中身の置き場（どれも `from zemi import 名前` で使える。前の zemi.py 1つのファイルと同じ名前）:
    dims.py      寸法・色 C・テンプレートの見た目の設定・Box
    markup.py    簡易マークアップ（Run・parse_markup）
    fit.py       文字を測る（Meter）・折り返し（wrap_to・wrap_fit・fold_jp）
    eq.py        数式（Eq）
    layouts.py   レイアウトの選び方・結論の置き場の見分け（has_conclusion）
    slide/       1枚（Slide）。部品は base（文字・流し込み）・shapes（図形・表・流れ図）・figures（図の置き方）・
                 forms（本文の形）・diagrams（図解の型）・fitcheck（組む時点の検査）の mixin
    deck.py      デッキ（Deck）
    autofix.py   組む段の自動の直し（下付き・本文の行末の「。」・原稿の図の向き・語の途中の改行。Deck.save が呼ぶ）
"""
from __future__ import annotations

from .dims import SKILL_DIR, TEMPLATE, SLIDE_W, SLIDE_H, BAND_TOP, CONTENT_BOTTOM, HEADING_POS, BODY_X, BOX_TOP, MESSAGE_POS, TABLE_NAMES, C, _C_DEFAULTS, template_style, PALETTE_FILE, palettes, recolor, contrast, _recolor_slide_number, body_area, apply_template_colors, BODY_PT, Box  # noqa: F401
from .markup import FLAG_STYLES, Run, parse_markup, split_lines  # noqa: F401
from .fit import _RC, _sys, _LB, _FONTS, _WIN, _FONT_FILES, _font, _is_ea, _pil_width, INSET_X, INSET_Y, LINE_FACTOR, line_height_in, fill_runs, Meter, _METER_DEFAULT, _meter, text_width_pt, line_extent_pt, _BREAK_AFTER, _PARTICLES, _NO_START, _NO_END, _MARKS, _split_runs, _strip_runs, _latin, wrap_runs, _cont_indent, _RULES, _rule, FOLD_CUT, fold_jp, wrap_fit, wrap_to  # noqa: F401
from .eq import Eq, EQ_SCALE, render_eq  # noqa: F401
from .layouts import slide_texts, has_conclusion, CONTENT_LAYOUT_NAMES, TITLE_LAYOUT_NAMES, PLAIN_LAYOUT_NAME, PLAIN_MARK, _PH_MINOR, band_placeholder_idx, pick_layouts  # noqa: F401
from .slide.figures import BESIDE_MAX_W, need_width_hint, source_font, readable_width  # noqa: F401
from .slide import Slide  # noqa: F401
from .deck import Deck  # noqa: F401


def __getattr__(name):
    """いま組んでいるデッキの Meter（Deck が作るたびに変わるので、fit から読む）。"""
    if name == "_METER":
        from . import fit
        return fit._METER
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
