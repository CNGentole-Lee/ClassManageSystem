"""ja_name —— 日语模式名字三行卡（纯 Qt，零输入法）。

老师的翻译法写进程序；汉字音读表不自建，构建期 pull 随包发。
输出三行：罗马音(小) / 假名(正常字号) / 中文原名(略小)，例见 README-ja-mode.md。

翻译法（就是老师那套，逐字、无词典、无 AI）：

    1. 简繁 / 日体新旧归一：乐 -> 樂，楽 -> 樂
    2. 逐字取音读（音読み），不取训读：凌 RYOU、天 TEN、樂 RAKU
    3. 假名行：大写赫本式串按五十音规则回转平假名，整名直接拼
    4. 罗马音行：首字为姓、其余为名；长音双写（RYOU -> Ryoo，不用 macron）
       段内首字母大写，段间空格；SHUN+NEN 拼出 Shunnen
    5. 中文行：原名

数据源（优先级从高到低）：
  * teacher_picks.json —— 老师亲自确认的多音字；
  * surname_readings.json —— 100 常见姓氏的日语定型读音（汉音优先），
    这是主力数据源，覆盖各班级的常见姓；
  * name_reading_fixes.json —— 从 KANJIDIC2 交叉验证的少数人名用字修正；
  * ja_on.json —— Unicode Unihan kJapaneseOn（Unicode License v3），
    一万多字的兜底，由 tools/pull_ja_data.py 生成。

后三者的读音结论都只是语言事实（读音对应关系不受著作权保护），未复制
任何第三方数据表，来源与许可见 resources/data/SOURCE.json。
教室里零联网、零输入法、零老师工作量：老师只输中文名单，三行是渲染时派生。
没查到音读的名字回退中文单行。

字体（onedir 发布口径）：
    随包放 resources/fonts/NotoSansCJKjp-Regular.otf（开源，LICENSE 同目录）。
    打包一律 --onedir，整目录 dist/ClassManageSystem/ 一起拷贝；
    不要 --onefile：临时解压目录会让 addApplicationFont 的路径飘。

链与预设：
    链里仍只存中文下标，三行全是渲染时派生；回放/导出按 preset_id 决定
    输出三行还是单行。切预设 = 切整套命名空间（名单 + 语言 + 分数 + 抽次）。
"""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

FONT_REL = Path("resources/fonts/NotoSansCJKjp-Regular.otf")
_jp_family: str | None = None

# ---------------------------------------------------------------------------
# 翻译法之一：赫本式大写罗马字 -> 平假名。
# 这是五十音拼写规则（语言基础设施），不是汉字表；汉字表全量来自 pull。
# ---------------------------------------------------------------------------
_KANA: dict[str, str] = {
    "A": "あ", "I": "い", "U": "う", "E": "え", "O": "お",
    "KA": "か", "KI": "き", "KU": "く", "KE": "け", "KO": "こ",
    "SA": "さ", "SHI": "し", "SU": "す", "SE": "せ", "SO": "そ",
    "TA": "た", "CHI": "ち", "TSU": "つ", "TE": "て", "TO": "と",
    "NA": "な", "NI": "に", "NU": "ぬ", "NE": "ね", "NO": "の",
    "HA": "は", "HI": "ひ", "FU": "ふ", "HE": "へ", "HO": "ほ",
    "MA": "ま", "MI": "み", "MU": "む", "ME": "め", "MO": "も",
    "YA": "や", "YU": "ゆ", "YO": "よ",
    "RA": "ら", "RI": "り", "RU": "る", "RE": "れ", "RO": "ろ",
    "WA": "わ", "WO": "を", "N": "ん",
    "GA": "が", "GI": "ぎ", "GU": "ぐ", "GE": "げ", "GO": "ご",
    "ZA": "ざ", "JI": "じ", "ZU": "ず", "ZE": "ぜ", "ZO": "ぞ",
    "DA": "だ", "DE": "で", "DO": "ど",
    "BA": "ば", "BI": "び", "BU": "ぶ", "BE": "べ", "BO": "ぼ",
    "PA": "ぱ", "PI": "ぴ", "PU": "ぷ", "PE": "ぺ", "PO": "ぽ",
    "KYA": "きゃ", "KYU": "きゅ", "KYO": "きょ",
    "SHA": "しゃ", "SHU": "しゅ", "SHO": "しょ",
    "CHA": "ちゃ", "CHU": "ちゅ", "CHO": "ちょ",
    "NYA": "にゃ", "NYU": "にゅ", "NYO": "にょ",
    "HYA": "ひゃ", "HYU": "ひゅ", "HYO": "ひょ",
    "MYA": "みゃ", "MYU": "みゅ", "MYO": "みょ",
    "RYA": "りゃ", "RYU": "りゅ", "RYO": "りょ",
    "GYA": "ぎゃ", "GYU": "ぎゅ", "GYO": "ぎょ",
    "JA": "じゃ", "JU": "じゅ", "JO": "じょ",
    "BYA": "びゃ", "BYU": "びゅ", "BYO": "びょ",
    "PYA": "ぴゃ", "PYU": "ぴゅ", "PYO": "ぴょ",
    "DJI": "ぢ", "DZU": "づ",
}
_UNITS = sorted(_KANA, key=len, reverse=True)


