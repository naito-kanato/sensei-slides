"""原稿の TODO：notes.md・figs.py の TODO の一覧、原稿を入れる（--fill-notes）、図を指す文、用語を README に。"""
from __future__ import annotations

import re
from pathlib import Path

from .table import col, plan
from .write import blocks

NOTE_SEC = re.compile(r"^## (\d+)\s*\n(.*?)(?=^## \d+|\Z)", re.S | re.M)
TODO_LINE = re.compile(r"^TODO[ \t]*$", re.M)


def notes_todo(work: Path) -> list:
    """notes.md の TODO の枚：「[N] 目安…」（枚の頭のコメントを1行に縮めて）。"""
    f = work / "notes.md"
    if not f.exists():
        return []
    out, seen = [], []
    for m in NOTE_SEC.finditer(f.read_text(encoding="utf-8")):
        if TODO_LINE.search(m.group(2)):
            c = re.search(r"<!--(.*?)-->", m.group(2), re.S)
            parts = [x.strip() for x in re.sub(r"\s+", " ", c.group(1) if c else "").split("／") if x.strip()]
            keep = []
            for x in parts:   # どの枚にも同じ言い方（目安・「1文目で…」）は最初の1回だけ出す
                x2 = x.replace("（1文目でこの語のつながりを言う）", "")
                if x2.startswith("目安"):
                    if x2 in seen:
                        continue
                    seen.append(x2)
                keep.append(x2)
            out.append(f"[{m.group(1)}] " + " ／ ".join(keep)[:220])
    if out:
        out.append("（前の枚から：1文目でこの語のつながりを言う。目安が書かれていない枚は、上の枚と同じ目安）")
    return out


def figs_todo(work: Path) -> list:
    """figs.py の TODO の図：「f_s02（14行目）：図の案…」。"""
    f = work / "figs.py"
    if not f.exists():
        return []
    t = f.read_text(encoding="utf-8").splitlines()
    out = []
    for i, l in enumerate(t):
        m = re.match(r"def (f_\w+)\(", l)
        if m and i + 1 < len(t) and "TODO" in t[i + 1]:
            out.append(f"{m.group(1)}（{i + 1}行目）：" + t[i + 1].strip().strip('"').replace("TODO ", "", 1)[:520])
    return out


NOTE_TAG = re.compile(r"\s*〔事実\s*\d+[^〕]*〕")       # 設計メモの事実の印（原稿には要らない）
MEMO_LINE = re.compile(r"^\s*※\s*[（(]メモ[)）].*$\n?", re.M)   # 作り手のメモの行（読み上げない）
SRC_TAG = re.compile(r"\s*〔[^〔〕\n]{1,60}〕")   # 発表の原稿の出どころ〔p.12〕〔Fig. 2〕〔II〕（設計の担当が script.md の事実に添える。読み上げない）


def spoken(text: str, src_tags: bool = False) -> str:
    """script.md の1枚の原稿から、読み上げない物を外す：〔事実N〕の印と「※（メモ）」の行。src_tags（発表）なら、読み上げる行の出どころ〔…〕も
    （※ の行の出どころは残す）。比べの試しで、推論距離の担当が足した〔事実16〕などの印と作業のメモが原稿に残り、採点者2人が「読み上げられない」と減点した。"""
    t = NOTE_TAG.sub("", MEMO_LINE.sub("", text))
    if src_tags:
        t = "\n".join(l if l.strip().startswith("※") else SRC_TAG.sub("", l) for l in t.split("\n"))
    return t.strip()


