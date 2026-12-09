"""tools/pull_ja_data.py —— 构建期拉开源汉字音读数据，生成随包只读表。

教室机零联网：只在开发机 / CI 上跑一次，产物随 --onedir 整目录发走::

    python tools/pull_ja_data.py

数据源（固定版本，可复现；不追 latest，跟 native_manifest 同脾气）::

    https://cdn.jsdelivr.net/gh/dahlia/unihan-json@gh-pages/12.1.0/
        kJapaneseOn.json        Unicode Unihan 音读（大写赫本式罗马字）
        kTraditionalVariant.json  简 -> 繁（乐 -> 樂）
        kZVariant.json          日体新旧字（楽 -> 樂）

数据遵循 Unicode License v3，见生成的 UNICODE-LICENSE.txt。
teacher_picks.json 是老师已确认的少数多音字读法，脚本不覆盖已存在的文件。
name_reading_fixes.json 是从 KANJIDIC2 交叉验证出的 3 条读音结论（只取事实，
不含其数据），surname_readings.json 是 100 常见姓氏的日语定型读音，
reading_bridge.json 是多音字词源桥表。这些人工整理的文件脚本都不覆盖。
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "data"
BASE = "https://cdn.jsdelivr.net/gh/dahlia/unihan-json@gh-pages/12.1.0/"
PROPS = ("kJapaneseOn", "kTraditionalVariant", "kZVariant")

# 老师表单里已确认的读音（Unihan 给多候选时钉一个）。不进程序，放数据文件。
TEACHER_PICKS = {"樂": "RAKU", "楽": "RAKU", "燃": "NEN"}

# 从 KANJIDIC2 (EDRDG, CC BY-SA 4.0) 交叉验证出的人名用字读音。
# 只取读音结论这一事实（姓氏在日语人名里的常规读法），不复制其数据表/字段：
# 事实不受著作权保护，KANJIDIC2 原表不随包分发，故 SA 不触发。
NAME_READING_FIXES = {"劉": "RYUU", "石": "SEKI", "莫": "BAKU"}
READING_FIXES_SOURCE = {
    "file": "name_reading_fixes.json",
    "note": ("仅含 3 条读音结论（劉=RYUU、石=SEKI、莫=BAKU），经 KANJIDIC2 交叉验证得出。"
             "只采用读音事实本身，未复制 KANJIDIC2 的任何表/字段；读音对应关系属事实，"
             "不受著作权保护。KANJIDIC2 由 EDRDG 发布，CC BY-SA 4.0，"
             "原始来源 https://www.edrdg.org/kanjidic/kanjidic2.xml.gz 。"),
    "source": "KANJIDIC2 (EDRDG)",
    "source_license": "CC BY-SA 4.0",
    "source_url": "https://www.edrdg.org/kanjidic/kanjidic2.xml.gz",
}
SURNAME_READINGS_SOURCE = {
    "file": "surname_readings.json",
    "note": ("100 个常见中文姓氏的日语定型读音（汉音优先），罗马字拼写归一到 Unihan 体系。"
             "读音为语言事实，不受著作权保护；来源为公开姓氏读音对照表。"),
    "entries": 100,
    "source": "常见中国姓氏日语读音对照（公开资料整理）",
    "source_url": "https://m.renrendoc.com/d-16149357.html",
}


def fetch(name: str) -> tuple[bytes, str]:
    url = BASE + name + ".json"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    return raw, hashlib.sha256(raw).hexdigest()


def cp_to_char(value: str) -> str | None:
    """kZVariant 里是 'U+6A02'，转成实际字符。"""
    if value.startswith("U+"):
        try:
            return chr(int(value[2:], 16))
        except ValueError:
            return None
    return value or None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    sources = {}
    blobs = {}
    for prop in PROPS:
        raw, sha = fetch(prop)
        sources[prop] = {"url": BASE + prop + ".json", "sha256": sha,
                         "bytes": len(raw)}
        blobs[prop] = json.loads(raw)
        print(prop, len(raw), "bytes", sha[:12])

    on = {ch: list(vals) for ch, vals in blobs["kJapaneseOn"].items() if vals}
    (OUT / "ja_on.json").write_text(
        json.dumps(on, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print("ja_on.json:", len(on), "chars")

    variants: dict[str, list[str]] = {}
    for prop in ("kTraditionalVariant", "kZVariant"):
        for ch, vals in blobs[prop].items():
            if not vals:
                continue
            bucket = variants.setdefault(ch, [])
            for v in vals:
                c = cp_to_char(str(v))
                if c and c != ch and c not in bucket:
                    bucket.append(c)
    (OUT / "variant.json").write_text(
        json.dumps(variants, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print("variant.json:", len(variants), "chars")

    picks = OUT / "teacher_picks.json"
    if not picks.exists():          # 老师改过就别覆盖
        picks.write_text(
            json.dumps(TEACHER_PICKS, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print("teacher_picks.json: created")

    fixes = OUT / "name_reading_fixes.json"
    if not fixes.exists():          # 人工精选的修正，别覆盖
        fixes.write_text(
            json.dumps(NAME_READING_FIXES, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print("name_reading_fixes.json: created")

    # 人工整理的表：脚本只提醒，不覆盖
    for curated in ("surname_readings.json", "reading_bridge.json"):
        if not (OUT / curated).exists():
            print(f"WARN: {curated} missing; corresponding readings unavailable")

    source_doc = json.loads((OUT / "SOURCE.json").read_text(encoding="utf-8")) \
        if (OUT / "SOURCE.json").exists() else {}
    source_doc.update({
        "unicode_version": "12.1.0",
        "license": "Unicode License v3",
        "reading_fixes": READING_FIXES_SOURCE,
        "surname_readings": SURNAME_READINGS_SOURCE,
        "sources": sources,
    })
    (OUT / "SOURCE.json").write_text(
        json.dumps(source_doc, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT / "UNICODE-LICENSE.txt").write_text(
        "Data derived from the Unicode Unihan Database (12.1.0).\n"
        "© 1991-2019 Unicode, Inc.  Distributed under the Unicode License v3.\n"
        "https://www.unicode.org/license.txt\n"
        "Upstream JSON mirror: https://github.com/dahlia/unihan-json\n",
        encoding="utf-8",
    )
    print("wrote:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
