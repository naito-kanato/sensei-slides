"""形の判定：図形の範囲・本文か図か・確認問題や表紙の枚か・箱の型の決まり。"""
import re

import language as LG

from .settings import cfg, FIG_MIN_H, MSO_AUTOSHAPE, MSO_GROUP, MSO_PICTURE, MSO_TABLE, MSO_TEXTBOX, PT


def rect_of(s):
    if s.get("text") and s.get("tw") is not None and s["tw"] > 0:
        return (s["tl"], s["tt"], s["tl"] + s["tw"], s["tt"] + s["th"])
    return (s["left"], s["top"], s["left"] + s["width"], s["top"] + s["height"])


CONTENT_SKIP = ("見出し", "結論の一文", "結論の線", "章のナビ", "青帯",
                "表の見出し", "表の行ラベル", "表のセル")   # 表の文字は数えない（短い語が並ぶだけで字数が増え、薄い枚が通っていた）


def content_chars(items):
    """本文・囲み・箱など、中身の文字（16pt 以上。タイトル・結論の一文・表・図の注記・ページ番号は除く）の字数。"""
    return round(sum(LG.measure(s.get("text") or "", cfg.LANG) for s in items
               if s.get("ph") is None and s.get("text") and s.get("name") not in CONTENT_SKIP and (s.get("size") or 0) >= 16))


