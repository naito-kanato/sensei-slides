"""描画の検査の基準の値（定数）と、デッキごとに変わる設定 cfg（言語・本文の量の目安。main がデッキを見て決める）。"""
import language as LG


PT = 72.0
BAND_TOP = 487.0        # 青帯の上端 (pt)
MARGIN = 0.25 * PT
TEXT_TARGET_CHARS = 140  # これを超えたら「目安超え」（目安は TEXT_AIM。2026-11-13 に狭めた：3本の比べで文が多いと減点され、AI は引き算が苦手。輪読・論文紹介の実際のデッキの実測：中央値 120字前後、多い1割が170字超）
TEXT_TARGET_LINES = 8    # これを超えたら「目安超え」
TEXT_MAX_CHARS = 170     # 本文の字数の上限（前は実測の最大 約210字。狭めた）
TEXT_MIN_CHARS = 60      # 本文の枚で、これより少なければ「本文が少ない」（見本の中央値は 90〜100字。1行だけの枚が出た）
TEXT_MIN_CHARS_FIG = 40  # 図が面積の2割以上の枚（図が主役）の下限
TEXT_FULL_CHARS = 80     # 目安（80〜120字）の下端。これより少ない枚には、行数だけで「目安超え」を出さない（短い行が並ぶと行数で削らせていた）
TEXT_MEDIAN_MIN = 80     # 本文の枚の中身の字数の中央値の下限（実際のデッキは 120字前後。Codex の試作は 66字で、全体に薄かった）
LO_GAP_SHIFT = 4.0      # LibreOffice の描画で、縦に並ぶ文字どうしの間隔に足す分（pt）。PowerPoint との差の実測の最小
TEXT_MAX_LINES = 10      # 本文の行数の上限
TEXT_AIM = "80〜120字"   # 目安の言い方（講座は main が下の値に替える）
# 講座（確認問題の枚があるデッキ）は前の目安 100〜150字に戻す（2026-11-27）。講座は話し手の居ない画面で学ぶので、
# 本文が薄いと原稿との往復になり、ぱっと見で概要がつかめない（80〜120字の講座を読んだ本人の声）
COURSE_AMOUNT = dict(TEXT_TARGET_CHARS=180, TEXT_TARGET_LINES=10, TEXT_MAX_CHARS=210, TEXT_MIN_CHARS=70,
                     TEXT_MIN_CHARS_FIG=50, TEXT_FULL_CHARS=100, TEXT_MEDIAN_MIN=100, TEXT_MAX_LINES=12, TEXT_AIM="100〜150字")
TALK_AMOUNT = {k: globals()[k] for k in COURSE_AMOUNT}   # 発表の値（上の定数）
LINE_MAX_BESIDE_FIG = 22  # 図・表の横にある本文の1行の長さ（全角。目安は18〜20字、これを超えたら WARN）
LINE_MAX = 25            # 図がないときの1行の長さ
FIG_GAP_MIN = 0.4 * PT   # 本文の右端と図の左端の間隔の下限
FIG_GAP_MIN_LO = 0.25 * PT  # LibreOffice で描いたとき。文字の範囲を PowerPoint より広く測る（同じ2つのデッキを両方で描いて、
                             # 文字の幅は中央値で +8〜17pt、最大 +65pt。以前は「狭く測る」として 0.5 in にしていて、PowerPoint で通るデッキに ERROR が出ていた）
LO_BOTTOM_TOL = 6.0       # LibreOffice は文字の高さを PowerPoint より約6pt 高く測る（同じ実測。中央値 +6pt）。下端の判定に足す分（pt）
FIG_GAP_BELOW_MIN = 0.3 * PT  # 本文の下端と、その下に置いた図・表の上端の間隔の下限
PIC_SCALE_MIN = 0.95     # 置いた幅／描いた幅 がこれ未満なら「縮小して置いている」
RASTER_FONT_MIN = 12.0   # 文字の大きさの記録が無い図（資料の図の切り出し・写真）を画像から測った文字の大きさの下限。
#   測り方：文字らしい塊（同じ高さの塊が横に並ぶもの）の高さの上から4分の1の値。figkit の図（14pt）で 14.3〜15.0pt と出る。
#   英語の論文紹介の見本で、論文の Fig. 3 を元の大きさのまま置いた枚が 8pt と出て読めなかった（ほかの論文の図は 13〜14pt）
FIG_FONT_MIN = 14.0      # 図の中のいちばん小さい文字が、置いた大きさでこれ未満なら ERROR（figkit.save が画像に書いた大きさ × 縮尺）。
                         # 試しの回で、目盛りが下限ちょうどの 13pt のまま置かれ、本文 18pt の横で読みにくかった
TABLE_FONT_MIN = 14.0    # 表のセルの文字の下限（s.table の既定は 16pt。詰め込むために小さくした表がぎっしり見えた）
TABLE_CELLS_MAX = 20     # 表のマス（見出しの行を除くセルと行ラベル）の上限。超えたら2枚に分けるか、判定の流れ図・ツリーに
TABLE_NAMES = ("表の見出し", "表の行ラベル", "表のセル")   # zemi.TABLE_NAMES と同じ（s.table の図形の名前）
TABLE_CELL_NAMES = TABLE_NAMES[1:]
EMPTY_BOTTOM = 4.5 * PT  # 本文の最下端がここより上で図も表もなければ「下が空いている」
FIG_MIN_H = 1.0 * PT     # これより低い画像は数式の画像とみなし、図に数えない
UNDERLINE_MAX = 2         # 1枚の下線の数の上限（下線は聞き手に指してほしい語だけ。ラベルと問いの見出しは太字）
FIG_AREA_MIN = 0.08      # 図の描いてある範囲がスライドの面積のこの割合より小さければ「図が小さい」（見本は 8〜25%）
FIG_EMPTY_BELOW = 2.5 * PT  # 横に置いた図の下端から帯の上端までがこれより空いていれば「図の下が空いている」
INK_WHITE = 235          # 画像の明るさ（0〜255）がこれ未満の画素を「描いてある」とみなす
MSO_AUTOSHAPE, MSO_GROUP, MSO_PICTURE, MSO_TEXTBOX, MSO_TABLE = 1, 6, 13, 17, 19
PH_TITLE, PH_BODY, PH_SLDNUM, PH_CENTER_TITLE = 1, 2, 13, 3


class Settings:
    """デッキごとに変わる設定。main がデッキを見て決める（言語・本文の量の目安。講座は COURSE_AMOUNT、発表は TALK_AMOUNT）。
    前はモジュールの変数を main が書き換えていた。検査の関数は cfg.LANG・cfg.TEXT_AIM などで読む。"""

    def __init__(self):
        self.LANG = LG.DEFAULT   # デッキの言語（main が pptx の言語の印か作業フォルダの設定から決める）
        self.use(TALK_AMOUNT)

    def use(self, amount: dict):
        for k, v in amount.items():
            setattr(self, k, v)


cfg = Settings()
MUTABLE = ("LANG",) + tuple(COURSE_AMOUNT)   # cfg が持つ名前（check_layout.LANG などで読むと、いまの値を返す）
