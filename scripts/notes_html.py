"""発表者ノート（原稿）を、スライド画像と横並びで読める1枚のHTMLにする。

    python notes_html.py "<資料名>_スライド.pptx"            # → <資料名>_原稿.html（スライドと同じフォルダ）
    python notes_html.py deck.pptx -o out.html               # 出力先を指定

- スライド画像は、PowerPoint で一時フォルダに書き出した PDF から作って HTML に埋め込み（1ファイルで完結）、PDF は消す
  （PowerPoint が無い PC では LibreOffice の PDF、それも無ければ PowerPoint を使わない描画 render_check_py.py の画像）
  （原稿HTMLがあるのでスライドの PDF はユーザーのフォルダに残さない）
- 各スライド：左にスライド画像、右に「番号・●見出し・青帯の結論・原稿」。幅が狭い画面では縦に並ぶ
- 原稿は1文ずつ段落に分け、「（資料外の補足）」「（教科書外の補足）」は灰色、「（要確認）」は橙で目立たせる
- ←/→ または j/k でスライド単位に移動、上部の番号から直接飛べる。ブラウザの印刷で PDF にもできる（1スライドずつ改ページ）
- コメントモード（C キーか上部の「コメント」ボタン）：原稿の文章を選ぶ／スライドをドラッグで囲むと、その場所にコメントできる。
  コメントはブラウザ（localStorage）に保存され、「一覧」→「書き出し」で <資料名>_コメント.json になる。
  それを comments_read.py で読み、答えを answers_add.py がこのページの右のサイドバーに入れる（コメントと1組。references/answer-deck.md）。
  作り直すときは、前のページに入っていた答え（と作業フォルダの 質問回答/answers.json）を引き継ぐ
- ライブ（live_server.py が http://localhost:… で出しているとき）：コメントは書いたときに作業フォルダの comments/live.json へ保存され、
  答え（answers.json）が変わると、開いたままのページに出る。ファイルをじかに開いたとき（file://）は、ライブの部分は動かない
- 答えの文の [式] の行と $…$ は組んだ式（MathML。外の部品は読みこまない）、#12 は押すとそのコメントへ移るリンクにする。
  一覧は左の縁のドラッグで幅、A− A＋ で文字の大きさを変えられ（ブラウザが覚える）、開いているあいだは上の枚の番号の列がコメントの目次になる
- コメントへのコメント（追加のコメント #3-1）：一覧の組の「＋ コメントを足す」、コメントモードで答えの文を選ぶ・答えの図を囲む。
  書き出しでは、そのコメントの replies に入る（古い書き出しも読める）。答えのキーは "#3-1"
- 動かせる図（答えの js。references/jsfig.md）：つまみと ▶ で動く図。動かせる図のある答えがあるときだけ、描画部品（assets/jsfig.js）が
  答えの欄に入る（外の部品は読まない）。囲んだ範囲のコメントには、そのときの絵とつまみの値も入る
"""
import argparse
import base64
import html
import io
import json
import re
import unicodedata
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER

sys.path.insert(0, str(Path(__file__).resolve().parent))
import language  # noqa: E402


MARKS = "●■◆▶▷►○□◇◎・▪▸•"   # 見出しの印


def slide_texts(prs):
    """各スライドの（タイトル, ●見出し, 青帯の結論, 原稿）を取り出す。"""
    out = []
    for sl in prs.slides:
        title = heading = band = ""
        for sh in sl.shapes:
            if sh.is_placeholder:
                pf = sh.placeholder_format
                if pf.type == PP_PLACEHOLDER.TITLE:
                    title = sh.text_frame.text.strip()
                elif pf.idx == 13:
                    band = sh.text_frame.text.strip()
            elif sh.name == "見出し" and sh.has_text_frame:
                t = sh.text_frame.text.strip()
                if t[:1] in MARKS:
                    heading = t.lstrip(MARKS).strip()
                else:   # 結論を見出しにする構造（結論ヘッダー・結論タイトル・副題）：印の無い「見出し」は、その枚の結論
                    band = band or t
            elif sh.name == "結論の一文" and sh.has_text_frame:   # 左の柱の結論
                band = band or sh.text_frame.text.strip()
        sep = "　／　" if "　／　" in title else "  /  " if "  /  " in title else None
        if sep:   # 結論が上にある構造では、●見出しをタイトルの行の後ろに「／ 見出し」と足してある（日本語でないデッキは「  /  」）
            title, heading = (x.strip() for x in title.split(sep, 1))
        if not title:  # 表紙・区切り：いちばん大きい文字を題目に
            boxes = [sh for sh in sl.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
            if boxes:
                big = max(boxes, key=lambda s: max(((r.font.size or 0) for p in s.text_frame.paragraphs for r in p.runs), default=0))
                title = big.text_frame.text.strip()
        notes = sl.notes_slide.notes_text_frame.text.strip() if sl.has_notes_slide else ""
        out.append((title, heading, band, notes))
    return out


QID = re.compile(r"^\s*(\d+-\d+)[\s　]+(.*)$", re.S)


def join_lines(t: str) -> str:
    """スライドで折った問題文を1行に戻す。日本語どうしは詰め、英字などをまたぐ所は空白1つ
    （英語の見本で「Smith(2021)」「usethe claim」のように語がくっついた）。"""
    def glue(m):
        a, b = m.string[m.start() - 1:m.start()], m.string[m.end():m.end() + 1]
        wide = lambda c: bool(c) and unicodedata.east_asian_width(c) in "WF"
        return "" if (wide(a) and wide(b)) else " "
    return re.sub(r"\s*\n[\s　]*", glue, t).strip()


def slide_questions(prs):
    """確認問題のスライド（●見出しに「問題」があり「解答」がない）から、問題番号と問題文を取り出す。
    問題は「1-1　問題文」の形で1問1つのテキスト枠になっている（build.py の qa()）。戻り値はスライドごとの [(番号, 問題文)]"""
    out = []
    for sl in prs.slides:
        heading = next((sh.text_frame.text for sh in sl.shapes if sh.name == "見出し" and sh.has_text_frame), "")
        qs = []
        if language.quiz_kind(heading) == "確認問題" or ("問題" in heading and "解答" not in heading):
            for sh in sl.shapes:
                if sh.has_text_frame and not sh.is_placeholder:
                    m = QID.match(sh.text_frame.text)
                    if m:
                        qs.append((m.group(1), join_lines(m.group(2))))
        out.append(qs)
    return out


def slide_images(pdf_path, width=1400, quality=82):
    import pymupdf as fitz  # PyMuPDF（古い呼び名 fitz は将来なくなる）。PDF を使う所でだけ読む（無くても他は動く）
    doc = fitz.open(pdf_path)
    imgs = []
    for page in doc:
        z = width / page.rect.width
        pix = page.get_pixmap(matrix=fitz.Matrix(z, z))
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality, optimize=True)
        imgs.append(base64.b64encode(buf.getvalue()).decode())
    doc.close()   # 一時フォルダを消せるように閉じる（Windows）
    return imgs


SENT = re.compile(r"[^。！？]*[。！？]+[」）』]*|[^。！？]+$")


LAB = r"(資料外の補足|教科書外の補足|資料外|要確認|図について)"


def tagify(esc):
    """先頭の「（資料外の補足）」などを札に変える。戻り値 (HTML, 札を付けたか)。"""
    if re.match(r"^（" + LAB + "：", esc):          # 「（教科書外の補足：本文。）」
        return re.sub(r"）$", "", re.sub(r"^（" + LAB + "：", r'<span class="tag">\1</span>', esc)), True
    if re.match(r"^（" + LAB + "）", esc):          # 「（資料外の補足）本文。」
        return re.sub(r"^（" + LAB + "）", r'<span class="tag">\1</span>', esc), True
    return esc, False


def format_notes(text):
    """原稿をHTMLの段落に。
    - 改行のある原稿（読み上げ原稿, notes.md）：行＝段落のまま。「※」で始まる行は読まない補足として灰色の囲みに
    - 改行のない原稿（従来のメモ形式）：1文ずつ段落に分ける
    資料外の補足・要確認・図についての札は、どちらの形でも付ける。"""
    lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
    if len(lines) > 1:
        out, srcs = [], []
        for l in lines:
            if re.match(r"^※\s*(?:出典[：:]|（出典）|Source:)", l):   # 出典は枚の最後に「出典（n件）」でたたむ（本文の流れを切らない）
                s = html.escape(re.sub(r"^※\s*(?:出典[：:]|（出典）|Source:)\s*", "", l))
                if s and s not in srcs:
                    srcs.append(s)
                continue
            if l.startswith("※"):
                body, tagged = tagify(html.escape(l[1:].strip()))
                cls = "aside check" if "要確認" in l[:8] else "aside"
                out.append(f'<p class="{cls}">{body if tagged else "<span class=tag>補足</span>" + body}</p>')
            else:
                out.append(f"<p>{html.escape(l)}</p>")
        if srcs:
            en = any(l.startswith("※ Source") for l in lines)
            label = f"Sources ({len(srcs)})" if en else f"出典（{len(srcs)}件）"
            out.append(f'<details class="src"><summary>{label}</summary>' + "".join(f'<p class="aside">{s}</p>' for s in srcs) + "</details>")
        return "\n".join(out)
    paras = []
    for block in lines:
        for s in SENT.findall(block):
            s = s.strip()
            if not s:
                continue
            cls = ""
            if re.match(r"^（(資料外|教科書外)", s) or "資料外の補足" in s[:12]:
                cls = "extra"
            elif s.startswith("（要確認）") or s.startswith("（要確認"):
                cls = "check"
            elif re.match(r"^（図について", s):
                cls = "fig"
            esc, _ = tagify(html.escape(s))
            paras.append(f'<p class="{cls}">{esc}</p>' if cls else f"<p>{esc}</p>")
    return "\n".join(paras) or '<p class="empty">（原稿なし）</p>'