def _to_kana(romaji: str) -> str:
    """RYOU -> りょう / SHUN -> しゅん / RAKU -> らく。"""
    s = romaji.upper().replace("'", "")
    out: list[str] = []
    i = 0
    while i < len(s):
        # 促音：双辅音 -> っ
        if (i + 1 < len(s) and s[i] == s[i + 1]
                and s[i] in "BCDFGHJKLMNPQRSTVWXYZ"):
            out.append("っ")
            i += 1
            continue
        for unit in _UNITS:
            if s.startswith(unit, i):
                out.append(_KANA[unit])
                i += len(unit)
                break
        else:
            i += 1                       # 未知音素跳过，不炸
    return "".join(out)


def _display_romaji(romaji: str) -> str:
    """RYOU -> ryou -> ryoo（长音双写，不用 macron）。"""
    s = romaji.lower().replace("'", "")
    s = s.replace("ou", "oo")           # こう/KOU -> koo，りょう/RYOU -> ryoo
    return s.capitalize()               # 段首字母大写


# ---------------------------------------------------------------------------
# 翻译法之二：加载 pull 数据 + 归一 + 逐字取音读
# ---------------------------------------------------------------------------
def _data_dir() -> Path | None:
    here = Path(__file__).resolve().parent
    cands = [
        here.parent / "resources" / "data",             # 源码：仓根
        Path.cwd() / "resources" / "data",               # cwd
        Path(getattr(sys, "_MEIPASS", here)) / "resources" / "data",
        Path(sys.executable).resolve().parent / "resources" / "data",  # onedir
    ]
    return next((p for p in cands if (p / "ja_on.json").is_file()), None)


@lru_cache(maxsize=1)
def _tables() -> tuple[dict, dict, dict, dict, dict]:
    d = _data_dir()
    if d is None:
        return {}, {}, {}, {}, {}
    def load(name: str) -> dict:
        try:
            return json.loads((d / name).read_text(encoding="utf-8"))
        except Exception:
            return {}
    return (load("ja_on.json"), load("variant.json"),
            load("teacher_picks.json"), load("surname_readings.json"),
            load("name_reading_fixes.json"))


def _on_of(ch: str) -> str:
    """逐字取一个音读：归一字形后按 老师确认 > 姓氏表 > 数据修正 > 首候选。

    优先级：
      1. teacher_picks —— 老师亲自确认的，最高；
      2. surname_readings —— 100 常见姓氏的日语定型读音（汉音优先），
         这是权威源，自身即读音依据，不受 Unihan 候选限制（如賈=KA、
         叶=YOU 在 Unihan 里没有对应候选）；
      3. name_reading_fixes —— 从 KANJIDIC2 交叉验证的少数人名用字；
      4. Unihan 首个候选 —— 兜底，覆盖一万多字。

    picks/fixes 是"从候选里挑一个"，所以必须 in vals 才生效（防上游换数据
    后钉无效读音）；姓氏表是独立权威源，直接用。
    """
    on, variants, picks, surnames, fixes = _tables()
    if not on:
        return ""
    chain = [ch] + list(variants.get(ch, []))
    for c in chain:
        vals = on.get(c)
        if not vals:
            continue
        # 老师确认：必须从候选里挑
        pick = picks.get(c) or picks.get(ch)
        if pick and pick in vals:
            return pick
        # 姓氏定型读音：独立权威源，不校验候选
        surname = surnames.get(c) or surnames.get(ch)
        if surname:
            return surname
        # 数据修正：必须从候选里挑
        fix = fixes.get(c) or fixes.get(ch)
        if fix and fix in vals:
            return fix
        return str(vals[0])
    return ""