# 原稿が図について言っていること（--prep が、図を描く枚ごとに出す）。原稿は設計の担当が図より先に書くので、原稿の「図の左は…、右は…」
# 「赤い棒」「2本の線」と、描いた図（1枚・青・1本）が食い違いやすい（比べ・見本で19本以上、検査を足しても再発）。描く瞬間に原稿の言葉を
# 目の前に置く。拾うのは図を指す手がかりのある文だけ：位置・パネル・色・印・数と、図・グラフ・画面などの語
_TN = r"[0-9０-９一二三四五六七八九十]+"
_TPART = r"(?:曲線|直線|折れ線|点線|破線|実線|線|棒|山|ピーク|谷|丸|矢印|箱|パネル|グラフ|折れ|段|列|帯|領域|カーブ|コマ|輪|図)"
TALK_CUES = (   # (手がかり, 重み, 語)。重みの合計の大きい文から1枚3文まで
    ("位置", 2, re.compile(
        r"(?<![左右])[左右](?:側|端|上|下|半分|寄り|奥|手前|列|段|の|に|が|は|から|へ|で|を|図)|左右に(?:並|分|置|描)"
        r"|(?:図|グラフ|画面|表|パネル|写真)の(?:上|下)(?![がげ回限昇降手])|(?<![以地天])(?:上|下)(?:半分|側|端|段)"
        r"|(?:一番|いちばん|最も)(?:上|下)"
        r"|(?<![以地天向])(?:上|下)(?:の|に示す|側の)(?:図|グラフ|写真|表|段|列|行|パネル|線|曲線|棒|箱|矢印|帯|領域|部分|半分|山|丸)"
        r"|(?:上|下)(?:へ|に)(?:行く|いく|向かう|進む|上がる)ほど|(?:上|下)から(?:順に|見|読|下|上|" + _TN + r")"
        r"|(?:上|下)に(?:描|並|置|示|載|重ね)"
        r"|\b(?:on|to) the (?:left|right)\b|\bat the (?:top|bottom|far left|far right)\b|\b(?:upper|lower|top|bottom) (?:left|right)\b"
        r"|\b(?:left|right|top|bottom|upper|lower)(?:-hand)? (?:panel|side|figure|graph|plot|curve|corner|half|column|row|part|image|inset|axis|box|diagram|trace)s?\b"
        r"|\bfrom (?:left to right|right to left|top to bottom|the left|the top)\b", re.I)),
    ("パネル", 2, re.compile(r"パネル|[（(]\s*[a-hA-H]\s*[)）]|差し込み|挿入図|インセット|[0-9０-９一二三四五六]+\s*コマ|コマ目|\binsets?\b|\bpanels?\b", re.I)),
    ("色", 2, re.compile(
        r"(?<![面空明紅潔余告純蒼卵])(?:赤|青|緑|黄|橙|紫|黒|白|灰|紺)(?=い|く|色|の|で|丸|線|枠|輪|点|矢|棒|塗|抜|、|。|と)"
        r"|オレンジ|ピンク|グレー|水色"
        r"|\b(?:red|blue|green|orange|purple|black|white|gr[ae]y|yellow|pink|cyan|magenta)\b(?! holes?| dwarfs?| giants?| noise| papers?)", re.I)),
    ("印", 2, re.compile(
        r"矢印|丸印|二重丸|星印|[×✕]印|バツ印|点線|破線|実線|太線|細線|(?:縦の|横の|斜めの)線|鎖線|囲み|囲ん|囲っ|吹き出し|網掛け|斜線|目盛|凡例|ラベル|い輪|輪で囲"
        r"|枠(?:で|線|に囲|の中に|の内側)|マーカー|塗っ|塗ら|塗り(?!替)"
        r"|\barrows?\b|\bcircled\b|\b(?:dashed|dotted)\b|\blegends?\b|\bmarkers?\b", re.I)),
    ("数", 2, re.compile(
        _TN + r"\s*(?:本|つ|個|枚(?!目)|段|列|色)の\s*" + _TPART
        + r"|(?:曲線|直線|線|棒|山|ピーク|谷|丸|矢印|箱|パネル|折れ|輪)が\s*" + _TN + r"\s*(?:本|つ|個|枚(?!目)|か所|箇所)"
        r"|\b(?:two|three|four|five|six|\d+) (?:lines|curves|peaks|bars|dots|panels|arrows|boxes|circles|traces|columns|rows|regions|kinks|dips)\b", re.I)),
    ("図", 1, re.compile(
        r"(?<![意地構企指合版系海電])図(?![るりれらろ書式々])|(?<!パラ)グラフ(?!ェン|ァイト|ィ)|画面|縦軸|横軸|曲線"
        r"|(?<![発代公地辞])表(?=の|は|で|を|が)|(?<!思い)描(?=い|か|き|く|け)"
        r"|(?:この|その|あの|どの)(?:線|曲線|直線|棒|山|ピーク|谷|丸|矢印|箱|帯|輪|段(?!階|落)|列|軸)"
        r"|\b(?:figures?(?! out)|graphs?|plots?|charts?|diagrams?|timelines?|x-axis|y-axis|horizontal axis|vertical axis|screen)\b|\bFig\.?\s?\d", re.I)),
)
TALK_OTHER = re.compile(r"(?:[0-9０-９]+\s*枚目|前の枚|次の枚)の\s*(?:[左右上下](?:側)?の?)?(?:図|グラフ|表)?の?")   # ほかの枚の図を指す所は数えない
TALK_LOOK = re.compile(r"^(?:では|まず|次に|ここで|さて)?、?(?:この|その|画面の|次の)?(?:図|グラフ|棒グラフ|年表|表|画面)(?:を|で)(?:見て|ご覧)\w*[。！]?$"
                       r"|^(?:now,? |first,? |next,? )?(?:let'?s |please )?(?:look|see) at (?:the|this) (?:figure|graph|plot|chart|diagram)\.?$", re.I)   # 中身の無い「図を見てください」
