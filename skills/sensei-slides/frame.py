"""テンプレートの枠（題・結論・道筋・ページ番号・色）だけを借りる。中の置き方は決めない。

    f = Frame("1", color=None); f.cover([...], subtitle=, roadmap=[...]); s, a = f.slide("段", "結論"); f.notes(s, "原稿"); f.save(path)
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

T = Path(__file__).resolve().parent
sys.path.insert(0, str(T / "scripts"))
from zemi import Deck  # noqa: E402
from zemi.dims import C  # noqa: E402


class Frame:
    def __init__(self, template="1", color=None, lang=None):
        p = Path(str(template)) if str(template).endswith(".pptx") else T / "assets/templates" / f"テンプレート{template}.pptx"
        self.deck = Deck(template=p, workdir=tempfile.mkdtemp(), color=color, lang=lang, valign="top")
        self.color = SimpleNamespace(main=C.BAND, accent=C.ACCENT, text=C.TEXT, emphasis=C.RED, pale=C.PALE, light=C.LIGHT)
        self._foot = None

    def cover(self, lines, subtitle=None, author=None, roadmap=None):
        return self.deck.title_slide(list(lines), subtitle=subtitle, author=author, roadmap=roadmap).slide

    def slide(self, section, conclusion=None):
        """section が roadmap の段の名前と同じなら、上に進み具合が出る。conclusion を省くと、結論の無い枚（確認問題など）。"""
        a = self.deck.area
        s = self.deck.slide(section, summary=conclusion)
        x, y = (a["fig_x"], 0.6) if "text_right" in a else (a["x"], a["top"])   # 左に柱のある枠は、柱の右の白い所
        return s.slide, SimpleNamespace(x=x, y=y, w=a["right"] - x, h=a["bottom"] - y)

    @staticmethod
    def notes(slide, text):
        slide.notes_slide.notes_text_frame.text = text

    def save(self, path):
        if self.deck.style.get("nav"):
            self.deck._draw_nav()
        self.deck.prs.core_properties.language = self.deck.lang_code
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.deck.prs.save(str(path))
