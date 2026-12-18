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
  作り直すときは、前のページに入っていた答え（とコメントの置き場 コメント/<ページの名前>/answers.json。livelib.store_dir）を引き継ぐ
- ライブ（live_server.py が http://localhost:… で出しているとき）：コメントは書いたときに置き場の comments/live.json へ保存され、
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
            else:   # 段落の頭の札（「（資料外の補足）本文」）も、1文ずつの形と同じく札と色にする
                body, tagged = tagify(html.escape(l))
                cls = ("extra" if re.match(r"^（(資料外|教科書外)", l) else "check" if l.startswith("（要確認") else "fig") if tagged else ""
                out.append(f'<p class="{cls}">{body}</p>' if cls else f"<p>{body}</p>")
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


PAGE_DIR = Path(__file__).resolve().parent.parent / "assets" / "notes_page"   # ページの骨組み（page.html）・CSS（style.css）・JS（page.js）


def page_part(name: str) -> str:
    """assets/notes_page/ の部品（改行は LF にそろえて読む）。"""
    return (PAGE_DIR / name).read_text(encoding="utf-8")



def qa_block(qs):
    """確認問題のスライドの原稿の下に置く「1-1 に答える」ボタン（答えはコメントとして保存し、AI が添削する）。
    見出しの文はふだんの形（ライブ）のもの。ファイルで書ける形・読むだけのページでは、page.js がその形の文（WORDS の qa_*）に替える"""
    if not qs:
        return ""
    rows = "".join(f'<div class="qa-row" data-q="{html.escape(q)}" data-text="{html.escape(t)}">'
                   f'<button class="qa-btn">{html.escape(q)} に答える</button><div class="qa-ans"></div></div>' for q, t in qs)
    return f'<div class="qa"><div class="qa-h">{html.escape(WORDS_JA["qa_live"])}</div>{rows}</div>'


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
    # JS の '…' の中に入る文。英語の側に ' を書かない（README's のような ' で JS が壊れ、英語のページでコメントが書けなかった）
    ("コメントがありません", "No comments"),
    ("'件、ダウンロードフォルダ）。AI に「コメントに答えて」と伝えれば、'", "' comments, Downloads folder). Send \"Answer my comments\" in the chat; '"),
    ("'README の保存先「'+SAVE_NAME+'」へ移してから読みます。'", "'it moves the file to the README folder \"'+SAVE_NAME+'\" and reads it.'"),
    ("'そこから読みます。'", "'it reads it from there.'"),
    ("'「'+name+'」を保存しました（'", "'Saved \"'+name+'\" ('"),
    ("コメントを文章でコピーしました（チャットに貼り付けられます）。", "Copied the comments as text (you can paste them into the chat)."),
    ("件を読み込みました。", " comments loaded."),
    ("読み込めませんでした: ", "Could not load: "),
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
    ("← → / j k で移動<span class=\"hc\">、C でコメント</span>、印刷でPDF", "← → / j k to move<span class=\"hc\">, C to comment</span>, print for PDF"),
    ("title=\"コメントモードの切り替え（C キー）\">コメント<kbd>", "title=\"Toggle comment mode (C key)\">Comment<kbd>"),
    ("title=\"コメントと答えをファイルに書き出す", "title=\"Export comments and answers to a file"),
    # 書き出しボタンの title の「（保存先：…）」は build_html が言語に合わせて作る
    (">書き出し</button>", ">Export</button>"),
    ("title=\"コメント一覧を開く・閉じる（L キー）\" aria-controls=\"cm-panel\" aria-expanded=\"false\"><span class=\"o\">一覧 ",
     "title=\"Open or close the comment list (L key)\" aria-controls=\"cm-panel\" aria-expanded=\"false\"><span class=\"o\">List "),
    ("<span class=\"c\">一覧を閉じる</span></button>", "<span class=\"c\">Close list</span></button>"),
    ("コメントモード：原稿の文章を選ぶとその部分に、スライドはドラッグで範囲を囲むとそこにコメントできます（C か Esc で終了）",
     "Comment mode: select text in the script, or drag a box on a slide, to comment there (C or Esc to exit)"),
    ("placeholder=\"疑問点・コメント\"", "placeholder=\"Question or comment\""),
    ("<button class=\"del\">削除</button><span class=\"hint\">Ctrl+Enter で保存</span><button class=\"cancel\">取消</button><button class=\"ok\">保存</button>",
     "<button class=\"del\">Delete</button><span class=\"hint\">Ctrl+Enter to save</span><button class=\"cancel\">Cancel</button><button class=\"ok\">Save</button>"),
    ("<div class=\"hd\"><b>コメント一覧</b>", "<div class=\"hd\"><b>Comments</b>"),
    ("title=\"JSON ファイルに書き出す（AI に渡す用）\"", "title=\"Export to a JSON file (to give to the AI)\""),
    (">文章でコピー</button>", ">Copy as text</button>"),
    ('title="AI の答えを、全部たたむ">全部たたむ</button>', 'title="Fold all AI answers">Fold all</button>'),
    ('title="AI の答えを、全部開く">全部開く</button>', 'title="Unfold all AI answers">Unfold all</button>'),
    ('title="未読の答えのあるコメントへ、順に移る">● 未読の答え <span></span> 件 →</button>', 'title="Go to the next comment with a new answer">● New answers: <span></span> →</button>'),
    ('title="まだ答えのないコメントへ、順に移る">未回答 <span></span> 件 →</button>', 'title="Go to the next comment without an answer">Unanswered: <span></span> →</button>'),
    ("title=\"押すと、枚の番号と説明をたたむ・開く\"", "title=\"Click to fold or unfold the slide numbers and notes\""),
    ("title=\"そのほか（文章でコピー・読み込み）\"", "title=\"More (copy as text, import)\""),
    # 英字の字体を先に（日本語の字体のままだと、" が全角の ” のように見えた）
    ('font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",system-ui,sans-serif', 'font-family:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,"Yu Gothic UI","Meiryo",sans-serif'),
    ('font-family:"BIZ UDPGothic","Yu Gothic UI","Meiryo",sans-serif', 'font-family:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,"Yu Gothic UI","Meiryo",sans-serif'),
    (">読み込み</button>", ">Import</button>"),
    # 確認問題の答えの欄の見出し（ふだんの形＝ライブの文。ほかの形の文は page.js が WORDS の qa_* で替える）
    ("あなたの答え（自動で保存され、AI がこのページで添削します）", "Your answers (saved automatically; the AI marks them on this page)"),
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
            "stale": "答えたあとでコメントを直した（次の「コメントに答えて」で答え直す）",
            "page": "ページに入っている答え（このブラウザにはコメントが無い）", "empty": "当てはまるコメントはありません",
            # 確認問題の答えの欄の見出し：ページの形ごとに、今の動きと合う文（ライブ・ファイルで書ける形・書き出しで渡す・読むだけ）
            "qa_live": "あなたの答え（自動で保存され、AI がこのページで添削します）",
            "qa_fs": "あなたの答え（自動で保存されます。AI に「コメントに答えて」と伝えると、このページで添削します）",
            "qa_exp": "あなたの答え（書き終えたら「書き出し」を押して、AI に「コメントに答えて」と伝えると、添削します）",
            "qa_ro": "あなたの答え（このページは読むだけです。答えを書くには、AI に「ライブで開いて」と頼んでください）",
            "ai_q": "AI の問い", "ai_root": "AI の問い（土台）", "ai_t": "AI が、聞き手がつまずきそうな所に先に入れた問い",
            "ai_root_t": "土台の問い：多くのつまずきが通る、大もとの問い（AI が先に入れて、先に答える）",
            "live": "● ライブ", "live_bad": "⚠ ライブ", "live_t": "ライブ中：コメントは自動で保存され、答えはこのまま出ます",
            "live_note": "ライブ中：コメントは自動で保存され（このページのフォルダの「コメント」の中）、AI の答えはこのページにそのまま出ます。",
            "live_down": "⚠ ライブが止まっています。コメントはこのブラウザに残ります。チャットに「コメントに答えて」と送ってください。",
            "live_idle": "AI はいまコメントを待っていません。チャットに「コメントに答えて」と送ると、AI が書いたコメントを見つけて、ここに答えます（コメントは貼らなくてよい）。",
            "copy": "その一言をコピー", "copied": "コピーしました。チャットに貼って送ってください", "resume": "コメントに答えて",
            "live_unsaved": "⚠ コメントをまだ保存できていません。もう一度試しています。",
            "live_unread": "⚠ コメントの置き場の {f} が読めません（壊れた・同期の途中）。前に読めた答えを出し、コメントはこのブラウザに残しています。チャットで AI に伝えてください。",
            "live_newer": "ページが作り直されました。", "reload": "新しい版を読みこむ", "reload_t": "作り直したページに替える（コメントと答えはそのまま）",
            "live_stop": "ライブが止まりました。コメントはこのブラウザに残ります。", "live_back": "ライブにつながりました。",
            "live_other": "⚠ このアドレス（URL）では、別の作業フォルダのライブ（題が同じ別のページ）が動いています。このページのコメントは、そちらに送らず、このブラウザに残します。チャットで AI に、このページのライブを始め直すよう伝えてください。",
            "live_other_t": "このアドレス（URL）では、別の作業フォルダのライブが動いています。コメントはこのブラウザに残ります。",
            "live_hold": "AI の答えが届いています。入力を終えると出ます。", "live_got": "AI の答えが届きました：", "more": " ほか",
            "working": "回答中", "working_t": "AI がこのコメントを読んで、答えを書いています", "writing": "AI が答えを書いています",
            "queued": "順番待ち", "queued_t": "届いています。AI は、いま別のコメントに答えています",
            "ref_t": "このコメントへ移る", "ref_none": "{n} は、いまの一覧にありません", "answered": "答えあり",
            "fs_dn": "一覧の文字を小さく", "fs_up": "一覧の文字を大きく", "grip_t": "ドラッグで一覧の幅を変える（ダブルクリックで元の幅）",
            "reply": "追加のコメント", "add": "＋ コメントを足す",
            "add_t": "このコメントや答えに、追加で質問・コメントする（コメントモードで答えの文を選ぶ・答えの図を囲むと、その部分へ）",
            "of_ans": "{k} の答えの一部へ", "of_fig": "{k} の答えの図の一部へ", "of_cm": "{k} のコメントの一部へ",
            "added": "{k} として足しました（この組のいちばん下）", "del_r": "この追加のコメントを消しますか？",
            "del_with": "このコメントを、追加のコメントごと消しますか？", "oq": "「", "cq": "」",
            "jsfig": "動かせる図", "js_wait": "確かめる前の図です（あとで直ることがあります）", "js_none": "（図は、まだ描けていません）",
            "js_play": "動かす・止める", "js_fail": "動かせる図が描けません", "js_sep": "、", "knobs": "そのときのつまみ：",
            "ro": "読むだけ", "ro_t": "このページは読むだけです（コメントと答えは見えます）。コメントを書くには、AI に「ライブで開いて」と頼んでください",
            "ro_write": "このページは読むだけです。コメントを書くには、AI に「ライブで開いて」と頼んでください。", "none_yet": "まだコメントはありません。",
            "ro_left": "このブラウザにだけ残っている前のコメントが {n} 件あります（前の版のページで書いたもの）。失わないよう、書き出して AI に渡すか、文章でコピーしてチャットに貼ってください。",
            "ro_export": "書き出し", "ro_copy": "文章でコピー", "ro_live": "ライブで開く",
            "ro_exported": "「{f}」を書き出しました（ダウンロードフォルダ）。AI に「コメントに答えて」と伝えると、拾って答えます。",
            "ro_copy_fail": "コピーできませんでした",
            "fs_dot": "● ダウンロードに保存", "fs_dot_wait": "ダウンロードに保存（未）", "fs_dot_exp": "書き出しで渡す",
            "fs_dot_t": "書いたコメントは、ダウンロードの中の {d} の {f} に自動で保存されます。AI が読んで、このページの隣の「コメント」フォルダに重ね、答えを同じフォルダに返します",
            "fs_exp_t": "このブラウザはフォルダへ保存できません。書き終えたら「書き出し」を押して（ダウンロードのフォルダに {f}）、AI に「コメントに答えて」と伝えてください",
            "fs_ask": "コメントはまだこのブラウザにだけあります。次に保存するとき、保存先（ダウンロードの中の {d}）を聞きます。",
            "fs_fail": "{d} に保存できませんでした（{e}）。コメントはこのブラウザに残っています。次に保存するとき、もう一度試します。",
            "fs_msg": "コメントはこのブラウザと、ダウンロードの中の {d} に自動で保存されます。書き終えたら AI に「コメントに答えて」と伝えてください。",
            "fs_msg_exp": "コメントはこのブラウザに保存されます。書き終えたら「書き出し」を押して、AI に「コメントに答えて」と伝えてください。",
            "draft_kept": "書きかけを残しました（同じ所をもう一度選ぶと戻ります）", "draft_back": "書きかけを戻しました",
            "fs_lapsed": "保存先（{d}）の許可が切れています。コメントはこのブラウザにだけ保存され、AI の答えは開き直すまで出ません。",
            "fg_head": "コメントの保存先を選びます",
            "fg_wrong": "選んだフォルダは「{d}」ではありませんでした。ダウンロードのフォルダそのものも選べません。もう一度選んでください。",
            "fg_again": "「{d}」への保存を、もう一度許可してください（ページを開き直すと、許可が切れることがあります）。",
            # 最初の保存の案内：押す物の名前と順だけ（本人「窓って言わない、ウィンドウってして」「文章ももうちょいわかりやすくして」。paper-live-diagram と同じ文）
            "fg_steps": "「OK」を押すと、ダウンロードのフォルダがウィンドウで開きます。"
                        "|「{d}」を選んで、「フォルダーの選択」を押します。"
                        "|ブラウザに聞かれたら、「変更を保存」（または「編集を許可」）を押します。",
            "fg_note": "見つからないときは、ウィンドウの「新しいフォルダー」で同じ名前のフォルダを作って選んでください。このページが書くのは、そのフォルダの中の1つのファイルだけです。",
            "fg_pick": "OK", "fg_allow": "許可する", "fg_cancel": "やめる",
            # 一覧を閉じたまま印を押したときのカード（paper-live-diagram と同じ文）
            "pk_label": "コメントと答え", "pk_list": "一覧で開く", "pk_list_t": "一覧でこのコメントを開きます（直す・コメントを足すは一覧で）",
            "pk_close": "閉じる（Esc）", "pk_none": "まだ答えていません", "pk_move": "ここをつかんで動かせます"}
