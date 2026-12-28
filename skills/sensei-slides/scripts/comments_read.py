"""原稿HTMLで書き出したコメント（<資料名>_コメント.json）を、回答づくりの作業リストにする。

    python comments_read.py --find                                   # *_コメント*.json とライブのコメント（コメント/*/comments/live.json）の候補を新しい順に（移さない）
    python comments_read.py --collect <講座フォルダ>                 # その講座のコメントを、ダウンロードから保存先へまとめて移す
    （JSON を指定して読むと、ダウンロードフォルダにある同じ保存先のコメントを全部、その講座の README の保存先へ移してから読む）
    python comments_read.py "<資料名>_コメント.json" --out <置き場>/comments
    python comments_read.py <json> --deck "<資料名>_スライド.pptx" --out <dir>   # デッキの場所を指定
    python comments_read.py <json> --out <置き場>/comments --all              # 答え済みのコメントも全部出す
    python comments_read.py <置き場>/comments/live.json --out <置き場>/comments --no-move
                                                                     # ライブのコメント（live_wait.py がこの形で呼ぶ。ダウンロードのファイルは移さない）

- <置き場> はコメントの置き場（原稿のページと同じフォルダの コメント/<ページの名前>/。livelib.store_dir）
- --out を指定すると、読んだ書き出しを <out>/comments.json に写す（answers_add.py が読む）。
  <out> の1つ上に answers.json（答え済み）があれば、まだ答えていないコメント（新しい・答えたあとで直された）だけを出す。

- デッキ（pptx と PDF）は JSON に記録された原稿HTMLの場所から探す（<資料名>_原稿.html → <資料名>_スライド.pptx か <資料名>.pptx）
- スライドの範囲へのコメントは、ページの画像からその範囲を少し広めに切り抜き、囲んだ範囲に赤枠を描いて
  <out>/c<番号>_s<スライド>.png に保存する（Read で見て、どこを指しているか確かめる）
- 文章へのコメントは、選んだ部分を【】で示し、前後の文脈つきで出す
- 枚ごとに「この枚の原稿：」で、その枚の原稿（読み上げ）の全文も出す（答える前に原稿を読みに行かずに済む。--all では出さない）
- コメントへのコメント（追加のコメント。書き出しの replies）は、もとのコメントの下に「↳ 追加 #3-1【未回答】」と出す。
  答えの文・コメントの文を選んだものは選んだ文を、答えの図を囲んだものは、その答えの図（answers.json の fig）の切り抜き
  <out>/c<番号>-<追加の番号>_ans.png を出す。もとのコメントに答え済みなら、その前の答えも全文で出す（何が伝わらなかったかを見るため）
  動かせる図（答えの js）を囲んだものは、囲んだときのつまみの値（「そのときのつまみ」）を出し、そのときの絵（書き出しの snap）から切り抜く
"""
import argparse
import json
import re
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))


def html_path(data):
    h = data.get("html", "")
    if len(h) > 3 and h[0] == "/" and h[2] == ":":      # /C:/Users/... → C:/Users/...
        h = h[1:]
    return Path(h) if h else None


DL = Path.home() / "Downloads"


def save_dir_of(data, roots=None):
    """コメントの保存先：書き出したときの原稿のページ（JSON の html）の隣の README の「書き出しの保存先」。
    ページは保存先の絶対パスを持たない（人に渡すとユーザー名やフォルダの場所が見えるため）。
    ページの場所に無ければ（写しを開いた・移した）、作業フォルダの下から同じ名前のページを探す。見つからなければ空"""
    from livelib import save_setting
    h = html_path(data)
    cands = [h] if h and h.is_file() else []
    if not cands and h and h.name:
        for root in [Path.cwd()] if roots is None else roots:   # roots=() は探さない
            cands += [q for q in Path(root).rglob(h.name) if "_work" not in q.parts][:3]
    for q in cands:
        s = save_setting(q)
        if s:
            return s[1]
    return ""


