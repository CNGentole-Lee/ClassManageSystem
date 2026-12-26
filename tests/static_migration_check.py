"""win7-legacy 静态迁移检查（第 1 层）。

本机 Python 3.14 即可跑，无 Qt 依赖。检查迁移是否做干净：
  - 无 PySide6 / shiboken6 残留
  - 无 .exec()（PySide2 用 exec_）
  - 无半透明 / 逐帧动画（方案③⑤）
  - 滚动路径无直接 setStyleSheet（方案②）
  - Python 3.8 语法兼容
  - 字体策略：保留完整 16MB 字体（方案④已废弃，老机无系统字体兜底）

用法：
    python win7-legacy/tests/static_migration_check.py

判题机风格：任一失败 exit 1，输出 [OK]/[FAIL] + 命中位置。
当前状态：实现尚未开始，本脚本预期 FAIL（这就是它的作用——守住闸门）。
"""

from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent
ROOT = LEGACY.parent

# 迁移后的源码目录：win7-legacy/src（从项目根复制而来、在 legacy 里改）
SRC_DIRS = [LEGACY / "src"]

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def py_files() -> list[Path]:
    out: list[Path] = []
    for d in SRC_DIRS:
        if d.is_dir():
            out.extend(sorted(d.rglob("*.py")))
    return out


def grep_sources(pattern: str, flags: int = 0) -> list[tuple[Path, int, str]]:
    rx = re.compile(pattern, flags)
    hits = []
    for p in py_files():
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if rx.search(line):
                hits.append((p, i, line.strip()))
    return hits


def main() -> int:
    files = py_files()
    print(f"== win7-legacy 静态迁移检查 ==")
    print(f"源码目录: {[str(d) for d in SRC_DIRS]}")
    print(f"Python 文件: {len(files)}")
    if not files:
        print("[FAIL] 未找到 legacy 源码——请先从项目根复制到 win7-legacy/src/")
        return 1

    # 1. 混栈残留
    hits = grep_sources(r"\b(?:from\s+PySide6|import\s+PySide6|import\s+shiboken6)\b")
    check("无 PySide6 / shiboken6 残留", not hits,
          f"{len(hits)} 处" + (f"，首例 {hits[0][0].name}:{hits[0][1]}" if hits else ""))

    # 2. exec() → exec_()（排除 exec_ 和其它对象的 exec）
    hits = grep_sources(r"\.exec\(\)")
    check("无 .exec()（PySide2 需 exec_）", not hits,
          f"{len(hits)} 处" + (f"，首例 {hits[0][0].name}:{hits[0][1]}" if hits else ""))

    # 3. 方案③：半透明必须扔掉
    hits = grep_sources(r"WA_TranslucentBackground")
    check("无半透明异形窗口（方案③）", not hits,
          f"{len(hits)} 处" + (f"，首例 {hits[0][0].name}:{hits[0][1]}" if hits else ""))

    # 4. 方案⑤：逐帧动画必须换 3 帧
    hits = grep_sources(r"\bQPropertyAnimation\b|\bQEasingCurve\b")
    check("无逐帧动画（方案⑤）", not hits,
          f"{len(hits)} 处" + (f"，首例 {hits[0][0].name}:{hits[0][1]}" if hits else ""))

    # 5. 方案②：滚动期间的样式必须走缓存入口（脏标记）。
    #    判定：_style_rolling/_style_final 里不能有内联样式字符串；
    #    且必须存在 _cached_qss 与 _apply_label_style 两个缓存入口。
    dp = LEGACY / "src" / "namepicker" / "draw_popup.py"
    dp_text = dp.read_text(encoding="utf-8") if dp.is_file() else ""
    has_cache_entry = "_cached_qss" in dp_text and "_apply_label_style" in dp_text
    inline_styles = []
    for fn in ("_style_rolling", "_style_final"):
        marker = f"def {fn}"
        if marker in dp_text:
            seg = dp_text.split(marker, 1)[1].split("\n    def ", 1)[0]
            if "setStyleSheet" in seg:
                inline_styles.append(fn)
    check("滚动样式走缓存入口（方案②）", has_cache_entry and not inline_styles,
          f"缓存入口={'有' if has_cache_entry else '无'}"
          + (f"，内联样式残留={inline_styles}" if inline_styles else ""))

    # 6. Python 3.8 语法兼容（feature_version=(3,8)）
    syntax_bad = []
    for p in files:
        try:
            ast.parse(p.read_text(encoding="utf-8"), filename=str(p),
                      feature_version=(3, 8))
        except SyntaxError as exc:
            syntax_bad.append(f"{p.name}:{exc.lineno}: {exc.msg}")
    check("Python 3.8 语法兼容", not syntax_bad,
          f"检查 {len(files)} 个文件" + (f"，{len(syntax_bad)} 个失败：{syntax_bad[0]}" if syntax_bad else ""))

    # 7. 字体策略（方案④已废弃，2026-12-15 决策）：
    #    老机（Win7）没有系统 CJK 字体，16MB 自带字体是唯一兜底，不能裁剪。
    #    原方案"子集化省 ~5MB RAM"的前提（有系统字体可回退）不成立 —— 裁了就缺字。
    #    此处改为验证"完整字体仍在、未被 subset 替换"，守住这个决策不被误改回去。
    font_dir = LEGACY / "src" / "resources" / "fonts"
    big_fonts = list(font_dir.glob("NotoSansCJKjp-Regular.otf"))
    subset_fonts = list(font_dir.glob("*subset*.otf"))
    check("字体策略：保留完整 16MB 字体（方案④废弃，老机无系统字体兜底）",
          bool(big_fonts) and not subset_fonts,
          f"完整字体={[p.name for p in big_fonts]}, subset={[p.name for p in subset_fonts]}")

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