WORDS_EN = {"answer": "Answer", "unread": "New", "none": "Unanswered", "all": "All", "fig": "Figure", "edit": "Edit", "badge": "Feedback",
            "stale": "You edited this comment after it was answered (it is answered again next time)",
            "page": "Answer saved in the page (this browser has no copy of the comment)", "empty": "No matching comments",
            "qa_live": "Your answers (saved automatically; the AI marks them on this page)",
            "qa_fs": "Your answers (saved automatically; tell the AI \"Answer my comments\", and it marks them on this page)",
            "qa_exp": "Your answers (when you finish, press \"Export\" and tell the AI \"Answer my comments\"; it marks them)",
            "qa_ro": "Your answers (this page is read only; to write answers, ask the AI to \"open it live\")",
            "ai_q": "AI question", "ai_root": "AI question (foundation)", "ai_t": "A question the AI added in advance where listeners may get stuck",
            "ai_root_t": "Foundation question: the underlying question that many stumbling points pass through (added and answered first by the AI)",
            "live": "● Live", "live_bad": "⚠ Live", "live_t": "Live: comments are saved automatically, and answers appear here",
            "live_note": "Live: comments are saved automatically (in the \"comments\" folder next to this page), and the AI's answers appear on this page.",
            "live_down": "⚠ Live is stopped. Your comments stay in this browser. Send \"Answer my comments\" in the chat.",
            "live_idle": "The AI is not watching for comments right now. Send \"Answer my comments\" in the chat, and the AI will find your comments and answer them here (no need to paste them).",
            "copy": "Copy that line", "copied": "Copied. Paste it in the chat and send", "resume": "Answer my comments",
            "live_unsaved": "⚠ Comments are not saved yet. Trying again.",
            "live_unread": "⚠ {f} in the comments folder cannot be read (broken or still syncing). The last readable answers are shown, and your comments stay in this browser. Tell the AI in the chat.",
            "live_newer": "The page was rebuilt.", "reload": "Load the new version", "reload_t": "Switch to the rebuilt page (comments and answers stay)",
            "live_stop": "Live stopped. Your comments stay in this browser.", "live_back": "Live is connected again.",
            "live_other": "⚠ A live session of another work folder (another page with the same title) is running at this address. Your comments on this page are not sent there and stay in this browser. Ask the AI in the chat to restart the live session for this page.",
            "live_other_t": "A live session of another work folder is running at this address. Your comments stay in this browser.",
            "live_hold": "An answer from the AI has arrived. It appears when you finish typing.", "live_got": "New answer from the AI: ", "more": " and more",
            "working": "Answering", "working_t": "The AI has read this comment and is writing an answer", "writing": "The AI is writing an answer",
            "queued": "Queued", "queued_t": "Received. The AI is answering another comment first",
            "ref_t": "Go to this comment", "ref_none": "{n} is not in the list now", "answered": "Answered",
            "fs_dn": "Smaller text in the list", "fs_up": "Larger text in the list", "grip_t": "Drag to change the list width (double-click to reset)",
            "reply": "Follow-up", "add": "+ Add a comment",
            "add_t": "Ask a follow-up on this comment or its answer (in comment mode, select text in an answer or drag a box on its figure)",
            "of_ans": "on part of the answer to {k}", "of_fig": "on part of the figure in the answer to {k}", "of_cm": "on part of comment {k}",
            "added": "Added as {k} (at the bottom of this thread)", "del_r": "Delete this follow-up?",
            "del_with": "Delete this comment and its follow-ups?", "oq": "\"", "cq": "\"",
            "jsfig": "Interactive figure", "js_wait": "Not checked yet (it may change)", "js_none": "(The figure cannot be drawn yet)",
            "js_play": "Play / pause", "js_fail": "Cannot draw the interactive figure", "js_sep": ", ", "knobs": "Sliders at the time: ",
            "ro": "Read only", "ro_t": "This page is read only (comments and answers are shown). To write comments, ask the AI to \"open it live\"",
            "ro_write": "This page is read only. To write comments, ask the AI to \"open it live\".", "none_yet": "No comments yet. ",
            "ro_left": "{n} earlier comments are only in this browser (written on an older version of the page). So they are not lost, export them for the AI, or copy them as text and paste them into the chat.",
            "ro_export": "Export", "ro_copy": "Copy as text", "ro_live": "Open live",
            "ro_exported": "Exported \"{f}\" (Downloads folder). Send \"Answer my comments\" in the chat, and the AI picks them up.",
            "ro_copy_fail": "Could not copy",
            "fs_dot": "● Saved to Downloads", "fs_dot_wait": "Downloads save (pending)", "fs_dot_exp": "Export to hand over",
            "fs_dot_t": "Your comments are saved automatically as {f} in {d} inside Downloads. The AI reads it, merges it into the \"comments\" folder next to this page, and puts its answers in the same folder",
            "fs_exp_t": "This browser cannot save to a folder. When you finish, press \"Export\" ({f} in the Downloads folder) and tell the AI \"Answer my comments\"",
            "fs_ask": "Your comments are only in this browser for now. On the next save, you will be asked for the place to save ({d} inside Downloads).",
            "fs_fail": "Could not save to {d} ({e}). Your comments stay in this browser. It will try again on the next save.",
            "fs_msg": "Comments are saved automatically in this browser and in {d} inside Downloads. When you finish, tell the AI \"Answer my comments\".",
            "fs_msg_exp": "Comments are saved in this browser. When you finish, press \"Export\" and tell the AI \"Answer my comments\".",
            "draft_kept": "Your unfinished comment was kept (select the same place again to get it back)", "draft_back": "Your unfinished comment is back",
            "fs_lapsed": "The permission for the save folder ({d}) has ended. Comments are saved only in this browser, and the AI's answers will not appear until you reopen the page.",
            "fg_head": "Choose where to save comments",
            "fg_wrong": "The chosen folder is not \"{d}\". The Downloads folder itself cannot be chosen either. Please choose again.",
            "fg_again": "Please allow saving to \"{d}\" again (the permission may end when the page is reopened).",
            "fg_steps": "Press \"OK\" to open your Downloads folder in a window."
                        "|Select \"{d}\" and press \"Select Folder\"."
                        "|If the browser asks, press \"Save changes\" (or \"Allow edit\").",
            "fg_note": "If you can't find it, create a folder with that name using \"New folder\" in the window and select it. This page writes only one file in that folder.",
            "fg_pick": "OK", "fg_allow": "Allow", "fg_cancel": "Cancel",
            "pk_label": "Comment and answer", "pk_list": "Open in list", "pk_list_t": "Open this comment in the list (edit or add comments there)",
            "pk_close": "Close (Esc)", "pk_none": "Not answered yet", "pk_move": "Drag here to move"}