TALK_ABBR = re.compile(r"(?:\b(?:Fig|Figs|Eq|Eqs|al|e\.g|i\.e|vs|No|Ref|Refs|cf|approx|Dr|Mr|Ms|Prof|Sec)|\b[A-Z])\.$")
TALK_MAX, TALK_WIDTH, TALK_LINES = 3, 60, 40   # 1枚の文の数・1文の幅（全角に直して）・出力の行の上限（超えたら枚の番号だけ）


def talk_sentences(text: str) -> list:
    """1枚の原稿 → 読み上げる文のリスト。※ の行・〔…〕の印・<!-- --> は外し、「。」（英語は「. 」）で切る（かっこの中では切らない）。"""
    t = re.sub(r"<!--.*?-->", "", text or "", flags=re.S)
    t = SRC_TAG.sub("", re.sub(r"※[^\n]*", "", t))
    out = []
    for line in t.splitlines():
        buf, depth = "", 0
        for i, ch in enumerate(line):
            buf += ch
            if ch in "「『（(【":
                depth += 1
            elif ch in "」』）)】":
                depth = max(0, depth - 1)
            elif depth == 0 and (ch in "。！？" or (ch in ".!?" and (i + 1 == len(line) or line[i + 1] == " ") and not TALK_ABBR.search(buf))):
                out.append(buf.strip())
                buf = ""
        out.append(buf.strip())
    return [s for s in out if s]


def _clip(s: str, at: int, width: float) -> str:
    """文を width（全角に直した幅）までに切る。手がかりの語（at）の少し前から始め、切れ目は読点にそろえ、切った側に「…」。"""
    import language as LG
    s = s.rstrip("。")
    if LG.width(s) <= width:
        return s
    a = at
    w = 0.0
    while a > 0 and w + LG.width(s[a - 1]) <= 12:
        a -= 1
        w += LG.width(s[a])
    b, w = a, 0.0
    while b < len(s) and w + LG.width(s[b]) <= width:
        w += LG.width(s[b])
        b += 1
    while a > 0 and w + LG.width(s[a - 1]) <= width:
        a -= 1
        w += LG.width(s[a])
    k = s.find("、", a, at) if a > 0 else -1   # 頭は読点のあとから（語の途中から始めない）
    if k >= 0 and LG.width(s[a:k + 1]) <= 20:
        a = k + 1
    k = s.rfind("、", at, b) if b < len(s) else -1   # 終わりも読点まで（手がかりの語は残す）
    if k > at and LG.width(s[a:k]) >= width * 0.6:
        b = k
    return ("…" if a > 0 else "") + s[a:b].strip() + ("…" if b < len(s) else "")


