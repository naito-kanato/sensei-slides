"""render_check.ps1 が書いた shapes.json（PowerPoint実描画の座標）を検査する。
render_check_py.py（PowerPoint を使わない描画。"engine": "python"）の shapes.json も、PowerPoint と同じ基準で見る
（文字の範囲を PowerPoint に合わせて計算しているので。LibreOffice の描画（"engine": "libreoffice"）だけ、間隔と下端をゆるめて見る）。

    python check_layout.py render/shapes.json [deck.pptx] [--template 自分のテンプレート.pptx]

検出するもの（ERROR は必ず直す、WARN は画像を見て判断）:
  ERROR  スライド外へのはみ出し / 青帯への侵入 / 要素どうしの重なり / タイトル・青帯まとめの折り返し
         本文と図・表の間隔が狭い（横に並ぶ本文の右端と図の左端が 0.4 in 未満）
         TODO が残っている（スライドの文字・図の中の文字。scaffold が置いた印を中身に書き換えていない）
  WARN   要素の間隔が詰まりすぎ / 左右の余白不足 / 図形内テキストの自動折り返し
         本文の文字量が目安を超えている（140字超 または 8行超。目安は 80〜120字。170字超・10行超は「多すぎる」。
         講座（確認問題の枚があるデッキ）は目安 100〜150字・180字超 10行超で目安超え・210字超 12行超で多すぎる）
         1行が長い（図・表の横では全角22字超（目安18〜20字）、図がなければ25字超）
         ※ 確認問題・解答・やり取り・添削のスライド（●見出しで判定）と、表紙・区切り（●見出しが無い）には文字量と行長の目安を当てない
         ※ 日本語でないデッキ（設定の「言語」。pptx の言語の印で見分ける）は、字数を全角に直した幅で数える（半角の字・空白は0.5）。
           体言止め・動詞で終わる行の検査は日本語だけ。ほかの言語は、文の終わりの記号（. 。 !）で終わる行を文章調として数える
         図を縮小して置いている（描いた幅より置いた幅が 5% 以上小さい → 図の文字が目安より小さくなる）
         下が空いている（本文の最下端が y 4.5 in より上で、図も表もない → 2枚を1枚にまとめるか、行間を広げて縦に配分）
         図が無い（●見出しのある本文のスライドに、図・表・大きな数字・比較のどれも無い）
         図が小さい（図の描いてある範囲＝画像の白でない部分の外枠と図形の合計が、スライドの 8% 未満）
         図の下が空いている（横に置いた図の下端（注記を含む）から帯までが 2.5 in より空いている）
         ※ 枠を大きく置いても、中の絵が小さい・まばらなら小さいと数える（過去の講座で、幅5inの枠に細い線1本の図が続き、
           どの検査も通ったのに下半分が空いて見えた反省）

構造（テンプレート）の形に合わせた検査（デッキの pptx のレイアウトから構造を見分ける。下の「テンプレートの形」の節）:
  ERROR  本文・図が本文の場所からはみ出す（左は本文・見出しの左端、右はページの余白 0.4 in、下は area.bottom。図は描いてある範囲で測る）
         上の見出しの領域（タイトルの枠・上の線や帯・結論の一文の行）にかかる / 飾り（左の細い帯・下の帯の線や地）に重なる
         柱からはみ出す文（柱の中で始まり text_right を越える） / 図が柱の縁をまたぐ / 表紙の題が柱の縁をまたぐ
         タイトルが枠に収まらない / 結論の一文が2行・右にはみ出す / 柱の結論の線が●見出しにかかる / 上の見出しの領域が本文の上端を越える
         ページ番号に重なる / テンプレートそのものの寸法の食い違い（タイトルの枠の高さ・結論の一文の行と線・帯と本文の下端など）
  WARN   図が柱の中にある / ページ番号の文字が下の帯の色に埋もれる（明暗差 3:1 未満）

最後に、スライドごとの一覧（字数・行数・最長行・図との間隔・図の縮尺）を必ず出す。
**ERROR 0 は「収まっている」という意味でしかない。** 一覧の値を目安（80〜120字、講座は 100〜150字・図の横は1行20字・間隔 0.4 in 以上・縮尺 1.0）に
寄せるところまでが描画確認（過去の質問回答デッキで、文章調・1行23〜26字のまま上限に収まるのを合格扱いにした反省）。

図の注目点に重ねる輪（zemi/ の s.oval、名前「注目の輪」）は図と重なるのが役目なので、重なり検査から外す。

文字量は「本文のテキストボックス」（18pt以上。●見出し・タイトル・青帯・表のセル・小さな注記は除く）で数える。
図の縮尺は pptx を python-pptx で開き、画像のピクセル数と dpi から「描いた幅」を出して「置いた幅」と比べる
（dpi が 100 未満の画像＝教科書の切り出しなどは比べない）。
"""
# 中身の置き場（どれも import check_layout のあと check_layout.名前 で使える。前の check_layout.py 1つのファイルと同じ名前。コマンドは前と同じ scripts/check_layout.py から）:
#   settings.py     基準の値と、デッキごとに変わる設定 cfg（言語・本文の量の目安）
#   shapes.py       形の判定（本文か図か・確認問題や表紙の枚か・箱の型の決まり）
#   text.py         字数と文の形（本文の量・文章調・文の塊の数・指し方）
#   pptx_checks.py  pptx を読む付け足しの検査（図の字の大きさ・原稿・流れ図・印・下線・確認問題など）
#   template.py     テンプレートの構造の検査
#   __init__.py     main（shapes.json を読んで全部を見る）
import json
import re
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # scripts/（language.py・linebreak.py などの置き場）
import language as LG
import linebreak as LB  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):  # cp932 の端末でも 𝑑 などの数式文字で落ちないように
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from .settings import PT, BAND_TOP, MARGIN, LO_GAP_SHIFT, COURSE_AMOUNT, TALK_AMOUNT, LINE_MAX_BESIDE_FIG, LINE_MAX, FIG_GAP_MIN, FIG_GAP_MIN_LO, LO_BOTTOM_TOL, FIG_GAP_BELOW_MIN, PIC_SCALE_MIN, RASTER_FONT_MIN, FIG_FONT_MIN, TABLE_FONT_MIN, TABLE_CELLS_MAX, TABLE_NAMES, TABLE_CELL_NAMES, EMPTY_BOTTOM, FIG_MIN_H, UNDERLINE_MAX, FIG_AREA_MIN, FIG_EMPTY_BELOW, INK_WHITE, MSO_AUTOSHAPE, MSO_GROUP, MSO_PICTURE, MSO_TEXTBOX, MSO_TABLE, PH_TITLE, PH_BODY, PH_SLDNUM, PH_CENTER_TITLE, Settings, cfg  # noqa: E402,F401
from .shapes import rect_of, CONTENT_SKIP, content_chars, rect_area, inter, label, is_ring, TEXT_SHAPE_NAMES, LABEL_NAMES, BODY_SHAPE_NAMES, is_figure, is_body, paragraphs, is_qa_slide, is_cover_slide, shape_rect, below_gap, beside, NOBAND_BOTTOM, BOX_NAMES, BOX_SOLID, BOX_FILL_H, BOX_FILL_W, BOX_AREA_MIN, COMPARE_MIN_LINES, BOX_MANY, BOX_MANY_FLOW, BOX_WIDE, BOX_SMALL_EACH, BOX_NOT, EMPTY_BELOW_NOBAND, HEADER_SHAPES, is_course_deck  # noqa: E402,F401
from .text import body_amount, SENTENCE_END, QUOTED, unquoted, sentence_lines, VERB_END, verb_lines, UNIT_ONE, UNIT_KNOWN, UNITS_WARN, UNITS_MAX, UNIT_PART_TEXT, text_units, WHERE_WORDS, where_mismatch, unit_lines, BLOCK_ONE_LONG, BLOCK_LONELY, NUM_RE, DUP_NUMS_MIN, QA_ITEM_MAX, QA_SIZE_MIN, _nums, fit_hint, over_target, unit_msgs, box_msgs  # noqa: E402,F401
from .pptx_checks import picture_scales, picture_fonts, figure_texts, glyph_pt, notes_texts, notes_where_mismatch, FLOW_READ, FLOW_FIG_WORD, OTHER_SLIDE, INNER_READ, FLOW_MIN_ARROWS, flow_reading, TODO_MARK, todo_left, raster_fonts, SOURCE_NOTE, SUP, RAW_SUB, text_marks, underlines, quiz_problems, is_red, red_counts, plain_slides, picture_ink, ink_of, _ink_row, visible_rect, band_slides, stale_slides  # noqa: E402,F401
from .template import EMU_PT, TEMPLATE_DIR, EDGE_TOL, RIGHT_TOL, PAGE_MARGIN, TOUCH, NUM_CONTRAST_MIN, NAV_BOTTOM, _BOX_TOP, _MESSAGE_POS, BOX_TOP_PT, _emu_rect, _fill_rgb, _decorations, _srgb, layout_geometry, _signature, _SIGNATURES, _template_signatures, area_pt, template_geometry, is_region, deco_kinds, frame_of, contrast, _is_mark_heading, is_message, template_problems, template_checks  # noqa: E402,F401
from .settings import MUTABLE  # noqa: E402