def build_html(deck_title, items, imgs, qs=None, save=None, cid="", lang=None, answers=None, page_id="", store="", mode="", dl=""):
    """answers：答えの欄に入れる JSON（answers_add.page_block）。None なら空（answers_add.py があとで書き換える）。
    page_id：ページの印（livelib.page_id。回の作業フォルダの live_id の乱数。ライブのサーバーが、自分のページかを照らす）"""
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
    fill = {"HTML_LANG": language.lang_code(lang).split('-')[0], "TITLE": html.escape(deck_title), "TITLE_WORD": "原稿" if ja else "Script",
            "CSS": page_part("style.css"), "SAVE_NAME": html.escape(save_name), "COURSE_ID": html.escape(cid), "PAGE_ID": html.escape(page_id),
            "STORE": html.escape(store), "MODE": html.escape(mode), "DL": html.escape(dl),
            "SUB": f"原稿（発表者ノート）・全{n}枚" if ja else f"Script (speaker notes), {n} slides", "NAV": nav, "SAVE_TITLE": save_title,
            "SECTIONS": "".join(secs), "ANSWERS": answers or EMPTY_ANSWERS,
            "WORDS": json.dumps(WORDS_JA if ja else WORDS_EN, ensure_ascii=False), "JS": page_part("page.js")}
    page = page_part("page.html")[:-1]   # 骨組みの最後の改行はページに入れない
    # 1回で埋める（埋めた中身の %%…%% は読み直さない）
    return localize(re.sub(r"%%([A-Z_]+)%%", lambda m: fill[m.group(1)], page), lang)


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


