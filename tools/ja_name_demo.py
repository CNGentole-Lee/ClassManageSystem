"""tools/ja_name_demo.py —— 日语三行卡 offscreen 自测 + 出图。

跑法（教室机不需要装任何东西，这里只是 CI/开发环境）::

    QT_QPA_PLATFORM=offscreen python tools/ja_name_demo.py

断言：
  * 凌天乐 / 李俊燃 由「翻译法 + pull 数据」复现老师给的三行，不是查硬编码表；
  * 程序里不出现任何中文人名（全量表在 resources/data/ja_on.json）；
  * 字号恒 roma < zh < ja；未收录名字回退中文单行。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from namepicker.ja_name import JaNameCard, jp_family, translate

OUT = Path("/data/workspace/ja_name_preview.png")
EXPECT = {
    "凌天乐": ("Ryoo Tenraku", "りょうてんらく", "凌天乐"),
    "李俊燃": ("Ri Shunnen", "りしゅんねん", "李俊燃"),
}
DEMO: list[tuple[str, int]] = [
    ("凌天乐", 40), ("李俊燃", 40), ("凌天乐", 26),
    ("张三", 40),   # 全量表：普通中文名也自动出三行，零老师工作量
    ("〇", 40),     # 真·查不到音读 -> 回退中文单行
]


def main() -> int:
    # 翻译法在程序里，名字表不在程序里
    src = (ROOT / "namepicker" / "ja_name.py").read_text(encoding="utf-8")
    for name in EXPECT:
        assert name not in src, f"名字被硬编码进程序了: {name}"
    print("assert 0 hardcoded names in ja_name.py: PASS")

    for name, want in EXPECT.items():
        got = translate(name)
        print(f"rule: {name} -> {got}")
        assert got == want, f"{name}: got {got}, want {want}"
    print("assert teacher examples reproduced by rule: PASS")
    assert translate("〇") == ("", "", "〇"), "missing-reading fallback broken"
    print("assert missing-reading -> Chinese-only fallback: PASS")

    # 语义判定：同一个「乐」字在不同词/名里按中文读音判出不同日语读音
    SEMANTIC = {
        "音乐": "おんがく",      # yue -> GAKU（音乐词源）
        "声乐": "せいがく",      # yue -> GAKU
        "欢乐": "かんらく",      # le  -> RAKU（欢乐词源）
        "天乐": "てんらく",      # le  -> RAKU
        "乐天": "らくてん",      # le  -> RAKU
    }
    for word, want_kana in SEMANTIC.items():
        got = translate(word)[1]
        assert got == want_kana, f"semantic {word}: got {got}, want {want_kana}"
    print(f"assert {len(SEMANTIC)} semantic polyphone cases: PASS")
    # 语义判定不能破坏已有正确样本与非桥表字
    assert translate("凌天乐")[1] == "りょうてんらく"
    assert translate("重庆")[1] == "ちょうけい"
    print("assert semantic judgement preserves other names: PASS")

    # 姓氏表：100 常见姓的日语定型读音是主力数据源。
    from namepicker.ja_name import _tables, _on_of, _to_kana
    on, variants, picks, surnames, fixes, _bridge = _tables()
    assert surnames, "surname_readings.json not loaded"
    for ch, want in surnames.items():
        assert _on_of(ch) == want, f"surname {ch}: got {_on_of(ch)}, want {want}"
        assert translate(ch)[1] == _to_kana(want), f"surname {ch} not rendered"
    print(f"assert {len(surnames)} surname readings applied: PASS")
    # 数据修正表：必须是 Unihan 候选里真实存在的读音；老师钉的仍优先。
    assert fixes, "name_reading_fixes.json not loaded"
    for ch, want in fixes.items():
        assert want in on.get(ch, []), f"fix {ch}={want} not a valid Unihan reading"
    for ch, want in picks.items():    # 老师钉的最高优先
        base = "樂" if ch == "楽" else ch
        assert _on_of(base) == want, f"teacher pick {ch} lost priority"
    print("assert teacher picks keep priority over surname/fix tables: PASS")
    # 修正值必须落在 Unihan 候选内：保证上游换数据后钉不存在的读音会被忽略。
    # _tables 是 lru_cache，改它返回的字典对象即可，不要 cache_clear（会重读文件）。
    on["測試"] = ["ALPHA"]
    fixes["測試"] = "OMEGA"
    assert _on_of("測試") == "ALPHA", "invalid fix must be ignored"
    del on["測試"], fixes["測試"]
    print("assert invalid reading fix is ignored: PASS")

    app = QApplication([])
    root = QWidget()
    root.setFixedSize(680, 540)
    root.setStyleSheet("QWidget{background:#191923;}")
    lay = QVBoxLayout(root)
    lay.setContentsMargins(24, 14, 24, 14)
    lay.setSpacing(4)
    title = QLabel("日本語モード / 三行名前カード")
    title.setAlignment(Qt.AlignCenter)
    title.setStyleSheet(
        'QLabel{color:#FFD700;font-family:"DejaVu Sans";font-size:16px;}'
    )
    lay.addWidget(title)

    for name, base in DEMO:
        card = JaNameCard(name, base)
        card.setFixedHeight(round(base * 2.4))
        lay.addWidget(card)
        roma, ja, zh = translate(name)
        r, z, j = card.sizes()
        ok = (not roma) or (r < z < j)
        print(f"{name} base={base} -> "
              f"roma={roma or '(none)'} | ja={ja or '(none)'} | zh={zh}")
        print(f"    sizes roma={r} zh={z} ja={j}  "
              f"assert roma<zh<ja: {'PASS' if ok else 'FAIL'}")
        assert ok
    print("jp font family:", jp_family())
    root.show()
    app.processEvents()
    root.grab().save(str(OUT))
    print("saved:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