def figure_sentences(text: str, limit: int = TALK_MAX, width: float = TALK_WIDTH) -> list:
    """1枚の原稿のうち、図を指す文（位置・パネル・色・印・数・図の語）を limit 文まで、出てきた順に（長い文は width で切る）。
    手がかりの種類の重みの合計が大きい文を先に選ぶ（「図を見てください」だけの文は出さない）。"""
    cands = []
    for k, s in enumerate(talk_sentences(text)):
        seen = TALK_OTHER.sub(lambda m: "＿" * len(m.group(0)), s)
        hits = {}
        for name, weight, rx in TALK_CUES:
            m = rx.search(seen)
            if m:
                hits[name] = (weight, m.start())
        if not hits or (set(hits) == {"図"} and TALK_LOOK.match(s.strip())):
            continue
        at = min((p for w, p in hits.values() if w > 1), default=min(p for _, p in hits.values()))   # 切るときは強い手がかりを残す
        cands.append((sum(w for w, _ in hits.values()), k, s, at))
    top = sorted(cands, key=lambda c: (-c[0], c[1]))[:limit]
    return [_clip(s, at, width) for _, _, s, at in sorted(top, key=lambda c: c[1])]


PART_LINE = re.compile(r"^\s*#\s*TODO .*で組む）|#\s*図の案から scaffold\.py が組んだ", re.M)   # build.py の PowerPoint の部品（流れ図・表・比べ）の行


def drawn_slides(work: Path) -> list:
    """図を描く・組む枚：figs.py に TODO の関数がある枚（f_s02 → 2）と、図の案が資料の図の本文の枚と、build.py に PowerPoint の部品の行がある枚
    （TODO の部品は制作の担当が組み、scaffold が組んだ部品も言い方を確かめる。比べで、原稿が画面に無い帯・表を指した枚は部品の枚だった）。"""
    out = set()
    b = work / "build.py"
    if b.exists():
        bt = b.read_text(encoding="utf-8")
        out |= {k for k, (x0, x1) in blocks(bt).items() if PART_LINE.search(bt[x0:x1])}
    f = work / "figs.py"
    if f.exists():
        t = f.read_text(encoding="utf-8").splitlines()
        for i, l in enumerate(t):
            m = re.match(r"def f_s(\d+)\w*\(", l)
            if m and i + 1 < len(t) and "TODO" in t[i + 1]:
                out.add(int(m.group(1)))
    try:
        import figplan
        rows = plan(work)[2]
    except (SystemExit, Exception):   # 表の読めない回は figs.py の TODO だけ
        rows = []
    for r in rows:
        if (col(r, "役割") or "本文") == "本文" and figplan.parse_fig(col(r, "図で見せるもの", "図"))[1] == "資料の図":
            out.add(r["#"])
    return sorted(out)


def figure_talk(work: Path) -> list:
    """--prep の「原稿は図についてこう言う」の行：図を描く枚ごとに「[N] 『…』『…』」。図を指す文が無い枚は出さない。
    全部で TALK_LINES 行を超えるなら、枚の番号だけ。script.md が無い・拾う文が無ければ空。"""
    sp = work / "script.md"
    if not sp.exists():
        return []
    secs = {int(m.group(1)): m.group(2) for m in NOTE_SEC.finditer(sp.read_text(encoding="utf-8"))}
    rows = [(n, figure_sentences(secs[n])) for n in drawn_slides(work) if n in secs]
    rows = [(n, ss) for n, ss in rows if ss]
    if not rows:
        return []
    tail = "→ 描いた図と合わない文は、notes.md のその枚の文の指す所を図に合わせて直す（文の中身は残す。図の案を変えたら plan_changes.md にも）"
    if len(rows) + 2 > TALK_LINES:
        return ["図を指す文がある枚：" + "・".join(str(n) for n, _ in rows) + "（多いので番号だけ。その枚の原稿は `grep -n` で）", tail]
    return [f"[{n}] " + "".join(f"『{s}』" for s in ss) for n, ss in rows] + [tail]


SRC_LINE = re.compile(r"^\s*※ (?:出典：|Source: )", re.M)            # スクリプトが入れた出典の行（note_sources。日本語・英語）
KEY_REF = re.compile(r"pp?\.\s?\d+(?:[–-]\d+)?|式\s?\(\d+(?:\.\d+)*\)|[Ee]q\.?\s?\(?\d+(?:\.\d+)*\)?|図\s?\d+(?:[.\-]\d+)*|Fig\.?\s?\d+|arXiv:\S+|10\.\d{4,}/\S+|[A-Z][a-z]{3,}|\d{4}")