CSS = """
:root{--band:#215F99;--text:#3d3d3e;--ink:#1f2a36;--muted:#8c8c8c;--line:#e3e8ef;--bg:#f6f8fb;--card:#fff;--extra:#7a7a7a;--check:#b45309;--accent:#005AFF}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--text);font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",system-ui,sans-serif;line-height:1.85}
header{position:sticky;top:0;z-index:5;background:var(--card);border-bottom:1px solid var(--line);padding:10px 20px}
header h1{margin:0;font-size:18px;color:var(--band)}
header .sub{font-size:12px;color:var(--muted);margin-left:10px;font-weight:normal}
nav{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}
nav a{font-size:12px;min-width:28px;text-align:center;padding:2px 6px;border:1px solid var(--line);border-radius:4px;color:var(--text);text-decoration:none}
nav a.on{background:var(--band);color:#fff;border-color:var(--band)}
main{margin:0 auto;padding:14px 16px 60vh}
section{display:grid;grid-template-columns:minmax(0,1.75fr) minmax(0,1fr);gap:22px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:18px;margin:0 0 18px;scroll-margin-top:96px}
section.cur{border-color:var(--band);box-shadow:0 0 0 2px rgba(33,95,153,.15)}
.img{position:sticky;top:110px;align-self:start}
.img img{width:100%;display:block;border:1px solid var(--line);border-radius:4px}
.meta{font-size:13px;color:var(--muted);margin-bottom:16px}
h2{font-size:21px;margin:2px 0 8px;color:var(--text)}
h2 .dot{color:var(--accent)}
.band{display:inline-block;background:var(--band);color:#fff;font-weight:bold;font-size:15px;padding:4px 12px;border-radius:4px;margin-bottom:10px}
/* 原稿はスライドの本文（20pt）より少し小さく、墨色でスライドの文字と見分ける（フォントはゴシックのまま。明朝はユーザーの好みでなかった）。
   スライド画像の幅は画面幅に比例するので、文字も vw で追従させる（画像列≈画面の62%、20pt≈スライド幅の2.1% ⇒ 本文≈1.3vw） */
.notes{color:var(--ink)}
.notes p{margin:0 0 .7em;font-size:clamp(13px,1.0vw,18px);line-height:1.9}
.notes p.extra{color:var(--extra);font-size:.88em}
.notes p.fig{color:var(--extra);font-size:.88em}
.notes p.check{color:var(--check)}
.notes .tag{font-size:12px;border:1px solid currentColor;border-radius:3px;padding:0 4px;margin-right:6px;white-space:nowrap}
.notes p.empty{color:var(--muted)}
.notes p.aside{font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",sans-serif;color:var(--extra);font-size:clamp(12px,.82vw,14.5px);line-height:1.7;border-left:3px solid var(--line);padding-left:10px;margin-top:.9em}
.notes details.src{margin-top:.9em;color:var(--extra);font-size:clamp(12px,.82vw,14.5px)}
.notes details.src summary{cursor:pointer;width:max-content}
.notes details.src p.aside{margin:.4em 0 0}
.notes p.aside.check{color:var(--check);border-left-color:#f3c48b}
.help{font-size:12px;color:var(--muted);margin-left:auto}
/* ---- コメント機能 ---- */
:root{--cm:#c2410c;--cmbg:#fff1d6}
.navrow{display:flex;align-items:flex-start;gap:12px;margin-top:6px}
.navrow nav{flex:1;margin-top:0}
.tools{display:flex;gap:6px;flex-shrink:0}
.tools button,.cm-pop button,.cm-panel button{font:inherit;font-size:12px;line-height:1.6;padding:2px 10px;border:1px solid #cfd6e0;border-radius:4px;background:#fff;color:var(--text);cursor:pointer}
.tools button:hover,.cm-pop button:hover,.cm-panel button:hover{border-color:var(--band)}
.tools button.on{background:var(--cm);border-color:var(--cm);color:#fff}
.tools kbd{font-family:inherit;font-size:11px;opacity:.75;margin-left:4px}
.cm-banner{display:none;margin-top:6px;font-size:12px;color:var(--cm);background:var(--cmbg);border-radius:4px;padding:3px 10px}
body.cm-on .cm-banner{display:block}
body.cm-on section{border-color:#f0c99a}
.shot{position:relative;user-select:none}
body.cm-on .shot{cursor:crosshair}
.cm-layer{position:absolute;inset:0}
.cm-rect{position:absolute;border:2px solid var(--cm);background:rgba(194,65,12,.07);border-radius:2px;cursor:pointer}
.cm-rect.tmp{border-style:dashed;pointer-events:none}
.cm-rect::after{content:attr(data-n);position:absolute;top:-11px;left:-11px;min-width:20px;height:20px;padding:0 5px;border-radius:10px;background:var(--cm);color:#fff;font-size:11px;line-height:20px;text-align:center}
.cm-rect.tmp::after{content:none}
mark.cm-hl{background:var(--cmbg);color:inherit;border-bottom:2px solid #f59e0b;cursor:pointer;padding:0}
mark.cm-hl.last::after{content:attr(data-n);font-size:10px;font-weight:bold;vertical-align:super;color:var(--cm);margin-left:1px}
mark.cm-hl.flash,.cm-rect.flash{outline:3px solid #f59e0b;outline-offset:1px}
body.cm-on .notes{cursor:text}
.cm-pop{position:fixed;z-index:30;width:340px;max-width:92vw;background:#fff;border:1px solid #d0d7e2;border-radius:8px;box-shadow:0 8px 28px rgba(0,0,0,.18);padding:10px 12px;display:none}
.cm-pop.open{display:block}
.cm-pop .k{font-size:12px;color:var(--muted);margin-bottom:4px}
.cm-pop .q{font-size:12px;color:#7c5a1a;background:var(--cmbg);border-radius:4px;padding:3px 6px;max-height:4.8em;overflow:auto;margin-bottom:6px}
.cm-pop textarea{width:100%;min-height:84px;font:inherit;font-size:14px;line-height:1.6;border:1px solid #cfd6e0;border-radius:4px;padding:6px 8px;resize:vertical}
.cm-pop .row{display:flex;gap:6px;justify-content:flex-end;align-items:center;margin-top:6px}
.cm-pop .row .del{margin-right:auto;color:#b91c1c}
.cm-pop .hint{font-size:11px;color:var(--muted);margin-right:auto}
.cm-panel{position:fixed;top:0;right:0;bottom:0;width:min(var(--listw),92vw);z-index:25;background:#fff;border-left:1px solid var(--line);box-shadow:-6px 0 20px rgba(0,0,0,.08);transform:translateX(105%);transition:transform .18s;display:flex;flex-direction:column}
.cm-panel.open{transform:none}
.cm-panel .hd{padding:10px 14px;border-bottom:1px solid var(--line)}
.cm-panel .hd b{color:var(--band)}
.cm-panel .hd .row{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}
.cm-panel .hd .x{float:right}
.cm-panel .list{overflow:auto;padding:10px 14px;flex:1}
.cm-panel .note{font-size:12px;color:var(--muted);margin:0 0 8px}
.cm-item{border:1px solid var(--line);border-radius:6px;padding:8px 10px;margin-bottom:8px;font-size:13px;line-height:1.6;cursor:pointer}
.cm-item:hover{border-color:var(--band)}
.cm-item .k{font-size:12px;color:var(--muted)}
.cm-item .k b{color:var(--cm)}
.cm-item .q{font-size:12px;color:#7c5a1a;margin:2px 0}
.cm-item .lost{color:#b91c1c;font-size:12px}
.cm-item .t{white-space:pre-wrap;color:var(--ink)}
/* ---- 答え（右のサイドバーにコメントと1組。answers_add.py がページに入れる） ---- */
:root{--ok:#3f8a36;--okbg:#e6f4e3;--listw:440px;--ls:1}
@media (min-width:900px){body.panel-open header,body.panel-open main{margin-right:var(--listw)}}
@media (max-width:899px){header{padding-right:104px!important}header h1{cursor:pointer;font-size:16px}header h1::after{content:" ▾";font-size:12px;color:var(--muted)}header.open h1::after{content:" ▴"}header:not(.open) .sub,header:not(.open) .help,header:not(.open) nav{display:none}header.open .sub{display:block;margin-left:0}.navrow{flex-wrap:wrap;margin-top:0}.tools{position:absolute;top:6px;right:8px;flex-direction:column;gap:3px}.tools button{font-size:11px;line-height:1.5;padding:1px 8px}.cm-panel{top:auto;left:0;width:100%;height:62vh;border-left:none;border-top:1px solid var(--line);border-radius:12px 12px 0 0;transform:translateY(105%)}#cm-grip{display:none}}
.cm-filt{display:flex;gap:4px;flex-wrap:wrap;margin-top:6px}
.cm-panel .cm-filt button.on{background:var(--band);border-color:var(--band);color:#fff}
.cm-item.sel{border-color:var(--band);box-shadow:0 0 0 2px rgba(33,95,153,.15)}
.cm-item.page{background:#fafafa}
.cm-item.st-ans .k b,.cm-item.st-unread .k b{color:var(--ok)}
.cm-item .tagn{margin-left:6px;font-size:11px;color:var(--cm);border:1px solid currentColor;border-radius:3px;padding:0 4px}
.cm-item .pg{font-size:11px;color:var(--muted);margin-top:4px}
.cm-item .acts{margin-top:4px;text-align:right}
.ans{margin-top:6px;border-top:1px dashed var(--line);padding-top:4px}
.cm-panel .ans-h{display:flex;gap:6px;align-items:baseline;width:100%;text-align:left;border:none;background:none;padding:2px 0;cursor:pointer;font-size:13px}
.cm-panel .ans-h::before{content:'▸';color:var(--muted)}
.cm-panel .ans.open .ans-h::before{content:'▾'}
.ans-h b{color:var(--ok);flex-shrink:0}
.ans-h .sum{color:var(--muted);overflow:hidden;white-space:nowrap;text-overflow:ellipsis;flex:1;min-width:0}
.ans.open .ans-h .sum{display:none}
.ans-h .new{font-size:11px;color:#fff;background:var(--accent);border-radius:8px;padding:0 6px;flex-shrink:0}
.ans-h .figmark{font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:3px;padding:0 4px;flex-shrink:0}
.ans-b{display:none;color:var(--ink);font-size:13.5px;line-height:1.75;background:#f3f8f1;border-left:3px solid #6aa84f;border-radius:3px;padding:6px 10px;margin-top:4px}
.ans.open .ans-b{display:block}
.ans-b p{margin:0 0 .4em}
.ans-b p.aside{color:var(--extra);font-size:12px}
.ans-fig{display:block;max-width:100%;max-height:260px;width:auto;height:auto;margin:6px auto 2px;border:1px solid var(--line);border-radius:4px;background:#fff;cursor:zoom-in}
mark.cm-hl.st-ans,mark.cm-hl.st-unread{background:var(--okbg);border-bottom-color:#5aa350}
mark.cm-hl.st-ans.last::after{color:var(--ok)}
mark.cm-hl.st-unread.last::after{color:var(--accent)}
.cm-rect.st-ans,.cm-rect.st-unread{border-color:#5aa350;background:rgba(90,163,80,.08)}
.cm-rect.st-ans::after{background:#5aa350}
.cm-rect.st-unread::after{background:var(--accent)}
.qa-badge{font:inherit;font-size:12px;margin-left:8px;padding:1px 8px;border:1px solid #5aa350;border-radius:4px;background:var(--okbg);color:var(--ok);cursor:pointer}
.cm-zoom{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.6);display:none;align-items:center;justify-content:center;cursor:zoom-out}
.cm-zoom.open{display:flex}
.cm-zoom img{max-width:94vw;max-height:92vh;background:#fff;border-radius:6px}
/* 動かせる図（答えの js）：図は canvas、その下につまみの列（▶・名前・つまみ・値）。図の幅は、高さが一覧の図の上限（260px）に収まるように、図の横÷縦（--ar）から決める */
.jsbox{--ar:1.6}
.ans-shot.jsw{width:min(100%,calc(260px*var(--ls)*var(--ar)))}
.ans-shot.jsw .ans-fig{display:block;width:100%;height:auto;max-height:none}
canvas.ans-fig{background:#fff;cursor:zoom-in}
body.cm-on .ans-shot canvas.ans-fig{cursor:crosshair}
.jsctl{width:min(100%,calc(260px*var(--ls)*var(--ar)));margin:2px auto 6px;font-size:calc(12px*var(--ls));color:var(--muted)}
.jsrow{display:flex;align-items:center;gap:8px;margin:2px 0;cursor:default}
.jsrow .jsplay{flex:none;width:26px;height:22px;padding:0;border:1px solid #cfd6e0;border-radius:4px;background:#fff;color:var(--ink);font-size:11px;line-height:1;cursor:pointer}
.jsrow .jsplay.none{border:0;background:none}
.jsrow .jsl{flex:none;max-width:46%}
.jsrow input[type=range]{flex:1;min-width:60px;accent-color:var(--band);cursor:pointer}
.jsrow output{flex:none;min-width:2.6em;text-align:right;font-variant-numeric:tabular-nums}
.jsrow output:empty{display:none}
.figwait{display:block;text-align:center;font-size:calc(11px*var(--ls));color:var(--muted)}
.cm-zoom .jsbig{display:none;width:min(1100px,94vw,calc((100vh - 170px)*var(--ar,1.5)));cursor:default}
.cm-zoom .jsbig canvas{display:block;width:100%;height:auto;background:#fff;border-radius:6px}
.cm-zoom .jsbig .jsctl{width:auto;margin:10px 0 0;padding:8px 12px;border-radius:6px;background:#fff;color:var(--ink);font-size:14px}
.cm-toast{position:fixed;right:16px;bottom:16px;z-index:40;max-width:min(460px,92vw);background:#1f2a36;color:#fff;font-size:13px;line-height:1.6;padding:8px 14px;border-radius:6px;box-shadow:0 6px 20px rgba(0,0,0,.2);opacity:0;transform:translateY(8px);transition:.2s;pointer-events:none}
.cm-toast.open{opacity:1;transform:none}
/* 確認問題に答える欄 */
.qa{margin-top:18px;border-top:1px dashed var(--line);padding-top:12px}
.qa-h{font-size:13px;color:var(--band);font-weight:bold;margin-bottom:8px}
.qa-row{margin-bottom:10px}
.qa-btn{font:inherit;font-size:13px;padding:3px 12px;border:1px solid var(--band);border-radius:4px;background:#fff;color:var(--band);cursor:pointer}
.qa-btn:hover{background:#eef4fb}
.qa-btn.done{border-color:#cfd6e0;color:var(--muted)}
.qa-ans{white-space:pre-wrap;font-size:14px;line-height:1.7;color:var(--ink);background:#f3f8f1;border-left:3px solid #6aa84f;border-radius:3px;padding:4px 10px;margin-top:5px}
.qa-ans:empty{display:none}
/* ライブ（live_server.py で開いているとき）：件数の横の「● ライブ」、止まった・新しい版の知らせ、回答中・順番待ちの印 */
#live-dot{align-self:center;font-size:12px;font-weight:bold;color:var(--ok);white-space:nowrap}
#live-dot.bad{color:#b91c1c}
#live-dot[hidden],.live-st[hidden]{display:none}
.live-st{margin-top:6px;font-size:12px;color:var(--ok);background:var(--okbg);border-radius:4px;padding:3px 10px}
.live-st.bad{color:#b91c1c;background:#fde8e8;font-weight:bold}
.live-st button{font:inherit;font-size:12px;padding:0 10px;margin-left:6px;border:1px solid var(--ok);border-radius:4px;background:#fff;color:var(--ok);cursor:pointer}
body.live #cm-export2{display:none}
.cm-item .tagn.work{color:var(--ok)}
.cm-item .tagn.wait{color:var(--muted)}
.ansload{margin-top:6px;padding:6px 10px 8px;border-left:3px solid #6aa84f;border-radius:3px;background:#f3f8f1;font-size:12px;font-weight:bold;color:var(--ok)}
.ansload .sp{display:inline-block;width:12px;height:12px;margin-right:8px;vertical-align:-2px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:ansspin .8s linear infinite}
.ansload .sk{height:8px;margin-top:7px;border-radius:4px;background:linear-gradient(90deg,#dfe9dc 25%,#c9dcc4 50%,#dfe9dc 75%);background-size:200% 100%;animation:ansshim 1.3s linear infinite}
.ansload .sk:nth-of-type(2){width:92%}
.ansload .sk:nth-of-type(3){width:64%}
@keyframes ansspin{to{transform:rotate(360deg)}}
@keyframes ansshim{from{background-position:200% 0}to{background-position:0 0}}
@media (prefers-reduced-motion:reduce){.ansload .sp,.ansload .sk{animation:none}}
/* 答えの式：文字の並びではなく、組んだ式で出す。ansMath が TeX に近い書き方を MathML に直す（ブラウザがそのまま組む。外の部品は要らず、オフラインで開ける）。
   [式] の行は白い帯、文の中の $…$ はその場に。答えの中の #12（#12-3）は、押すとそのコメントへ移る */
.ans-b .fx{margin:.5em 0;padding:.45em .6em;text-align:center;color:var(--ink);background:#fff;border-radius:6px;overflow-x:auto;overflow-y:hidden;scrollbar-width:thin}
.ans-b .fx .fxl+.fxl{margin-top:.4em}
.ans-b math{font-family:"Cambria Math","STIX Two Math","Latin Modern Math",math;font-size:1.1em}
.ans-b .fx math{font-size:1.2em}
.ans-b math mtext{font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",system-ui,sans-serif;font-size:.86em}
.ans-b a.rf{color:inherit;text-decoration:underline dotted;text-underline-offset:2px;cursor:pointer;white-space:nowrap}
.ans-b a.rf:hover{color:var(--ok)}
/* 一覧の幅（左の縁をドラッグ。ダブルクリックで元の幅）と、一覧の文字の大きさ（A− A＋）。どちらもブラウザが覚え、ほかのデッキのページでも同じになる */
#cm-grip{position:absolute;top:0;bottom:0;left:-5px;width:11px;cursor:ew-resize;z-index:2;touch-action:none}
#cm-grip::after{content:"";position:absolute;top:0;bottom:0;left:4px;width:3px;background:var(--band);opacity:0;transition:opacity .15s}
#cm-grip:hover::after,body.cm-drag #cm-grip::after{opacity:.55}
.cm-panel:not(.open) #cm-grip{display:none}
body.cm-drag{cursor:ew-resize;-webkit-user-select:none;user-select:none}
body.cm-drag .cm-panel{transition:none}
.cm-panel .hd .fs{float:right;display:flex;gap:4px;margin-right:6px}
.cm-panel .hd .fs button{font-weight:bold;padding:2px 8px}
.cm-panel .hd .fs button:disabled{opacity:.35;cursor:default}
.cm-item{font-size:calc(13px*var(--ls))}
.cm-item .k,.cm-item .q,.cm-item .lost{font-size:calc(12px*var(--ls))}
.cm-item .tagn,.cm-item .pg{font-size:calc(11px*var(--ls))}
.cm-panel .ans-h{font-size:calc(13px*var(--ls))}
.ans-h .new,.ans-h .figmark{font-size:calc(11px*var(--ls))}
.ans-b{font-size:calc(13.5px*var(--ls))}
.ans-b p.aside{font-size:calc(12px*var(--ls))}
.ans-fig{max-height:calc(260px*var(--ls))}
.ansload{font-size:calc(12px*var(--ls))}
/* コメントの目次：一覧を開いていてコメントがあるあいだ、上の枚の番号の列の代わりに出す（枚ごとに、枚の番号とコメントの番号を並べる）。
   番号の色は本文の印と同じ：緑＝答えあり・青＝未読の答え・橙＝まだ答えなし。押すと一覧と本文がそのコメントへ移る。左の小さなボタンで枚の目次に戻せる */
.navbox{flex:1;min-width:0;display:flex;align-items:flex-start;gap:6px}
#snav[hidden],.ctoc[hidden],.toc-sw[hidden]{display:none}
.toc-sw{flex:none;font:inherit;font-size:11px;line-height:1.6;margin-top:2px;padding:1px 6px;border:1px dashed #cfd6e0;border-radius:4px;background:#fff;color:var(--band);cursor:pointer;white-space:nowrap}
.toc-sw:hover{border-color:var(--band)}
.ctoc{position:relative;flex:1;min-width:0;display:flex;flex-wrap:wrap;align-items:center;gap:4px 3px;max-height:58px;overflow-y:auto;scrollbar-width:thin;line-height:1.5;padding:1px 2px}
.ctoc a{text-decoration:none;cursor:pointer}
.ctoc .g{font-size:12px;min-width:28px;text-align:center;padding:1px 6px;margin-left:8px;border:1px solid var(--line);border-radius:4px;color:var(--muted)}
.ctoc .g:first-child{margin-left:0}
.ctoc .g.cur{border-color:var(--band);color:var(--band);font-weight:bold}
.ctoc .c{font-size:12px;font-weight:bold;padding:0 6px;border-radius:9px;border:1px solid transparent}
.ctoc .c.st-ans{color:var(--ok);background:var(--okbg)}
.ctoc .c.st-unread{color:#fff;background:var(--accent)}
.ctoc .c.st-none{color:var(--cm);background:var(--cmbg)}
.ctoc .c.top{border-color:currentColor}
.ctoc .c.st-unread.top{border-color:#1f2a36}
.ctoc .c.sel{box-shadow:0 0 0 2px rgba(33,95,153,.45)}
.ctoc .none{font-size:12px;color:var(--muted)}
.ctoc .c.r{font-weight:normal;font-size:11px;padding:0 4px}
/* コメントへのコメント（追加のコメント #3-1）：もとのコメントと答えの下に、右へ下げて左に線を引く（答えの箱と見分けがつくよう 18px） */
.cm-item .rp{margin:8px 0 0 18px;padding:4px 6px 4px 10px;border-left:2px solid #cfd6e0;cursor:pointer}
.cm-item .rp.sel{background:#eef4fb;border-left-color:var(--band);border-radius:0 4px 4px 0}
.cm-item .rp.flash{outline:3px solid #f59e0b;outline-offset:1px}
.cm-item .rp.st-none .k b{color:var(--cm)}
.cm-item .rp.st-ans .k b,.cm-item .rp.st-unread .k b{color:var(--ok)}
.cm-item .more{margin-top:6px}
.cm-panel .rp-add{border-style:dashed;color:var(--band)}
.cm-item a.rf{color:inherit;text-decoration:underline dotted;text-underline-offset:2px;cursor:pointer}
.rgn{position:relative;overflow:hidden;width:min(180px,100%);margin:3px 0;border:1px solid var(--line);border-radius:3px;background:#fff}
.rgn img{position:absolute;max-width:none;display:block}
/* 答えの図：コメントモードで囲むと、その範囲への追加のコメント（囲んだ範囲は図の上に枠と番号で出す） */
.ans-shot{position:relative;display:block;width:fit-content;max-width:100%;margin:6px auto 2px}
.ans-shot .ans-fig{margin:0}
.ans-shot .cm-layer{pointer-events:none}
.ans-shot .cm-rect{pointer-events:auto}
body.cm-on .ans-shot,body.cm-on .ans-shot .ans-fig{cursor:crosshair;-webkit-user-select:none;user-select:none}
@media (max-width:900px){section{grid-template-columns:1fr}.img{position:static}.notes p{font-size:15px}main{padding:12px 12px 40vh}header{padding:8px 12px}}
@media print{header{position:static}nav,.ctoc,.toc-sw,.help,.tools,.live-st,.cm-banner,.cm-pop,.cm-panel,.cm-layer,.qa-btn,.qa-badge,.cm-zoom,.jsctl{display:none}body.panel-open header,body.panel-open main{margin-right:0}mark.cm-hl{background:none;border:none}mark.cm-hl.last::after{content:none}main{padding:0}section{break-inside:avoid;break-after:page;border:none;box-shadow:none;grid-template-columns:1fr;gap:10px}.img{position:static}.img img{max-height:45vh;width:auto;margin:0 auto}body{background:#fff}}
"""