def page_store(pptx, out) -> Path:
    """原稿のページ out のコメントの置き場（livelib.store_dir：ページと同じフォルダの コメント/<名前>/）を用意して返す。
    デッキの回の作業フォルダの前の置き場（質問回答/）にコメントと答えがあれば、先に写す（livelib.move_store。食い違えば ✘ で止める）"""
    import livelib
    store = livelib.store_dir(out)
    rnd = None
    try:
        import check_done
        rnd = check_done.find_work(Path(pptx).resolve())
    except Exception:   # noqa: BLE001
        pass
    if rnd is not None and rnd.name != livelib.QA_DIR:     # 回答デッキ（作業フォルダが 質問回答）のページは、前の置き場を持たない
        try:
            msg = livelib.move_store(rnd / livelib.QA_DIR, rnd, store)
        except livelib.Conflict as e:
            sys.exit(f"✘ {e}")
        if msg:
            print(msg)
    store.mkdir(parents=True, exist_ok=True)
    return store


def carried_answers(pptx, out, items=None, deck=""):
    """(件数, 答えの欄の JSON)：前のページに入っていた答えと、置き場（コメント/<名前>/）の answers.json（あればこちらが先）、
    置き場のコメント（ライブで書いた分。無ければ前のページに入っていた分）。件数は答えとコメントを足した数（0 なら空の欄）。
    作り直しても答えが消えない（ブラウザのコメントは、ページの題が同じなのでそのまま残る）。"""
    import answers_add
    import livelib
    prev = answers_add.read_page_answers(out)
    w = page_store(pptx, out)
    if items is not None:   # 根の担当が書いた AI の問い（レビューの「## AI の問い」）を、まだ入っていなければ置き場に足す
        import precomments
        for m in precomments.for_page(pptx, out, w, [format_notes(t[3]) for t in items], deck):
            print(m)
    qa, stored, cs = w, {}, None
    try:
        stored = answers_add.load_answers(w)
        cs = answers_add.store_comments(w)
    except livelib.Unreadable as e:     # 置き場には触らない。前のページの答え・コメントだけを入れたと言う（check_done.py が ✘ にする）
        print(f"！置き場のファイルが読めない：{e}。前のページに入っていた答えとコメントだけを入れた。"
              f"直したら answers_add.py {w.as_posix()} で入れ直す")
    merged = {**prev, **stored}
    if cs is None:      # 置き場にコメントが無い：前のページに入っていたコメントを引き継ぐ（ファイルで開いても全部見える）
        cs = answers_add.read_page_comments(out)
    return len(merged) + len(cs), answers_add.page_block(qa, merged, cs)