def translate(name_zh: str) -> tuple[str, str, str]:
    """老师的翻译法：中文名 -> (罗马音, 假名, 中文)。

    查不到任何音读时回退中文单行，不弹窗、不补字段、不猜。
    """
    ons = [_on_of(c) for c in name_zh]
    if not any(ons):
        return "", "", name_zh
    # 假名行：整名直接拼
    ja = "".join(_to_kana(o) for o in ons if o)
    # 罗马音行：首字为姓、其余为名
    def seg(parts: list[str]) -> str:
        body = "".join(p.lower().replace("'", "") for p in parts if p)
        return body.replace("ou", "oo").capitalize()
    roma = " ".join(filter(None, (seg(ons[:1]), seg(ons[1:]))))
    return roma, ja, name_zh


def resolve(name_zh: str) -> tuple[str, str, str]:
    """兼容旧调用名。"""
    return translate(name_zh)


def reload_picks() -> None:
    """老师改了 teacher_picks.json 后热重载（无需重启）。"""
    _tables.cache_clear()


# ---------------------------------------------------------------------------
# 字体（图层，表扬过的部分原样保留）
# ---------------------------------------------------------------------------
def jp_family() -> str:
    global _jp_family
    if _jp_family:
        return _jp_family
    for base in (Path(__file__).resolve().parent.parent, Path.cwd()):
        p = base / FONT_REL
        if p.is_file():
            fid = QFontDatabase.addApplicationFont(str(p))
            if fid >= 0:
                fam = QFontDatabase.applicationFontFamilies(fid)
                if fam:
                    _jp_family = fam[0]
                    return _jp_family
    fams = QFontDatabase.families()
    for key in ("Noto Sans CJK JP", "Noto Sans JP", "Noto Sans CJK SC",
                "WenQuanYi Micro Hei", "Droid Sans Fallback"):
        if key in fams:
            _jp_family = key
            return key
    _jp_family = next(
        (f for f in fams if "cjk" in f.lower() or "jp" in f.lower()),
        fams[0] if fams else "Sans",
    )
    return _jp_family


class JaNameCard(QWidget):
    """三行名字卡：罗马音(小) / 日语(正常) / 中文(略小但大于罗马音)。

    字号恒满足 roma < zh < ja，缩放只改 base_size 一处。
    揭晓时一次性 setText 三行；滚动期间 set_rolling() 只显示中文，不闪三行。
    """

    RATIO_ZH = 0.70
    RATIO_ROMA = 0.45

    def __init__(self, name_zh: str = "", base_size: int = 40, parent=None):
        super().__init__(parent)
        self._base = int(base_size)
        self._roma = QLabel(self)
        self._ja = QLabel(self)
        self._zh = QLabel(self)
        for lb in (self._roma, self._ja, self._zh):
            lb.setAlignment(Qt.AlignCenter)
            # 三行都不换行、不省略：格子尺寸已按最长假名/中文量过
            # （_measure_cell），这里再截断就是真丢了。
            lb.setWordWrap(False)
            lb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            lb.setMinimumHeight(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addStretch()
        lay.addWidget(self._roma)
        lay.addWidget(self._ja)
        lay.addWidget(self._zh)
        lay.addStretch()
        self.set_name(name_zh)

    def sizes(self) -> tuple[int, int, int]:
        ja = max(8, self._base)
        zh = max(8, round(self._base * self.RATIO_ZH))
        roma = max(8, round(self._base * self.RATIO_ROMA))
        return roma, zh, ja

    def set_name(self, name_zh: str) -> None:
        self._apply(*translate(name_zh))

    def set_rolling(self, name_zh: str) -> None:
        self._apply("", "", name_zh)

    def _apply(self, roma: str, ja: str, zh: str) -> None:
        r, z, j = self.sizes()
        fam = jp_family()
        self._roma.setStyleSheet(
            f'QLabel{{color:#8fc9e8;font-family:"DejaVu Sans";'
            f'font-size:{r}px;background:transparent;}}'
        )
        self._ja.setStyleSheet(
            f'QLabel{{color:#ffffff;font-family:"{fam}";'
            f'font-size:{j}px;font-weight:bold;background:transparent;}}'
        )
        self._zh.setStyleSheet(
            f'QLabel{{color:#c9d2dc;font-family:"{fam}";'
            f'font-size:{z}px;background:transparent;}}'
        )
        self._roma.setText(roma)
        self._ja.setText(ja)
        self._zh.setText(zh)
        self._roma.setVisible(bool(roma))
        self._ja.setVisible(bool(ja))