def rect_area(s):
    r = rect_of(s)
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def inter(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return (w, h) if w > 0 and h > 0 else (0, 0)


def label(s):
    t = (s.get("text") or "").replace("\r", " ").replace("\n", " ").strip()
    return f"{s['name']}「{t[:18]}」" if t else s["name"]


def is_ring(s):
    """図の上に重ねる注目の輪（s.oval）。重なりは意図したものなので検査しない。"""
    return "注目" in s["name"] or s["name"].startswith(("Oval", "楕円"))


TEXT_SHAPE_NAMES = {"問い", "場合分け", "塊の本文", "塊の見出し", "定義", "展開の右", "展開の左", "帰結", "手順", "答え", "結論の囲み", "縦の前提", "縦の結論"}   # 部品（zemi）が置く、本文の図形の名前
LABEL_NAMES = {"並べた図のラベル", "並べた図の値", "前後の値", "区切り", "結論の一文", "章のナビ"}   # 結論の副題・柱の結論・章のナビも本文に数えない   # 図に付くラベル・数値（本文の字数に数えない）
BODY_SHAPE_NAMES = {"場合分け"}                                    # 図形の中の文字だが本文に数えるもの


def is_figure(s):
    """図・表に数える図形（画像は高さ1in以上、グループ、表、矢印と輪以外の図形）。本文の形の部品の囲み（場合分け・結論の囲み）は数えない。"""
    if s.get("ph") is not None or s.get("name") in TEXT_SHAPE_NAMES or s.get("name") in ("区切りの地", "章のナビ"):
        return False
    if s["type"] == MSO_PICTURE:
        return s["height"] >= FIG_MIN_H
    if s["type"] == MSO_AUTOSHAPE:
        return not (is_ring(s) or "矢印" in s["name"] or "Arrow" in s["name"])
    return s["type"] in (MSO_GROUP, MSO_TABLE)


def is_body(s):
    """本文のテキストボックス（18pt以上。注記・表のセル・プレースホルダは除く）。"""
    return ((s.get("type") == MSO_TEXTBOX or s.get("name") in BODY_SHAPE_NAMES) and s.get("ph") is None and bool(s.get("text"))
            and s.get("name") not in ("見出し",) and s.get("name") not in LABEL_NAMES
            and (s.get("size") or 20) >= 17.5 and not is_ring(s))   # 図に重ねる注記（s.note）は本文に数えない


def paragraphs(s):
    """本文の段落。日本語は空白を除いた文字列、ほかの言語は空白を1つにまとめた文字列（語の区切りを残す）。"""
    for para in s["text"].replace("\n", "\r").split("\r"):
        if LG.is_japanese(cfg.LANG):
            t = para.replace(" ", "").replace("　", "").replace("\t", "")
        else:
            t = re.sub(r"\s+", " ", para).strip()
        if t and not t.startswith("●"):
            yield t


def is_qa_slide(items):
    """確認問題・解答・実際のやり取りのスライド（●見出しで判定）。文字量と行の長さの目安は当てない（要素を削らない）。"""
    for s in items:
        t = (s.get("text") or "").strip()
        if (s.get("name") == "見出し" or t.startswith("●")) and LG.is_qa_heading(t):
            return True
    return False


def is_cover_slide(items):
    """表紙・区切り（論文の表紙など）のスライド：●見出しが無い。題名・著者・書誌は本文ではないので、文字量・行長・文体の目安を当てない
    （論文の図を CC BY で使うときは、表紙に雑誌・DOI を書く必要があり、本文として数えると WARN になっていた）。"""
    return not any(s.get("name") == "見出し" or (s.get("text") or "").strip().startswith("●") for s in items)


def shape_rect(s):
    """図形そのものの枠（表のセルや箱は、中の文字の枠ではなく箱で測る）。"""
    return (s["left"], s["top"], s["left"] + s["width"], s["top"] + s["height"])


def below_gap(text, fig):
    """fig が text の下にあり、横に重なる範囲があるか。あれば縦の間隔 (pt) を返す。"""
    rt, rf = rect_of(text), shape_rect(fig)
    if rf[1] < rt[3] - 2 or min(rt[2], rf[2]) - max(rt[0], rf[0]) <= 0:
        return None
    return rf[1] - rt[3]


def beside(text, fig):
    """fig が text の右にあり、縦に重なる範囲があるか。あれば横の間隔 (pt) を返す（負は重なり）。
    fig は箱で測る（表のセルを文字の枠で測ると、セルの左端より内側・文字の高さだけになり、
    質問の要旨の行がセルに接していても見逃した。過去の質問回答デッキ）。"""
    rt, rf = rect_of(text), shape_rect(fig)
    if rf[0] <= rt[0]:
        return None
    if min(rt[3], rf[3]) - max(rt[1], rf[1]) <= 0:
        return None
    return rf[0] - rt[2]


NOBAND_BOTTOM = 7.5 * PT - 0.45 * PT   # 下の帯の無い構造で、本文・図の下端の限り（ページ番号の上）
# 箱の型（カード・段違い・循環・ツリー・判定・前後・比較・縦の矢印・場合分け）の枚：箱が小さく余白が大きいと ERROR。
# 見本帳と見本で測った値：寂しく見えた枚は本文の塊の高さが本文の場所の 0.32〜0.48、幅が 0.57〜0.64。よく見えた枚は高さ 0.64 以上・幅 0.72 以上。
# 箱そのものの面積（比較の2列・カード・判定の箱など）が本文の場所の 0.12 未満なら「箱が小さい」（比較の2列に2行ずつで右半分が空いた講座の枚は 0.08）
BOX_NAMES = ("比較の", "カード_", "カードの値", "前後_", "ツリー", "判定の", "場合分け", "縦の")
BOX_SOLID = ("比較の", "カード_", "前後_", "ツリー", "判定の")   # 面積を測る箱（場合分け・縦の矢印は文の塊なので測らない）
BOX_FILL_H, BOX_FILL_W, BOX_AREA_MIN = 0.55, 0.65, 0.12
COMPARE_MIN_LINES = 3   # 比較の2列は面積でなく各列の行数で見る（3行×2列＋結び1行で、本文の行数の目安 8行に収まる）
# 箱が多い・広い枚：目線が散る（「箱が多くて目線が散る」とユーザーに言われた）。5個以上か、本文の場所の半分を超えたら WARN。
# ただし矢印でつながった流れ（段・手順・循環・筋）で、1つ1つが小さい箱は、まとめると順番が読めなくなるので5個まで許す
BOX_MANY, BOX_MANY_FLOW, BOX_WIDE, BOX_SMALL_EACH = 5, 6, 0.5, 0.15
BOX_NOT = ("青帯", "結論の囲み", "結論の線", "章のナビ", "見出し", "注目の輪", "区切りの地")
EMPTY_BELOW_NOBAND = 1.6 * PT          # 帯の無い枚で、本文の下端からその限りまでがこれより空いていたら「下が空いている」
HEADER_SHAPES = ("見出し", "結論の一文", "結論の線", "章のナビ")   # zemi/deck.py が上の見出しの領域に置く図形（Deck.HEADER_NAMES と同じ）


def is_course_deck(shapes, n_slides):
    """確認問題の枚があるデッキ＝講座。"""
    for i in range(1, n_slides + 1):
        head = " ".join((s.get("text") or "") for s in shapes if s["slide"] == i
                        and (s.get("name") == "見出し" or (s.get("text") or "").strip().startswith("●")))
        if LG.quiz_kind(head) == "確認問題":
            return True
    return False