def _move(q, dest):
    import re
    target = Path(dest) / re.sub(r" \(\d+\)(?=\.json$)", "", q.name)   # ブラウザが付ける「 (1)」を外す
    try:
        q.replace(target)
    except OSError:
        import shutil
        shutil.copy2(q, target)
        q.unlink()
    print(f"移しました（README の保存先へ）: {target}")
    return target


def move_course_files(data, p=None):
    """原稿HTMLの「書き出し」はダウンロードフォルダに保存されるので、README で決めた保存先（JSON の save_dir）へ移す。
    移すのは、読むと決めたコメントと**保存先が同じ**（書き出したページの隣の README が同じ保存先を指す）コメントだけ。
    別の講座のコメントには触らない（ファイル名で見分けないので、講座ごとの印は要らない）。戻り値は p の移動後の場所"""
    dest = dest_of(data)
    if not dest:
        return p
    todo = same_dest(dest)
    if p is not None and p.resolve().parent == DL.resolve() and p.resolve() not in [q.resolve() for q in todo]:
        todo.append(p)
    moved = {q.resolve(): _move(q, dest) for q in todo}
    return moved.get(p.resolve(), p) if p is not None else None


def dest_of(data, search=True):
    """書き出しの保存先（前の版の書き出しは save_dir を持つ。今はページの隣の README から決める）。無い・フォルダでなければ空。
    search=False は、ページが元の場所に無いとき作業フォルダの下を探さない（ダウンロードのファイルを1つずつ見るときに遅くならないように）"""
    dest = data.get("save_dir") or save_dir_of(data, None if search else ())
    return str(Path(dest).resolve()) if dest and Path(dest).is_dir() else ""


def same_dest(dest):
    """ダウンロードフォルダのコメントの書き出しのうち、保存先が dest のもの（古い順。新しいものが最後に上書き）"""
    out = []
    for q in sorted([*DL.glob("*_コメント*.json"), *DL.glob("*_comments*.json")], key=lambda q: q.stat().st_mtime):
        try:
            if dest_of(json.loads(q.read_text(encoding="utf-8")), search=False) == dest:
                out.append(q)
        except Exception:
            pass
    return out


def collect(folder):
    """ダウンロードフォルダの、保存先が folder（講座フォルダ）のコメントを全部そこへ移す（読まずに片づけるだけ）"""
    dest = str(Path(folder).resolve())
    todo = same_dest(dest) if Path(folder).is_dir() else []
    for q in todo:
        _move(q, dest)
    if not todo:
        print(f"ダウンロードフォルダに、保存先が {folder} のコメントはありません")


def find_recent(n=8):
    """ダウンロードフォルダと、いまのフォルダ以下（_work を除く）のコメントJSONを新しい順に表示する（移さない）"""
    import livelib
    dl = livelib.downloads_dir()
    files = set(dl.glob("*_コメント*.json")) | set(dl.glob("*_comments*.json"))   # 英語のデッキは _comments.json
    # ファイルで書ける形のページの保存（決まった名前。live_wait.py が置き場へ写す）
    files |= {p for d in (dl, dl / livelib.DL_SUB) if d.is_dir() for p in d.iterdir() if (m := livelib.DL_RE.match(p.name)) and m.group(2) == "comments"}
    files |= {p for pat in ("*_コメント*.json", "*_comments*.json") for p in Path.cwd().rglob(pat) if "_work" not in p.parts}
    # ライブのページが置き場に保存したコメント（コメント/<名前>/comments/live.json）
    files |= {p for top in livelib.STORE_TOP for p in Path.cwd().rglob(f"{top}/*/comments/{livelib.LIVE_NAME}") if "_work" not in p.parts}
    files = sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files[:n]:
        print(p)
    if not files:
        print(f"{dl} と {Path.cwd()} 以下に *_コメント*.json・コメント/*/comments/live.json がありません")


def deck_paths(data, deck_arg):
    if deck_arg:
        pptx = Path(deck_arg)
    else:
        hp = html_path(data) or Path("不明_原稿.html")
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import language
        pptx = language.sibling(hp, "script", "slides")   # X_原稿.html → X_スライド.pptx、X_script.html → X_slides.pptx
        if not pptx.exists():      # 名前の終わりを付けないデッキ：X_原稿.html → X.pptx
            plain = hp.with_name(language.strip_suffix(hp.stem, "script") + ".pptx")
            pptx = plain if plain.exists() else pptx
    return pptx, pptx.with_suffix(".pdf")


