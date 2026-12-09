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

    (OUT / "SOURCE.json").write_text(
        json.dumps({"unicode_version": "12.1.0", "license": "Unicode License v3",
                    "sources": sources}, ensure_ascii=False, indent=2),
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