def same_source(writer: str, script_lines: list) -> bool:
    """書き手の出典の行の決め手の語（頁・式・図・arXiv・DOI・人名・年）が、どれもスクリプトの出典の行に入っているか。
    表に無い出典だけを書いた行（決め手が無い・ほかの語がある）は残す（course.md：表に無い出典だけ ※（出典） で足す）。"""
    keys = set(KEY_REF.findall(writer))
    have = " ".join(script_lines)
    return bool(keys) and all(k in have for k in keys)
WRITER_SRC = re.compile(r"^\s*※\s*[（(](?:出典|Source)[)）].*$\n?", re.M)     # 書き手が原稿に書いた出典の行


def fill_notes(work: Path, src: Path):
    """「## N」ごとの原稿を、notes.md のその枚の TODO の行に入れる（ほかの行はそのまま）。入れた枚と、まだ TODO の枚を返す。"""
    f = work / "notes.md"
    text = f.read_text(encoding="utf-8")
    tags = (work / "outline.md").exists() and not (work / "memo.md").exists()   # 発表：原稿の出どころ〔p.12〕は読み上げない
    new = {int(m.group(1)): spoken(m.group(2), tags) for m in NOTE_SEC.finditer(src.read_text(encoding="utf-8")) if spoken(m.group(2), tags)}
    done = []

    def put(m):
        n, body = int(m.group(1)), m.group(2)
        if n in new and TODO_LINE.search(body):
            done.append(n)
            t = new[n]
            got = [l for l in body.splitlines() if SRC_LINE.match(l)]
            if got:   # スクリプトが表から出典の行を入れた枚は、同じ出典を言う書き手の「※（出典）」の行を外す（同じ出典が2回出た。12-09 の輪読版の4〜14枚目）
                t = WRITER_SRC.sub(lambda m: "" if same_source(m.group(0), got) else m.group(0), t).strip()
            body = TODO_LINE.sub(lambda _: t, body, count=1)
        return f"## {m.group(1)}\n" + body
    text = NOTE_SEC.sub(put, text)
    f.write_text(text, encoding="utf-8")
    left = [int(m.group(1)) for m in NOTE_SEC.finditer(text) if TODO_LINE.search(m.group(2))]
    return done, left


def terms_to_readme(work: Path):
    """設計メモの4節（用語・記号の決め事）を、講座の README の「決め事」に写す（references/course.md 4節「スライドを作る前に
    README の決め事に写す」）。標準の流れでは写す担当がおらず、比べの4本とも README の決め事が下書きのままだった。
    担当にさせず、組む前にスクリプトが写す。同じ回の行は置き換える。戻り値は知らせの1行（写さなかったら None）。"""
    memo, m = work / "memo.md", re.search(r"_(\d{2})$", work.name)
    readme = work.parent.parent / re.sub(r"_\d{2}$", "", work.name) / "00_README.md"
    if not (memo.exists() and readme.exists() and m):
        return None
    sec = re.search(r"^## 4\..*?$(.*?)(?=^## |\Z)", memo.read_text(encoding="utf-8"), re.S | re.M)
    terms = [l.strip()[2:].strip() for l in (sec.group(1).splitlines() if sec else []) if l.strip().startswith("- ")]
    terms = [t for t in terms if t and t not in ("なし", "—")]
    if not terms:
        return None
    n = int(m.group(1))
    tag = f"（第{n}回）"
    with open(readme, encoding="utf-8", newline="") as f:   # 改行をそのまま読む（CRLF の README を LF にしない）
        raw = f.read()
    eol ="\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines()
    head = next((i for i, l in enumerate(lines) if l.startswith("## 決め事")), None)
    if head is None:
        return None
    end = next((i for i in range(head + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    body = [l for l in lines[head + 1:end] if not l.startswith(f"- {tag}") and "<回を作るたびに足す>" not in l]
    while body and not body[-1].strip():
        body.pop()
    body += [f"- {tag}{t}" for t in terms] + [""]
    tail = eol if raw.endswith(("\n", "\r")) else ""
    readme.write_text(eol.join(lines[:head + 1] + body + lines[end:]) + tail, encoding="utf-8", newline="")
    return f"README の決め事に用語・記号を写した（第{n}回・{len(terms)}行）"