JS = r"""
const secs=[...document.querySelectorAll('section')],links=[...document.querySelectorAll('nav a')];
let cur=0;
function mark(i){cur=i;secs.forEach((s,k)=>s.classList.toggle('cur',k===i));links.forEach((a,k)=>a.classList.toggle('on',k===i));
 try{follow(i);ctocCur(i)}catch(e){}}   // 右のサイドバーとコメントの目次も、読んでいる枚へ付いていく（初めの1回は、まだ定義の前）
function go(i){i=Math.max(0,Math.min(secs.length-1,i));secs[i].scrollIntoView({block:'start'});mark(i);history.replaceState(null,'','#s'+(i+1));}
const tgt=e=>e.target instanceof Element?e.target:document.body;
document.addEventListener('keydown',e=>{if(tgt(e).closest('input,textarea,.jsctl')||e.ctrlKey||e.metaKey||e.altKey)return;
 if(['ArrowRight','ArrowDown','j','PageDown',' '].includes(e.key)){e.preventDefault();go(cur+1);}
 if(['ArrowLeft','ArrowUp','k','PageUp'].includes(e.key)){e.preventDefault();go(cur-1);}});
const io=new IntersectionObserver(es=>{es.forEach(en=>{if(en.isIntersecting&&en.intersectionRatio>.5)mark(secs.indexOf(en.target));});},{threshold:[.5]});
secs.forEach(s=>io.observe(s));
const h=location.hash.match(/^#s(\d+)$/);if(h)go(+h[1]-1);else mark(0);

/* ================= コメント機能 =================
   文章：コメントモードで原稿の文章を選ぶ → その範囲にコメント（引用＋前後の文脈＋文字位置で記録）
   スライド：コメントモードでスライド画像をドラッグ → 囲んだ範囲にコメント（画像に対する 0〜1 の割合で記録）
   保存はこのブラウザの localStorage。「一覧」→「書き出し」で JSON にして AI に渡す */
const KEY='zemi-comments:'+document.title;
const $=s=>document.querySelector(s);
$('header h1').addEventListener('click',()=>$('header').classList.toggle('open'));   /* スマホ：タイトルを押すと、枚数・ページ番号・操作の説明が開く */
let C=[],on=false,drag=null,pop=null,IT=[];
const D0=(()=>{try{return JSON.parse(document.getElementById('cm-answers').textContent)||{}}catch(e){return{}}})(),A=Array.isArray(D0.answers)?D0.answers:[],
  AM=Object.fromEntries(A.map(a=>[a.id,a])),SEENKEY='zemi-seen:'+document.title,PANELKEY='zemi-panel:'+document.title,opened=new Set();
let seen={},filt='all',selId=null,touched=0;try{seen=JSON.parse(localStorage.getItem(SEENKEY)||'{}')}catch(e){}
/* ライブ：live_server.py が出しているページ（http://localhost:…）のときだけ on になる。ファイルをじかに開いたときは、今までどおり */
const LIVE={on:false,v:'',cv:null,path:'',html0:null,working:new Set(),wk:'',attend:false,got:new Set()};
const FIRST_SEEN=(()=>{try{return localStorage.getItem(SEENKEY)===null}catch(e){return false}})();
function load(){try{C=JSON.parse(localStorage.getItem(KEY)||'[]')}catch(e){C=[]}}
function save(){try{localStorage.setItem(KEY,JSON.stringify(C))}catch(e){if(!LIVE.on)alert('ブラウザに保存できませんでした。「書き出し」でファイルに残してください。')}
  livePush()}   // ライブ中は、作業フォルダ（comments/live.json）にも保存する
function saveLocal(){try{localStorage.setItem(KEY,JSON.stringify(C))}catch(e){}}
function nextN(){return C.reduce((m,c)=>Math.max(m,c.n),0)+1}
function uid(){return 'c'+Date.now().toString(36)+Math.random().toString(36).slice(2,6)}
function esc(s){return String(s).replace(/[&<>"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]))}
/* ---- コメントへのコメント（追加のコメント）：c.replies＝[{id, n, comment, created, updated?, of?, on?, quote?, rect?}]。番号は #3-1（もとの番号-追加の番号）。
   of・on はどこへのコメントか（of＝"#3" か "#3-1"、on＝ans 答えの文・fig 答えの図（rect は図に対する 0〜1 の割合）・cm コメントの文）。
   答えは id で引く（answers_add.py のキーは "#3-1"）。ページに入っている答えにだけある追加のコメントは PR に（ブラウザに無いもの。保存しない）（REPLY-BEGIN） */
let PR=new Map();
const RS=c=>{const P=PR.get(c.id);return P?[...(c.replies||[]),...P].sort((p,q)=>p.n-q.n):(c.replies||[])},ents=c=>[c,...RS(c)];
const keyOf=(c,r)=>'#'+c.n+(r?'-'+r.n:'');
function nextRn(c){return RS(c).reduce((m,r)=>Math.max(m,r.n||0),0)+1}
function findAny(id){for(const c of IT){if(c.id===id)return{c,r:null};const r=RS(c).find(x=>x.id===id);if(r)return{c,r}}return null}
function byKey(k){const m=String(k||'').match(/^#?(\d+)(?:-(\d+))?$/);if(!m)return null;const c=IT.find(x=>String(x.n)===m[1]);if(!c)return null;
  if(!m[2])return{c,r:null};const r=RS(c).find(x=>String(x.n)===m[2]);return r?{c,r}:null}
const ofText=(k,on)=>(L['of_'+on]||L.of_ans).replace('{k}',k);
const ofHtml=r=>esc(L['of_'+(r.on||'ans')]||L.of_ans).replace('{k}','<a class="rf" data-ref="'+esc(String(r.of).replace(/^#/,''))+'" title="'+esc(L.ref_t)+'">'+esc(r.of)+'</a>');
/* 書き出しに入れるコメントの項目（ページに入っている答えにしかないコメントに、追加のコメントを足すとき、このブラウザのコメントに写す） */
const CKEEP=['id','n','slide','kind','quote','start','end','prefix','suffix','rect','q','comment'];
function ensureC(id){let c=C.find(x=>x.id===id);if(c)return c;const p=IT.find(x=>x.id===id);if(!p)return null;
  c={};CKEEP.forEach(k=>{if(p[k]!==undefined)c[k]=p[k]});c.created=new Date().toISOString();C.push(c);return c}
/* （REPLY-END） */
/* ---- 動かせる図（答えの js。JSFIG-BEGIN） ----
   答えの欄の "jsfig"（描画部品 assets/jsfig.js。動かせる図のある答えがあるときだけ入る）と、答えの jsrc（図のスクリプト ans/名前.js の中身）を、
   ここで1回ずつ動かす（外のファイルは読まないので、ファイルをじかに開いても動く。図のスクリプトに誤りがあっても、ほかの図とページは動く）。
   一覧では止まった図（答えの fig）を出しておき、図が描けたら canvas とつまみに置きかえる（描けなければ止まった図のまま）。
   つまみの値は、答えの id と図の名前で覚える（一覧の描き直し・ライブの描き直し・大きく見る図で、値を保つ）。ライブで図のスクリプトが変わったときだけ、最初の値に戻る */
const JSR={},BLANK='data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
function runJs(src){try{const s=document.createElement('script');s.textContent=src;document.head.appendChild(s);s.remove()}catch(e){}}
function jsLib(src){if(!window.PF&&src)runJs(src);if(window.PF&&PF.words)PF.words({play:L.js_play,fail:L.js_fail,sep:L.js_sep})}
const jsNm=a=>a&&a.js?String(a.js).replace(/^.*\//,'').replace(/\.js$/,''):'';
function jsReg(){if(!window.PF)return;A.forEach(a=>{const n=jsNm(a);if(n&&a.jsrc&&JSR[n]!==a.jsrc){JSR[n]=a.jsrc;runJs(a.jsrc)}})}
const jsName=a=>{const n=jsNm(a);return n&&window.PF&&PF.has(n)?n:''};
function mountJs(root){if(!window.PF)return;
  root.querySelectorAll('img.ans-fig[data-js]').forEach(im=>{const an=im.closest('.ans');try{PF.mount(im,((an&&an.dataset.id)||'x')+'|'+im.dataset.js)}catch(e){}});
  /* 止まった図のない動かせる図が描けなかったら、空の枠を残さない */
  root.querySelectorAll('img.ans-fig[data-only]').forEach(im=>{const b=im.closest('.jsbox'),w=b&&b.querySelector('.figwait');if(w)w.textContent=L.js_none;const sh=im.closest('.ans-shot');if(sh)sh.remove()})}
/* （JSFIG-END） */
/* ---- 答えの文：組んだ式と、コメントの番号へのリンク（MATH-BEGIN） ----
   `[式] …` の行と、文の中の `$…$` を MathML に直す（ブラウザがそのまま組む。外の部品は読みこまないので、ファイルをじかに開いても出る）。
   書き方は TeX に近い：_ ^ { }、\frac{a}{b}、\sqrt{a}、\alpha・\Delta・\varphi などのギリシャ文字、
   \propto \approx \times \le \ge \to \langle \rangle \odot、\sin \cos \exp、\mathrm{mM}（単位）、\text{言葉}、\overline{a}、\left( \right)、
   アクセント \hat \bar \tilde \dot \ddot \vec、筆記体 \mathcal{M}（ℳ）。かな・漢字はそのまま書ける。x₀・A²・√(…) のような書き方も受ける。
   answers_add.py の MATH_CMD は、ここが知っている命令の一覧（足すときは両方に） */
const MSYM={alpha:'α',beta:'β',gamma:'γ',delta:'δ',epsilon:'ε',varepsilon:'ε',zeta:'ζ',eta:'η',theta:'θ',kappa:'κ',lambda:'λ',mu:'μ',nu:'ν',xi:'ξ',pi:'π',rho:'ρ',sigma:'σ',tau:'τ',phi:'ϕ',varphi:'φ',chi:'χ',psi:'ψ',omega:'ω',
  Gamma:'Γ',Delta:'Δ',Theta:'Θ',Lambda:'Λ',Sigma:'Σ',Phi:'Φ',Psi:'Ψ',Omega:'Ω',hbar:'ℏ',infty:'∞',partial:'∂',ell:'ℓ'};
const MOP={propto:'∝',approx:'≈',simeq:'≃',sim:'∼',times:'×',cdot:'⋅',pm:'±',mp:'∓',le:'≤',leq:'≤',ge:'≥',geq:'≥',ll:'≪',gg:'≫',neq:'≠',ne:'≠',to:'→',rightarrow:'→',leftarrow:'←',Rightarrow:'⇒',
  cdots:'⋯',ldots:'…',langle:'⟨',rangle:'⟩',equiv:'≡',sum:'∑',int:'∫',prod:'∏',mid:'|',lvert:'|',rvert:'|',odot:'⊙'};
const MACC={bar:'¯',hat:'ˆ',widehat:'ˆ',tilde:'˜',widetilde:'˜',dot:'˙',ddot:'¨',vec:'→'};
const MCALX={B:0x212C,E:0x2130,F:0x2131,H:0x210B,I:0x2110,L:0x2112,M:0x2133,R:0x211B};
const mcal=s=>[...s].map(c=>/[A-Z]/.test(c)?String.fromCodePoint(MCALX[c]||0x1D49C+c.charCodeAt(0)-65):c).join('');
const MFN=new Set(['sin','cos','tan','exp','log','ln','sinh','cosh','tanh','max','min','lim','arcsin','arccos','arctan']);
const MSUB='₀₁₂₃₄₅₆₇₈₉₊₋ₙₓₐₑₒ',MSUBT='0123456789+-nxaeo',MSUP='⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ',MSUPT='0123456789+-n';
function ansMathPre(t){let o='';
  for(let i=0;i<t.length;i++){const c=t[i];let j;
    if((j=MSUB.indexOf(c))>=0){let r='';while(i<t.length&&(j=MSUB.indexOf(t[i]))>=0){r+=MSUBT[j];i++}i--;o+='_{'+r+'}';continue}
    if((j=MSUP.indexOf(c))>=0){let r='';while(i<t.length&&(j=MSUP.indexOf(t[i]))>=0){r+=MSUPT[j];i++}i--;o+='^{'+r+'}';continue}
    if(c==='√'){if(t[i+1]==='('){let d=0,k=i+1;for(;k<t.length;k++){if(t[k]==='(')d++;else if(t[k]===')'&&--d===0)break}
        if(k<t.length){o+='\\sqrt{'+ansMathPre(t.slice(i+2,k))+'}';i=k;continue}}
      const m=t.slice(i+1).match(/^[A-Za-z0-9α-ωΑ-Ω]+/);if(m){o+='\\sqrt{'+m[0]+'}';i+=m[0].length;continue}}
    o+=c}
  return o}
function ansMath(src,block){const t=ansMathPre(String(src)),T=[];let i=0,m;
  const CJK=/^[　-ヿ㐀-鿿＀-￯]+/;
  while(i<t.length){const r=t.slice(i),c=t[i];
    if(/\s/.test(c)){i++;continue}
    if(m=r.match(/^\\(?:mathcal|mathscr)\s*(?:\{([A-Za-z\s]*)\}|([A-Za-z]))/)){T.push({k:'mi',v:mcal((m[1]||m[2]||'').replace(/\s/g,''))});i+=m[0].length;continue}
    if(m=r.match(/^[\uD800-\uDBFF][\uDC00-\uDFFF]/)){T.push({k:'mi',v:m[0]});i+=2;continue}
    if(m=r.match(/^\\(text|mathrm|mathit|mathbf|operatorname)\s*\{/)){let d=0,k=i+m[0].length-1;for(;k<t.length;k++){if(t[k]==='{')d++;else if(t[k]==='}'&&--d===0)break}
      T.push({k:m[1]==='text'?'text':'rm',v:t.slice(i+m[0].length,k)});i=k+1;continue}
    if(m=r.match(/^\\([A-Za-z]+)/)){T.push({k:'cmd',v:m[1]});i+=m[0].length;continue}
    if(m=r.match(/^\\([,;:! ])/)){T.push({k:'sp',v:m[1]===';'?.28:m[1]===':'?.22:m[1]==='!'?0:.17});i+=2;continue}
    if(m=r.match(/^\\(.)/)){T.push({k:'mo',v:m[1]});i+=2;continue}
    if('{}_^'.includes(c)){T.push({k:c});i++;continue}
    if(m=r.match(/^\d+(?:\.\d+)?/)){T.push({k:'mn',v:m[0]});i+=m[0].length;continue}
    if(m=r.match(CJK)){T.push({k:'text',v:m[0]});i+=m[0].length;continue}
    if(m=r.match(/^[A-Za-z]+/)){if(MFN.has(m[0])){T.push({k:'cmd',v:m[0]});i+=m[0].length;continue}T.push({k:'mi',v:c});i++;continue}
    if(/\p{L}/u.test(c)){T.push({k:'mi',v:c,up:/[Α-Ωℏ∂]/.test(c)});i++;continue}
    T.push({k:'mo',v:c==='-'?'−':c==="'"?'′':c});i++}
  let p=0;const pk=()=>T[p],row=n=>n.length===1?n[0]:'<mrow>'+n.join('')+'</mrow>';
  const mo=(v,st)=>'<mo'+(st?' stretchy="false"':'')+'>'+esc(v)+'</mo>';
  function group(){const x=pk();if(!x)return '<mrow></mrow>';if(x.k==='{'){p++;const n=list('}');if(pk()&&pk().k==='}')p++;return row(n)}return atom()}
  function atom(){const x=T[p++];if(!x)return '';
    if(x.k==='{'){p--;return group()}
    if(x.k==='mn')return '<mn>'+x.v+'</mn>';
    if(x.k==='mi')return '<mi'+(x.up?' mathvariant="normal"':'')+'>'+esc(x.v)+'</mi>';
    if(x.k==='text')return '<mtext>'+esc(x.v)+'</mtext>';
    if(x.k==='rm')return '<mi mathvariant="normal">'+esc(x.v)+'</mi>';
    if(x.k==='sp')return '<mspace width="'+x.v+'em"></mspace>';
    if(x.k==='mo')return mo(x.v,/[()\[\]|⟨⟩]/.test(x.v));
    if(x.k==='cmd'){const v=x.v;
      if(v==='frac'||v==='dfrac'||v==='tfrac'){const a=group(),b=group();return '<mfrac>'+a+b+'</mfrac>'}
      if(v==='sqrt')return '<msqrt>'+group()+'</msqrt>';
      if(v==='overline')return '<mover>'+group()+'<mo stretchy="true">‾</mo></mover>';
      if(MACC[v])return '<mover accent="true">'+group()+'<mo stretchy="false">'+MACC[v]+'</mo></mover>';
      if(v==='left'||v==='right'){const y=T[p++];if(!y||y.v==='.')return '';const s2=y.k==='cmd'?(MOP[y.v]||''):y.v;return '<mo stretchy="true">'+esc(s2)+'</mo>'}
      if(v==='quad')return '<mspace width="1em"></mspace>';if(v==='qquad')return '<mspace width="2em"></mspace>';
      if(MSYM[v])return '<mi'+(/[Α-Ωℏ∞∂]/.test(MSYM[v])?' mathvariant="normal"':'')+'>'+MSYM[v]+'</mi>';
      if(MOP[v])return mo(MOP[v],/[|⟨⟩]/.test(MOP[v]));
      if(MFN.has(v))return '<mrow><mi>'+v+'</mi><mo>&#x2061;</mo></mrow>';   // 1つの組に（V_{max} の添え字が2つに割れない）
      return '<mtext>\\'+esc(v)+'</mtext>'}
    return ''}
  function list(stop){const n=[];while(p<T.length&&pk().k!==stop){if(pk().k==='}'){p++;continue}
      let b;if(pk().k==='_'||pk().k==='^')b='<mrow></mrow>';else b=atom();let sub=null,sup=null;
      while(pk()&&(pk().k==='_'||pk().k==='^')){const w=T[p++].k,g=group();if(w==='_')sub=g;else sup=g}
      n.push(sub&&sup?'<msubsup>'+b+sub+sup+'</msubsup>':sub?'<msub>'+b+sub+'</msub>':sup?'<msup>'+b+sup+'</msup>':b)}
    return n}
  let out;try{out=list(null).join('')}catch(e){return esc(src)}
  return '<math'+(block?' display="block"':'')+'>'+out+'</math>'}
/* 文の中：$…$ は式、#12・#12-3 は、押すとそのコメントへ移るリンク（-3 の所は、そのコメント #12 へ） */
const ansTxt=t=>esc(t).replace(/#(\d+)(?:-(\d+))?(?![\d-])/g,(m,a,b)=>'<a class="rf" data-ref="'+a+(b?'-'+b:'')+'" title="'+esc(L.ref_t)+'">'+m+'</a>');
const ansInl=t=>String(t).split(/(\$[^$\n]+\$)/).map(x=>/^\$[^$\n]+\$$/.test(x)?ansMath(x.slice(1,-1),false):ansTxt(x)).join('');
/* 答えの1行：[式] の行は白い帯の組んだ式（\\ で行を分ける）、※ の行は小さい灰色、ほかは段落 */
function ansLine(l){const t=l.trim(),m=t.match(/^[\[［]\u5f0f[\]］]\s*(.*)$/);
  if(m)return '<div class="fx">'+m[1].replace(/^\$+|\$+$/g,'').split(/\\\\/).filter(x=>x.trim()).map(x=>'<div class="fxl">'+ansMath(x,true)+'</div>').join('')+'</div>';
  return t.startsWith('※')?'<p class="aside">'+ansInl(t)+'</p>':'<p>'+ansInl(l)+'</p>'}
/* たたんだ答えの頭に見せる1行：式の印を取る */
const ansPlain=t=>String(t||'').replace(/^[ \t　]*[\[［]\u5f0f[\]］]\s*/gm,'').replace(/\$/g,'').replace(/\\(?:text|mathrm)\{([^}]*)\}/g,'$1').replace(/\\[A-Za-z]+/g,' ').replace(/[{}]/g,'').replace(/\s+/g,' ').trim();
/* 式の行が欄より広いときは、字を少し縮めて収める（78% まで。それでも入らなければ横に送れる）。欄の幅・文字の大きさが変わるたびに合わせ直す */
const fxFit=el=>{const w=el.clientWidth;if(!w||el._w===w)return;el._w=w;el.style.fontSize='';const n=el.scrollWidth;
  if(n>w+1)el.style.fontSize=Math.max(78,Math.floor((w-4)/n*100))+'%'};
const fxRO=typeof ResizeObserver==='function'?new ResizeObserver(es=>es.forEach(e=>fxFit(e.target))):null;
/* （MATH-END） */
function notesOf(i){return secs[i].querySelector('.notes')}
function shotOf(i){return secs[i].querySelector('.shot')}
function setMode(v){on=v;document.body.classList.toggle('cm-on',on);$('#cm-mode').classList.toggle('on',on);if(!on)closePop();}

/* ---- 文章の範囲 <-> 文字位置 ---- */
function offset(root,node,off){const r=document.createRange();r.setStart(root,0);r.setEnd(node,off);return r.toString().length}
function locate(root,c){
  const T=root.textContent;
  if(T.slice(c.start,c.end)===c.quote)return [c.start,c.end];
  let best=null,score=-1,i=T.indexOf(c.quote);
  while(i>=0){
    const pre=T.slice(Math.max(0,i-c.prefix.length),i),suf=T.slice(i+c.quote.length,i+c.quote.length+c.suffix.length);
    let s=0;for(let k=1;k<=Math.min(pre.length,c.prefix.length)&&pre[pre.length-k]===c.prefix[c.prefix.length-k];k++)s++;
    for(let k=0;k<Math.min(suf.length,c.suffix.length)&&suf[k]===c.suffix[k];k++)s++;
    s-=Math.abs(i-c.start)/1e6;
    if(s>score){score=s;best=[i,i+c.quote.length]}
    i=T.indexOf(c.quote,i+1);
  }
  return best;
}
function wrap(root,a,b,c){
  const tw=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let pos=0,n,parts=[];
  while((n=tw.nextNode())){const L=n.nodeValue.length,s=Math.max(a,pos),e=Math.min(b,pos+L);
    if(s<e&&n.nodeValue.slice(s-pos,e-pos).trim())parts.push([n,s-pos,e-pos]);pos+=L;if(pos>=b)break;}
  parts.forEach(([n,x,y],k)=>{let t=n;if(x>0)t=t.splitText(x);if(y-x<t.nodeValue.length)t.splitText(y-x);
    const m=document.createElement('mark');m.className='cm-hl st-'+thSt(c)+(k===parts.length-1?' last':'');
    m.dataset.id=c.id;m.dataset.n=c.n;m.title='#'+c.n+' '+c.comment;t.parentNode.insertBefore(m,t);m.appendChild(t);});
}
function render(){
  document.querySelectorAll('mark.cm-hl').forEach(m=>m.replaceWith(...m.childNodes));
  secs.forEach(s=>{const r=s.querySelector('.notes');if(r)r.normalize();const l=s.querySelector('.cm-layer');if(l)l.innerHTML='';});
  IT=items();
  [...IT].sort((p,q)=>p.n-q.n).forEach(c=>{
    const i=c.slide-1;if(!secs[i]||c.kind==='answer')return;
    if(c.kind==='text'){const root=notesOf(i),pos=locate(root,c);c.lost=!pos;if(pos)wrap(root,pos[0],pos[1],c);}
    else{const d=document.createElement('div');d.className='cm-rect st-'+thSt(c);d.dataset.id=c.id;d.dataset.n=c.n;d.title='#'+c.n+' '+c.comment;
      const [x,y,w,hh]=c.rect;Object.assign(d.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});
      shotOf(i).querySelector('.cm-layer').appendChild(d);}
  });
  $('#cm-count').textContent=IT.reduce((s,c)=>s+ents(c).length,0);renderList();renderAnswers();renderCtoc();
}
function kindLabel(c){return c.kind==='text'?'原稿':c.kind==='answer'?c.q+' への答え':'スライドの範囲'}
function renderAnswers(){document.querySelectorAll('.qa-row').forEach(r=>{
  const c=C.find(c=>c.kind==='answer'&&c.q===r.dataset.q),b=r.querySelector('.qa-btn'),
    a=(c&&AM[c.id])||(!c&&A.find(a=>a.kind==='answer'&&a.q===r.dataset.q));
  r.querySelector('.qa-ans').textContent=c?c.comment:a?a.comment:'';b.textContent=c?r.dataset.q+' の答えを直す':r.dataset.q+' に答える';b.classList.toggle('done',!!c);
  let g=r.querySelector('.qa-badge');if(a&&!g){g=document.createElement('button');g.className='qa-badge';g.textContent=L.badge;b.after(g);}
  if(g){g.style.display=a?'':'none';if(a)g.dataset.id=a.id;}});}

/* ---- 入力欄（新規・編集） ---- */
function openPop(x,y,opt){
  pop=opt;const el=$('#cm-pop');
  el.querySelector('.k').textContent=opt.label;
  const q=el.querySelector('.q');q.style.display=opt.quote?'block':'none';q.textContent=opt.quote||'';
  const ta=el.querySelector('textarea');ta.value=opt.text||'';
  el.querySelector('.del').style.display=opt.id||opt.rid?'inline-block':'none';
  el.classList.add('open');
  const W=el.offsetWidth,H=el.offsetHeight;
  el.style.left=Math.max(8,Math.min(innerWidth-W-8,x))+'px';el.style.top=Math.max(8,Math.min(innerHeight-H-8,y))+'px';
  setTimeout(()=>ta.focus(),0);
}
function closePop(){const el=$('#cm-pop');el.classList.remove('open');if(pop&&pop.tmp)pop.tmp.remove();pop=null;}
function commitPop(){
  if(!pop)return;const t=$('#cm-pop textarea').value.trim(),now=new Date().toISOString();let nr=null,nc=null;
  if(!t){if(pop.id||pop.rid)delC(pop.id||pop.rid);closePop();return;}
  if(pop.rid){const f=findAny(pop.rid);if(f&&f.r&&!f.r.page){f.r.comment=t;f.r.updated=now;}}
  else if(pop.reply){nc=ensureC(pop.reply.cid);   // 追加のコメント：そのコメントの replies のいちばん下に #N-M で足す
    if(nc){nc.replies=nc.replies||[];nr=Object.assign({id:uid(),n:nextRn(nc),comment:t,created:now},pop.reply.data);nc.replies.push(nr);}}
  else if(pop.id){const c=C.find(c=>c.id===pop.id);c.comment=t;c.updated=now;}
  else{const c=Object.assign({id:uid(),n:nextN(),comment:t,created:now},pop.data);C.push(c);}
  save();closePop();render();
  if(nr){selId=nr.id;touched=Date.now();render();const el=$('#cm-list').querySelector(`.rp[data-rid="${nr.id}"]`);   // 一覧は動かさず、足した所を光らせる
    if(el){el.scrollIntoView({block:'nearest'});el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1600);}
    toast(L.added.replace('{k}',keyOf(nc,nr)));}
}
function delC(id){const f=findAny(id);
  if(f&&f.r){const c=C.find(x=>x.id===f.c.id);if(c)c.replies=(c.replies||[]).filter(x=>x.id!==id);if(selId===id)selId=f.c.id;}
  else C=C.filter(c=>c.id!==id);
  save();render();}
function editC(id,x,y){const f=findAny(id);if(!f||(f.r||f.c).page)return;const c=f.c,r=f.r;
  if(r){openPop(x,y,{rid:id,text:r.comment,quote:r.quote||'',label:keyOf(c,r)+' · '+L.reply});return;}
  openPop(x,y,{id,text:c.comment,quote:c.kind==='text'?c.quote:'',label:'#'+c.n+'　スライド '+c.slide+'・'+kindLabel(c)});}
function addReply(c,x,y){openPop(x,y,{label:'#'+c.n+'-'+nextRn(c)+' · '+L.reply,reply:{cid:c.id,data:{}}});}
/* コメントモードで、一覧の答えの文・コメントの文を選んだら、その部分への追加のコメント */
function listSel(){const s=getSelection();if(!s||s.isCollapsed||!s.rangeCount)return;const rg=s.getRangeAt(0);
  const sc=rg.startContainer.nodeType===1?rg.startContainer:rg.startContainer.parentElement,el=sc&&sc.closest('#cm-list .ans-b, #cm-list .t');if(!el)return;
  const rr=rg.cloneRange();if(!el.contains(rg.endContainer))rr.setEnd(el,el.childNodes.length);
  const quote=rr.toString().replace(/\s+/g,' ').trim();if(!quote)return;
  const it=el.closest('.cm-item'),c=it&&IT.find(x=>x.id===it.dataset.id);if(!c)return;
  const rp=el.closest('.rp'),r0=rp&&RS(c).find(x=>x.id===rp.dataset.rid),k=keyOf(c,r0),onv=el.classList.contains('ans-b')?'ans':'cm';
  const rs=rr.getClientRects(),b=rs[rs.length-1]||rr.getBoundingClientRect();s.removeAllRanges();
  openPop(b.left-120,b.bottom+8,{label:'#'+c.n+'-'+nextRn(c)+' · '+L.reply+' · '+ofText(k,onv),quote,reply:{cid:c.id,data:{of:k,on:onv,quote}}});}

/* ---- 文章を選んでコメント ---- */
document.addEventListener('mouseup',e=>{
  if(drag){endDrag(e);return;}
  if(on&&tgt(e).closest('#cm-list')){setTimeout(listSel,0);return;}
  if(!on||tgt(e).closest('#cm-pop,.cm-panel,header'))return;
  setTimeout(()=>{
    const sel=getSelection();if(!sel.rangeCount||sel.isCollapsed)return;
    const r=sel.getRangeAt(0),sec=(r.startContainer.nodeType===1?r.startContainer:r.startContainer.parentNode).closest('section');
    if(!sec)return;const root=sec.querySelector('.notes');if(!root.contains(r.startContainer))return;
    let a=offset(root,r.startContainer,r.startOffset),b=root.contains(r.endContainer)?offset(root,r.endContainer,r.endOffset):root.textContent.length;
    const T=root.textContent;while(a<b&&/\s/.test(T[a]))a++;while(b>a&&/\s/.test(T[b-1]))b--;
    if(b-a<1)return;
    const quote=T.slice(a,b),i=secs.indexOf(sec),box=r.getBoundingClientRect();
    sel.removeAllRanges();
    openPop(box.left,box.bottom+8,{label:'スライド '+(i+1)+'・原稿へのコメント',quote,
      data:{slide:i+1,kind:'text',quote,start:a,end:b,prefix:T.slice(Math.max(0,a-40),a),suffix:T.slice(b,b+40)}});
  },0);
});

/* ---- スライドをドラッグで囲んでコメント ---- */
document.addEventListener('mousedown',e=>{
  if(!on||e.button!==0)return;
  const as=tgt(e).closest('#cm-list .ans-shot');   // 一覧の答えの図：囲んだ範囲への追加のコメント
  if(as){const it=as.closest('.cm-item');if(!it||tgt(e).closest('.cm-rect'))return;e.preventDefault();closePop();
    const l=as.querySelector('.cm-layer'),b=l.getBoundingClientRect(),tmp=document.createElement('div');tmp.className='cm-rect tmp';l.appendChild(tmp);
    const cv=as.querySelector('canvas.ans-fig');if(cv&&window.PF)PF.pause(cv);   // 動かせる図は、囲むあいだ止める
    drag={shot:as,b,x0:clamp((e.clientX-b.left)/b.width),y0:clamp((e.clientY-b.top)/b.height),tmp,ans:{cid:it.dataset.id,k:as.dataset.k,cv}};moveDrag(e);return;}
  const shot=tgt(e).closest('.shot');if(!shot||tgt(e).closest('.cm-rect'))return;
  e.preventDefault();closePop();
  const b=shot.getBoundingClientRect(),tmp=document.createElement('div');tmp.className='cm-rect tmp';
  shot.querySelector('.cm-layer').appendChild(tmp);
  drag={shot,b,x0:(e.clientX-b.left)/b.width,y0:(e.clientY-b.top)/b.height,tmp};moveDrag(e);
});
function clamp(v){return Math.max(0,Math.min(1,v))}
function dragRect(e){const d=drag,x1=clamp((e.clientX-d.b.left)/d.b.width),y1=clamp((e.clientY-d.b.top)/d.b.height);
  return [Math.min(d.x0,x1),Math.min(d.y0,y1),Math.abs(x1-d.x0),Math.abs(y1-d.y0)]}
function moveDrag(e){const [x,y,w,hh]=dragRect(e);Object.assign(drag.tmp.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});}
document.addEventListener('mousemove',e=>{if(drag)moveDrag(e)});
function endDrag(e){
  let [x,y,w,hh]=dragRect(e);const d=drag;drag=null;
  if(w*d.b.width<8&&hh*d.b.height<8){w=.04;hh=.06;x=clamp(d.x0-w/2);y=clamp(d.y0-hh/2);}  // クリックだけなら小さな枠
  const rect=[x,y,w,hh].map(v=>Math.round(v*1000)/1000);
  Object.assign(d.tmp.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});
  if(d.ans){const c=IT.find(c=>c.id===d.ans.cid);if(!c){d.tmp.remove();return;}
    /* 動かせる図：囲んだときの絵（snap）とつまみの値（knobs）も入れる（comments_read.py が、その絵から切り抜き、つまみの値を出す） */
    const sn=d.ans.cv&&window.PF?PF.snap(d.ans.cv,960):null,data=Object.assign({of:d.ans.k,on:'fig',rect},sn?{snap:sn.url,snapwh:[sn.w,sn.h],knobs:sn.knobs}:{});
    openPop(e.clientX+12,e.clientY+12,{label:'#'+c.n+'-'+nextRn(c)+' · '+L.reply+' · '+ofText(d.ans.k,'fig'),tmp:d.tmp,reply:{cid:c.id,data}});return;}
  const i=secs.indexOf(d.shot.closest('section'));
  openPop(e.clientX+12,e.clientY+12,{label:'スライド '+(i+1)+'・スライドの範囲へのコメント',tmp:d.tmp,data:{slide:i+1,kind:'region',rect}});
}

/* ---- 既存のコメントを開く ---- */
document.addEventListener('click',e=>{
  const t=tgt(e).closest('mark.cm-hl,.cm-rect:not(.tmp)');if(!t||t.closest('#cm-list')||(on&&!getSelection().isCollapsed))return;
  selectItem(t.dataset.id);
});

/* ---- 一覧・書き出し・読み込み ---- */
/* 絞り込みは、ひと続き（もとのコメント＋追加のコメント）で：どれかが未回答・未読なら、そのひと続きを出す */
function pass(c){return filt==='all'||(filt==='none'&&ents(c).some(x=>!ansOf(x)||stale(x)))||(filt==='unread'&&ents(c).some(unread))}
/* x：コメントか追加のコメント、k：その番号（#3・#3-1。答えの図を囲んだときの of になる） */
function ansHtml(x,k){const a=ansOf(x);if(!a)return '';const op=opened.has(x.id)||unread(x);
  const body=a.text.split('\n').filter(l=>l.trim()).map(ansLine).join('');
  /* 動かせる図（jn）：止まった図（a.img）を出しておき、renderList の mountJs で canvas とつまみに置きかえる。止まった図がまだ無い（確かめる前）ときは、スクリプトの図だけ */
  const jn=jsName(a),only=!!jn&&!a.img,def=jn&&PF._reg[jn];
  const im=a.img||only?`<span class="ans-shot${jn?' jsw':''}" data-k="${k}"><img class="ans-fig" src="${a.img||BLANK}" alt="${esc(a.alt||'')}"${a.img&&a.w?` width="${a.w}" height="${a.h}"`:''}${jn?` data-js="${esc(jn)}"`:''}${only?' data-only="1"':''} draggable="false"><span class="cm-layer"></span></span>`:'';
  const fig=jn?`<div class="jsbox" style="--ar:${(def.w/def.h).toFixed(3)}">${im}${only?`<span class="figwait">${esc(L.js_wait)}</span>`:''}</div>`:im;
  return `<div class="ans${op?' open':''}" data-id="${x.id}"><button class="ans-h"><b>${L.answer}</b>${unread(x)?`<span class="new">${L.unread}</span>`:''}`
    +`<span class="sum">${esc(ansPlain(a.text.split('\n')[0]).slice(0,60))}</span>${a.img||jn?`<span class="figmark">${jn?L.jsfig:L.fig}</span>`:''}</button><div class="ans-b">${body}${fig}</div></div>`;}
/* 答えの図を囲んだ追加のコメント：囲んだ範囲の切り抜きを小さく見せる */
function rgnHtml(r){if(!r.rect||r.on!=='fig')return '';const f=byKey(r.of),a=f&&ansOf(f.r||f.c);const [x,y,w,h]=r.rect;
  /* 動かせる図を囲んだものは、囲んだときの絵（snap）から切り抜く */
  const sw=r.snap&&r.snapwh,src=sw?r.snap:a&&a.img,W=sw?r.snapwh[0]:a&&a.w,H=sw?r.snapwh[1]:a&&a.h;if(!src||!W||!H||!w||!h)return '';
  return `<div class="rgn" style="aspect-ratio:${w*W} / ${h*H}"><img src="${src}" alt="" draggable="false" style="width:${100/w}%;left:${-x/w*100}%;top:${-y/h*100}%"></div>`}
function repHtml(c,r,pick){const k=keyOf(c,r);
  return `<div class="rp st-${stOf(r)}${r.id===selId?' sel':''}${r.page?' page':''}" data-rid="${r.id}">
   <div class="k"><b>${k}</b>　${esc(L.reply)}${r.of?' · '+ofHtml(r):''}${tagOf(r,pick)}</div>
   ${r.quote?`<div class="q">${L.oq}${esc(r.quote.length>60?r.quote.slice(0,60)+'…':r.quote)}${L.cq}</div>`:''}${rgnHtml(r)}${r.knobs?`<div class="q">${esc(L.knobs)}${esc(r.knobs)}</div>`:''}
   <div class="t">${esc(r.comment)}</div>${stale(r)?`<div class="lost">${L.stale}</div>`:''}${loadOf(r,pick)}${ansHtml(r,k)}
   ${r.page?`<div class="pg">${L.page}</div>`:`<div class="acts"><button class="ed">${L.edit}</button></div>`}</div>`}
function renderList(){
  const L2=$('#cm-list'),all=IT,E=all.flatMap(ents),nNone=E.filter(x=>!ansOf(x)||stale(x)).length,nNew=E.filter(unread).length;
  $('#cm-filt').innerHTML=[['all',L.all,E.length],['none',L.none,nNone],['unread',L.unread,nNew]]
    .map(([k,t,n])=>`<button data-f="${k}" class="${filt===k?'on':''}">${t} ${n}</button>`).join('');
  if(!all.length){L2.innerHTML='<p class="note">まだコメントはありません。「コメント」ボタン（C キー）でコメントモードにして、原稿の文章を選ぶか、スライドをドラッグで囲んでください。</p>';return;}
  const pick=LIVE.on&&E.some(x=>todoOf(x)&&LIVE.working.has(x.id));   // AI がいま答えているコメント（追加のコメントも）がある
  L2.innerHTML=all.filter(pass).sort((p,q)=>p.slide-q.slide||p.n-q.n).map(c=>`<div class="cm-item st-${stOf(c)}${c.id===selId?' sel':''}${RS(c).some(r=>r.id===selId)?' sub':''}${c.page?' page':''}" data-id="${c.id}" data-slide="${c.slide}">
   <div class="k"><b>#${c.n}</b>　スライド ${c.slide}・${kindLabel(c)}${tagOf(c,pick)}</div>
   ${c.kind!=='region'?`<div class="q">「${esc(c.quote.length>60?c.quote.slice(0,60)+'…':c.quote)}」</div>`:''}
   ${c.lost?'<div class="lost">原稿が変わって、選んだ文章が見つかりません</div>':''}
   <div class="t">${esc(c.comment)}</div>${stale(c)?`<div class="lost">${L.stale}</div>`:''}${loadOf(c,pick)}${ansHtml(c,keyOf(c))}
   ${c.page?`<div class="pg">${L.page}</div>`:`<div class="acts"><button class="ed">${L.edit}</button></div>`}${RS(c).map(r=>repHtml(c,r,pick)).join('')}
   <div class="more"><button class="rp-add" type="button" title="${esc(L.add_t)}">${esc(L.add)}</button></div></div>`).join('')||`<p class="note">${L.empty}</p>`;
  if(fxRO)L2.querySelectorAll('.fx').forEach(e=>fxRO.observe(e));
  mountJs(L2);
  /* 答えの図を囲んだ追加のコメントは、その図の上に枠と番号（#3-1）で出す */
  L2.querySelectorAll('.cm-item').forEach(it=>{const c=IT.find(x=>x.id===it.dataset.id);if(!c)return;
    RS(c).forEach(r=>{if(!r.rect||r.on!=='fig')return;const sh=[...it.querySelectorAll('.ans-shot')].find(s=>s.dataset.k===r.of);if(!sh)return;
      const d=document.createElement('div'),[x,y,w,hh]=r.rect;d.className='cm-rect st-'+stOf(r);d.dataset.id=r.id;d.dataset.n=c.n+'-'+r.n;d.title=keyOf(c,r)+' '+r.comment;
      Object.assign(d.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:hh*100+'%'});sh.querySelector('.cm-layer').appendChild(d)})});
}
$('#cm-filt').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;filt=b.dataset.f;touched=Date.now();renderList();renderCtoc();});
$('#cm-list').addEventListener('click',e=>{touched=Date.now();if(e.target.closest('.jsctl'))return;const it=e.target.closest('.cm-item');if(!it)return;
  const id=it.dataset.id,c=IT.find(c=>c.id===id);if(!c)return;
  const rp=e.target.closest('.rp'),xid=rp?rp.dataset.rid:id;   // 追加のコメントの中を押したら、その追加のコメントを選ぶ
  const rc=e.target.closest('.cm-rect:not(.tmp)');if(rc){showItem(rc.dataset.id,true);return;}
  const f=e.target.closest('.ans-fig');if(f){if(!on)zoom(f);return;}   // コメントモードでは、答えの図は囲む所（拡大しない）
  if(e.target.closest('.rp-add')){const r=e.target.getBoundingClientRect();addReply(c,r.left-200,r.bottom+6);return;}
  if(e.target.closest('.ed')){const r=e.target.getBoundingClientRect();editC(xid,r.left-260,r.bottom+6);return;}
  if(e.target.closest('.ans-h')){const an=e.target.closest('.ans'),aid=an.dataset.id,op=!an.classList.contains('open');setSeen(aid);
    if(op)opened.add(aid);else opened.delete(aid);selId=aid;render();return;}
  if(getSelection&&!getSelection().isCollapsed)return;   // 答えの文を選んで写すときは移らない
  showItem(xid,true);});
/* そのコメントを選んで、一覧と本文をそこへ移す（一覧の組・コメントの目次・答えの中の #12 から）。
   inList：一覧の組を押したとき（一覧は動かさない）。ほかは一覧も、その組が見える所へ送る。
   id はコメントか追加のコメント（追加のコメントなら、一覧のその追加のコメントへ送り、そこを光らせる） */
function showItem(id,inList){const f=findAny(id);if(!f)return;const c=f.c,r=f.r,x=r||c;selId=id;touched=Date.now();
  if(!pass(c))filt='all';seenThread(c);if(ansOf(x))opened.add(id);if(!panelOpen())setPanel(true);render();
  const L2=$('#cm-list'),el=r?L2.querySelector(`.rp[data-rid="${id}"]`):L2.querySelector(`.cm-item[data-id="${id}"]`);
  if(el&&!inList){const t=el.getBoundingClientRect().top-L2.getBoundingClientRect().top+L2.scrollTop;
    if(t<L2.scrollTop||t+el.offsetHeight>L2.scrollTop+L2.clientHeight)L2.scrollTop=Math.max(0,t-6)}
  go(c.slide-1);touched=Date.now();
  if(r){if(el){el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1600);}return;}
  setTimeout(()=>document.querySelectorAll(`mark.cm-hl[data-id="${id}"],.cm-rect[data-id="${id}"],.qa-badge[data-id="${id}"]`).forEach(el=>{
    if(el.closest('#cm-list'))return;el.classList.add('flash');el.scrollIntoView({block:'center'});setTimeout(()=>el.classList.remove('flash'),1600);}),350);}
/* 答えの中の「#12」「#12-3」を押すと、そのコメント（#12-3 は追加のコメント #12-3 そのもの）へ移る（文を選んでいるときは移らない） */
document.addEventListener('click',e=>{const rf=tgt(e).closest('a.rf');if(!rf)return;e.preventDefault();e.stopPropagation();
  const sl=getSelection();if(sl&&!sl.isCollapsed)return;
  const f=byKey(rf.dataset.ref);
  if(!f){toast(L.ref_none.replace('{n}','#'+rf.dataset.ref));return}
  showItem((f.r||f.c).id)},true);
/* ---- 答え（answers_add.py がページの <script id="cm-answers"> に入れる。ブラウザのコメントを消しても、別のブラウザでも出る） ---- */
/* c はコメントか追加のコメント（どちらも答えは id で引く） */
function ansOf(c){return AM[c.id]||null}
function unread(c){const a=ansOf(c);return !!a&&seen[c.id]!==a.at}
function stale(c){const a=ansOf(c);return !!a&&!c.page&&a.comment!==c.comment}
function stOf(c){return !ansOf(c)||stale(c)?'none':unread(c)?'unread':'ans'}
function todoOf(c){return !c.page&&(!ansOf(c)||stale(c))}
/* ひと続き（もとのコメント＋追加のコメント）の印の色（本文の印）：どれかが未回答なら橙、どれかが未読なら青、そろえば緑 */
function thSt(c){const E=ents(c);return E.some(x=>!ansOf(x)||stale(x))?'none':E.some(unread)?'unread':'ans'}
/* ひと続きのどれかを選ぶと、未読の答えは開いたまま、全部を「見た」にする */
function seenThread(c){ents(c).forEach(x=>{if(unread(x))opened.add(x.id);setSeen(x.id)})}
/* 回答中＝AI が拾ったコメント。AI がライブに付いていて（LIVE.attend）、ほかに拾ったコメントがないときは、届いたばかりのコメントも回答中。
   AI がいま別のコメントに答えているあいだに届いたコメントは「順番待ち」 */
function wkOf(c,pick){return LIVE.on&&todoOf(c)&&(LIVE.working.has(c.id)||(LIVE.attend&&!pick))}
function tagOf(c,pick){if(wkOf(c,pick))return `<span class="tagn work" title="${esc(L.working_t)}">${L.working}</span>`;
  if(LIVE.on&&pick&&todoOf(c))return `<span class="tagn wait" title="${esc(L.queued_t)}">${L.queued}</span>`;
  return !ansOf(c)?`<span class="tagn">${L.none}</span>`:''}
function loadOf(c,pick){return wkOf(c,pick)?`<div class="ansload" role="status"><span class="sp"></span>${esc(L.writing)}<div class="sk"></div><div class="sk"></div><div class="sk"></div></div>`:''}
/* 一覧に出すコメント：このブラウザのコメントと、ページに入っている答えにだけあるコメント（page）。
   追加のコメントへの答え（kind:'reply'）は、もとのコメントの下へ（ブラウザに無ければ PR に。もとのコメントも無ければ、答えの写し pc から） */
function items(){const ids=new Set(C.map(c=>c.id)),rids=new Set();C.forEach(c=>(c.replies||[]).forEach(r=>rids.add(r.id)));
  const all=[...C,...A.filter(a=>a.kind!=='reply'&&!ids.has(a.id)).map(a=>Object.assign({page:true},a))];PR=new Map();
  A.filter(a=>a.kind==='reply'&&!rids.has(a.id)).forEach(a=>{let p=all.find(c=>c.id===a.parent);
    if(!p){p=Object.assign({page:true},a.pc||{id:a.parent,n:a.n,slide:a.slide,kind:'text',quote:'',comment:''});all.push(p)}
    if(!PR.has(p.id))PR.set(p.id,[]);PR.get(p.id).push({page:true,id:a.id,n:a.rn,comment:a.comment,quote:a.quote,of:a.of,on:a.on,rect:a.rect,knobs:a.knobs})});
  PR.forEach(v=>v.sort((p,q)=>p.n-q.n));
  return all}
function setSeen(id){const a=AM[id];if(a&&seen[id]!==a.at){seen[id]=a.at;try{localStorage.setItem(SEENKEY,JSON.stringify(seen))}catch(e){}}}
function panelOpen(){return $('#cm-panel').classList.contains('open')}
function setPanel(v,remember){$('#cm-panel').classList.toggle('open',v);document.body.classList.toggle('panel-open',v);
  if(remember)try{localStorage.setItem(PANELKEY,v?'open':'closed')}catch(e){}
  updateToc()}
function selectItem(id){const f=findAny(id);if(!f)return;const c=f.c;selId=id;touched=Date.now();setPanel(true);
  if(!pass(c))filt='all';seenThread(c);if(ansOf(f.r||c))opened.add(id);render();
  const el=f.r?document.querySelector(`.rp[data-rid="${id}"]`):document.querySelector(`.cm-item[data-id="${id}"]`);if(el){el.scrollIntoView({block:'nearest'});el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1200);}}
function follow(i){if(!panelOpen()||Date.now()-touched<2500)return;const el=document.querySelector(`.cm-item[data-slide="${i+1}"]`);if(!el)return;
  const L2=$('#cm-list');L2.scrollTo({top:el.offsetTop-L2.offsetTop-6,behavior:'smooth'});}
/* 大きく見る。動かせる図は、大きい図を作り直す（つまみの値は、一覧の図と共有。大きい図でも動かせる） */
function zoom(el){const z=$('#cm-zoom'),im=z.querySelector('img'),jb=z.querySelector('.jsbig');jb.innerHTML='';jb.style.display='none';im.style.display='';
  if(el.tagName==='CANVAS'){const big=window.PF&&PF.build(el.dataset.js,el.dataset.key||'x',el.getAttribute('aria-label')||'','jsfig');if(!big)return;
    const ar=(big.cv.style.aspectRatio||'').split('/').map(Number);jb.style.setProperty('--ar',ar[0]>0&&ar[1]>0?ar[0]/ar[1]:1.5);
    jb.appendChild(big.cv);jb.appendChild(big.ctl);jb.style.display='block';im.style.display='none';z.classList.add('open');return}
  im.src=el.src;im.alt=el.alt;z.classList.add('open');}
function unzoom(){const z=$('#cm-zoom');z.classList.remove('open');z.querySelector('.jsbig').innerHTML='';}
$('#cm-zoom').onclick=e=>{if(tgt(e).closest('.jsbig'))return;unzoom()};
$('#cm-list').addEventListener('scroll',()=>{touched=Date.now()},{passive:true});
document.addEventListener('click',e=>{const g=tgt(e).closest('.qa-badge');if(g)selectItem(g.dataset.id);});
/* ---- コメントの目次（上の枚の番号の列の代わり。一覧を開いていてコメントがあるあいだ） ----
   枚ごとに、枚の番号（押すとその枚へ）と、コメントの番号（押すと一覧と本文がそのコメントへ）を並べる。一覧の絞り込みに合わせる。
   左の小さなボタンで、枚の番号の列に戻す（どちらにしたかはブラウザが覚える。ほかのデッキのページでも同じ） */
const TOCKEY='zemi-toc';
function tocMode(){try{return localStorage.getItem(TOCKEY)||'c'}catch(e){return 'c'}}
function stWord(c){const s=stOf(c);return s==='ans'?L.answered:s==='unread'?L.unread:L.none}
function renderCtoc(){let last=0,h='';
  IT.filter(pass).sort((p,q)=>p.slide-q.slide||p.n-q.n).forEach(c=>{
    if(c.slide!==last){last=c.slide;h+=`<a class="g${c.slide-1===cur?' cur':''}" data-s="${c.slide}" title="${esc(L.toc_g.replace('{n}',c.slide))}">${c.slide}</a>`}
    h+=`<a class="c st-${stOf(c)}${c.id===selId?' sel':''}" data-id="${c.id}" title="${esc('#'+c.n+' · '+stWord(c)+' · '+(c.comment||''))}">#${c.n}</a>`
      +RS(c).map(r=>`<a class="c r st-${stOf(r)}${r.id===selId?' sel':''}" data-id="${r.id}" title="${esc(keyOf(c,r)+' · '+stWord(r)+' · '+(r.comment||''))}">${keyOf(c,r)}</a>`).join('')});
  $('#ctoc').innerHTML=h||`<span class="none">${esc(L.empty)}</span>`;updateToc()}
function updateToc(){const can=panelOpen()&&IT.length>0,on=can&&tocMode()==='c',sw=$('#toc-sw');
  $('#snav').hidden=on;$('#ctoc').hidden=!on;sw.hidden=!can;sw.textContent=on?L.toc_s:L.toc_c;sw.title=on?L.toc_s_t:L.toc_c_t;if(on)syncCtoc()}
function ctocCur(i){document.querySelectorAll('#ctoc a.g').forEach(a=>a.classList.toggle('cur',+a.dataset.s===i+1))}
/* 一覧のいちばん上に見えているコメントに、目次でも印を付け、目次の見える所へ送る（目次の上にマウスがあるあいだは送らない） */
function syncCtoc(){const ct=$('#ctoc');if(ct.hidden)return;const box=$('#cm-list'),top=box.getBoundingClientRect().top+4;
  const it=[...box.querySelectorAll('.cm-item')].find(x=>x.getBoundingClientRect().bottom>top);
  ct.querySelectorAll('a.c.top').forEach(a=>a.classList.remove('top'));if(!it)return;
  const a=ct.querySelector(`a.c[data-id="${it.dataset.id}"]`);if(!a)return;a.classList.add('top');
  if(!ct.matches(':hover')&&(a.offsetTop<ct.scrollTop||a.offsetTop+a.offsetHeight>ct.scrollTop+ct.clientHeight))ct.scrollTop=Math.max(0,a.offsetTop-3)}
$('#cm-list').addEventListener('scroll',syncCtoc,{passive:true});
$('#toc-sw').onclick=()=>{try{localStorage.setItem(TOCKEY,tocMode()==='c'?'s':'c')}catch(e){}updateToc()};
$('#ctoc').addEventListener('click',e=>{const a=e.target.closest('a');if(!a)return;e.preventDefault();
  if(a.classList.contains('g')){go(+a.dataset.s-1);return}
  showItem(a.dataset.id)});
/* ---- 一覧の幅（左の縁をドラッグ。ダブルクリックで元の幅）と、文字の大きさ（A− A＋ の7段階） ----
   どちらもブラウザが覚える（zemi-listw・zemi-listfs。デッキごとではなく共通）。値は :root の --listw・--ls なので、描き直し（ライブも）では変わらない */
const LWKEY='zemi-listw',LSKEY='zemi-listfs',FS=[.9,1,1.15,1.3,1.45,1.6,1.8];
function memGet(k){try{return localStorage.getItem(k)}catch(e){return null}}
function memSet(k,v){try{if(v==='')localStorage.removeItem(k);else localStorage.setItem(k,String(v))}catch(e){}}
function setLW(w){const R=document.documentElement.style;if(w)R.setProperty('--listw',w+'px');else R.removeProperty('--listw')}
function clampW(w){return Math.round(Math.max(300,Math.min(w,1100,innerWidth-420)))}   // 本文（スライドと原稿）に 420px は残す
let fsI=FS.indexOf(+(memGet(LSKEY)||1));if(fsI<0)fsI=1;
function setFS(i){fsI=Math.max(0,Math.min(FS.length-1,i));document.documentElement.style.setProperty('--ls',FS[fsI]);
  $('#cm-fs-dn').disabled=fsI===0;$('#cm-fs-up').disabled=fsI===FS.length-1;
  document.querySelectorAll('#cm-list .fx').forEach(el=>{el._w=0;fxFit(el)})}
{const w0=+memGet(LWKEY)||0;if(w0)setLW(clampW(w0));
 addEventListener('resize',()=>{const w=+memGet(LWKEY)||0;if(w)setLW(clampW(w))});
 setFS(fsI);
 const dn=$('#cm-fs-dn'),up=$('#cm-fs-up'),g=$('#cm-grip');dn.title=L.fs_dn;up.title=L.fs_up;g.title=L.grip_t;
 dn.onclick=()=>{setFS(fsI-1);memSet(LSKEY,FS[fsI])};up.onclick=()=>{setFS(fsI+1);memSet(LSKEY,FS[fsI])};
 let dragW=false;
 g.addEventListener('pointerdown',e=>{dragW=true;try{g.setPointerCapture(e.pointerId)}catch(_){}document.body.classList.add('cm-drag');e.preventDefault()});
 g.addEventListener('pointermove',e=>{if(dragW)setLW(clampW(innerWidth-e.clientX))});
 const end=()=>{if(!dragW)return;dragW=false;document.body.classList.remove('cm-drag');
   const w=parseInt(document.documentElement.style.getPropertyValue('--listw'))||0;memSet(LWKEY,w||'')};
 g.addEventListener('pointerup',end);g.addEventListener('pointercancel',end);
 g.addEventListener('dblclick',()=>{setLW(0);memSet(LWKEY,'')})}
function exportData(){return{format:'zemi-comments',version:1,deck:document.title.replace(/ 原稿$/,''),
  html:LIVE.path||decodeURIComponent(location.pathname),course_id:document.body.dataset.courseId||'',
  slides:secs.length,exported:new Date().toISOString(),
  comments:[...C].sort((p,q)=>p.slide-q.slide||p.n-q.n).map(({lost,...c})=>c)}}
function asText(){const d=exportData();let s=`# コメント：${d.deck}（${d.comments.length}件）\n`,last=0;
  d.comments.forEach(c=>{if(c.slide!==last){s+=`\n## スライド ${c.slide}\n`;last=c.slide;}
    s+=c.kind==='answer'?`- #${c.n} ${c.q} への答え（問題：${c.quote}）\n  → ${c.comment.replace(/\n/g,'\n    ')}\n`
      :c.kind==='text'?`- #${c.n} 原稿「${c.quote}」\n  → ${c.comment.replace(/\n/g,'\n    ')}\n`
      :`- #${c.n} スライドの範囲（左${Math.round(c.rect[0]*100)}%・上${Math.round(c.rect[1]*100)}%・幅${Math.round(c.rect[2]*100)}%・高さ${Math.round(c.rect[3]*100)}%）\n  → ${c.comment.replace(/\n/g,'\n    ')}\n`;
    /* コメントへのコメントは、もとのコメントの下に「↳ #3-1」で（どこへのコメントかと、選んだ文も） */
    (c.replies||[]).forEach(r=>{s+=`  ↳ ${keyOf(c,r)} ${L.reply}${r.of?' · '+ofText(r.of,r.on||'ans'):''}${r.quote?' '+L.oq+r.quote+L.cq:''}\n    → ${r.comment.replace(/\n/g,'\n      ')}\n`});});
  return s;}
/* 書き出すファイル名：README の講座IDを頭に付ける（01_生成AIは何をしているか → AI01_生成AIは何をしているか_コメント.json） */
function exportName(){const b=fileBase(),id=document.body.dataset.courseId||'';
  return (id?(/^\d/.test(b)?id+b:id+'_'+b):b)+'_コメント.json'}
function fileBase(){const f=(LIVE.path||decodeURIComponent(location.pathname)).split('/').pop()||'';return f.replace(/_(原稿|script)\.html$/,'').replace(/\.html$/,'')||document.title.replace(/ 原稿$/,'')}
/* 書き出し：保存先は資料フォルダの README（00_README.md の「書き出しの保存先」）で決まる。ページには保存先の名前だけを入れ、
   絶対パスは入れない（原稿のページを人に渡すと、ユーザー名やフォルダの場所が見えるため）。
   ブラウザはページから任意のフォルダへ書けないので、ふだんは何も聞かずにダウンロードフォルダへ保存し、
   AI が comments_read.py で読むときに、JSON の html（書き出したときのページの場所）の隣の README から保存先を決めて移す（ユーザーにフォルダを選ばせない）。
   一覧の「保存先フォルダを登録」で一度フォルダを許可しておけば（任意・全デッキ共通）、以後はそこへ直接保存する */
const SAVE_NAME=document.body.dataset.saveName||'';
function idb(){return new Promise((ok,ng)=>{const r=indexedDB.open('zemi-comments',1);r.onupgradeneeded=()=>r.result.createObjectStore('kv');r.onsuccess=()=>ok(r.result);r.onerror=()=>ng(r.error);})}
async function kv(k,v){const db=await idb();return new Promise((ok,ng)=>{const t=db.transaction('kv',v===undefined?'readonly':'readwrite'),s=t.objectStore('kv');
  const r=v===undefined?s.get(k):v===null?s.delete(k):s.put(v,k);r.onsuccess=()=>ok(r.result);r.onerror=()=>ng(r.error);})}
const DIRKEY='dir:'+((document.body.dataset.courseId||'')+'/'+SAVE_NAME||'default');
function toast(s){const t=$('#cm-toast');t.textContent=s;t.classList.add('open');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('open'),6000);$('#cm-msg').textContent=s;}
async function grantedDir(){   // 登録済みで、いま許可が出ているフォルダだけ返す（確認の画面は出さない）
  try{const h=await kv(DIRKEY);if(h&&await h.queryPermission({mode:'readwrite'})==='granted')return h;}catch(e){}
  return null;
}
async function registerDir(){
  if(!window.showDirectoryPicker){toast('このブラウザでは登録できません。書き出しはダウンロードフォルダに保存されます');return;}
  try{const h=await showDirectoryPicker({id:'zemi-comments',mode:'readwrite'});
    if(SAVE_NAME&&h.name!==SAVE_NAME&&!confirm('「'+h.name+'」が選ばれました。README の保存先は「'+SAVE_NAME+'」です。\nこのフォルダを登録しますか？'))return;
    await kv(DIRKEY,h);toast('「'+h.name+'」を保存先に登録しました（同じ保存先のデッキ全部で使います）');}
  catch(e){if(e.name!=='AbortError')toast('登録できませんでした: '+e.message);}
}
async function doExport(){
  if(!C.length){toast('コメントがありません');return;}
  const name=exportName(),body=JSON.stringify(exportData(),null,1),d=await grantedDir();
  if(d){try{const fh=await d.getFileHandle(name,{create:true}),w=await fh.createWritable();await w.write(body);await w.close();
      toast('「'+d.name+'」に '+name+' を保存しました（'+C.length+'件）。AI に「コメントの回答を再開して」と伝えてください。');return;}
    catch(e){console.warn(e);}}
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([body],{type:'application/json'}));
  a.download=name;document.body.appendChild(a);a.click();a.remove();
  toast('「'+name+'」を保存しました（'+C.length+'件、ダウンロードフォルダ）。AI に「コメントの回答を再開して」と伝えれば、'
    +(SAVE_NAME?'README の保存先「'+SAVE_NAME+'」へ移してから読みます。':'そこから読みます。'));
}
$('#cm-export').onclick=doExport;
$('#cm-export2').onclick=doExport;
$('#cm-where').onclick=registerDir;
$('#cm-copy').onclick=async()=>{const s=asText();
  try{await navigator.clipboard.writeText(s)}catch(e){const t=document.createElement('textarea');t.value=s;document.body.appendChild(t);t.select();document.execCommand('copy');t.remove();}
  $('#cm-msg').textContent='コメントを文章でコピーしました（チャットに貼り付けられます）。';};
$('#cm-import').onclick=()=>$('#cm-file').click();
$('#cm-file').onchange=async e=>{const f=e.target.files[0];if(!f)return;
  try{const d=JSON.parse(await f.text());let k=0;(d.comments||[]).forEach(c=>{const o=C.find(x=>x.id===c.id);
    if(o){(c.replies||[]).forEach(r=>{o.replies=o.replies||[];if(o.replies.some(x=>x.id===r.id))return;   // 持っていない追加のコメントだけ足す
        if(o.replies.some(x=>x.n===r.n))r.n=nextRn(o);o.replies.push(r);k++;});return;}
    if(C.some(x=>x.n===c.n))c.n=nextN();C.push(c);k++;});save();render();$('#cm-msg').textContent=k+'件を読み込みました。';}
  catch(err){alert('読み込めませんでした: '+err.message)}e.target.value='';};
$('#cm-clear').onclick=()=>{if(C.length&&confirm('このページのコメント '+C.length+' 件を全部消します。先に「書き出し」で保存しましたか？')){C=[];save();render();}};
/* ---- 確認問題に答える（コメントモードでなくても使える） ---- */
document.addEventListener('click',e=>{const b=tgt(e).closest('.qa-btn');if(!b)return;
  const r=b.closest('.qa-row'),i=secs.indexOf(b.closest('section')),c=C.find(c=>c.kind==='answer'&&c.q===r.dataset.q),bb=b.getBoundingClientRect();
  openPop(bb.left,bb.bottom+6,{id:c&&c.id,text:c?c.comment:'',quote:r.dataset.text,label:r.dataset.q+' への答え（スライド '+(i+1)+'）',
    data:{slide:i+1,kind:'answer',q:r.dataset.q,quote:r.dataset.text}});});
$('#cm-mode').onclick=()=>setMode(!on);
$('#cm-open').onclick=()=>setPanel(!panelOpen(),true);
$('#cm-close').onclick=()=>setPanel(false,true);
$('#cm-pop .ok').onclick=commitPop;$('#cm-pop .cancel').onclick=closePop;
$('#cm-pop .del').onclick=()=>{if(!pop||!(pop.id||pop.rid))return;const c=pop.id&&C.find(c=>c.id===pop.id);
  if(confirm(pop.rid?L.del_r:c&&(c.replies||[]).length?L.del_with:'このコメントを消しますか？')){delC(pop.id||pop.rid);closePop();}};
document.addEventListener('keydown',e=>{
  if(tgt(e).closest('#cm-pop')){if(e.key==='Escape'){e.preventDefault();closePop();}
    if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();commitPop();}return;}
  if(tgt(e).closest('input,textarea,.jsctl')||e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==='c'||e.key==='C'){e.preventDefault();setMode(!on);}
  if(e.key==='l'||e.key==='L'){e.preventDefault();setPanel(!panelOpen(),true);}
  if(e.key==='Escape'){if($('#cm-zoom').classList.contains('open'))unzoom();else if(pop)closePop();else if(panelOpen())setPanel(false);else if(on)setMode(false);}
});
/* ---- ライブ：開いたまま、コメントを作業フォルダに保存し、答えを読みこんで出す ----
   live_server.py が出しているページ（http://localhost:ポート/）のときだけ動く（ファイルをじかに開いたときは LIVE_OK が偽で、何もしない）。
   ・コメント：save() のたびに、いまの全部（「書き出し」と同じ形）を POST /live/comments へ送る → 作業フォルダ/comments/live.json
   ・答え：GET /live/state をくり返し呼ぶ（変わるまでサーバーが最大 20 秒待って返す）。answers.json が変わったら A・AM に入れて描き直す
   描き直しは、書きかけ（小窓・範囲を囲んでいる途中）のあいだは待つ。一覧の位置は、いちばん上に見えているコメントで合わせ直す */
const LIVE_OK=/^https?:$/.test(location.protocol)&&/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
const DQ='doc='+encodeURIComponent(document.title.replace(/ 原稿$/,'')),A0M=Object.assign({},AM);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function liveNote(){const el=$('#live-st'),dot=$('#live-dot');dot.hidden=!LIVE.on;if(!LIVE.on){el.hidden=true;return}
  const bad=LIVE.down||LIVE.saved===false||!!LIVE.unread;el.className='live-st'+(bad?' bad':'');dot.className=bad?'bad':'';
  dot.textContent=bad?L.live_bad:L.live;dot.title=bad?'':L.live_t;
  const idle=!bad&&!LIVE.newer&&LIVE.ready&&!LIVE.attend&&C.some(c=>ents(c).some(todoOf));   // 答えていないコメントがあるのに、AI が待っていない
  el.hidden=!(bad||LIVE.newer||idle);
  el.innerHTML=LIVE.down?esc(L.live_down):LIVE.unread?esc(L.live_unread.replace('{f}',LIVE.unread)):LIVE.saved===false?esc(L.live_unsaved)
    :LIVE.newer?esc(L.live_newer)+`<button id="live-reload" type="button" title="${esc(L.reload_t)}">${esc(L.reload)}</button>`
    :idle?esc(L.live_idle)+`<button id="live-copy" type="button">${esc(L.copy)}</button>`:'';}
$('#live-st').addEventListener('click',e=>{if(e.target.closest('#live-reload'))location.reload();
  if(e.target.closest('#live-copy')){const done=()=>toast(L.copied);try{navigator.clipboard.writeText(L.resume).then(done,()=>toast(L.resume))}catch(x){toast(L.resume)}}});
function livePush(){if(!LIVE.on)return;liveNote();LIVE.dirty=true;clearTimeout(LIVE.pushT);LIVE.pushT=setTimeout(liveSend,250)}
async function liveSend(){if(!LIVE.on||LIVE.pushing||!LIVE.dirty)return;LIVE.pushing=true;LIVE.dirty=false;let ok=false;
  /* 作業フォルダの live.json が読めなかった（503）ときは、読めるようになってから、まず読みこんで重ねてから送る（ページに無いコメントを上書きで消さない） */
  try{if(!LIVE.resync||await liveComments()){const r=await fetch('/live/comments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(exportData())});
    if(r.ok){LIVE.cv=(await r.json()).cv;ok=true}else if(r.status===503)LIVE.resync=true}}catch(e){}
  LIVE.pushing=false;
  if(ok){const was=LIVE.saved;LIVE.saved=true;if(was===false)liveNote();if(LIVE.dirty)liveSend();return}
  LIVE.dirty=true;if(LIVE.saved!==false){LIVE.saved=false;liveNote()}clearTimeout(LIVE.pushT);LIVE.pushT=setTimeout(liveSend,2000)}
/* 作業フォルダのコメントを読みこむ（ライブでは、こちらが元。別のタブで書いた分もここから入る）。
   このブラウザにだけあるコメント・直した文は、作業フォルダの保存より新しいものだけ残して、送り直す（サーバーが止まっていたあいだに書いた分） */
async function liveComments(){let d;try{const r=await fetch('/live/comments?'+DQ);if(!r.ok){if(r.status===503)LIVE.resync=true;return false}d=await r.json()}catch(e){return false}
  LIVE.cv=d.cv;LIVE.resync=false;const sv=d.data;
  if(!sv||!Array.isArray(sv.comments)){if(C.length)livePush();return true}
  const ex=sv.exported||'',next=sv.comments.map(({lost,...c})=>c);let extra=0;
  C.forEach(c=>{const {lost,...k}=c,i=next.findIndex(x=>x.id===c.id);
    if(i>=0){if((c.updated||'')>ex&&next[i].comment!==c.comment){const sr=next[i].replies;next[i]=Object.assign({},k);delete next[i].replies;if(sr)next[i].replies=sr;extra++}
      /* 追加のコメントも同じ：作業フォルダの保存より新しいものだけ残す */
      (c.replies||[]).forEach(r=>{const sr=next[i].replies||[],j=sr.findIndex(x=>x.id===r.id);
        if(j>=0){if((r.updated||'')>ex&&sr[j].comment!==r.comment){sr[j]=r;extra++}return}
        if((r.updated||r.created||'')>ex){const r2=Object.assign({},r);if(sr.some(x=>x.n===r2.n))r2.n=sr.reduce((m,x)=>Math.max(m,x.n||0),0)+1;
          next[i]=Object.assign({},next[i],{replies:[...sr,r2]});extra++}});
      return}
    if((c.updated||c.created||'')>ex){if(next.some(x=>x.n===k.n))k.n=next.reduce((m,x)=>Math.max(m,x.n),0)+1;next.push(k);extra++}});
  C=next;saveLocal();if(extra)livePush();return true}
/* サーバーの状態を、ページのデータ（A・AM）に入れる。ページに入っていた答えに、answers.json の答えを重ねる。
   作業フォルダの読めないファイル（answers.json・live.json）は、前に読めた答えを出したまま、そう出す */
function liveApply(s){LIVE.v=s.v;if(!s.same){const u=(s.unreadable||[]).join(', ');if(u!==(LIVE.unread||'')){LIVE.unread=u;liveNote()}}
  if(s.same||!s.answers)return;const got=[];let ch=false;
  if(s.page)LIVE.path=s.page;
  const M=Object.assign({},A0M);s.answers.forEach(a=>{M[a.id]=a});
  Object.keys(AM).forEach(k=>{if(!(k in M)){delete AM[k];ch=true}});
  Object.keys(M).forEach(k=>{if(JSON.stringify(AM[k])!==JSON.stringify(M[k])){if(!AM[k]||AM[k].at!==M[k].at)got.push(k);AM[k]=M[k];ch=true}});
  if(ch){A.splice(0,A.length,...Object.values(AM));if(A.some(a=>a.jsrc)){if(window.PF)jsReg();else liveLib()}}   // 動かせる図：スクリプトが変わった図だけ読み直す
  const wk=(s.working||[]).slice().sort().join('\n');
  if(wk!==LIVE.wk){LIVE.wk=wk;LIVE.working=new Set(s.working||[]);ch=true}
  if(!!s.attend!==LIVE.attend){LIVE.attend=!!s.attend;ch=true}
  if(ch)liveNote();
  if(LIVE.html0==null)LIVE.html0=s.html;else if(s.html!==LIVE.html0&&!LIVE.newer){LIVE.newer=true;liveNote()}
  if(ch)liveRender(got)}
/* 動かせる図の描画部品：ファイルのページに入っていなければ（動かせる図の答えが、ライブで初めて来た）、サーバーから読む */
function liveLib(){if(LIVE.lib)return;LIVE.lib=1;const sc=document.createElement('script');sc.src='/live/jsfig.js';
  sc.onload=()=>{jsLib('');jsReg();liveRender()};document.head.appendChild(sc)}
/* 書きかけのあいだは描き直さない（小窓の入力が消える）。文を選んでいるだけなら、8 秒まで待つ */
function liveBusy(){if(drag||pop)return 2;const sl=getSelection();return sl&&!sl.isCollapsed?1:0}
function liveRender(got){if(!LIVE.pend)LIVE.pendAt=performance.now();LIVE.pend=true;(got||[]).forEach(k=>LIVE.got.add(k));clearTimeout(LIVE.rT);LIVE.rT=setTimeout(liveFlush,80)}
function liveFlush(){if(!LIVE.pend)return;const busy=liveBusy();
  if(busy===2||(busy===1&&performance.now()-LIVE.pendAt<8000)){
    if(busy===2&&LIVE.got.size&&!LIVE.told){LIVE.told=true;toast(L.live_hold)}
    clearTimeout(LIVE.rT);LIVE.rT=setTimeout(liveFlush,600);return}
  LIVE.pend=false;LIVE.told=false;const box=$('#cm-list'),top=box.getBoundingClientRect().top;let an=null;
  for(const it of box.querySelectorAll('.cm-item')){const r=it.getBoundingClientRect();if(r.bottom>top+4){an={id:it.dataset.id,off:r.top-top};break}}
  render();
  if(an){const it=box.querySelector(`.cm-item[data-id="${an.id}"]`);if(it)box.scrollTop+=it.getBoundingClientRect().top-top-an.off}
  const ls=LIVE.ready?[...LIVE.got].map(k=>{const f=findAny(k);return f?keyOf(f.c,f.r):''}).filter(Boolean):[];LIVE.got.clear();
  if(ls.length)toast(L.live_got+ls.slice(0,4).join(' ')+(ls.length>4?L.more:''))}
async function liveStart(){if(!LIVE_OK)return;let s=null;
  try{const r=await fetch('/live/state?'+DQ);if(r.ok)s=await r.json()}catch(e){}
  if(!s||!s.live)return;
  LIVE.on=true;document.body.classList.add('live');await liveComments();liveApply(s);
  if(FIRST_SEEN){A.forEach(a=>{seen[a.id]=a.at});try{localStorage.setItem(SEENKEY,JSON.stringify(seen))}catch(e){}}   // この番地ではじめて開いたときは、いまある答えを全部「見た」として始める
  $('#cm-msg').textContent=L.live_note;
  clearTimeout(LIVE.rT);LIVE.pend=true;LIVE.pendAt=0;liveFlush();LIVE.ready=true;liveNote();
  try{if(matchMedia('(min-width:900px)').matches&&localStorage.getItem(PANELKEY)!=='closed')setPanel(true);}catch(e){}
  for(;;){s=null;const t0=performance.now();
    try{const r=await fetch('/live/state?'+DQ+'&v='+encodeURIComponent(LIVE.v)+'&wait=20');if(r.ok)s=await r.json()}catch(e){}
    if(!s||!s.live){if(!LIVE.down){LIVE.down=true;liveNote();toast(L.live_stop)}await sleep(2500);continue}
    if(LIVE.down){LIVE.down=false;liveNote();toast(L.live_back);if(LIVE.dirty)liveSend()}
    if(s.same){if(performance.now()-t0<300)await sleep(1000);continue}
    if(s.cv!==LIVE.cv&&!LIVE.dirty&&!LIVE.pushing){await liveComments();liveRender()}   // 別のタブで書かれたコメント
    liveApply(s)}}

jsLib(D0.jsfig);jsReg();
load();render();
/* 広い画面では、コメントか答えがあればサイドバーを開いて始める（閉じたら覚える）。狭い画面は閉じて始め、印を押すと下から出る */
try{if(matchMedia('(min-width:900px)').matches&&localStorage.getItem(PANELKEY)!=='closed'&&IT.length)setPanel(true);}catch(e){}
liveStart();
"""


