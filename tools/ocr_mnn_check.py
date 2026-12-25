"""轻量 C++ OCR 后端胶水回归测试（合成 CLI 输出，不依赖真实模型/照片）。"""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _HERE)
sys.path.insert(0, _ROOT)

from _encoding import utf8_output  # noqa: E402

utf8_output()

from _settings_isolation import isolate_settings  # noqa: E402

isolate_settings()

failures = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def main() -> int:
    from ocr import mnn_backend

    names = ["测试甲", "测试乙", "测试丙", "测试丁", "测试戊"]

    # 1) 组件缺失时明确报错
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["OCR_MNN_BIN"] = os.path.join(tmp, "missing_cli")
        os.environ["OCR_MNN_MODEL"] = os.path.join(tmp, "missing.mnn")
        os.environ["OCR_MNN_DICT"] = os.path.join(tmp, "missing.txt")
        check("availability false when binaries missing", not mnn_backend.available())
        try:
            mnn_backend.recognize_groups(["/tmp/a.jpg"], names)
            check("missing component raises OcrUnavailable", False)
        except mnn_backend.OcrUnavailable:
            check("missing component raises OcrUnavailable", True)

        # 2) 假 CLI 返回固定 JSON，验证解析与名单下标映射
        cli = os.path.join(tmp, "fake_cli")
        model = os.path.join(tmp, "m.mnn")
        dictionary = os.path.join(tmp, "d.txt")
        payload = {
            "windows": 12,
            "rss_mb": 29,
            "ms": 120,
            "groups": [["测试甲", "测试乙"], ["测试戊"], ["不存在的名字"]],
            "hits": [{"name": "测试甲", "group": 1, "score": -0.3, "margin": 9.0,
                      "page": 0, "box": [10, 20, 100, 60]}],
            "rejected": ["测试丁"],
        }
        if os.name == "nt":
            with open(cli, "w", encoding="utf-8") as fh:
                fh.write(f"@echo off\necho {json.dumps(payload, ensure_ascii=False)}\n")
        else:
            with open(cli, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\n" + f"cat <<'JSON'\n{json.dumps(payload, ensure_ascii=False)}\nJSON\n")
            os.chmod(cli, os.stat(cli).st_mode | stat.S_IXUSR)
        for p in (model, dictionary):
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("x")
        os.environ["OCR_MNN_BIN"] = cli
        os.environ["OCR_MNN_MODEL"] = model
        os.environ["OCR_MNN_DICT"] = dictionary
        check("availability true with all files", mnn_backend.available())
        result = mnn_backend.recognize_groups(["/tmp/a.jpg"], names)
        check("group 1 mapped to roster indices", result.groups.get(1) == [0, 1], str(result.groups))
        check("group 2 mapped", result.groups.get(2) == [4], str(result.groups))
        check("unknown name dropped", all(i < len(names) for g in result.groups.values() for i in g))
        check("rejected listed as unmatched", result.unmatched == ["测试丁"], str(result.unmatched))
        check("raw_lines kept for review", result.raw_lines == ["测试甲"])

    for key in ("OCR_MNN_BIN", "OCR_MNN_MODEL", "OCR_MNN_DICT"):
        os.environ.pop(key, None)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
