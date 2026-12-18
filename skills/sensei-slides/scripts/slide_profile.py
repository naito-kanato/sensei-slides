"""そのデッキの設定（オプションの一覧）を読む。スキル全体の共通プロフィールは置かない（設定はデッキごと）。

設定の置き場所：
  ゼミ：構成案 outline.md の `## オプション` の表（| オプション | 今の値 |）
  講座：各回の設計メモ memo.md の1節の `- 項目：値` の行（講座の README の「学習者とゴール」から写す）
  追加したテンプレート：作業フォルダの `スライドテンプレート/テンプレート一覧.md`（make_template.py が書く）

    python slide_profile.py --table [--kind ゼミ|講座] [--set 項目=値 ...]   # 始めるときに見せる一覧（先頭に「〇〇語で作ります」の一行。必須の抜けに印）
    python slide_profile.py <作業フォルダ>                                   # そのデッキの設定と、追加したテンプレート

build.py から：
    from slide_profile import load_profile, author, deck_options
    P = load_profile(HERE)          # 作業フォルダの outline.md（講座は memo.md）の設定と、追加したテンプレート
    AUTHOR = author(P)              # 表紙の名前（一覧に書いてなければ空文字）
    deck = Deck(workdir=HERE / "build", **deck_options(P))   # 一覧の「テンプレート」「色」。無ければ同梱のテンプレート1
"""
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TEMPLATE_FOLDER = "スライドテンプレート"   # 追加のテンプレートの元と出力を置く、作業フォルダの中のフォルダ
REGISTRY = "テンプレート一覧.md"           # 追加したテンプレートの一覧（スライドテンプレート/ の中）
DEFAULT_TEMPLATE = "同梱（既定）"
BUNDLED_DIR = SKILL / "assets" / "templates"   # 同梱のテンプレート（名前＝ファイル名。テンプレート1〜8、番号は見やすさの順。色は 配色.json）
BUNDLED = BUNDLED_DIR / "テンプレート1.pptx"   # 名前を言わないときのテンプレート

# 聞き手のテーマへの詳しさ → 丁寧さ（推論距離のつまみ。references/inference-distance.md 1節）
FAMILIARITY = {"初学者": 0, "多少知っている": 0, "かなり知っている": 1}   # 3段。丁寧さは 0・0・1（詳しさで二重に割り引かない）
# 段ごとの聞き手の像の一言。前提知識の一覧に無い語は、この像の聞き手が知っているかで決める（inference-distance.md 1節）
FAMILIARITY_IMAGE = {"初学者": "そのテーマの分野もほとんど知らない（高校までと日常の知識）",
                     "多少知っている": "その分野の基礎（大学の入門の授業くらい）は知っているが、テーマの小分野は知らない",
                     "かなり知っている": "その分野が専門"}
FAMILIARITY_OLD = "初学者・多少知っている"   # 前の版の1つの選択肢。多少知っているとして読む
FAMILIARITY_CHOICES = "／".join(f"{k}＝{v}" for k, v in FAMILIARITY_IMAGE.items())
FAMILIARITY_KEY = "聞き手のテーマへの詳しさ"
# 推論距離を測るだけにする設定（監査して穴を記録するが、手当てはしない。references/inference-distance.md 8節）
MEASURE_KEY = "推論距離"
AUDIENCE_KEY = "聞き手の分野と目的"   # 最初にチャットで聞く答え（next_step.py の START_CHAT）。着地点のおまかせの材料。講座は README の学習者とゴールに残す
LANG_KEY = "言語"   # スライド・原稿・原稿のページの言語（scripts/language.py）。構成案・設計メモ・担当への依頼は日本語のまま

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse(text):
    """`## 節` → `### 小節` → `- 項目: 値` を入れ子の dict に。小節のない節は {項目: 値}。空欄の項目は入れない。"""
    out, sec, sub = {}, None, None
    for line in text.splitlines():
        if m := re.match(r"^##\s+(.+?)\s*$", line):
            sec, sub = m.group(1), None
            out.setdefault(sec, {})
        elif m := re.match(r"^###\s+(.+?)\s*$", line):
            sub = m.group(1)
            if sec is not None:
                out[sec].setdefault(sub, {})
        elif (m := re.match(r"^-\s*([^:：]+?)\s*[:：]\s*(.*?)\s*$", line)) and sec is not None:
            key, val = m.group(1), m.group(2)
            if not val:
                continue
            (out[sec][sub] if sub else out[sec])[key] = val
    return out