TEXTS_NAME = "deck_texts.json"   # 置き場の直下：各枚の文の控え（deck_texts）


def deck_texts(pptx: Path, work: Path | None = None) -> list:
    """各枚の（タイトル, ●見出し, 青帯の結論, 原稿）。notes_html.slide_texts と同じもの。
    置き場（work）があれば、控え（work/deck_texts.json）に、デッキの場所・大きさ・時刻（と取り出す notes_html.py の時刻）と一緒に残し、
    どれも変わっていなければ控えから読む（ライブで1件ごとにデッキを開き直さない。開くのに1秒近くかかる）"""
    st, code = pptx.stat(), (Path(__file__).resolve().parent / "notes_html.py").stat()
    key = [str(pptx.resolve()), st.st_size, st.st_mtime_ns, code.st_mtime_ns]
    cp = Path(work) / TEXTS_NAME if work is not None else None
    if cp is not None and cp.exists():
        try:
            d = json.loads(cp.read_text(encoding="utf-8"))
            if d.get("deck") == key:
                return [tuple(t) for t in d["slides"]]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    from pptx import Presentation
    from notes_html import slide_texts
    texts = slide_texts(Presentation(str(pptx)))
    if cp is not None:
        try:
            import livelib
            livelib.write_atomic(cp, json.dumps({"deck": key, "slides": texts}, ensure_ascii=False))
        except OSError:
            pass
    return texts


def crop(pdf, slide, rect, out, width=1600, margin=0.12):
    import pymupdf as fitz  # PyMuPDF（古い呼び名 fitz は将来なくなる）。PDF を使う所でだけ読む（無くても他は動く）
    from PIL import Image   # 切り抜く所でだけ読む（ライブで1件ごとに読みこむと遅い）
    doc = fitz.open(pdf)
    page = doc[slide - 1]
    z = width / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(z, z))
    doc.close()
    return crop_image(Image.frombytes("RGB", (pix.width, pix.height), pix.samples), rect, out, margin)


def crop_png(png, rect, out, margin=0.12):
    """答えの図（PNG）の、囲んだ範囲のまわりを切り抜く（追加のコメントで、答えの図を囲んだとき）"""
    from PIL import Image
    with Image.open(png) as im:
        return crop_image(im.convert("RGB"), rect, out, margin)


def crop_page(html, slide, rect, out, margin=0.12):
    """原稿のページに入っているスライドの画像から切り抜く（PDF が無いとき）"""
    import base64
    import io
    from PIL import Image
    try:
        shots = re.findall(r'<div class="shot"><img src="data:image/\w+;base64,([^"]+)"', Path(html).read_text(encoding="utf-8"))
        im = Image.open(io.BytesIO(base64.b64decode(shots[slide - 1]))).convert("RGB")
    except (OSError, ValueError, IndexError, TypeError):
        return None
    return crop_image(im, rect, out, margin)


def crop_snap(data_url, rect, out, margin=0.12):
    """動かせる図を囲んだとき、ページが書き出しに入れた、そのときの絵（data URL）から切り抜く"""
    import base64
    import io
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")
    except Exception:
        return None
    return crop_image(im, rect, out, margin)