def qa_block(qs):
    """確認問題のスライドの原稿の下に置く「1-1 に答える」ボタン（答えはコメントとして保存・書き出し）"""
    if not qs:
        return ""
    rows = "".join(f'<div class="qa-row" data-q="{html.escape(q)}" data-text="{html.escape(t)}">'
                   f'<button class="qa-btn">{html.escape(q)} に答える</button><div class="qa-ans"></div></div>' for q, t in qs)
    return f'<div class="qa"><div class="qa-h">あなたの答え（書き出すと、まとめて添削します）</div>{rows}</div>'


SAVE_RE = re.compile(r"書き出し(?:の)?保存先\s*[:：]\s*(.+)")
CID_RE = re.compile(r"講座\s*ID\s*[:：]\s*([A-Za-z][A-Za-z0-9]*)")


def memo_lines(path):
    """資料フォルダのメモ（00_README.md など）の行"""
    folder = path.resolve().parent
    memos = sorted(folder.glob("00_*.md")) + sorted(folder.glob("*README*.md")) + sorted(folder.glob("*メモ*.md"))
    for memo in dict.fromkeys(memos):
        yield from memo.read_text(encoding="utf-8", errors="ignore").splitlines()


def save_setting(pptx):
    """資料フォルダの README の「書き出しの保存先: …」を読む。戻り値 (フォルダ名, パス) か None。
    値が「このフォルダ」で始まればメモのあるフォルダ、それ以外はパス（相対ならメモのフォルダから）"""
    folder = pptx.resolve().parent
    for line in memo_lines(pptx):
        m = SAVE_RE.search(line)
        if m:
            v = m.group(1).strip().strip("`")
            p = folder if v.startswith("このフォルダ") else (folder / v).resolve()
            return p.name, str(p)
    return None