def main(path, pptx_path=None, template=None, lang=None, brief=False):
    """brief（--brief）：スライドごとの一覧は直す所（「←」の行）だけを出し、字数のまとめを省く。make_deck.py が使う（会話を短く保つ）。"""
    data = json.load(open(path, encoding="utf-8-sig"))
    W, H = data["slideWidth"], data["slideHeight"]
    shapes = data["shapes"]
    if isinstance(shapes, dict):
        shapes = [shapes]
    cfg.use(COURSE_AMOUNT if is_course_deck(shapes, data["slides"]) else TALK_AMOUNT)   # 同じ処理で前のデッキの値を残さない
    pptx_path = pptx_path or data.get("pptx")
    cfg.LANG = LG.lang_name(lang) if lang else LG.deck_language(pptx_path if pptx_path and Path(pptx_path).exists() else None,
                                                            Path(path).resolve().parent.parent)
    if not LG.is_japanese(cfg.LANG):
        print(f"（言語：{cfg.LANG}。字数は全角に直した幅で数える：半角の字・空白は0.5。目安の数は日本語と同じ。"
              "体言止め・動詞止めの検査はせず、文の終わりの記号で終わる行を文章調として数える）")
    stale = stale_slides(pptx_path, data, shapes) if pptx_path and Path(pptx_path).exists() else []
    if stale:
        print(f"[ERROR] 描画結果が今の pptx と食い違う（スライド {', '.join(map(str, stale[:10]))}）: "
              + ("pptx を作り直したあとに描き直していない。make_deck.py をもう一度走らせる" if data.get("engine") == "python" else
                 "PowerPoint が古い版を開いた。render_check.ps1 をやり直す（一時フォルダの複製から開く版か確かめる）"))
    scales = picture_scales(pptx_path, shapes)
    pic_fonts = picture_fonts(pptx_path)
    raster = raster_fonts(pptx_path) if pptx_path and Path(pptx_path).exists() else {}
    notes = notes_texts(pptx_path) if pptx_path and Path(pptx_path).exists() else {}
    fig_txt = figure_texts(pptx_path) if pptx_path and Path(pptx_path).exists() else {}
    inks = picture_ink(pptx_path)
    unders = underlines(pptx_path) if pptx_path and Path(pptx_path).exists() else {}
    marks = text_marks(pptx_path) if pptx_path and Path(pptx_path).exists() else {}
    plains = plain_slides(pptx_path) if pptx_path and Path(pptx_path).exists() else set()
    thin_slides = set()
    reds = red_counts(pptx_path) if pptx_path and Path(pptx_path).exists() else None
    no_red = set()
    body_contents = []   # 本文の枚の中身の字数（デッキ全体の薄さを見る）
    banded = band_slides(pptx_path) if pptx_path and Path(pptx_path).exists() else None
    lo = data.get("engine") == "libreoffice"
    gap_min = FIG_GAP_MIN_LO if lo else FIG_GAP_MIN
    if lo:
        print("（LibreOffice で描いた結果。文字の範囲を PowerPoint より広く・高く測るので、本文と図の間隔は 0.25 in、下端は 6pt ゆるめて見る。"
              "折り返しの WARN は PowerPoint では出ないこともあるので画像で確かめる）")
    n_err = n_warn = 0
    n_err += bool(stale)
    geo = template_geometry(pptx_path, template) if pptx_path and Path(pptx_path).exists() else None
    t_area = t_conc = None
    if geo:
        t_area = geo["area"]
        t_conc = (geo["style"] or {}).get("conclusion", "band") if geo["style"] is not None else None
        if geo["style"] is not None:
            print(f"（構造：{geo['name']}「{geo['style'].get('label', '')}」の本文の場所・飾り・枠で検査）")
            for m in template_problems(geo["content"], geo["style"], t_area, W, H):
                print(f"[ERROR] テンプレート {geo['name']} の寸法: {m}")
                n_err += 1
        else:
            print("（テンプレートが同梱のどれとも合わない。飾り・枠との重なりだけ見る。本文の場所も見るには --template <テンプレート.pptx>）")
    amounts = []
    table = []
    for i in range(1, data["slides"] + 1):
        items = [s for s in shapes if s["slide"] == i]
        msgs = []
        band_top = BAND_TOP if banded is None or i in banded else NOBAND_BOTTOM
        chars, lines, longest = body_amount(items)
        figs = [s for s in items if is_figure(s)]
        bodies = [s for s in items if is_body(s)]
        qa = is_qa_slide(items)
        cover = is_cover_slide(items)
        if chars and not cover:
            amounts.append(chars)
        fig_ratio = sum(rect_area(f) for f in figs) / (W * H) if figs else 0.0
        big_fig = fig_ratio > 0.45
        min_chars = cfg.TEXT_MIN_CHARS_FIG if fig_ratio >= 0.20 else cfg.TEXT_MIN_CHARS   # 図が主役の枚（面積の2割以上）は少し少なくてよい
        content = content_chars(items)   # 囲み・箱の中の文字も入れた中身の字数（表は除く。「少なすぎ」はこちらで見る）
        body_slide = (not (qa or cover) and i not in plains and not big_fig
                      and any(s.get("ph") == PH_TITLE for s in items)
                      and not any(s.get("name") in ("区切りの地", "全面の図") for s in items))
        if body_slide:
            body_contents.append(content)
        # 比較の枚も見る（左右に1語ずつだけの枚が通っていた）。大きな数字の枚は数字が主役なので外す
        thin = body_slide and content < min_chars and not any(s.get("name") == "大きな数字" for s in items)
        if thin:
            thin_slides.add(i)
            msgs.append(("WARN", f"本文が少ない（{content}字。目安 {cfg.TEXT_AIM}）→ 本文の要点を3〜4個にし、根拠の数値・具体例・よくある間違いを1つ足す"
                                 "（1行だけの枚にしない。言うことが無い枚なら前後の枚とまとめる。"
                                 "見出しの言い換えや「〜の見方」「別々の要因」のような中身の無い行で字数を埋めない）"))
        if body_slide and reds is not None and reds.get(i, 0) == 0:
            no_red.add(i)
            msgs.append(("WARN", "赤字が無い → その枚で一番言いたい語句（設計メモ・構成案の本文の要点で★の所）を1か所 {r:…} にする"))
        if qa or cover:
            pass  # 問題・解答（要素を削らない）と表紙・区切り（本文ではない）には、文字量・行長の目安を当てない
        elif chars > cfg.TEXT_MAX_CHARS or lines > cfg.TEXT_MAX_LINES:
            msgs.append(("WARN", f"本文の文字量が多すぎる（{chars}字・{lines}行。目安 {cfg.TEXT_AIM}、上限{cfg.TEXT_MAX_CHARS}字・{cfg.TEXT_MAX_LINES}行）"
                                 " → 式の導出・長い説明などの細部を発表者ノートへ移すか、スライドを分ける"))
        elif over_target(chars, lines):
            msgs.append(("WARN", f"本文の文字量が目安を超えている（{chars}字・{lines}行。目安 {cfg.TEXT_AIM}）"
                                 " → 式の導出・長い説明だけをノートへ。根拠の数値・具体例は残す。行が多いなら塊（ラベル＋説明）に分けて読みやすく"))
        # 1行の長さ（図・表が横にあるときは20字、なければ25字）
        any_beside = any(beside(t, f) is not None for t in bodies for f in figs)
        lim = LINE_MAX_BESIDE_FIG if any_beside else LINE_MAX
        if longest > lim and not (qa or cover):
            msgs.append(("WARN", f"1行が長い（最長{longest}字。目安 {'図・表の横は' if any_beside else ''}{lim}字）"
                                 " → \\n の位置を直すか、文を短くする（図を左に寄せて逃げない）"))
        # 語の途中・助詞の前・数と単位の間での改行（読みにくい。linebreak の決まり）
        if not (qa or cover):
            bad = [x for b in bodies for x in LB.bad_breaks((b.get("text") or "").replace("\n", "\r").split("\r"))]
            if bad:
                msgs.append(("WARN", "語の途中で改行（" + "・".join(f"「{x}」" for x in bad[:3]) + ("…" if len(bad) > 3 else "") + "）"
                                     " → 文節の切れ目（「、」・助詞の後ろ）で折る。\\n を外すと scaffold・zemi が linebreak の決まりで折る"))
        # 日本語でないデッキに残った日本語（表紙の名前・上の題・部品の決まった言葉も含めて、全部の文字で見る）
        left = [(s.get("text") or "").replace("\r", " ").replace("\n", " ").strip() for s in items
                if LG.japanese_left(s.get("text") or "", cfg.LANG)]
        if left:
            msgs.append(("ERROR", f"日本語の文字が残っている（言語：{cfg.LANG}）: " + " / ".join(f"「{t[:24]}」" for t in left[:4])
                                  + f" → {cfg.LANG}に直す（表紙の名前・上の題・確認問題の見出しも）。日本語の語をわざと見せるなら、原稿で言う"))
        for where, fix in todo_left(items, fig_txt.get(i, "")):
            msgs.append(("ERROR", f"TODO が残っている: {where} → {fix}"))
        # 「右の図」などの言葉と、図の実際の位置
        for t in [s for s in items if s.get("type") == MSO_TEXTBOX and s.get("ph") is None and s.get("text")]:
            w = where_mismatch(t, figs)
            if w:
                msgs.append(("ERROR", f"本文が「{w}の図」と言うが、{w}に図が無い：「{(t.get('text') or '')[:24]}」"
                                      " → 言葉を図の位置に合わせる（原稿の言い方も）"))
        w = notes_where_mismatch(notes.get(i, ""), figs, W)
        if w:
            msgs.append(("WARN", f"原稿が「{w}の図」と言うが、{w}側に図が無い → 原稿の言い方を図の位置に合わせる"
                                 "（型を変えたときに残りやすい。左に図・右に文の型なら「左の図」）"))
        # 図の数字を本文で言い直していないか（図と文の二重）
        if not (qa or cover) and fig_txt.get(i):
            body_txt = " ".join(s.get("text") or "" for s in items if is_body(s))
            dup = sorted(_nums(body_txt) & _nums(fig_txt[i]))
            if len(dup) >= DUP_NUMS_MIN:
                msgs.append(("WARN", f"図と本文で同じ数字を言い直している（{'・'.join(dup[:5])}） → 本文では数字を繰り返さず、"
                                     "図の読み方か、そこから言えることだけを書く（数字は図に任せる）"))
        # 確認問題・解答の枚：字が小さい・1つが長い（毎回の採点で「小さい字の長文」と減点された）
        if qa:
            qa_boxes = [s for s in items if s.get("type") == MSO_TEXTBOX and s.get("ph") is None and s.get("text")
                        and s.get("name") not in ("見出し",) and (s.get("size") or 22) < 30]
            small = [s for s in qa_boxes if (s.get("size") or 22) < QA_SIZE_MIN and LG.measure(s.get("text") or "", cfg.LANG) > 8]
            longq = [s for s in qa_boxes if LG.measure(re.sub(r"\s+", "", s.get("text") or "") if LG.is_japanese(cfg.LANG) else s.get("text") or "", cfg.LANG) > QA_ITEM_MAX]
            if small:
                msgs.append(("WARN", f"確認問題・解答の字が小さい（{min(s.get('size') or 0 for s in small):g}pt） → 本文と同じ 22pt に"
                                     "（scaffold.py の qa() の size）"))
            if longq:
                msgs.append(("WARN", f"確認問題・解答の1つが長い（{len(longq)} か所、{QA_ITEM_MAX}字を超える） → 問いは1文、解答は要点だけにし、"
                                     "くわしい説明は原稿へ。1枚の問題・解答は3つまで"))
        # 文の塊の組み方：1つの長い塊、長い塊＋1行だけの塊は読みにくい。釣り合う2つに分ける（ユーザーの指摘）
        if not (qa or cover):
            ul = unit_lines(items)
            if len(ul) == 1 and ul[0] >= BLOCK_ONE_LONG:
                msgs.append(("WARN", f"文が1つの塊で長い（{ul[0]} 行） → 小見出しを付けて、釣り合う2つの塊に分ける（s.block を2つ）"))
            elif len(ul) == 2 and min(ul) <= BLOCK_LONELY[0] and max(ul) >= max(BLOCK_LONELY[1], 3 * min(ul)):
                msgs.append(("WARN", f"短い塊が、長い塊に付いている（{min(ul)} 行と {max(ul)} 行） → 短い方を長い塊に入れるか、"
                                     "行を分け直して釣り合う2つの塊にする"))
        # 文の塊の数（言いたいことは1枚に1つ。塊が多いと、どこから読むかが分からない）
        if not (qa or cover):
            msgs += unit_msgs(items)
        # 文章調（体言止めになっていない行）
        sent = [] if (qa or cover) else sentence_lines(items)
        if sent:
            if LG.is_japanese(cfg.LANG):
                msgs.append(("WARN", f"文章調の行が {len(sent)} 行（本文は体言止め・短い言い切り。style-guide 2・3節）: "
                                     + " / ".join(f"「{t[:16]}」" for t in sent[:4])
                                     + " → 「〜できない」→「〜不可」「〜は無理」、「合っています。正確には〜」→「合っている：〜」のように名詞句で切る"))
            else:
                msgs.append(("WARN", f"文の形の行が {len(sent)} 行（本文は短い句。style-guide 7節）: "
                                     + " / ".join(f"「{t[:28]}」" for t in sent[:4])
                                     + ' → 文末の記号を取り、句にする（"The model cannot see the source." → "No access to the source"）'))
        verb = [] if (qa or cover) else verb_lines(items)
        if verb:
            msgs.append(("WARN", f"動詞で終わる行が {len(verb)} 行: " + " / ".join(f"「{t[:16]}」" for t in verb[:4])
                                 + " → 名詞句にできないか確かめる（「進む」→「進行」、「伸びる」→「伸長」、「抜ける」→「脱離」、"
                                   "「当たりにくい」→「衝突がまれ」）。「〜を示す」程度の短い言い切りは残してよい"))
        # 本文と図・表の間隔（横に並ぶとき）
        min_gap = None
        for t in [s for s in items if s.get("type") == MSO_TEXTBOX and s.get("ph") is None and s.get("text")]:
            for f in figs:
                g = beside(t, f)
                if g is None or f["left"] - t["left"] < 1.0 * PT:   # 図の下の注記など、同じ列にあるものは除く
                    continue
                if min_gap is None or g < min_gap:
                    min_gap = g
                if 0 <= g < gap_min:
                    msgs.append(("ERROR", f"本文と図・表の間隔が狭い({g / PT:.2f}in < {gap_min / PT:.1f}in): {label(t)} → {label(f)}"
                                          " → 本文の行を短くする（図を右へずらすだけでは余白が偏る）"))
            for f in figs:   # 図が主役の型（s.figure_main）：左の図と、右の列の文
                g = beside(f, t)
                if g is not None and t["left"] - f["left"] >= 1.0 * PT and 0 <= g < gap_min:
                    msgs.append(("ERROR", f"図と右の文の間隔が狭い({g / PT:.2f}in < {gap_min / PT:.1f}in): {label(f)} → {label(t)}"
                                          " → 図を少し小さく（figure_main の w）するか、右の列の文を短くする"))
        # 本文の下に図・表を置いたときの縦の間隔（過去の質問回答デッキ：本文の直下に表が密着していた）
        for t in bodies:
            for f in figs:
                g = below_gap(t, f)
                if g is not None and lo:
                    g += LO_GAP_SHIFT   # LibreOffice は文字を高く測るので、縦の間隔を狭く測る
                if g is not None and g < FIG_GAP_BELOW_MIN:
                    msgs.append(("WARN", f"本文の直下の図・表との縦の間隔が狭い({g / PT:.2f}in < {FIG_GAP_BELOW_MIN / PT:.2f}in): {label(t)} ↓ {label(f)}"
                                         " → 表・図を右に移して本文を横に置くか、本文を削って間隔を空ける"))
        # 図の縮尺（描いた幅より小さく置くと図の文字が小さくなる）
        min_scale = None
        for name, (placed, drawn, sc) in scales.get(i, {}).items():
            if min_scale is None or sc < min_scale:
                min_scale = sc
            if sc < PIC_SCALE_MIN:
                msgs.append(("WARN", f"図を縮小して置いている（描いた幅 {drawn:.2f}in → 置いた幅 {placed:.2f}in、×{sc:.2f}）: {name}"
                                     " → 図の文字が目安より小さくなる。fig()/blank() の幅を置く幅に合わせて描き直す"))
        # 図の中の文字の大きさ（置いた大きさで）。目盛り・注記が本文よりずっと小さいと読めない
        for name, mf, sc in pic_fonts.get(i, []):
            eff = mf * sc
            if eff < FIG_FONT_MIN - 0.25:
                # ERROR：小さいまま残さない（WARN のときは「前からある」として残り、見本に 13.4pt の図が残った）
                msgs.append(("ERROR", f"図の文字が小さい（いちばん小さい字が置いた大きさで {eff:.1f}pt < {FIG_FONT_MIN:g}pt）: {name}"
                                      " → 置く大きさで描き直す（figs.py の fig() の幅を置く幅に合わせ、目盛り・注記の fontsize を 14 以上。"
                                      "入らなければラベルを減らす）"))
        for name, pt, w_in in raster.get(i, []):   # 資料の図の切り出しなど、文字の大きさの記録の無い図は画像から測る
            if pt < RASTER_FONT_MIN:
                from zemi import need_width_hint
                msgs.append(("ERROR", f"図の文字が小さい（資料の図など、画像から測った文字が約 {pt:.0f}pt < {RASTER_FONT_MIN:g}pt）: {name}"
                                     " → " + need_width_hint(w_in, pt, RASTER_FONT_MIN)))
        # 表の文字とマスの数（詰め込んだ表は、ぎっしり見えて読まれない）
        cells = [s for s in items if s.get("name") in TABLE_NAMES and s.get("text")]
        if cells and not cover:
            sizes = [s["size"] for s in cells if s.get("size")]
            if sizes and min(sizes) < TABLE_FONT_MIN - 0.25:
                msgs.append(("WARN", f"表の文字が小さい（{min(sizes):g}pt < {TABLE_FONT_MIN:g}pt）"
                                     " → 列か行を減らす・セルの言葉を短くする・表を2枚に分ける（s.table の size は 16 が既定）"))
            n_cells = sum(s.get("name") in TABLE_CELL_NAMES for s in cells)
            if n_cells > TABLE_CELLS_MAX:
                msgs.append(("WARN", f"表のマスが多い（{n_cells} マス > {TABLE_CELLS_MAX}）"
                                     " → 言いたい比べに要る行・列だけ残すか、2枚に分ける。条件で結論が分かれる表なら、判定の流れ図・ツリーに"))
        # 下が空いている: 本文スライド（タイトルあり）で、図も表もなく、本文の最下端が 4.5in より上
        designed = any(s.get("name") in ("大きな数字", "比較の左") or (s.get("name") or "").startswith("まとめの") for s in items)   # 大きな数字・比べる型は、下が空く形
        # 箱が多い・広い（目線が散る）。流れ図の4段までは通す
        if not cover:
            solid_boxes = [s for s in items if s.get("type") == 1 and s.get("ph") is None and s.get("name") not in BOX_NOT
                           and "矢印" not in (s.get("name") or "") and "Arrow" not in (s.get("name") or "")
                           and s["width"] > 0.6 * PT and s["height"] > 0.4 * PT]
            if solid_boxes:
                body_area = (W - 0.8 * PT) * max(band_top - 1.4 * PT, 1.0)
                barea_ = sum(s["width"] * s["height"] for s in solid_boxes) / body_area
                flow_ = (any("矢印" in (s.get("name") or "") or "Arrow" in (s.get("name") or "") for s in items)
                         or any((s.get("name") or "").startswith(("カード_段違い", "カード_循環")) for s in items))
                small_ = all(s["width"] * s["height"] < BOX_SMALL_EACH * body_area for s in solid_boxes)
                many = BOX_MANY_FLOW if flow_ and small_ else BOX_MANY
                if len(solid_boxes) >= many or barea_ > BOX_WIDE:
                    msgs.append(("WARN", f"箱が多い・広い（{len(solid_boxes)} 個、本文の場所の {barea_:.0%}。目安は4個まで"
                                         f"（矢印でつながった小さな段は5個まで）・半分まで）"
                                         " → 同じ役割の箱は1つにまとめる、箱をやめて白い地の文字の塊（太字の見出し＋文。区切りは余白）にする、"
                                         "箱は主役（答え・結論）だけに。同じ段の中は作りをそろえる（左右とも箱か、全部文字）"))
        # 箱の型の枚：箱が小さく、余白が大きい（下が空く形として見逃していた。寂しく見えると言われた）
        if not (qa or cover):
            msgs += box_msgs(items, W, band_top)
        if chars and any(s.get("ph") == PH_TITLE for s in items) and not figs and not designed:
            bottom = max((s["top"] + s["height"] for s in items if s.get("ph") is None), default=0)
            if bottom < EMPTY_BOTTOM:
                msgs.append(("WARN", f"下が空いている（本文の最下端 {bottom / PT:.2f}in < {EMPTY_BOTTOM / PT:.1f}in、図・表なし）"
                                     " → 2枚を1枚にまとめるか、行間を広げて縦に配分する（本文は20ptのまま）"))
        if chars and not figs and not designed and not (qa or cover):
            msgs.append(("WARN", "図が無い（本文だけのスライド） → 図・表・大きな数字・比較のどれかを置く（渡す前の確認では ✘）"))
        if len(unders.get(i, [])) > UNDERLINE_MAX:
            u = unders[i]
            msgs.append(("WARN", f"下線が多い（{len(u)} か所：{'・'.join(x[:10] for x in u[:5])}） → 下線は聞き手に指してほしい語だけ、"
                                 f"1枚{UNDERLINE_MAX}か所まで。用語の小見出しは太字（s.block・s.ask の既定）、強調は赤字に"))
        tm = marks.get(i, {})
        if tm.get("notes"):
            msgs.append(("WARN", f"出どころの断りがスライドに出ている：{' / '.join('「' + x[:28] + '」' for x in tm['notes'][:3])}"
                                 " → 資料外・自分の計算の断りは原稿の ※ 行へ移す（スライドに残してよいのは、図の「（概略）」と、"
                                 "解釈の行の「（講師の解釈）」〔発表は「（発表者の解釈）」〕だけ。英語なら (schematic)・(lecturer's interpretation)・(presenter's interpretation)）"))
        if tm.get("subs"):
            msgs.append(("WARN", f"下付きになっていない文字：{'・'.join(dict.fromkeys(tm['subs']))}"
                                 " → 下付きは `_{p}` で書く（例 \"x²_{n}\"）"))
        if band_top != BAND_TOP and not (qa or cover or designed):   # 下の帯の無い枚：本文の下端からページの下までが大きく空いている
            low = max((rect_of(s)[3] for s in items if s.get("ph") is None and s.get("name") not in ("見出し", "章のナビ")), default=0)
            if low and band_top - low > EMPTY_BELOW_NOBAND:
                msgs.append(("WARN", f"下が空いている（本文の下端 {low / PT:.2f}in、ページの下まで {(band_top - low) / PT:.1f}in。帯の無い構造）"
                                     " → 図を縦に大きく描くか、本文の行間を広げる。zemi/ は帯の無い構造で本文を縦の中央に寄せるが、"
                                     "それでも空くなら中身が足りない（2枚を1枚にまとめるか、図・例を足す）"))
        # 図の大きさ：枠ではなく、描いてある範囲で測る（細い線1本・小さな箱2つの図を、大きな枠に置いて通していた反省）
        parts = [f for f in figs if f["top"] < band_top - 10 and f.get("name") != "青帯"]
        fig_area = None
        if parts and not (qa or cover or designed):
            fig_area = 0.0
            for f in parts:
                fig_area += ink_of(f, inks.get(i, []))[2] if f["type"] == MSO_PICTURE else f["width"] * f["height"]
            if fig_area < FIG_AREA_MIN * W * H:
                msgs.append(("WARN", f"図が小さい（描いてある範囲がスライドの {fig_area / (W * H) * 100:.0f}%、目安 {FIG_AREA_MIN * 100:.0f}% 以上）"
                                     " → 枠を広げるのではなく、絵そのものを大きく描き直す（右に置く図は幅4.5〜5in・高さ3〜4in を埋める）。"
                                     "描く物が少ないなら、値・具体例・名前を図に足すか、上に文・下に図の型・大きな数字の型にする"))
            # 横に置いた図の下が空いている（図とその注記の下端から帯まで）
            side = [f for f in parts if any(beside(t, f) is not None and f["left"] - t["left"] >= 1.0 * PT for t in bodies)]
            if side:
                col = min(f["left"] for f in side) - 0.3 * PT
                side = [f for f in parts if f["left"] >= col]   # 縦の流れ図の下の箱など、本文より下まで続く同じ列の図も含める
                top0 = min(f["top"] for f in side)
                low = max(ink_of(f, inks.get(i, []))[1] if f["type"] == MSO_PICTURE else f["top"] + f["height"] for f in side)
                for s in items:
                    if (s.get("ph") is None and s.get("type") == MSO_TEXTBOX and s.get("text") and s["left"] >= col
                            and s["top"] >= top0 and rect_of(s)[3] < band_top - 10):
                        low = max(low, rect_of(s)[3])
                if band_top - low > FIG_EMPTY_BELOW + (band_top - BAND_TOP):
                    msgs.append(("WARN", f"図の下が空いている（図と注記の下端 {low / PT:.2f}in、下まで {(band_top - low) / PT:.1f}in）"
                                         " → 図を縦に大きく描く（高さ3〜4in）か、図の下に値の表・例を足す。横長の図なら上に文・下に図の型（figure_below）"))
        # テンプレートの形（本文の場所・上の見出しの領域・飾り・柱・高さ・ページ番号）
        t_msgs, edge = template_checks(items, geo["slides"].get(i) if geo else None, t_area, t_conc, W, H, band_top, inks.get(i, []),
                                       right_tol=RIGHT_TOL + (0.1 * PT if lo else 0))   # LibreOffice の描画は字の幅が PowerPoint と違い、講座の見本の注記で 0.1 in ほど広く測れた
        msgs += t_msgs
        content = []
        for s in items:
            ph = s.get("ph")
            r = rect_of(s)
            if ph == PH_SLDNUM or s["name"] == "区切りの地":   # 区切りの枚の全面の地は、帯・余白・重なりの検査から外す
                continue
            if ph == PH_TITLE:
                if s["lines"] > s["paras"]:
                    msgs.append(("ERROR", f"タイトルが折り返している: {label(s)}"))
                content.append((s, r))
                continue
            if (ph == PH_BODY or s["name"] == "青帯") and r[1] >= BAND_TOP - 10:  # 青帯のまとめ文（テンプレートに枠が無いときは zemi が描いた「青帯」）
                if s["lines"] > s["paras"] or (s["tw"] or 0) > W - 20:
                    msgs.append(("ERROR", f"青帯のまとめ文が長すぎて折り返す/はみ出す: {label(s)}"))
                continue
            if r[0] < -1 or r[1] < -1 or r[2] > W + 1 or r[3] > H + 1:
                msgs.append(("ERROR", f"スライド外にはみ出し: {label(s)} rect={[round(v) for v in r]}"))
            limit = band_top - 2 + (LO_BOTTOM_TOL if lo else 0)   # 描画の誤差 2pt（LibreOffice はさらに高く測る分）
            if r[3] > limit and r[1] < H:
                what = "青帯にかかっている" if band_top == BAND_TOP else "下の余白が狭い（ページ番号にかかる）"
                msgs.append(("ERROR", f"{what}(下端 {r[3] / PT:.2f}in > {limit / PT:.2f}in): {label(s)}"))
            if (r[0] < MARGIN or r[2] > W - MARGIN) and id(s) not in edge:   # 本文の場所からはみ出す ERROR を出したものは重ねて言わない
                msgs.append(("WARN", f"左右の余白が狭い: {label(s)}"))
            if re.search(r"〔\s*(事実|データ)\s*\d+", s.get("text") or ""):   # 設計メモの出どころの印がスライドに漏れた
                msgs.append(("ERROR", f"出どころの印（〔事実N〕〔データN〕）がスライドに出ている: {label(s)} → 消す（出典はスライドの注記に「（出典名 年）」の形で）"))
            if s.get("text") and s["lines"] > s["paras"]:
                msgs.append(("WARN", f"自動で折り返している（1文字だけ次行に落ちる等を画像で確認）: {label(s)}"))
            content.append((s, r))
        for (a, ra), (b, rb) in combinations(content, 2):
            if is_ring(a) or is_ring(b):
                continue
            if (a.get("name") or "").endswith("の地") or (b.get("name") or "").endswith("の地"):   # 文を載せる地（まとめの右の列など）は重なるのが役目
                continue
            w, h = inter(ra, rb)
            if w > 2 and h > 2 and w * h > 6:
                msgs.append(("ERROR", f"重なり: {label(a)} × {label(b)} ({w:.0f}x{h:.0f}pt)"))
            elif a.get("text") and b.get("text"):
                # 縦に並ぶテキストどうしの隙間が極端に狭い
                hov = min(ra[2], rb[2]) - max(ra[0], rb[0])
                gap = max(rb[1] - ra[3], ra[1] - rb[3])
                if lo:   # LibreOffice は縦の間隔を PowerPoint より約4〜6pt 狭く測る（2つのデッキで実測、最小 3.9pt）
                    gap += LO_GAP_SHIFT
                if hov > 0 and 0 <= gap < 3:
                    msgs.append(("WARN", f"間隔が狭い({gap:.1f}pt): {label(a)} / {label(b)}"))
        if msgs:
            print(f"--- slide {i}")
            for lvl, m in msgs:
                print(f"  [{lvl}] {m}")
                n_err += lvl == "ERROR"
                n_warn += lvl == "WARN"
        if chars or figs:
            table.append((i, chars, lines, longest, any_beside, min_gap, min_scale, qa or i in plains, len(sent), len(verb), cover,
                          None if fig_area is None else fig_area / (W * H)))

    # スライドごとの一覧（ERROR 0 でも必ず見る。目安から外れた値に ← を付ける）
    if table and brief:
        rows_bad = []
        for i, chars, lines, longest, any_beside, min_gap, min_scale, qa, n_sent, n_verb, cover, area in table:
            skip = qa or cover
            f = [n for n, c in (("文字量", not skip and over_target(chars, lines)),
                                ("文字が少ない", i in thin_slides), ("赤字なし", i in no_red),
                                ("行長", not skip and longest > (LINE_MAX_BESIDE_FIG if any_beside else LINE_MAX)),
                                ("文章調", bool(n_sent)), ("動詞止め", bool(n_verb)), ("間隔", min_gap is not None and min_gap < gap_min),
                                ("縮尺", min_scale is not None and min_scale < PIC_SCALE_MIN), ("図が小さい", area is not None and area < FIG_AREA_MIN)) if c]
            if f:
                rows_bad.append(f"  [{i}] {chars}字・{lines}行・最長{longest}字 ← {'・'.join(f)}")
        if rows_bad:
            print("目安から外れた枚（直す）：\n" + "\n".join(rows_bad))
    elif table:
        print(f"\nスライドごとの一覧（目安：{cfg.TEXT_AIM}、1行は図の横で20字・図なしで25字、文章調 0行、図との間隔 0.4in 以上、縮尺 1.0、"
              f"図の範囲 {FIG_AREA_MIN * 100:.0f}% 以上）")
        print("  枚  字数  行数  最長行  文章調  図との間隔  図の縮尺  図の範囲")
        for i, chars, lines, longest, any_beside, min_gap, min_scale, qa, n_sent, n_verb, cover, area in table:
            flags = []
            skip = qa or cover
            if not skip and over_target(chars, lines):
                flags.append("文字量")
            if i in thin_slides:
                flags.append("文字が少ない")
            if i in no_red:
                flags.append("赤字なし")
            if not skip and longest > (LINE_MAX_BESIDE_FIG if any_beside else LINE_MAX):
                flags.append("行長")
            if n_sent:
                flags.append("文章調")
            if n_verb:
                flags.append("動詞止め")
            if min_gap is not None and min_gap < gap_min:
                flags.append("間隔")
            if min_scale is not None and min_scale < PIC_SCALE_MIN:
                flags.append("縮尺")
            if area is not None and area < FIG_AREA_MIN:
                flags.append("図が小さい")
            gap_s = "   —   " if min_gap is None else f"{min_gap / PT:6.2f}in"
            sc_s = "  —  " if min_scale is None else f"×{min_scale:.2f}"
            sc_s += "   —  " if area is None else f"   {area * 100:4.0f}%"
            sent_s = "  — " if skip else f"{n_sent:3d}行" + (f"(+動詞{n_verb})" if n_verb else "")
            mark = ("  ← " + "・".join(flags)) if flags else ("  （問題・解答）" if qa else "  （表紙・区切り）" if cover else "")
            print(f"  {i:2d}  {chars:4d}  {lines:3d}   {longest:3d}字   {sent_s}   {gap_s}   {sc_s}{mark}")
    for m in quiz_problems(shapes, data["slides"]):
        n_err += 1
        print(f"[ERROR] 確認問題：{m}")
    if len(body_contents) >= 4:
        b = sorted(body_contents)
        med = b[len(b) // 2] if len(b) % 2 else (b[len(b) // 2 - 1] + b[len(b) // 2]) / 2
        if med < cfg.TEXT_MEDIAN_MIN:
            n_warn += 1
            print(f"[WARN] デッキ全体の本文が薄い（本文の枚の中身の字数の中央値 {med:.0f}字。下限 {cfg.TEXT_MEDIAN_MIN}字・実際のデッキは 120字前後）"
                  " → 少ない枚から順に、根拠の数値・具体例・よくある間違い・図の読み方を足す（字数合わせの行は足さない）")
    if amounts and not brief:
        a = sorted(amounts)
        print(f"\n本文の字数: 中央値 {a[len(a) // 2]}字 / 最大 {a[-1]}字（目安 {cfg.TEXT_AIM}、最大{cfg.TEXT_MAX_CHARS}字）")
    print(f"{data['slides']} slides: {n_err} errors, {n_warn} warnings")
    return 1 if n_err else 0


def cli(argv) -> int:
    """コマンドの入口（check_layout.py・python -m check_layout から）。"""
    args = list(argv)
    brief = "--brief" in args
    if brief:
        args.remove("--brief")
    tmpl = None
    if "--template" in args:   # 自分で足したテンプレート（同梱のどれとも形が合わないもの）の本文の場所で見るとき
        k = args.index("--template")
        tmpl = args[k + 1]
        del args[k:k + 2]
    return main(args[0], args[1] if len(args) > 1 else None, template=tmpl, brief=brief)


def __getattr__(name):
    """デッキごとに変わる設定（LANG・TEXT_AIM など）は cfg の今の値を返す（前のモジュールの変数と同じ読み方で）。"""
    if name in MUTABLE:
        return getattr(cfg, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