def crop_image(im, rect, out, margin=0.12):
    """囲んだ範囲に赤枠を描き、まわりを少し広めに切り抜いて保存する"""
    from PIL import ImageDraw
    W, H = im.size
    x, y, w, h = rect
    box = [x * W, y * H, (x + w) * W, (y + h) * H]
    ImageDraw.Draw(im).rectangle(box, outline=(220, 30, 30), width=5)
    mx, my = margin * W, margin * H
    c = im.crop((max(0, box[0] - mx), max(0, box[1] - my), min(W, box[2] + mx), min(H, box[3] + my)))
    out.parent.mkdir(parents=True, exist_ok=True)
    c.save(out)
    return out


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # Windows のコンソール既定（cp932）でも日本語が化けないように
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("json", nargs="?")
    ap.add_argument("--find", action="store_true", help="ダウンロードフォルダの新しいコメントJSONを表示")
    ap.add_argument("--collect", metavar="FOLDER", help="講座フォルダ（README で保存先にしたフォルダ）のコメントを、ダウンロードからまとめて移す")
    ap.add_argument("--deck", help="スライドの pptx（省略時は JSON の原稿HTMLの場所から探す）")
    ap.add_argument("--out", help="範囲コメントの切り抜きの出力先（省略時は JSON の隣の <名前>_切り抜き）。指定すると書き出しを <out>/comments.json に写す")
    ap.add_argument("--all", action="store_true", help="答え済みのコメントも出す")
    ap.add_argument("--no-move", action="store_true", help="ダウンロードのコメントを保存先へ移さない（ライブの待ち受けが使う）")
    a = ap.parse_args(argv)
    if a.collect:
        collect(a.collect)
        return
    if a.find or not a.json:
        find_recent()
        return
    jp = Path(a.json)
    import livelib
    if jp.name == livelib.LIVE_NAME and jp.parent.name == "comments":    # 正本（置き場の live.json）を読む：窓口のコメントを先に重ねる
        import answers_add
        import live_wait
        work = jp.parent.parent
        html, port = answers_add.html_of(work), livelib.server_info(work).get("port")
        if html is not None and not (port and live_wait.alive(port, work)):     # サーバーが動いていれば、サーバーが重ねる
            try:
                for m in answers_add.sync_window(work, html):
                    print(m)
            except livelib.Unreadable:
                pass
    data = json.loads(jp.read_text(encoding="utf-8"))
    if not a.no_move:
        jp = move_course_files(data, jp)
    cm = data.get("comments", [])
    pptx, pdf = deck_paths(data, a.deck)
    out = Path(a.out) if a.out else jp.with_name(jp.stem + "_切り抜き")
    done_n, answers, work, later = 0, {}, None, 0
    if a.out:   # コメントの置き場（コメント/<名前>/comments）：書き出しを写し、答え済みを省く
        import answers_add
        import livelib
        if out.name == "comments":   # 前の置き場・回の作業フォルダの comments を渡されても、置き場に読み替える
            out = livelib.qa_work(out.parent) / "comments"
        out.mkdir(parents=True, exist_ok=True)
        (out / "comments.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        work = out.parent
        try:
            answers = answers_add.load_answers(work)
        except livelib.Unreadable as e:   # 空とみなすと、答え済みも「まだ」に見える
            sys.exit(f"✘ 答え（{answers_add.STORE}）が読めない：{e}\n"
                     "  同期の途中なら終わってから、壊れていれば前の版（同期の履歴・衝突でできた写し）に戻してから、もう一度")
        if not a.all:
            left = answers_add.unanswered(cm, answers)
            done_n, cm = len(cm) - len(left), left
            # 順番：読む人のコメントがあれば全部（先に）、なければ AI の問いを1件（根の問いが先。answers_add.pick）
            got = answers_add.pick(answers_add.todo_entries(cm, answers))
            keep = {id(c) for _, c, _ in got}
            later = sum(1 for _, c, r in answers_add.todo_entries(cm, answers) if r is None and answers_add.is_ai(c) and id(c) not in keep)
            cm = [c for c in cm if id(c) in keep]
    elif a.all and jp.parent.name == "comments":   # 置き場の comments/live.json を --all で（新しい担当の読み直し）：答え済みに答えの1行目を付ける
        import answers_add
        import livelib
        if (jp.parent.parent / answers_add.STORE).exists():
            work = jp.parent.parent
            try:
                answers = answers_add.load_answers(work)
            except livelib.Unreadable as e:
                sys.exit(f"✘ 答え（{answers_add.STORE}）が読めない：{e}")

    def own_todo(c):   # もとのコメントそのものに、まだ答えていない（追加のコメントだけが残っているときは、切り抜きを作らない）
        return not done(c, answers)

    info = {}
    if pptx.exists():
        info = {i + 1: t for i, t in enumerate(deck_texts(pptx, work))}
    else:
        print(f"注意: デッキが見つかりません: {pptx}（--deck で指定）")

    print(f"# コメント：{data.get('deck', jp.stem)}（{len(cm)}件、書き出し {data.get('exported', '')[:16]}）")
    print(f"デッキ: {pptx}")
    if done_n:
        import answers_add
        print(f"答え済みの {done_n} 件は省いた（全部見るなら --all）。出すのは、まだ答えていない {len(cm)} 件"
              f"（{'・'.join(answers_add.todo_labels(cm, answers))}）")
    if later:
        print(f"AI の問いはあと {later} 件（1件ずつ出す。答えを入れて、もう一度走らせると次が出る。読む人のコメントが来れば、そちらが先）")
    if a.out and not cm:
        print("まだ答えていないコメントはありません")
    rootn = {c.get("rid"): f"#{c.get('n')}" for c in data.get("comments", []) if isinstance(c, dict) and c.get("root")}
    last = None
    for c in sorted(cm, key=lambda c: (c["slide"], c["n"])):
        s = c["slide"]
        if s != last:
            title, heading, band, notes = info.get(s, ("", "", "", ""))
            print(f"\n## スライド {s}　●{heading or title}" + (f"　［青帯］{band}" if band else ""))
            if notes and not a.all:   # まだ答えていない枚の原稿（読み上げ）の全文：担当が答える前に原稿を読みに行く呼び出しを省く
                print("この枚の原稿：" + notes.replace("\n", " / "))
            last = s
        by = ("【AI の事前のコメント・根の問い】" if c.get("root") else "【AI の事前のコメント】") if answers_add_is_ai(c) else ""
        if c["kind"] == "answer":
            print(f"- #{c['n']} 【{c['q']} への答え】問題：{c.get('quote', '')}")
        elif c["kind"] == "text":
            pre, suf = c.get("prefix", "")[-25:], c.get("suffix", "")[:25]
            print(f"- #{c['n']}{by} 原稿：…{pre}【{c['quote']}】{suf}…".replace("\n", " / "))
        else:
            x, y, w, h = c["rect"]
            where = f"左{x:.0%}・上{y:.0%}・幅{w:.0%}・高さ{h:.0%}"
            if not (a.all or own_todo(c)):
                print(f"- #{c['n']} スライドの範囲（{where}）")
            else:
                dst = out / f"c{c['n']}_s{s}.png"
                png = crop(pdf, s, c["rect"], dst) if pdf.exists() else crop_page(html_path(data), s, c["rect"], dst)
                print(f"- #{c['n']} スライドの範囲（{where}）" + (f"→ 切り抜き {png}" if png else "※スライドの画像が無いので切り抜きなし"))
        print(("  答え：" if c["kind"] == "answer" else "  コメント：") + c["comment"].replace("\n", "\n  　　　　　"))
        if by and not done(c, answers):   # AI の問い：答えの材料（根の言葉で答える。answer-deck.md「AI の問いに答える」）
            if c.get("root"):
                print(f"  根のメモ：{c.get('rid', '')} {c.get('name', '')}｜芯：「{c.get('core', '')}」"
                      "（この根の言葉で、根を置いた枚より深く答える。最後の行に ※出典）")
            elif c.get("source"):   # 資料の問い：筋に乗らなかった資料の持ち物（story.md 4節）
                print(f"  資料のメモ：「{c['source']}」（資料のその所を読み、資料の言葉で答える。最後の行に ※出典：資料の場所）")
            else:
                print(f"  穴のメモ：「{c.get('hole', '')}」｜補う前提：{c.get('gap', '')}"
                      + (f"｜根：{c['rid']}（根の芯の言葉で答え、根の問い {rootn.get(c['rid'], '')} の答えの要点をこの答えの中で言い直す）" if c.get("rid") else "｜根：なし"))
        reps = [r for r in c.get("replies") or [] if isinstance(r, dict)]
        if c.get("id") in answers:
            print("  ※答えたあとでコメントを直した（answers_add.py --replace で答え直す）"
                  if answers[c["id"]].get("comment") != c["comment"] else
                  ("  ※答え済み　答えの1行目：" + first_line(answers[c["id"]]) if a.all else "  ※答え済み"))
            if reps and (a.all or any(not done(r, answers) for r in reps)):   # 追加のコメントに答えるときは、前の答えを全文で
                print("  前の答え：" + answer_text(answers[c["id"]]))
        for r in reps:
            print_reply(c, r, answers, work, out, a.all)


def answers_add_is_ai(c):
    import answers_add
    return answers_add.is_ai(c)


def answer_text(a, head=0):
    """答えの文を1行に（図があれば図の名前も）。head を渡すと、その字数で切る"""
    t = " / ".join(x.strip() for x in (a.get("text") or "").splitlines() if x.strip())
    if head and len(t) > head:
        t = t[:head] + "…"
    return t + (f"（動かせる図 {a['js']}）" if a.get("js") else f"（図 {a['fig']}）" if a.get("fig") else "")


def first_line(a):
    """答えの1行目（問いへの答え。--all で、全文を読まずに前の答えを踏まえる）"""
    t = next((x.strip() for x in (a.get("text") or "").splitlines() if x.strip()), "")
    return (t[:120] + "…" if len(t) > 120 else t) + (" ＋図" if a.get("fig") or a.get("js") else "")


def done(x, answers):
    """答え済みか（答えがあり、答えたあとで文を直していない）"""
    a = answers.get(x.get("id"))
    return a is not None and a.get("comment") == x.get("comment")

ON_WORD = {"ans": " の答え", "fig": " の答えの図", "cm": " のコメント"}


def print_reply(c, r, answers, work, out, all_=False):
    """コメントへのコメント（追加のコメント）を1件出す。答え済みのものは、やりとりの流れが分かるよう頭だけ"""
    key = f"#{c['n']}-{r.get('n')}"
    a = answers.get(r.get("id"))
    st = "未回答" if a is None else "答えたあとで直された" if a.get("comment") != r.get("comment") else "答え済み"
    print(f"  ↳ 追加 {key}　id={r.get('id')}　【{st}】")
    of = (r.get("of") or "") + ON_WORD.get(r.get("on"), "")
    if r.get("quote"):
        print(f"     選んだ文（{of or '#' + str(c['n'])}の一部）：「{r['quote']}」".replace("\n", " / "))
    if r.get("rect"):
        x, y, w, h = r["rect"]
        where = f"左{x:.0%}・上{y:.0%}・幅{w:.0%}・高さ{h:.0%}"
        tgt = next((v for v in answers.values() if r.get("of") and
                    f"#{v.get('n')}" + (f"-{v['rn']}" if v.get("rn") else "") == r["of"]), None)
        fig = (Path(work) / tgt["fig"]) if (work is not None and tgt and tgt.get("fig")) else None
        dst = Path(out) / f"c{c['n']}-{r.get('n')}_ans.png"
        png = None
        if all_ or st != "答え済み":   # 動かせる図は、囲んだときの絵から（つまみの値で絵が変わるので、止まった図からは切らない）
            png = crop_snap(r["snap"], r["rect"], dst) if r.get("snap") else crop_png(fig, r["rect"], dst) if fig is not None and fig.exists() else None
        if png is not None:
            print(f"     選んだ範囲（{of}の一部：{where}）→ 切り抜き {png}")
        else:
            print(f"     選んだ範囲（{of}の一部：{where}）" + ("" if st == "答え済み" else "※答えの図が見つからないので切り抜きなし"))
        if r.get("knobs"):
            print(f"     そのときのつまみ（動かせる図）：{r['knobs']}")
    print("     コメント：" + (r.get("comment") or "").replace("\n", "\n     　　　　　"))
    if a is not None:
        print("     前の答え：" + answer_text(a, 0 if (all_ or st != "答え済み") else 60))


if __name__ == "__main__":
    main()