def course_id(pptx):
    """README の「講座ID: GA」を読む。書き出すコメントのファイル名の頭に付け（GA01_…_コメント.json）、
    同じIDのコメントだけをまとめて保存先へ移すのに使う。なければ空文字"""
    for line in memo_lines(pptx):
        m = CID_RE.search(line)
        if m:
            return m.group(1)
    return ""


# 日本語でないデッキの原稿のページの画面の言葉（日本語 → 英語）。日本語以外の言語は英語の画面にする。
# 長いものから順に置き換える。ファイルの名前の決まり（_原稿.html・_コメント.json）は comments_read.py が探すので変えない
UI_EN = [
    ("ブラウザに保存できませんでした。「書き出し」でファイルに残してください。", "Could not save in this browser. Use Export to keep a file."),
    ("まだコメントはありません。「コメント」ボタン（C キー）でコメントモードにして、原稿の文章を選ぶか、スライドをドラッグで囲んでください。",
     "No comments yet. Press Comment (C key) for comment mode, then select text in the script or drag a box on a slide."),
    ("原稿が変わって、選んだ文章が見つかりません", "The script changed; the selected text was not found"),
    ("このブラウザでは登録できません。書き出しはダウンロードフォルダに保存されます", "This browser cannot register a folder. Exports go to your Downloads folder"),
    # JS の '…' の中に入る文。英語の側に ' を書かない（README's のような ' で JS が壊れ、英語のページでコメントが書けなかった）
    ("'「'+h.name+'」が選ばれました。README の保存先は「'", "'\"'+h.name+'\" was chosen. The save folder in the README is \"'"),
    ("」です。\\nこのフォルダを登録しますか？", "\".\\nRegister this folder?"),
    ("'「'+h.name+'」を保存先に登録しました（同じ保存先のデッキ全部で使います）'", "'\"'+h.name+'\" is now the save folder (used for every deck with the same folder)'"),
    ("登録できませんでした: ", "Could not register: "),
    ("コメントがありません", "No comments"),
    ("'件）。AI に「コメントの回答を再開して」と伝えてください。'", "' comments). Send \"Resume answering comments\" in the chat.'"),
    ("'件、ダウンロードフォルダ）。AI に「コメントの回答を再開して」と伝えれば、'", "' comments, Downloads folder). Send \"Resume answering comments\" in the chat; '"),
    ("'README の保存先「'+SAVE_NAME+'」へ移してから読みます。'", "'it moves the file to the README folder \"'+SAVE_NAME+'\" and reads it.'"),
    ("'そこから読みます。'", "'it reads it from there.'"),
    ("'「'+d.name+'」に '+name+' を保存しました（'", "'Saved '+name+' in \"'+d.name+'\" ('"),
    ("'「'+name+'」を保存しました（'", "'Saved \"'+name+'\" ('"),
    ("コメントを文章でコピーしました（チャットに貼り付けられます）。", "Copied the comments as text (you can paste them into the chat)."),
    ("件を読み込みました。", " comments loaded."),
    ("読み込めませんでした: ", "Could not load: "),
    ("'このページのコメント '+C.length+' 件を全部消します。先に「書き出し」で保存しましたか？'",
     "'Delete all '+C.length+' comments on this page? Did you Export them first?'"),
    ("このコメントを消しますか？", "Delete this comment?"),
    ("label:r.dataset.q+' への答え（スライド '+(i+1)+'）'", "label:'Answer '+r.dataset.q+' (slide '+(i+1)+')'"),
    ("'スライド '+(i+1)+'・原稿へのコメント'", "'Slide '+(i+1)+' · comment on the script'"),
    ("'スライド '+(i+1)+'・スライドの範囲へのコメント'", "'Slide '+(i+1)+' · comment on a slide area'"),
    ("'　スライド '+c.slide+'・'+kindLabel(c)", "'  Slide '+c.slide+' · '+kindLabel(c)"),
    ("</b>　スライド ${c.slide}・${kindLabel(c)}", "</b>  Slide ${c.slide} · ${kindLabel(c)}"),
    ("c.kind==='text'?'原稿':c.kind==='answer'?c.q+' への答え':'スライドの範囲'", "c.kind==='text'?'Script':c.kind==='answer'?'Answer '+c.q:'Slide area'"),
    ("r.dataset.q+' の答えを直す':r.dataset.q+' に答える'", "'Edit answer '+r.dataset.q:'Answer '+r.dataset.q"),
    ("`# コメント：${d.deck}（${d.comments.length}件）\\n`", "`# Comments: ${d.deck} (${d.comments.length})\\n`"),
    ("`\\n## スライド ${c.slide}\\n`", "`\\n## Slide ${c.slide}\\n`"),
    ("${c.q} への答え（問題：${c.quote}）", "Answer ${c.q} (question: ${c.quote})"),
    ("- #${c.n} 原稿「${c.quote}」", "- #${c.n} Script \"${c.quote}\""),
    ("スライドの範囲（左${Math.round(c.rect[0]*100)}%・上${Math.round(c.rect[1]*100)}%・幅${Math.round(c.rect[2]*100)}%・高さ${Math.round(c.rect[3]*100)}%）",
     "Slide area (left ${Math.round(c.rect[0]*100)}%, top ${Math.round(c.rect[1]*100)}%, width ${Math.round(c.rect[2]*100)}%, height ${Math.round(c.rect[3]*100)}%)"),
    ("<div class=\"q\">「${esc(c.quote.length>60?c.quote.slice(0,60)+'…':c.quote)}」</div>",
     "<div class=\"q\">\"${esc(c.quote.length>60?c.quote.slice(0,60)+'…':c.quote)}\"</div>"),
    ("/ 原稿$/", "/ Script$/"),
    ("+'_コメント.json'}", "+'_comments.json'}"),   # 書き出すファイルの名前の終わりも英語に（comments_read はどちらも探す）
    ("← → / j k で移動、C でコメント、印刷でPDF", "← → / j k to move, C to comment, print for PDF"),
    ("title=\"コメントモードの切り替え（C キー）\">コメント<kbd>", "title=\"Toggle comment mode (C key)\">Comment<kbd>"),
    ("title=\"コメントと答えをファイルに書き出す", "title=\"Export comments and answers to a file"),
    # 書き出しボタンの title の「（保存先：…）」は build_html が言語に合わせて作る
    (">書き出し</button>", ">Export</button>"),
    ("title=\"コメント一覧・書き出し（L キー）\">一覧 ", "title=\"Comment list and export (L key)\">List "),
    ("コメントモード：原稿の文章を選ぶとその部分に、スライドはドラッグで範囲を囲むとそこにコメントできます（C か Esc で終了）",
     "Comment mode: select text in the script, or drag a box on a slide, to comment there (C or Esc to exit)"),
    ("placeholder=\"疑問点・コメント\"", "placeholder=\"Question or comment\""),
    ("<button class=\"del\">削除</button><span class=\"hint\">Ctrl+Enter で保存</span><button class=\"cancel\">取消</button><button class=\"ok\">保存</button>",
     "<button class=\"del\">Delete</button><span class=\"hint\">Ctrl+Enter to save</span><button class=\"cancel\">Cancel</button><button class=\"ok\">Save</button>"),
    ("class=\"x\">閉じる</button>", "class=\"x\">Close</button>"),
    ("</span><b>コメント一覧</b>", "</span><b>Comments</b>"),
    ("title=\"JSON ファイルに書き出す（AI に渡す用）\"", "title=\"Export to a JSON file (to give to the AI)\""),
    ("title=\"任意：一度フォルダを許可すると、以後はダウンロードを通さず直接そこへ保存する\">保存先フォルダを登録",
     "title=\"Optional: allow a folder once, and later exports are saved there directly\">Register save folder"),
    (">文章でコピー</button>", ">Copy as text</button>"),
    # 英字の字体を先に（日本語の字体のままだと、" が全角の ” のように見えた）
    ('font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",system-ui,sans-serif', 'font-family:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,"Yu Gothic UI","Meiryo",sans-serif'),
    ('font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",sans-serif', 'font-family:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,"Yu Gothic UI","Meiryo",sans-serif'),
    (">読み込み</button>", ">Import</button>"),
    (">全部消す</button>", ">Delete all</button>"),
    ("コメントはこのブラウザに自動で保存されます。全部書いたら「書き出し」で AI に渡します。",
     "Comments are saved in this browser automatically. When you are done, Export them for the AI."),
    ("あなたの答え（書き出すと、まとめて添削します）", "Your answers (export them, and they are marked together)"),
    # 「1-1 に答える」ボタンは localize の中で「Answer 1-1」に（語順が変わるので置き換えでは書けない）
    ("<span class=tag>補足</span>", "<span class=tag>Note</span>"),
    ("（原稿なし）", "(no script)"),
    ("alt=\"スライド ", "alt=\"Slide "),
    ("<div class=\"meta\">スライド ", "<div class=\"meta\">Slide "),
]


