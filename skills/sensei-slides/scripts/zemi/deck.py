"""デッキ（Deck）：テンプレートを開き、枚を足し、保存の前に組む時点の検査を出す。"""
from __future__ import annotations

import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from .dims import BAND_TOP, BOX_TOP, C, MESSAGE_POS, SLIDE_H, SLIDE_W, TEMPLATE, apply_template_colors, body_area, contrast, palettes, recolor, template_style
from . import fit as _fit
from .fit import INSET_X, INSET_Y, Meter, _RC, line_height_in, text_width_pt, wrap_to
from .layouts import PLAIN_LAYOUT_NAME, PLAIN_MARK, _PH_MINOR, band_placeholder_idx, pick_layouts
from .markup import parse_markup, split_lines
from .slide import Slide


class Deck:
    def __init__(self, template: str | Path = TEMPLATE, workdir: str | Path = "build",
                 content_layout: str | None = None, title_layout: str | None = None, color: str | None = None,
                 sections: list | None = None, valign: str | None = None, lang: str | None = None):
        """template：構造（テンプレート1〜8 か追加したもの）。color：配色の名前（assets/templates/配色.json。省けば構造の標準の色）。
        sections：章のナビの構造で上に並べる章の名前（省けば、本文の枚のタイトルを出てきた順に）。
        lang：スライドの言語（設定の「言語」。省けば日本語）。文字の言語の印と pptx の言語の印に書き、検査がそれで目安を変える。"""
        import language
        self.lang = language.lang_name(lang)
        self.lang_code = language.lang_code(self.lang)
        self.alt_code = "en-US" if self.lang_code.startswith("ja") else "ja-JP"
        # 部品が入れる字下げ・区切りの空白。日本語は全角の空白、ほかの言語は半角2つ（英語の試しで、全角の空白が英字の間に残った）
        self.sp = "　" if self.lang == "日本語" else "  "
        self.prs = Presentation(str(template))
        try:   # 文字を測る道具（描画の検査と同じ計算。テンプレートのテーマの書体・デッキの言語で）
            self.meter = Meter(self.prs, self.lang_code, self.alt_code) if _RC else None
        except Exception:   # noqa: BLE001
            self.meter = None
        _fit._METER = self.meter   # 部品の外の text_width_pt・wrap_to も、このデッキの Meter で測る
        self._notes: list = []   # 組む時点の知らせ [(枚, 文)]（save で WARN にして出す）
        self._wraps: list = []   # 右の限りで折り返した行 [(枚, 元の行, 1行の字数, 部品)]
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        w, h = self.prs.slide_width / 914400, self.prs.slide_height / 914400
        if abs(w - SLIDE_W) > 0.05 or abs(h - SLIDE_H) > 0.05:
            print(f"[WARN] テンプレートの大きさ {w:.2f}×{h:.2f} in が 16:9（{SLIDE_W}×{SLIDE_H} in）でない。"
                  "部品の位置は 16:9 で決めてあるので、ずれる")
        self.style = template_style(template)
        if color and color != self.style.get("palette"):
            pal = palettes().get(color)
            if pal is None:
                raise KeyError(f"配色 {color!r} がない。使える配色: {list(palettes())}")
            self.style = dict(self.style, colors={**self.style.get("colors", {}), **pal["colors"]}, palette=color,
                              band_rules=self.style.get("nav", False))
            recolor(self.prs, self.style, pal)
        apply_template_colors(self.style)
        self.band_align = PP_ALIGN.LEFT if self.style.get("band_align") == "l" else PP_ALIGN.CENTER
        self.layout_content, self.layout_title = pick_layouts(self.prs, content_layout, title_layout)
        self.band_idx = band_placeholder_idx(self.layout_content, self.prs.slide_height)
        self.layout_plain = next((l for l in self.prs.slide_layouts if l.name == PLAIN_LAYOUT_NAME), None)
        # タイトルの枠の幅 (in) と文字の大きさ (pt)。見出しをタイトルの後ろに足すとき、枠に入るかを見る
        tph = next((ph for ph in self.layout_content.placeholders if ph.placeholder_format.type == PP_PLACEHOLDER.TITLE), None)
        self.title_w = tph.width / 914400 if tph is not None and tph.width else SLIDE_W - 1.2
        sz = self.prs.slide_master._element.xpath("./p:txStyles/p:titleStyle/a:lvl1pPr/a:defRPr/@sz")
        self.title_size = int(sz[0]) / 100 if sz and str(sz[0]).isdigit() else 32.0
        # 結論の置き場（骨格）：band＝下の帯（既定）、box＝下の帯の代わりに淡い橙の結論の囲み、
        # title＝上に小さく話題（タイトルの枠）、その下に大きく結論の一文（帯は無し）。テンプレートの .json の "conclusion"
        # lead＝タイトルの下の副題の1行、column＝左の柱の下。本文の場所はテンプレートの .json の "area"（構造ごとの割合）
        self.conclusion = self.style.get("conclusion", "band")
        self.area = body_area(self.style)
        self.x0, self.x1 = self.area["x"], self.area["right"]
        # 横いっぱいの部品（比べる・前後・2つ並べた図・大きな数字）の範囲。柱のある構造では右の白い所
        self.wide = (self.area["fig_x"], self.x1) if "text_right" in self.area else (self.x0, self.x1)
        self.content_bottom = self.area["bottom"]
        # 上の見出しの領域の下端：図を見出しの横まで上げてよい高さ（結論の一文が上にある構造では、本文の上端の少し上まで）。
        # ほかの構造ではタイトルの枠の下（+0.1 in）か 1.1 in の低くない方。章のナビの構造はタイトルが 0.6〜1.3 in と低く、
        # 1.1 in 固定のままだと、図を header_bottom に置くとタイトルの枠に食い込んでいた（check_layout の構造の検査で見つけた）
        title_bottom = max(((ph.top + ph.height) / 914400 for ph in self.layout_content.placeholders
                            if ph.placeholder_format.type == PP_PLACEHOLDER.TITLE and ph.top is not None and ph.height is not None),
                           default=0.9)
        self.header_bottom = (self.area["top"] - 0.15 if self.conclusion in ("title", "header", "lead")
                              else max(1.1, round(title_bottom + 0.1, 2)))
        self.sections = sections
        # 本文の縦の寄せ：下の帯の無い構造では、上寄せのままだと下が大きく空く（下の帯が下の重しになっていた見本を、
        # 帯の無い構造で組んだら下が空いた反省）。center＝本文の塊を、上の見出しの線から本文の下端までの間で縦の中央に
        self.valign = valign or self.style.get("valign") or ("center" if self.conclusion in ("title", "header", "lead", "box") else "top")
        self.slides: list[Slide] = []

    def _draw_band(self, slide, summary):
        """テンプレートに青帯の枠が無いとき、同じ位置に青帯（C.BAND の面）と白い太字のまとめ文を描く。名前は「青帯」。"""
        sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(BAND_TOP), Inches(SLIDE_W), Inches(SLIDE_H - BAND_TOP))
        sh.name = "青帯"
        sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor.from_string(C.BAND)
        sh.line.fill.background()
        style = sh._element.find(qn("p:style"))
        if style is not None:
            sh._element.remove(style)
        tf = sh.text_frame
        tf.word_wrap = False
        self._set_placeholder_text(sh, summary, align=PP_ALIGN.CENTER)
        for p in tf.paragraphs:
            for r in p.runs:
                r.font.size = Pt(24); r.font.bold = True
                if not r.font.color or r.font.color.type is None:
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    def _add_slide_number(self, slide, layout):
        for ph in layout.placeholders:
            if ph.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER:
                slide.shapes.clone_placeholder(ph)
                sp = slide.shapes[-1]
                txBody = sp.text_frame._txBody
                p = txBody.find(qn("a:p"))
                for child in list(p):
                    p.remove(child)
                fld = p.makeelement(qn("a:fld"), {"id": "{189DD758-679A-0341-A1B9-815B1BDB6AE1}", "type": "slidenum"})
                rpr = fld.makeelement(qn("a:rPr"), {"lang": self.lang_code, "altLang": self.alt_code})
                t = fld.makeelement(qn("a:t"), {})
                t.text = str(len(self.prs.slides))
                fld.append(rpr); fld.append(t); p.append(fld)
                return

    def _set_placeholder_text(self, ph, text: str, align=None, append: bool = False, size: float | None = None):
        tf = ph.text_frame
        lines = split_lines(parse_markup(text))
        for j, line in enumerate(lines):
            p = tf.paragraphs[-1] if append else tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            if align is not None:
                p.alignment = align
            for r in line:
                run = p.add_run()
                run.text = r.text
                if size:
                    run.font.size = Pt(size)
                rPr = run._r.get_or_add_rPr()
                rPr.set("lang", self.lang_code); rPr.set("altLang", self.alt_code)
                if r.baseline:
                    rPr.set("baseline", str(r.baseline))
                if r.color:
                    run.font.color.rgb = RGBColor.from_string(r.color)
                if r.i:
                    run.font.italic = True; run.font.name = "Times New Roman"

    def _cover_span(self, layout) -> tuple:
        """表紙の横の範囲 (in)：左右の端から全面の高さで伸びる飾り（柱・左の帯）を除いた所。題・著者をこの中央に置く。
        ページの中央に置くと、左の淡い柱の構造で題が柱の縁をまたいでいた（check_layout の構造の検査で見つけた）。"""
        x0, x1 = 0.0, SLIDE_W
        parts = ([] if layout._element.get("showMasterSp") == "0" else [layout.slide_master]) + [layout]
        for part in parts:
            for sh in part.shapes:
                if sh.is_placeholder or sh.height is None or sh.height < 0.9 * self.prs.slide_height:
                    continue
                left, right = sh.left / 914400, (sh.left + sh.width) / 914400
                if left <= 0.05:
                    x0 = max(x0, right)
                elif right >= SLIDE_W - 0.05:
                    x1 = min(x1, left)
        return x0, x1

    def title_slide(self, lines: list[str], author: str | None = None, subtitle: str | None = None,
                    size: float = 44, bold: bool = True, roadmap: list[str] | None = None) -> Slide:
        """表紙／区切りスライド（左上の縦棒だけのレイアウト）。lines は節番号付きの題目を1行ずつ。
        論文の表紙（過去の論文紹介のデッキの形）は lines に英題（2行まで）、subtitle に和訳（28pt）、author に著者名（20pt、\\n で2行）。
        元デッキの英題は太字でないので bold=False にする。
        roadmap は、問いから答えまでの段 ["A", "B（Bが答える問い）", "C"]。題の下に、段を点と細い線でつないだ道筋を置く
        （点の下に段の名前、その下に（）の中の問いを小さく）。段の名前が本文の枚の節（slide の title か section）と同じなら、
        その枚の上の小見出しが「A › B › C」の進み具合になり、今の段だけ濃くなる（_breadcrumb）。"""
        slide = self.prs.slides.add_slide(self.layout_title)
        for ph in list(slide.placeholders):  # 空のタイトル枠は使わない（元デッキ同様テキストボックスで置く）
            ph._element.getparent().remove(ph._element)
        s = Slide(self, slide)
        text = "\n".join(lines)
        runs = split_lines(parse_markup(text))
        x0, x1 = self._cover_span(self.layout_title)
        size0 = size
        while True:   # 題が表紙の幅に入らなければ 2pt ずつ小さく（32pt まで。それでも入らない1行の題は2行に折ってやり直す）
            tw = max(text_width_pt(l, size, bold) for l in runs) / 72.0 + 2 * INSET_X + 0.1
            if tw <= x1 - x0 - 0.4:
                break
            if size <= 32:
                if len(runs) == 1:
                    text = wrap_to(text, x1 - x0 - 0.6, size0)
                    runs = split_lines(parse_markup(text))
                    if len(runs) > 1:
                        size = size0
                        continue
                break
            size -= 2
        if tw > x1 - x0 - 0.4:
            self._notes.append((len(self.prs.slides), f"表紙の題が幅に入らない（{size}pt でも {tw:.1f} in > {x1 - x0 - 0.4:.1f} in）："
                                                       f"「{text[:16]}」 → \\n で行を分ける"))
        th = len(runs) * line_height_in(size) * 0.95 + 2 * INSET_Y
        top = 2.44 if len(runs) >= 2 else 2.75
        cx = (x0 + x1) / 2
        s.text(cx - tw / 2, top, text, size=size, bold=bold, align="c", w=tw)
        y = top + th + 0.25
        if subtitle:
            sw = max(text_width_pt(l, 28) for l in split_lines(parse_markup(subtitle))) / 72.0 + 0.3
            b = s.text(cx - sw / 2, y, subtitle, size=28, align="c", w=sw)
            y = b.bottom + 0.3
        if roadmap:
            y = self._roadmap_strip(s, roadmap, x0, x1, y + 0.1) + 0.1
        if author:
            aw = text_width_pt(parse_markup(author), 20) / 72.0 + 0.3
            s.text(cx - aw / 2, max(y + 0.6, 4.98), author, size=20, align="c", w=aw)
        self._add_slide_number(slide, self.layout_title)
        self.slides.append(s)
        return s

    @staticmethod
    def roadmap_steps(roadmap) -> list:
        """道筋の段 ["A", "B（問い）"] → [(名前, 問い)]（問いが無ければ ""）。"""
        out = []
        for r in roadmap or []:
            m = re.match(r"^\s*(.+?)\s*[（(]\s*(.+?)\s*[）)]\s*$", r)
            out.append((m.group(1), m.group(2)) if m else (r.strip(), ""))
        return out

    def _roadmap_strip(self, s, roadmap, x0, x1, y) -> float:
        """表紙の道筋：段を点と細い線でつなぎ、点の下に段の名前（太字）と、その段が答える問い（小さく）。下端の y を返す。
        「今日の道筋：A → B → C」の1行より、段の数と順番が一目で分かる（見本のゼミで、道筋が画面に無いと採点者2人が減点した）。"""
        steps = self.roadmap_steps(roadmap)
        self.roadmap = [n for n, _ in steps]
        k = len(steps)
        lab = "今日の道筋" if self.lang == "日本語" else "Today"
        s.text(x0 + 0.6, y, lab, size=14, color=C.GRAY, name="道筋")
        y += 0.45
        slot = (x1 - x0 - 1.2) / k
        xs = [x0 + 0.6 + slot * (j + 0.5) for j in range(k)]
        if k > 1:
            s.line(xs[0], y + 0.11, xs[-1], y + 0.11, color="C8CED6", width=2.0).name = "道筋の線"
        bottom = y + 0.3
        for x, (name, ask) in zip(xs, steps):
            dot = s.slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x - 0.11), Inches(y), Inches(0.22), Inches(0.22))
            dot.name = "道筋の点"
            dot.fill.solid(); dot.fill.fore_color.rgb = RGBColor.from_string(C.BAND)
            dot.line.fill.background()
            st = dot._element.find(qn("p:style"))
            if st is not None:
                dot._element.remove(st)
            nm = wrap_to(name, slot - 0.15, 18)
            b = s.text(x - (slot - 0.1) / 2, y + 0.3, nm, size=18, bold=True, color=C.BAND, align="c", w=slot - 0.1, name="道筋", fit=False)
            bottom = max(bottom, b.bottom)
            if ask:
                b2 = s.text(x - (slot - 0.1) / 2, b.bottom - 0.02, wrap_to(ask, slot - 0.15, 14), size=14, color=C.TEXT, align="c",
                            w=slot - 0.1, name="道筋", fit=False)
                bottom = max(bottom, b2.bottom)
        return bottom

    def _breadcrumb(self, ph, cur: str):
        """本文の枚の上の小見出し（タイトルの枠）を、道筋の段の進み具合「A › B › C」にする。今の段だけ主色の太字、ほかは灰色。
        ●見出しは、このあと s.heading が「／ 見出し」として後ろに足す。"""
        tf = ph.text_frame
        p = tf.paragraphs[0]
        sep = " › "
        for j, n in enumerate(self.roadmap):
            if j:
                r = p.add_run(); r.text = sep
                r.font.color.rgb = RGBColor.from_string(C.GRAY)
            r = p.add_run(); r.text = n
            rPr = r._r.get_or_add_rPr()
            rPr.set("lang", self.lang_code); rPr.set("altLang", self.alt_code)
            on = n == cur
            r.font.bold = on
            r.font.color.rgb = RGBColor.from_string(C.BAND if on else C.GRAY)

    def slide(self, title: str, summary: str | None = None, section: str | None = None, plain: bool | None = None) -> Slide:
        """本文スライド（タイトル＋結論の置き場）。summary は「このスライドの結論」1文（下の帯・囲み・結論の一文・副題・柱の下。構造による）。
        section は章のナビの構造での今の章（省けば title）。
        summary の無い枚は、自動で帯も●も無い枚になる（「本文（帯なし）」のレイアウト。空の帯を出さない。plain で明示もできる）。
        結論が要るかは、構成案・設計メモの「役割」の列で決まる（本文だけが要る。渡す前の確認が structures.role_mismatches で突き合わせる）。"""
        if plain is None:
            plain = not summary
        if plain and summary:
            print(f"[WARN] 帯なしの枚「{title}」に summary がある → 帯なしの枚には結論を置かない（結論があるなら plain を外す）")
            summary = None
        slide = self.prs.slides.add_slide(self.layout_plain if plain and self.layout_plain is not None else self.layout_content)
        if plain:
            slide.name = PLAIN_MARK
        for ph in list(slide.placeholders):
            t = ph.placeholder_format.type
            if t == PP_PLACEHOLDER.TITLE:
                if getattr(self, "roadmap", None) and (section or title) in self.roadmap and not plain:
                    self._breadcrumb(ph, section or title)   # 道筋の段の名前の枚は、上の小見出しを進み具合に
                else:
                    self._set_placeholder_text(ph, title)
            elif self.band_idx is not None and ph.placeholder_format.idx == self.band_idx:
                if summary:
                    self._set_placeholder_text(ph, summary, align=self.band_align)
                else:
                    ph._element.getparent().remove(ph._element)
            elif ph.placeholder_format.type not in _PH_MINOR:
                ph._element.getparent().remove(ph._element)   # 使わない空の枠（他のテンプレートの本文枠など）は消す
        s = Slide(self, slide)
        s._plain = plain
        if summary and self.band_idx is None:
            if self.conclusion == "box":
                s.conclude_box(summary, y=BOX_TOP, cx=SLIDE_W / 2)
            elif self.conclusion == "title":
                # 結論の一文がこの枚の見出し（名前「見出し」。●見出しは s.heading で、この下に小さく置ける）
                s.text(MESSAGE_POS[0], MESSAGE_POS[1], summary, size=28, bold=True, color=C.BAND, name="見出し")
                s._message = True
            elif self.conclusion == "header":   # 小さな話題の行の下に、大きく結論の一文（濃い墨。入らなければ少し小さく）
                mx, my = self.area.get("message", (0.66, 0.56))
                size = 28 if text_width_pt(parse_markup(summary), 28) / 72.0 < self.area["right"] - mx else 24
                s.text(mx, my + (0.04 if size == 24 else 0), summary, size=size, bold=True, color=C.TEXT, name="見出し")
                s._message = True
            elif self.conclusion == "lead":   # タイトルの下の副題の1行（差し色の太字、24pt）
                lx, ly = self.area.get("lead", (0.75, 0.98))
                # 差し色が白地で 4.5:1 に届かない配色（山吹・オレンジ・珊瑚）では主色で（山吹の副題は 2.0:1 で読めなかった）
                col = C.BULLET if contrast(C.BULLET, "FFFFFF") >= 4.5 else C.BAND
                s.text(lx, ly, summary, size=24, bold=True, color=col, name="見出し")   # この枚の見出しを兼ねる
                s._message = True
            elif self.conclusion == "column":  # 左の柱の、タイトルのすぐ下に結論（柱の幅で折り返す）、その下に差し色の線
                cx, cy, cw = self.area.get("column", (0.45, 1.05, 3.8))
                b = s.text(cx, cy, wrap_to(summary, cw, 20), size=20, bold=True, color=C.BAND, name="結論の一文")
                s.line(cx + 0.08, b.bottom + 0.1, cx + 1.2, b.bottom + 0.1, color=C.BULLET, width=3.0).name = "結論の線"
            else:
                self._draw_band(slide, summary)
        self._add_slide_number(slide, self.layout_content)
        s.cur_x, s.cur_y = self.area["x"], self.area["top"]
        s.section = section or title
        self.slides.append(s)
        return s

    def _draw_nav(self):
        """章のナビの構造：本文の枚の上に、章の名前を並べ、今の章を主色に（保存の前に、全部の章がそろってから描く）。"""
        body = [s for s in self.slides if getattr(s, "section", None)]
        names = self.sections or list(dict.fromkeys(s.section for s in body))
        if not names:
            return
        x0, x1, y, h, gap = 0.45, SLIDE_W - 0.45, 0.08, 0.38, 0.06
        w = (x1 - x0 - gap * (len(names) - 1)) / len(names)
        for s in body:
            for k, n in enumerate(names):
                cur = n == s.section
                s.rect(x0 + k * (w + gap), y, w, h, fill=C.BAND if cur else C.LIGHT, text=n, size=14,
                       color="FFFFFF" if cur else C.TEXT, bold=cur, name="章のナビ")

    def section(self, number, title: str, lead: str | None = None) -> Slide:
        """区切りの枚：全面を主色で塗り、章の番号と題（白）。独立した話が4つ以上の長い発表で、章の頭に。"""
        slide = self.prs.slides.add_slide(self.layout_title)
        for ph in list(slide.placeholders):
            ph._element.getparent().remove(ph._element)
        s = Slide(self, slide)
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, self.prs.slide_width, self.prs.slide_height)
        bg.name = "区切りの地"
        bg.fill.solid(); bg.fill.fore_color.rgb = RGBColor.from_string(C.BAND)
        bg.line.fill.background()
        style = bg._element.find(qn("p:style"))
        if style is not None:
            bg._element.remove(style)
        s.text(1.6, 2.9, f"{number}{self.sp}{title}", size=40, bold=True, color="FFFFFF", name="区切り")
        if lead:
            s.text(1.6, 3.85, lead, size=22, color="FFFFFF", name="区切り")
        self.slides.append(s)
        return s

    def build_up(self, title: str, heading: str, items: list, summary: str | None = None,
                 size: float = 22, gap: float = 0.35, figure=None, fig_x: float = 7.6) -> list:
        """項目を1つずつ足していく枚（漸進表示）：items の数だけ枚を作り、k 枚目は k 個目までを出す。
        前の項目は灰色、今の項目だけ濃く。研究の要約・手順を1項目ずつ話すときに。figure で毎枚の右に同じ図。
        戻り値は作った Slide のリスト。"""
        out = []
        for k in range(1, len(items) + 1):
            s = self.slide(title, summary=summary if k == len(items) else None, plain=False)   # 途中の枚も本文のまま（帯が出たり消えたりしない）
            s.heading(heading)
            s.at(self.area["x"], s.cur_y)
            for j, it in enumerate(items[:k]):
                text = it if j == k - 1 else "{g:" + it + "}"
                s.p(text, size=size, gap=gap, name="漸進表示")
            if figure:
                s.image(figure, x=fig_x, y=1.9)
            out.append(s)
        return out

    HEADER_NAMES = ("見出し", "結論の一文", "結論の線", "章のナビ")

    def _distribute(self):
        """本文の枚ごとに、本文の塊（見出し・結論・ページ番号を除く図形）を、本文の上端から下端までの間で縦の中央に寄せる。
        空きが 0.5 in に満たない枚は動かさない。動かすのは 1 in まで（上に浮きすぎないように）。"""
        top, bottom = self.area["top"], self.area["bottom"]
        for s in self.slides:
            if not hasattr(s, "section"):
                continue
            body = [sh for sh in s.slide.shapes if not sh.is_placeholder and sh.name not in self.HEADER_NAMES
                    and sh.top is not None and sh.height is not None and sh.top / 914400 < bottom
                    and not (sh.name == "結論の囲み" and sh.top / 914400 >= BOX_TOP - 0.05)]   # 下の結論の囲みは動かさない
            if not body:
                continue
            y0 = min(sh.top for sh in body) / 914400
            y1 = max(sh.top + sh.height for sh in body) / 914400
            free = bottom - y1
            gap_top = max(0.0, y0 - top)
            dy = min(1.0, (free - gap_top) / 2)
            if free < 0.5 or dy < 0.15:
                continue
            for sh in body:
                sh.top = sh.top + Emu(int(dy * 914400))

    def fit_report(self, squeeze: bool = True) -> list:
        """組む時点の知らせ [(枚, 文)]：本文の場所に入るか（0.3 in までの超えは塊の間を詰めて直し、出さない）・右の限り・図との間隔・
        図の文字の大きさと、描画の検査の構造の決まり（文の塊の数・箱が小さい・箱のまわりが空いている。check_layout の同じ関数で）。
        1回だけ計算する（save と、設計メモの確認 check_memo.py の見積もりが使う）。"""
        if getattr(self, "_report", None) is not None:
            return self._report
        out = list(self._notes)
        for s in self.slides:
            out += s._fit_check(squeeze)
        out += self._structure_notes()
        self._report = sorted(out, key=lambda x: x[0])
        return self._report

    def _structure_notes(self) -> list:
        """描画の検査の構造の決まり（check_layout.unit_msgs・box_msgs）を、組んだ枚に同じ基準で当てる。"""
        if self.meter is None:
            return []
        try:
            import check_layout as CL
        except Exception:   # noqa: BLE001
            return []
        out = []
        W = self.prs.slide_width / 12700.0
        for s in self.slides:
            if not hasattr(s, "section"):
                continue
            n = s._no()
            try:
                items = _RC.shape_rows(self.meter.rd, s.slide, n)
            except Exception:   # noqa: BLE001
                continue
            if CL.is_qa_slide(items) or CL.is_cover_slide(items):
                continue
            banded = (band_placeholder_idx(s.slide.slide_layout, self.prs.slide_height) is not None
                      or any(sh.name == "青帯" for sh in s.slide.shapes))
            for level, msg in CL.unit_msgs(items) + CL.box_msgs(items, W, CL.BAND_TOP if banded else CL.NOBAND_BOTTOM):
                if level == "ERROR":   # 描画の検査で ERROR になるものだけ（WARN は検査の出力に任せる）
                    out.append((n, msg.split(" → ")[0] + "（描画の検査と同じ基準）"))
        return out

    def save(self, path: str | Path, title: str | None = None, author: str | None = None):
        # 組む段の自動の直し（autofix.py）：語の途中の改行は、組む時点の検査（幅・下端）の前に行の境を動かす。
        # 下付き・「。」・原稿の図の向きは、図形を動かし終えたあと（保存の直前）に pptx の文字を直す。どれも1回だけ
        fixed = getattr(self, "_autofixed", None)
        if fixed is None and _RC is not None:
            from . import autofix
            fixed = self._autofixed = {"改行": autofix.mend_breaks(self)}
        if not getattr(self, "_reported_once", False):
            for n, msg in self.fit_report():
                print(f"[WARN] {n}枚目：{msg}")
            self._reported_once = True
        if self.valign == "center" and not getattr(self, "_distributed", False):
            self._distribute()
            self._distributed = True
        if self.style.get("nav") and not getattr(self, "_nav_drawn", False):
            self._draw_nav()
            self._nav_drawn = True
        if title:
            self.prs.core_properties.title = title
        if author:
            self.prs.core_properties.author = author
        self.prs.core_properties.language = self.lang_code   # check_layout・notes_html がこれで言語を知る
        if fixed is not None and "文字" not in fixed:
            from . import autofix
            fixed["文字"] = autofix.fix_text(self)
            for line in autofix.summary(fixed["改行"], fixed["文字"]):
                print(line)
        self.prs.save(str(path))
        print(f"saved {path} ({len(self.prs.slides)} slides)")