def read_options(text: str) -> dict:
    """設定の一覧 {項目: 値}：`## オプション` の表の行と、講座の設計メモの1節の `- 項目：値` の行。"""
    out = {}
    sec = re.search(r"^##\s*オプション\s*$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if sec:
        for line in sec.group(1).splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.strip().startswith("|") and len(cells) >= 2 and cells[0] not in ("オプション", "") and not set(cells[0]) <= set("-: "):
                if cells[1] and cells[1] not in ("（未設定）", "—"):
                    out[cells[0]] = cells[1]
    sec = re.search(r"^##\s*1\.[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if sec:
        for m in re.finditer(r"^-\s*([^:：\n]+?)\s*[:：]\s*(.+?)\s*$", sec.group(1), re.M):
            out.setdefault(m.group(1), m.group(2))
    for old in ("聞き手のプロフィール", "学習者のプロフィール"):   # 前の版の名前（分野だけ）。前の版で作った作業フォルダも読めるように
        if old in out:
            out.setdefault(AUDIENCE_KEY, out.pop(old))
    return out


def measure_only(text: str) -> bool:
    """「推論距離：測るだけ」の回か（構成案の `## オプション` の表か、設計メモの1節の `- 推論距離：測るだけ`）。既定は直す。"""
    return "測る" in read_options(text or "").get(MEASURE_KEY, "")


def find_registry(start=None):
    """start から親へたどって、最初に見つかった `スライドテンプレート/テンプレート一覧.md`。無ければ None。"""
    p = Path(start or Path.cwd()).resolve()
    for d in [p, *p.parents]:
        f = d / TEMPLATE_FOLDER / REGISTRY
        if f.exists():
            return f
    return None


def load_profile(start=None):
    """そのデッキの設定 {"オプション": {...}, "テンプレート": {...}, "_path": 一覧の場所}。start は作業フォルダ（outline.md か memo.md のある所）。
    見つからなければ空の dict（同梱のテンプレート1・名前なしで作る）。"""
    d = {}
    folder = Path(start or Path.cwd()).resolve()
    for name in ("outline.md", "memo.md"):
        f = folder / name
        if f.exists():
            d["オプション"] = read_options(f.read_text(encoding="utf-8"))
            d["_options_path"] = str(f)
            break
    if (folder / "memo.md").exists() and re.search(r"_\d{2}$", folder.name):   # 講座の回：講座名と回数（表紙の名前の既定）
        course = re.sub(r"_\d{2}$", "", folder.name)
        root = folder.parent.parent if folder.parent.name == "_work" else folder.parent
        readme = root / course / "00_README.md"
        total = None
        if readme.exists():
            t = readme.read_text(encoding="utf-8")
            m = re.search(r"全\s*(\d+)\s*回", t)
            total = int(m.group(1)) if m else (len(re.findall(r"^\|\s*\d+\s*\|", t, re.M)) or None)
            # 講座の README の「学習者とゴール」の `- 項目：値` も設定に読む（設計メモの1節に書いてあればそちらが先）。
            # 英語の見本の作り直しで、README にだけ書いたテンプレートが組むときに抜け、同梱のテンプレート1で組まれた
            sec = re.search(r"^##\s*(?:学習者|受講者)とゴール\s*$(.*?)(?=^##\s|\Z)", t, re.S | re.M)
            if sec:
                base = {k.strip(): v.strip() for k, v in re.findall(r"^-\s*([^:：\n]+?)\s*[:：]\s*(.+?)\s*$", sec.group(1), re.M)}
                d["オプション"] = {**base, **d.get("オプション", {})}
        d["_course"] = (course, total)
    reg = find_registry(folder)
    if reg:
        d["テンプレート"] = parse(reg.read_text(encoding="utf-8")).get("テンプレート", {})
        d["_path"] = str(reg)
    return d


def option(p, key, default=None):
    return p.get("オプション", {}).get(key, default)


def author(p):
    """表紙の名前。発表：一覧の「発表者名」、無ければ空（表紙に名前の行を作らない。仮の名前を入れない）。
    講座：「講座名（全N回）」、学習者の名前があれば「講座名（全N回）・〇〇さん向け」。
    日本語でない講座は「Course name (N lectures)」「…, for 〇〇」（英語の試しで、表紙に「全1回」が残った）。
    「なし」「無し」「none」「—」と書いた名前は空とみなす（英語の見本の作り直しで、表紙に「なし」と出た）。"""
    def named(key):
        v = (option(p, key) or "").strip()
        return "" if v.lower() in ("なし", "無し", "none", "n/a", "—", "-", "（なし）") else v
    if p.get("_course"):
        import language as LG
        course, total = p["_course"]
        who = named("学習者の名前")
        if LG.is_japanese(option(p, LANG_KEY)):   # フォルダ名の「_」は空白に、全1回は回数を書かない（表紙に「高周波_輪読（全1回）」と出た。12-09）
            name = course.replace("_", " ")
            head = f"{name}（全{total}回）" if total and total > 1 else name
            return named("発表者名") or (f"{head}・{who}さん向け" if who else head)
        name = course.replace("_", " ")
        head = f"{name} ({total} lecture{'s' if total != 1 else ''})" if total else name
        return named("発表者名") or (f"{head}, for {who}" if who else head)
    return named("発表者名") or named("学習者の名前") or ""


def politeness(p):
    """丁寧さ：一覧に書いてあればその値、無ければ聞き手のテーマへの詳しさから（初学者 0・多少知っている 0・かなり知っている 1）。"""
    v = option(p, "丁寧さ")
    if v and re.search(r"\d", v):
        return int(re.search(r"\d", v).group(0))
    return level_of(option(p, FAMILIARITY_KEY))


def familiarity_label(familiarity):
    """詳しさの値 → 段の名前（初学者／多少知っている／かなり知っている）。後ろに像の一言が付いていてもよい（最初に出る段の名前を取る）。
    前の版の「初学者・多少知っている」は多少知っているとして読む。分からなければ None。"""
    v = (familiarity or "").replace(FAMILIARITY_OLD, "多少知っている")
    hits = [(v.find(k), k) for k in FAMILIARITY if k in v]
    return min(hits)[1] if hits else None


def level_of(familiarity):
    """詳しさの言葉 → 丁寧さ。分からなければ None。"""
    k = familiarity_label(familiarity)
    return None if k is None else FAMILIARITY[k]


def bundled_templates():
    """同梱のテンプレート {名前: {pptx}}。一覧に書かなくても、名前で選べる。"""
    return {f.stem: {"pptx": str(f)} for f in sorted(BUNDLED_DIR.glob("*.pptx"))} if BUNDLED_DIR.is_dir() else {}


def templates(p):
    """使えるテンプレート {名前: {pptx, 元のスライド, 本文のレイアウト, 表紙のレイアウト}}：同梱のものと、追加したもの（同じ名前なら追加したほう）。"""
    return {**bundled_templates(), **{k: v for k, v in p.get("テンプレート", {}).items() if isinstance(v, dict)}}


def structure_names():
    """同梱のテンプレートの構造の名前 → ファイルの名前（{"下の帯": "テンプレート4", …}）。構造の名前でも選べるようにする（「結論の囲みで」）。"""
    import json
    out = {}
    for f in sorted(BUNDLED_DIR.glob("テンプレート*.json")) if BUNDLED_DIR.is_dir() else []:
        try:
            out[json.loads(f.read_text(encoding="utf-8"))["label"]] = f.stem
        except Exception:
            pass
    return out


def _clean(name):
    """括弧の注記を外す。英語の呼び名「Template 3」は「テンプレート3」に読み替える（英語の使い方のページの呼び方）。"""
    if not name:
        return name
    name = re.sub(r"（.*?）|\(.*?\)", "", name).strip()
    return re.sub(r"^template\s*(\d+)$", r"テンプレート\1", name, flags=re.I)


def template_name(p, name=None, place_name=None):
    """使うテンプレートの名前：依頼で指定した名前 → 一覧の「テンプレート」 → 無ければ None（同梱の既定）。
    名前は「テンプレート3」でも、構造の名前（「結論の囲み」）でもよい。place_name は使わない（互換のため残す）。"""
    for n in (_clean(name), _clean(option(p, "テンプレート"))):
        if n and n not in templates(p) and n in structure_names():
            n = structure_names()[n]
        if n and n != DEFAULT_TEMPLATE and not n.startswith("同梱"):
            if n in templates(p):
                return n
            print(f"[WARN] テンプレート「{n}」が無いので同梱のものを使う（使える名前: {list(templates(p))}）")
    return None


def template(p, name=None, place_name=None, _resolved=False):
    """テンプレートの pptx のパス。既定は同梱の テンプレート1（assets/templates/、変えない）。追加したテンプレートは名前で選ぶ。"""
    n = name if _resolved else template_name(p, name)
    if n:
        tp = Path(templates(p)[n].get("pptx", ""))
        if not tp.is_absolute() and p.get("_path"):
            tp = Path(p["_path"]).parent.parent / tp
        if tp.exists():
            return tp
        print(f"[WARN] テンプレート「{n}」の pptx {tp} が見つからないので同梱のものを使う")
    return BUNDLED


# 始めるときに聞く一覧：(項目, 既定値, 選べる値・説明, 必須か)。kind＝ゼミ／講座で出す行が変わる
OPTIONS = [
    (FAMILIARITY_KEY, "", FAMILIARITY_CHOICES + "（聞き手の像と丁寧さがこれで決まる。像の一言を添えてよい）", True),
    ("丁寧さ", "", "詳しさから（初学者 0・多少知っている 0・かなり知っている 1）。1枚に許す「あとで使う前提」の穴の数。変えてもよい", False),
    (MEASURE_KEY, "直す", "直す（監査して、要の穴に手当てする）／測るだけ（監査して穴を記録するが、手当てはしない。手当ての効きを比べるとき用）", False),
    (LANG_KEY, "日本語", "既定は依頼文の言語（英語の依頼なら英語）。日本語／英語／ほかの言語（スライド・原稿・確認問題・原稿のページをその言語で作る。"
     "構成案・設計メモの説明と担当への依頼は日本語のまま。表のタイトル・●見出し・結論の列と確認問題の文はその言語で書く）", False),
    ("資料", "なし", "なし（テーマだけから。事実は出典で確かめる）／フォルダに入れたもの（materials.py が 資料/ に格納）", False),
    (AUDIENCE_KEY, "", "聞き手が専門にしている分野（ざっくり）と、どういう状況で何のために学ぶ（聞く）か（最初にチャットで聞いた答えのまま）。"
     "着地点の「おまかせ」と、知らない言葉を聞き手の分野の言葉で言い換えるときの材料", False),
    ("聞き手の着地点", "おまかせ", "おまかせ（設計の担当が「聞き手の分野と目的」の答えから、「なぜ」が止まる所・根拠の形を決めて書き、返答で知らせる）／"
     "一言で指定（例「投資の判断ができる所まで」「等価回路で納得する所まで」）。詳しさとは別に、結論の理由をどこまで書くか・どの形の根拠で見せるかが変わる", False),
    ("発表者名", "", "表紙に出す名前（任意）", False),
    ("原稿のモード", "発表", "発表（自分が話す）／AI講義（AIが講師）", False),
    ("発表時間", "", "任意：分（決まっていれば。原稿の長さと枚数の目安に使う）", False),
    ("枚数の目安", "", "本文の枚数の目安（表紙・区切りを除く）。空なら発表時間÷1.5〜2分", False),
    ("枚数が少ないとき", "足さない（短くてよい）", "足さない（短くてよい）／説明を厚くする", False),
    ("答えの位置", "", "先（問いのすぐ後で答えを言い、あとの枚で根拠。Minto 流。発表の既定）／後（前で問いを立て、後ろ3分の1で答えを回収。講座の既定）", False),
    ("ねらい", "", "資料の種類から（論文を紹介する（問題から／方法から）・教科書の節を読む・自分の研究を伝える・提案して納得してもらう など）。"
     "既定の話の型が決まる（python <skill>/scripts/story.py --aims）。講座は地図の「ねらい」の列", False),
    ("範囲", "全部の結果", "全部の結果／主要な結果に絞る", False),
    ("議論のスライド", "入れない", "入れる（疑問点・限界・自分の研究との関係）／入れない", False),
    ("構成案の確認", "見せる", "見せる／任せる（見せずに完成まで）", False),
    ("出力先", "発表フォルダ（<資料名>/）", "スライドと原稿のページを置くフォルダ（資料置き場 資料/ と同じフォルダ）", False),
    ("本文の形の割合", "", "任意：手本にしたい自分のデッキから analyze_structure.py が数えた1行（構成案で本文の形をこの割合に寄せる）", False),
    ("コメントへの答え", "ライブ", "ライブ（原稿のページを http://localhost:… で開いたまま、書いたコメントにその場で答える）／"
     "書き出し（ライブを使わず、ファイルで書ける形のページで書いて「コメントに答えて」と頼む）／スライドの回答デッキ（別のデッキで答える。担当が多く重い）。"
     "ライブと書き出しは、答えが原稿のページの右のサイドバーに、コメントと1組で入る（目安2〜5文・要るときだけ図1枚）", False),
    ("回数の上限", "標準", "標準（担当の起動・make_deck の回数に上限。仕上げの make_deck は4回など）／多め（2倍）／なし。使いすぎを防ぐ", False),
    ("トークンの上限", "Codex 250万・Antigravity 200万・Claude Code 700万", "1回で使ってよいトークン（キャッシュの読みは1/10で数える）を道具ごとに。超えたら止めて聞き、続けてよければ同じ量だけ足して再開する。「なし」で見ない", False),
    ("担当ごとのトークンの上限", "大30%・中25%・小10%", "担当1人（会話1本）が使ってよいトークンを、トークンの上限に対する割合で。大＝設計の担当・制作の担当（質問回答のデッキは仕上げ役・制作役）、"
     "中＝図・仕上げの直し・完成後のレビュー（質問回答のデッキ）、小＝地図・推論距離。超えたら止めて聞く。「なし」で見ない", False),
    ("使用量の上限", "月20%・週40%", "1回（講座の1回・発表の1つ）で使ってよい使用量の枠の％を、枠ごとに（月・週・5時間。例「月20%・週40%・5時間80%」、見ない枠は「なし」）。"
     "超えたら続ける前に聞く。道具が記録に残す枠だけ測れる（今は Codex。どの枠があるかはプランによる）", False),
]
COURSE_SKIP = {"ねらい", "発表者名", "原稿のモード", "発表時間", "枚数の目安", "枚数が少ないとき", "範囲", "議論のスライド", "構成案の確認", "出力先", "本文の形の割合"}


def answer_mode(p) -> str:
    """オプション「コメントへの答え」：live（ライブ。既定）／export（書き出し）／deck（スライドの回答デッキ）。
    前の版の値「原稿に差し込む」は既定（ライブ）として読む"""
    v = str(option(p or {}, "コメントへの答え", "") or "")
    if "スライド" in v or "デッキ" in v or "slide" in v.lower() or "deck" in v.lower():
        return "deck"
    if "書き出" in v or "export" in v.lower():
        return "export"
    return "live"


def options_table(p=None, overrides=None, kind="ゼミ"):
    """始めるときにユーザーに見せる一覧（Markdown）。必須の項目が空なら「（必須・未設定）」と出す。
    overrides = 依頼文や答えから決まった値 {項目: 値}。丁寧さは、書いていなければ詳しさから入れる。"""
    ov = dict(overrides or {})
    p = p or {}
    cur = {**p.get("オプション", {}), **ov}
    if "丁寧さ" not in cur and level_of(cur.get(FAMILIARITY_KEY)) is not None:
        cur["丁寧さ"] = f"{level_of(cur[FAMILIARITY_KEY])}（詳しさから）"
    rows = []
    for key, default, choices, required in OPTIONS:
        if kind == "講座" and key in COURSE_SKIP:
            continue
        if key == "答えの位置" and not cur.get(key):
            default = "後（講座の既定）" if kind == "講座" else "先（発表の既定）"
        v = cur.get(key) or default or ("（必須・未設定）" if required else "（任意・未設定）" if "任意" in choices else "（未設定）")
        rows.append((key, v, choices))
    tv = cur.get("テンプレート") or DEFAULT_TEMPLATE
    rows.append(("テンプレート", tv, "／".join([DEFAULT_TEMPLATE, *templates(p)]) + "（追加は「テンプレを追加して」）"))
    rows.append(("色", cur.get("色") or "テンプレートの標準", "青・紺とオレンジ・生成りと山吹・藍・青緑・珊瑚・墨と山吹・深緑・グレーと赤・墨と藍"))
    lines = ["| オプション | 今の値 | 選べる値 |", "|---|---|---|"]
    lines += [f"| {k} | {v} | {c} |" for k, v, c in rows]
    return "\n".join(lines)


def language_line(p=None, overrides=None) -> str:
    """一覧の上に貼る一行：何語で作るか（依頼文の言語。設定の「言語」）。"""
    import language as LG
    cur = {**(p or {}).get("オプション", {}), **(overrides or {})}
    lang = LG.lang_name(cur.get(LANG_KEY))
    return f"**{lang}で作ります**（スライド・原稿・確認問題・原稿のページ。ほかの言語にするなら言ってください）"


def missing_required(values: dict, kind="ゼミ"):
    """必須の項目で空のもの（一覧の値 {項目: 値} から）。"""
    return [k for k, _, _, req in OPTIONS if req and not (kind == "講座" and k in COURSE_SKIP)
            and not (values.get(k) and "未設定" not in values.get(k, ""))]


def language(p) -> str:
    """そのデッキの言語の正式な名前（設定の「言語」。無ければ日本語）。"""
    import language as LG
    return LG.lang_name(option(p, LANG_KEY))


def deck_options(p, name=None, place_name=None, color=None, lang=None):
    """Deck(...) に渡す引数：テンプレート（構造）と、使うレイアウトの名前と、配色。既定は同梱の テンプレート1 の標準の色。
        deck = Deck(workdir=HERE / "build", **deck_options(P))                                # 一覧の「テンプレート」「色」
        deck = Deck(workdir=HERE / "build", **deck_options(P, name="テンプレート3", color="深緑"))   # 構造と色を名前で
    色は、color → 一覧の「色」 → 無ければテンプレートの標準の色（assets/templates/配色.json の名前）。
    言語は、lang → 一覧の「言語」（日本語でなければ Deck に渡す。検査と原稿のページがそれで目安と画面の言葉を変える）。"""
    n = template_name(p, name)
    t = templates(p).get(n, {}) if n else {}
    c = color or option(p, "色")
    out = {"template": template(p, n, _resolved=True),
           "content_layout": t.get("本文のレイアウト"), "title_layout": t.get("表紙のレイアウト")}
    if c and c not in ("標準", "既定", "テンプレートの標準"):
        out["color"] = c
    lg = lang or option(p, LANG_KEY)
    if lg:
        import language as LG
        if not LG.is_japanese(lg):
            out["lang"] = LG.lang_name(lg)
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("start", nargs="?", help="作業フォルダ（省略時は今のフォルダ）")
    ap.add_argument("--table", action="store_true", help="始めるときに見せる一覧（Markdown）を出す")
    ap.add_argument("--kind", default="ゼミ", choices=["ゼミ", "講座"])
    ap.add_argument("--set", action="append", default=[], metavar="項目=値", help="依頼文や答えで決まった値（何度でも）")
    a = ap.parse_args()
    p = load_profile(a.start)
    ov = dict(s.split("=", 1) for s in a.set if "=" in s)
    if a.table:
        print(language_line(p, ov) + "\n")
        print(options_table(p, ov, a.kind))
        miss = missing_required({**p.get("オプション", {}), **ov}, a.kind)
        if miss:
            print(f"\n必須の抜け：{'・'.join(miss)}（【質問】で聞いてから進める）")
        return 0
    opts = p.get("オプション", {})
    print(f"設定：{p.get('_options_path', '（outline.md・memo.md が無い）')}")
    print("  " + ("、".join(f"{k}={v}" for k, v in opts.items()) if opts else "（まだ無い）"))
    print(f"  丁寧さ：{politeness(p) if politeness(p) is not None else '（未設定）'}　表紙の名前：{author(p) or '（無し）'}　言語：{language(p)}")
    print(f"  テンプレート：既定＝{BUNDLED.name}　追加済み：{'、'.join(p.get('テンプレート', {})) or 'なし'}"
          + (f"（{p['_path']}）" if p.get("_path") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