def localize(page: str, lang=None) -> str:
    """日本語でないデッキなら、原稿のページの画面の言葉を英語にする。"""
    if language.is_japanese(lang):
        return page
    for ja, en in sorted(UI_EN, key=lambda x: -len(x[0])):
        page = page.replace(ja, en)
    return re.sub(r'(<button class="qa-btn">)([^<]+?) に答える</button>', r"\1Answer \2</button>", page)


EMPTY_ANSWERS = '{"answers":[]}'
# サイドバーの答えの言葉（日本語でないデッキは英語）
WORDS_JA = {"answer": "答え", "unread": "未読", "none": "未回答", "all": "すべて", "fig": "図", "edit": "直す", "badge": "添削あり",
            "stale": "答えたあとでコメントを直した（次の「コメントの回答を再開して」で答え直す）",
            "page": "ページに入っている答え（このブラウザにはコメントが無い）", "empty": "当てはまるコメントはありません",
            "live": "● ライブ", "live_bad": "⚠ ライブ", "live_t": "ライブ中：コメントは自動で保存され、答えはこのまま出ます",
            "live_note": "ライブ中：コメントは作業フォルダに自動で保存され、AI の答えはこのページにそのまま出ます（「書き出し」は押さなくてよい）。",
            "live_down": "⚠ ライブが止まっています。コメントはこのブラウザに残ります。チャットに「コメントの回答を再開して」と送ってください。",
            "live_idle": "AI はいまコメントを待っていません。チャットに「コメントの回答を再開して」と送ると、AI が書いたコメントを見つけて、ここに答えます（コメントは貼らなくてよい）。",
            "copy": "その一言をコピー", "copied": "コピーしました。チャットに貼って送ってください", "resume": "コメントの回答を再開して",
            "live_unsaved": "⚠ コメントをまだ保存できていません。もう一度試しています。",
            "live_unread": "⚠ 作業フォルダの {f} が読めません（壊れた・同期の途中）。前に読めた答えを出し、コメントはこのブラウザに残しています。チャットで AI に伝えてください。",
            "live_newer": "ページが作り直されました。", "reload": "新しい版を読みこむ", "reload_t": "作り直したページに替える（コメントと答えはそのまま）",
            "live_stop": "ライブが止まりました。コメントはこのブラウザに残ります。", "live_back": "ライブにつながりました。",
            "live_hold": "AI の答えが届いています。入力を終えると出ます。", "live_got": "AI の答えが届きました：", "more": " ほか",
            "working": "回答中", "working_t": "AI がこのコメントを読んで、答えを書いています", "writing": "AI が答えを書いています",
            "queued": "順番待ち", "queued_t": "届いています。AI は、いま別のコメントに答えています",
            "ref_t": "このコメントへ移る", "ref_none": "{n} は、いまの一覧にありません", "answered": "答えあり",
            "toc_g": "スライド {n} へ", "toc_s": "枚の目次", "toc_c": "コメントの目次",
            "toc_s_t": "上の列を、スライドの番号に戻す", "toc_c_t": "上の列を、スライドごとのコメントの番号にする（緑＝答えあり・青＝未読・橙＝未回答）",
            "fs_dn": "一覧の文字を小さく", "fs_up": "一覧の文字を大きく", "grip_t": "ドラッグで一覧の幅を変える（ダブルクリックで元の幅）",
            "reply": "追加のコメント", "add": "＋ コメントを足す",
            "add_t": "このコメントや答えに、追加で質問・コメントする（コメントモードで答えの文を選ぶ・答えの図を囲むと、その部分へ）",
            "of_ans": "{k} の答えの一部へ", "of_fig": "{k} の答えの図の一部へ", "of_cm": "{k} のコメントの一部へ",
            "added": "{k} として足しました（この組のいちばん下）", "del_r": "この追加のコメントを消しますか？",
            "del_with": "このコメントを、追加のコメントごと消しますか？", "oq": "「", "cq": "」",
            "jsfig": "動かせる図", "js_wait": "確かめる前の図です（あとで直ることがあります）", "js_none": "（図は、まだ描けていません）",
            "js_play": "動かす・止める", "js_fail": "動かせる図が描けません", "js_sep": "、", "knobs": "そのときのつまみ："}
