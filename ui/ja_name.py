"""ja_name —— 日语模式名字三行卡（纯 Qt，零输入法）。

老师的翻译法写进程序；汉字音读表不自建，构建期 pull 随包发。
输出三行：罗马音(小) / 假名(正常字号) / 中文原名(略小)，例见 README-ja-mode.md。

翻译法（老师的逐字音读规则 + 多音字语义判定）：

    1. 简繁 / 日体新旧归一：乐 -> 樂，楽 -> 樂
    2. 逐字取音读（音読み），不取训读：凌 RYOU、天 TEN、樂 RAKU
    3. 多音字语义判定：把整名喂给 pypinyin 定中文读音，再经词源桥表选
       对应日语音读——"音乐"读 GAKU（音乐词源）、"欢乐"读 RAKU（欢乐词源）。
       同一个字在不同名字里可判出不同读音，这才是准确率的核心。
    4. 假名行：大写赫本式串按五十音规则回转平假名，整名直接拼
    5. 罗马音行：首字为姓、其余为名；长音双写（RYOU -> Ryoo，不用 macron）
       段内首字母大写，段间空格；SHUN+NEN 拼出 Shunnen
    6. 中文行：原名

读音数据源（单字结论，优先级从高到低）：
  * surname_readings.json —— 100 常见姓氏的日语定型读音（汉音优先）；
  * name_reading_fixes.json —— 从 KANJIDIC2 交叉验证的少数人名用字修正；
  * ja_on.json —— Unicode Unihan kJapaneseOn（Unicode License v3），
    一万多字的兜底，由 tools/pull_ja_data.py 生成。

  原来的 teacher_picks.json（老师钉的三个字）已删除：其中的 樂=RAKU
  由语义判定接管（且更准，"音乐"能判 GAKU），燃=NEN 本就是 Unihan 首位。
  不再有"老师钦定"这条特殊通道，所有读音一视同仁都是数据。

语义判定数据源：
  * reading_bridge.json —— 高频多音字"中文读音 -> 日语音读"的词源桥表，
    只收录"中文异读对应日语异读"的字（乐等）；日语同音的多音字不收录。
  * pypinyin（MIT）—— 2.5MB 中文短语词库做多音消歧，源码 vendor 在
    vendor/pypinyin（不从 pip 安装），纯离线、惰性加载；万一加载失败
    优雅降级为单字结论（见 _semantic_on）。

读音结论与桥表都只是语言事实（不受著作权保护），未复制第三方数据表，
来源与许可见 resources/data/SOURCE.json。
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

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QFontDatabase, QFont, QFontMetrics, QPixmap, QPainter, QColor
from PySide6.QtWidgets import QApplication, QLabel, QSizePolicy, QVBoxLayout, QWidget
from namepicker.glyph_cache import GlyphCache

# 双字体：SC（简中写法更准，含假名）优先，JP 兜底。现代机硬盘无成本。
FONT_FILES = (
    Path("resources/fonts/NotoSansCJKsc-Regular.otf"),
    Path("resources/fonts/NotoSansCJKjp-Regular.otf"),
)
_jp_family: str | None = None
# jp_family() 在遍历字体时先记下 JP 兜底族名，SC 不存在时循环结束再用。
# 必须在模块级初始化：两个字体文件都缺失时循环体不执行，直接读未定义全局会 NameError。
_jp_fallback: str | None = None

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
            load("surname_readings.json"), load("name_reading_fixes.json"),
            load("reading_bridge.json"))


# pypinyin 惰性加载：源码已 vendor 进项目（vendor/pypinyin，MIT），
# 不依赖 pip 安装——教室机零联网、CI 不必装依赖。它的 2.5MB 词库只在
# 日语三行名真正用到时才加载，不拖慢普通（非日语）启动。
# 加载顺序：项目内 vendor/ 优先，找不到再回退系统安装（兼容开发环境）。
_pinyin = None
_pinyin_tried = False


def _vendor_dir() -> Path | None:
    """定位 vendor/ 目录（源码运行与 onedir 打包两种布局）。"""
    here = Path(__file__).resolve().parent
    # onedir 打包后：数据在 exe 同级目录；onefile 在 sys._MEIPASS；
    # 源码运行：项目根（namepicker 的上级）。
    bases = [here.parent, Path.cwd(),
             Path(sys.executable).resolve().parent]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bases.append(Path(meipass))
    for base in bases:
        cand = base / "vendor"
        if (cand / "pypinyin" / "__init__.py").is_file():
            return cand
    return None


def _get_pinyin():
    global _pinyin, _pinyin_tried
    if _pinyin_tried:
        return _pinyin
    _pinyin_tried = True
    vendor = _vendor_dir()
    if vendor is not None:
        vpath = str(vendor)
        if vpath not in sys.path:
            sys.path.insert(0, vpath)   # vendor 优先于 site-packages
    try:
        from pypinyin import pinyin as _py, Style
        _pinyin = (_py, Style)
    except ImportError:
        _pinyin = None
    return _pinyin


@lru_cache(maxsize=4096)
def _name_pinyin(name_zh: str) -> tuple[str, ...]:
    """整名的中文读音（每个字一个拼音），供多音字语义判定用。

    用整名而非单字喂给 pypinyin，才能命中 phrases_dict 的词的消歧
    （音乐→yinyue、欢乐→huanle）。4096 条缓存覆盖整个名单。
    """
    got = _get_pinyin()
    if got is None:
        return ()
    pinyin_fn, Style = got
    try:
        rows = pinyin_fn(name_zh, style=Style.NORMAL, heteronym=False)
        return tuple(r[0] for r in rows if r)
    except Exception:
        return ()


def _semantic_on(ch: str, name_zh: str, fallback: str) -> str:
    """多音字语义判定：按整名里该字的中文读音，查词源桥表选日语音读。

    只在桥表收录该字、pypinyin 给出读音、且映射存在于 Unihan 候选时生效；
    任何一步不满足就用 fallback（原有姓氏表/修正表/Unihan 首位结论）。
    同一个字在不同名字里可判出不同读音——这正是语义判定的价值。
    """
    on, variants, _, _, bridge = _tables()      # 一次解包，别重复调用
    entry = bridge.get(ch)
    if not isinstance(entry, dict) or "map" not in entry:
        return fallback
    pys = _name_pinyin(name_zh)
    if len(pys) != len(name_zh):
        return fallback
    # 该字在整名里的位置（可能有重复字，取第一个匹配的桥表字）
    idx = next((i for i, c in enumerate(name_zh) if c == ch), -1)
    if idx < 0:
        return fallback
    hit = entry["map"].get(pys[idx])
    if not hit:
        return fallback
    on_val = hit["on"] if isinstance(hit, dict) else str(hit)
    # 桥表目标必须在 Unihan 候选里（防御数据错误）
    for c in [ch] + list(variants.get(ch, [])):
        if on_val in on.get(c, []):
            return on_val
    return fallback


def _on_of(ch: str) -> str:
    """逐字取一个音读：归一字形后按 姓氏表 > 数据修正 > 首候选。

    优先级：
      1. surname_readings —— 100 常见姓氏的日语定型读音（汉音优先），
         这是权威源，自身即读音依据，不受 Unihan 候选限制（如賈=KA、
         叶=YOU 在 Unihan 里没有对应候选）；
      2. name_reading_fixes —— 从 KANJIDIC2 交叉验证的少数人名用字；
      3. Unihan 首个候选 —— 兜底，覆盖一万多字。

    fixes 是"从候选里挑一个"，所以必须 in vals 才生效（防上游换数据
    后钉无效读音）；姓氏表是独立权威源，直接用。
    多音字的语境判定在 translate() 层用语义桥表接管，见 _semantic_on。
    """
    on, variants, surnames, fixes, _bridge = _tables()
    if not on:
        return ""
    chain = [ch] + list(variants.get(ch, []))
    for c in chain:
        vals = on.get(c)
        if not vals:
            continue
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
    ons = []
    for ch in name_zh:
        base = _on_of(ch)                       # 姓氏表/修正表/Unihan 首位
        # 多音字语义判定：用整名上下文覆盖单字结论（如"音乐"的乐=GAKU）
        ons.append(_semantic_on(ch, name_zh, base) if base else base)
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


def reload_reading_data() -> None:
    """数据文件改了之后热重载（无需重启）。清表缓存即可，
    拼音结果缓存按名字键、内容不变，不必清。"""
    _tables.cache_clear()


# 兼容旧名（早期叫 reload_picks，那时只有老师钉的 picks 一张表）
reload_picks = reload_reading_data


# ---------------------------------------------------------------------------
# 字体（图层，表扬过的部分原样保留）
# ---------------------------------------------------------------------------
def jp_family() -> str:
    global _jp_family, _jp_fallback
    if _jp_family:
        return _jp_family
    for base in (Path(__file__).resolve().parent.parent, Path.cwd()):
        for rel in FONT_FILES:
            p = base / rel
            if p.is_file():
                fid = QFontDatabase.addApplicationFont(str(p))
                if fid >= 0:
                    fam = QFontDatabase.applicationFontFamilies(fid)
                    if fam and fam[0] == "Noto Sans CJK SC":
                        _jp_family = fam[0]     # SC 优先：中文写法准确
                        return _jp_family
                    _jp_fallback = fam[0]       # 记住 JP，循环完后兜底
    if _jp_fallback:
        _jp_family = _jp_fallback
        return _jp_family
    fams = QFontDatabase.families()
    for key in ("Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Sans JP",
                "WenQuanYi Micro Hei", "Droid Sans Fallback"):
        if key in fams:
            _jp_family = key
            return key
    _jp_family = next(
        (f for f in fams if "cjk" in f.lower() or "jp" in f.lower()),
        fams[0] if fams else "Sans",
    )
    return _jp_family


#: 名字行位图缓存（所有卡片共享）。main 用 devicePixelRatio 渲染高清位图，
#: 兑现"清晰"的苹果风；上限 256 张（现代 PC 内存充裕）。
_GLYPH_CACHE = GlyphCache(limit=256, stats_enabled=True)


def _device_dpr() -> float:
    """当前显示器的像素比（Retina=2）；取主屏，GUI 主线程调用。"""
    app = QApplication.instance()
    try:
        return float(app.primaryScreen().devicePixelRatio()) if app else 1.0
    except Exception:
        return 1.0


def _render_line(text: str, family: str, px: int, weight: int, color: str, dpr: float,
                 tracking: float = 0.0) -> QPixmap:
    """首次渲染一行文本为高清位图。weight 用数值（Apple 阶梯 300/400/600/700，
    不用 bool bold）——semibold 600 是 Apple 的 display 字重；tracking 负字距是
    "Apple tight" 的签名（design-md/apple: -0.28 ~ -0.374px）。"""
    font = QFont(family)
    font.setPixelSize(int(px))
    font.setWeight(QFont.Weight(weight))
    if tracking:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, tracking)
    fm = QFontMetrics(font)
    w = fm.horizontalAdvance(text) + 4
    h = fm.height()
    pm = QPixmap(max(1, int(w * dpr)), max(1, int(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setFont(font)
    painter.setPen(QColor(color))
    # 逻辑坐标绘制：pm 设了 devicePixelRatio(dpr)， painter 坐标按逻辑像素算；
    # 不能用 pm.rect()（设备像素 rect），否则 DPR>1 时文字被居中到画布外→空白。
    painter.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, text)
    painter.end()
    return pm


def _cached_line(text: str, family: str, px: int, weight: int, color: str, tracking: float = 0.0):
    if not text:
        return QPixmap()          # PySide6 的 setPixmap 不接受 None
    dpr = _device_dpr()
    k = _GLYPH_CACHE.key(text, family=family, px=px, bold=bool(weight >= 600),
                         color=color, dpr=dpr) + (weight, tracking)
    return _GLYPH_CACHE.get_or_render(k, lambda: _render_line(text, family, px, weight, color, dpr, tracking))


class JaNameCard(QWidget):
    """三行名字卡：罗马音(小) / 日语(正常) / 中文(略小但大于罗马音)。

    字号恒满足 roma < zh < ja，缩放只改 base_size 一处。
    揭晓时一次性 setText 三行；滚动期间 set_rolling() 只显示中文，不闪三行。
    """

    # 苹果风字号层级（用户定）：0.6 : 1 : 0.75（罗马音 : 日语 : 中文）
    # 旧值 0.45/0.70 —— 假名行之前几乎撑满卡片，三行层级对比过强；新值更均衡、克制。
    RATIO_ZH = 0.75
    RATIO_ROMA = 0.60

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
        # Apple 深色 token（design-md/apple）：on-dark / body-muted / ink-muted-48。
        # 唯一强调色只给交互元素 —— 文字行纯灰阶层级，无第二色相。
        r, z, j = self.sizes()
        fam = jp_family()
        self._roma.setPixmap(_cached_line(roma, "DejaVu Sans", r, 400, "#7a7a7a"))
        self._ja.setPixmap(_cached_line(ja, fam, j, 600, "#ffffff", -0.37))
        self._zh.setPixmap(_cached_line(zh, fam, z, 400, "#cccccc"))
        self._roma.setVisible(bool(roma))
        self._ja.setVisible(bool(ja))