def page_mark(pptx, out):
    """ページの印（body の data-page-id）：ページの置き場の live_id（livelib.page_id。前の置き場の回の作業フォルダに印があれば、それを写して使う）"""
    import livelib
    return livelib.page_id(page_store(pptx, out)) or ""


def livelib_store(out) -> str:
    import livelib
    return livelib.store_dir(out).as_posix()


def main():
    import livelib
    import tempfile
    import pymupdf as fitz
    fitz.TOOLS.mupdf_display_errors(False)   # LibreOffice の PDF の構造ツリーの警告（無害）を出さない
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("-o", "--out", help="出力HTML（省略時は <資料名>_原稿.html）")
    ap.add_argument("--mode", choices=["live", "file"],
                    help="ページの形：live＝ライブで書き、ファイルで開くと読むだけ（既定）。file＝ファイルで開いても書ける"
                         "（ライブが立たないとき。ふつうは live_server.py --no-live が切り替える）。省略時は前のページの形のまま")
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
    answers = carried_answers(pptx, out, items, deck_title)
    pid = page_mark(pptx, out)
    mode = {"live": "", "file": livelib.FILE_MODE}[a.mode] if a.mode else livelib.page_mode(out)
    store = livelib.store_dir(out).relative_to(out.parent).as_posix()    # 置き場の場所（ページからの相対。ファイルで書ける形が示す）
    out.write_text(build_html(deck_title, items, imgs, slide_questions(prs), save, cid, lang=lang,
                              answers=answers[1] if answers[0] else None, page_id=pid, store=store, mode=mode,
                              dl=livelib.make_dl_base(out.name, pid)), encoding="utf-8")
    if answers[0]:
        print(f"コメントと答え {answers[0]} 件を入れた（前のページと 置き場 {livelib_store(out)} から）")
    if save:
        print(f"コメントの保存先（README の指定）: {save[1]}" + (f"　講座ID: {cid}" if cid else ""))
    print(f"saved {out} ({len(items)} slides, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):   # パイプで走らせると日本語の Windows では cp932 になり、✔ や珍しい字で落ちる
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    main()