WORDS_EN = {"answer": "Answer", "unread": "New", "none": "Unanswered", "all": "All", "fig": "Figure", "edit": "Edit", "badge": "Feedback",
            "stale": "You edited this comment after it was answered (it is answered again next time)",
            "page": "Answer saved in the page (this browser has no copy of the comment)", "empty": "No matching comments",
            "live": "● Live", "live_bad": "⚠ Live", "live_t": "Live: comments are saved automatically, and answers appear here",
            "live_note": "Live: comments are saved to the work folder automatically, and the AI's answers appear on this page (no need to Export).",
            "live_down": "⚠ Live is stopped. Your comments stay in this browser. Send \"Resume answering comments\" in the chat.",
            "live_idle": "The AI is not watching for comments right now. Send \"Resume answering comments\" in the chat, and the AI will find your comments and answer them here (no need to paste them).",
            "copy": "Copy that line", "copied": "Copied. Paste it in the chat and send", "resume": "Resume answering comments",
            "live_unsaved": "⚠ Comments are not saved yet. Trying again.",
            "live_unread": "⚠ {f} in the work folder cannot be read (broken or still syncing). The last readable answers are shown, and your comments stay in this browser. Tell the AI in the chat.",
            "live_newer": "The page was rebuilt.", "reload": "Load the new version", "reload_t": "Switch to the rebuilt page (comments and answers stay)",
            "live_stop": "Live stopped. Your comments stay in this browser.", "live_back": "Live is connected again.",
            "live_hold": "An answer from the AI has arrived. It appears when you finish typing.", "live_got": "New answer from the AI: ", "more": " and more",
            "working": "Answering", "working_t": "The AI has read this comment and is writing an answer", "writing": "The AI is writing an answer",
            "queued": "Queued", "queued_t": "Received. The AI is answering another comment first",
            "ref_t": "Go to this comment", "ref_none": "{n} is not in the list now", "answered": "Answered",
            "toc_g": "Go to slide {n}", "toc_s": "Slides", "toc_c": "Comments",
            "toc_s_t": "Show slide numbers in the top row again", "toc_c_t": "Show the comment numbers by slide in the top row (green = answered, blue = new, orange = unanswered)",
            "fs_dn": "Smaller text in the list", "fs_up": "Larger text in the list", "grip_t": "Drag to change the list width (double-click to reset)",
            "reply": "Follow-up", "add": "+ Add a comment",
            "add_t": "Ask a follow-up on this comment or its answer (in comment mode, select text in an answer or drag a box on its figure)",
            "of_ans": "on part of the answer to {k}", "of_fig": "on part of the figure in the answer to {k}", "of_cm": "on part of comment {k}",
            "added": "Added as {k} (at the bottom of this thread)", "del_r": "Delete this follow-up?",
            "del_with": "Delete this comment and its follow-ups?", "oq": "\"", "cq": "\"",
            "jsfig": "Interactive figure", "js_wait": "Not checked yet (it may change)", "js_none": "(The figure cannot be drawn yet)",
            "js_play": "Play / pause", "js_fail": "Cannot draw the interactive figure", "js_sep": ", ", "knobs": "Sliders at the time: "}


def build_html(deck_title, items, imgs, qs=None, save=None, cid="", lang=None, answers=None):
    """answers：答えの欄に入れる JSON（answers_add.page_block）。None なら空（answers_add.py があとで書き換える）。"""
    n = len(items)
    ja = language.is_japanese(lang)
    save_name = (save or ("", ""))[0]   # 名前だけ（絶対パスはページに入れない）
    save_title = (f"（保存先：{save_name}）" if ja else f" (save folder: {save_name})") if save_name else ""
    qs = qs or [[] for _ in items]
    nav = "".join(f'<a href="#s{i+1}">{i+1}</a>' for i in range(n))
    secs = []
    for i, ((title, heading, band, notes), img) in enumerate(zip(items, imgs)):
        # ●見出しと青帯は左のスライド画像に見えているので、原稿側には出さない
        secs.append(f"""<section id="s{i+1}">
<div class="img"><div class="shot"><img src="data:image/jpeg;base64,{img}" alt="スライド {i+1}" draggable="false"><div class="cm-layer"></div></div></div>
<div><div class="meta">スライド {i+1} / {n}</div><div class="notes">{format_notes(notes)}</div>{qa_block(qs[i] if i < len(qs) else [])}</div>
</section>""")
    return localize(f"""<!doctype html>
<html lang="{language.lang_code(lang).split('-')[0]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="generator" content="sensei-slides notes_html.py">
<title>{html.escape(deck_title)} {"原稿" if ja else "Script"}</title><style>{CSS}</style></head>
<body data-save-name="{html.escape(save_name)}" data-course-id="{html.escape(cid)}"><header><div style="display:flex;align-items:baseline"><h1>{html.escape(deck_title)}<span class="sub">{f"原稿（発表者ノート）・全{n}枚" if ja else f"Script (speaker notes), {n} slides"}</span></h1>
<span class="help">← → / j k で移動、C でコメント、印刷でPDF</span></div>
<div class="navrow"><div class="navbox"><button id="toc-sw" class="toc-sw" type="button" hidden></button><nav id="snav">{nav}</nav><div id="ctoc" class="ctoc" hidden></div></div><div class="tools">
<button id="cm-mode" title="コメントモードの切り替え（C キー）">コメント<kbd>C</kbd></button>
<button id="cm-export2" title="コメントと答えをファイルに書き出す{save_title}">書き出し</button>
<button id="cm-open" title="コメント一覧・書き出し（L キー）">一覧 <span id="cm-count">0</span></button><span id="live-dot" hidden></span></div></div>
<div class="cm-banner">コメントモード：原稿の文章を選ぶとその部分に、スライドはドラッグで範囲を囲むとそこにコメントできます（C か Esc で終了）</div><div id="live-st" class="live-st" role="status" hidden></div></header>
<main>{''.join(secs)}</main>
<div id="cm-pop" class="cm-pop"><div class="k"></div><div class="q"></div><textarea placeholder="疑問点・コメント"></textarea>
<div class="row"><button class="del">削除</button><span class="hint">Ctrl+Enter で保存</span><button class="cancel">取消</button><button class="ok">保存</button></div></div>
<aside id="cm-panel" class="cm-panel"><div id="cm-grip"></div><div class="hd"><button id="cm-close" class="x">閉じる</button><span class="fs"><button id="cm-fs-dn" type="button">A−</button><button id="cm-fs-up" type="button">A＋</button></span><b>コメント一覧</b>
<div class="row"><button id="cm-export" title="JSON ファイルに書き出す（AI に渡す用）">書き出し</button><button id="cm-where" title="任意：一度フォルダを許可すると、以後はダウンロードを通さず直接そこへ保存する">保存先フォルダを登録</button><button id="cm-copy">文章でコピー</button>
<button id="cm-import">読み込み</button><button id="cm-clear">全部消す</button><input id="cm-file" type="file" accept=".json,application/json" hidden></div>
<p class="note" id="cm-msg" style="margin:6px 0 0">コメントはこのブラウザに自動で保存されます。全部書いたら「書き出し」で AI に渡します。</p><div class="cm-filt" id="cm-filt"></div></div>
<div class="list" id="cm-list"></div></aside>
<div id="cm-toast" class="cm-toast"></div><div id="cm-zoom" class="cm-zoom"><img alt=""><div class="jsbig"></div></div>
<script id="cm-answers" type="application/json">{answers or EMPTY_ANSWERS}</script>
<script>const L={json.dumps(WORDS_JA if ja else WORDS_EN, ensure_ascii=False)};{JS}</script></body></html>""", lang)


def python_images(pptx, width=1400, quality=82):
    """PowerPoint を使わない描画（render_check_py.py）でスライドの画像を作る（PowerPoint も LibreOffice も無い PC のため）。"""
    import tempfile
    import render_check_py
    imgs = []
    with tempfile.TemporaryDirectory() as td:
        render_check_py.render(pptx, td, width)
        for f in sorted(Path(td).glob("slide-*.png")):
            buf = io.BytesIO()
            with Image.open(f) as im:
                im.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True)
            imgs.append(base64.b64encode(buf.getvalue()).decode())
    return imgs


def export_temp_pdf(pptx, tmpdir):
    """一時フォルダに PDF を書き出す（ユーザーのフォルダには PDF を残さない）。
    Windows では PowerPoint 本体で。PowerPoint が無い・開けないときは LibreOffice で（render_check_lo.py）。
    PowerPoint が入っていない PC で LibreOffice も無ければ None（呼ぶ側が PowerPoint を使わない描画の画像で代える）。"""
    import platform
    import shutil
    import subprocess
    pdf = Path(tmpdir) / "slides.pdf"
    msg = ""
    if platform.system() == "Windows" and shutil.which("powershell"):
        ps1 = Path(__file__).resolve().parent / "export_pdf.ps1"
        r = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps1), "-Pptx", str(pptx.resolve()),
                            "-Pdf", str(pdf)], capture_output=True, text=True, errors="replace")
        if pdf.exists():
            return pdf
        msg = f"PowerPoint で PDF に書き出せない:\n{r.stdout}\n{r.stderr}\n"
    try:
        import render_check_lo
        render_check_lo.export_pdf(pptx, pdf)
        print("スライド画像は LibreOffice で書き出した（PowerPoint が無い・開けないため）")
        return pdf
    except SystemExit as e:
        try:
            import check_env
            has_pp = check_env.has_powerpoint()
        except Exception:
            has_pp = False
        if not has_pp:   # PowerPoint が入っていない PC：PowerPoint を使わない描画の画像で作る
            return None
        sys.exit(f"スライド画像を作れませんでした。{msg}LibreOffice でも書き出せない：{e}")


def carried_answers(pptx, out):
    """(件数, 答えの欄の JSON)：前のページに入っていた答えと、作業フォルダの 質問回答/answers.json（あればこちらが先）。
    作り直しても答えが消えない（ブラウザのコメントは、ページの題が同じなのでそのまま残る）。"""
    import answers_add
    import livelib
    prev = answers_add.read_page_answers(out)
    qa, stored = None, {}
    try:
        import check_done
        w = check_done.find_work(pptx.resolve())
        if w is not None and w.name != "質問回答" and (w / "質問回答" / answers_add.STORE).exists():
            qa = w / "質問回答"
            stored = answers_add.load_answers(qa)
    except livelib.Unreadable as e:     # answers.json には触らない。前のページの答えだけを入れたと言う（check_done.py が ✘ にする）
        print(f"！答えのファイルが読めない：{e}。前のページに入っていた答えだけを入れた。"
              f"直したら answers_add.py {qa.as_posix() if qa else '<質問回答>'} で入れ直す")
    except Exception:
        pass
    merged = {**prev, **stored}
    return len(merged), answers_add.page_block(qa, merged)


def main():
    import tempfile
    import pymupdf as fitz
    fitz.TOOLS.mupdf_display_errors(False)   # LibreOffice の PDF の構造ツリーの警告（無害）を出さない
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("-o", "--out", help="出力HTML（省略時は <資料名>_原稿.html）")
    a = ap.parse_args()
    pptx = Path(a.pptx)
    prs = Presentation(str(pptx))
    lang0 = language.name_of_code(prs.core_properties.language)
    stem = language.strip_suffix(pptx.stem, "slides")
    out = Path(a.out) if a.out else pptx.with_name(stem + language.suffix("script", lang0) + ".html")   # 英語なら _script.html
    items = slide_texts(prs)
    with tempfile.TemporaryDirectory() as td:
        pdf = export_temp_pdf(pptx, td)
        imgs = slide_images(pdf) if pdf else None
    if imgs is None:
        imgs = python_images(pptx)
        print("スライド画像は PowerPoint を使わない描画で作った（PowerPoint も LibreOffice も無いため。見た目は近いが、同じではない）")
    if len(imgs) != len(items):
        print(f"注意: スライド {len(items)} 枚に対し画像 {len(imgs)} 枚")
    deck_title = prs.core_properties.title or items[0][0] or stem
    save, cid = save_setting(pptx), course_id(pptx)
    lang = language.name_of_code(prs.core_properties.language)   # zemi.Deck が書いた言語の印（無ければ日本語）
    answers = carried_answers(pptx, out)
    out.write_text(build_html(deck_title, items, imgs, slide_questions(prs), save, cid, lang=lang,
                              answers=answers[1] if answers[0] else None), encoding="utf-8")
    if answers[0]:
        print(f"コメントへの答え {answers[0]} 件を入れた（前のページと 質問回答/answers.json から）")
    if save:
        print(f"コメントの保存先（README の指定）: {save[1]}" + (f"　講座ID: {cid}" if cid else ""))
    print(f"saved {out} ({len(items)} slides, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):   # パイプで走らせると日本語の Windows では cp932 になり、✔ や珍しい字で落ちる
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    main()
