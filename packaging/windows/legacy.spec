# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置 —— Windows 7 专用版（win7-legacy）。

只能在 Windows 上执行（PyInstaller 不支持交叉编译）。CI 里跑：
    pyinstaller packaging/windows/legacy.spec --noconfirm --clean

与主线 spec 的差别（都是被 Windows 7 逼出来的）：
  * Python 3.8 + PySide2（Win7 最高只到 Python 3.8 / Qt 5.15）
  * 入口是 src/main.py（legacy 分支是 src/ 布局，主线是扁平布局）
  * 资源在 src/resources（主线在根目录 resources/）
  * 没有 OCR 相关二进制：拍照识别整条链在 legacy 上被砍掉了

产物：dist/ClassManageSystem/（目录版，供 Inno Setup 打包）
"""

import os
import re

#: False = 单目录版本（目录 + 可替换的 Qt DLL），由 Inno Setup 打成安装包。
#: 目录模式是 LGPL 第 4(d) 条的要求：用户要能替换 Qt 库。
ONEFILE = False

APP_NAME = "ClassManageSystem"

#: legacy 发行号；与 tag / 资产名保持一致。
LEGACY_VERSION = "1.0.0-legacy"

ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir, os.pardir))
SRC = os.path.join(ROOT, "src")
ICON = os.path.join(SPECPATH, "app.ico")


def version_file() -> str:
    """把 version_info.txt 的版本号换成 legacy 版本号。"""
    parts = ("1", "0", "0", "0")
    ints = ", ".join(parts)
    dotted = ".".join(parts)

    template_path = os.path.join(SPECPATH, "version_info.txt")
    with open(template_path, encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r"filevers=\(\s*[\d,\s]+\)", f"filevers=({ints})", text)
    text = re.sub(r"prodvers=\(\s*[\d,\s]+\)", f"prodvers=({ints})", text)
    text = re.sub(r"StringStruct\('FileVersion',\s*'[^']*'\)",
                  f"StringStruct('FileVersion', '{dotted}')", text)
    text = re.sub(r"StringStruct\('ProductVersion',\s*'[^']*'\)",
                  f"StringStruct('ProductVersion', '{dotted}')", text)

    generated = os.path.join(SPECPATH, "version_info.generated.txt")
    with open(generated, "w", encoding="utf-8") as fh:
        fh.write(text)
    return generated


VERSION_FILE = version_file()

NATIVE_BINS = ("cmd_sign.exe", "cmd_verify.exe")


def require_native() -> list:
    """两个原生模块必须随包分发，否则程序只能以只读模式运行。"""
    pairs = []
    for name in NATIVE_BINS:
        path = os.path.join(SRC, "native", name)
        if not os.path.isfile(path):
            raise SystemExit(
                "[x] src/native/%s is missing.\n"
                "    这些二进制是为 Win7 / 无 AVX 机器预编译的，不要用主线的替代。" % name)
        pairs.append((path, "native"))
    return pairs


def resources() -> list:
    """随包资源：字体、读音表、许可证。"""
    data = [
        # 资源目录：src/resources → 运行时 resources/
        (os.path.join(SRC, "resources"), "resources"),
        # Apache-2.0 第 4(d) 条：再分发必须带许可证与 NOTICE
        (os.path.join(ROOT, "LICENSE"), "."),
        (os.path.join(ROOT, "NOTICE"), "."),
        (os.path.join(ROOT, "THIRD-PARTY-NOTICES.md"), "."),
        # 原生模块的专有许可：关于窗口的「原生模块」分页读它
        (os.path.join(SRC, "native", "LICENSE"), "native"),
        # 一键还原用的原始副本（gzip）
        (os.path.join(SRC, "namepicker", "native_backup"), "native"),
        # vendor 的 pypinyin 是动态 import（见 ja_name._get_pinyin），
        # PyInstaller 静态分析看不到，必须显式随包；含词库与 MIT 许可证。
        # 这里放的是 0.51.0（Python 3.8 兼容，词库是内联 .py，不依赖外部 JSON），
        # 不是主线的 0.55.0。故意不加 hiddenimports：让 pypinyin 只从这里的
        # 源码目录加载，词库与包版本必须一致。
        (os.path.join(SRC, "vendor", "pypinyin"), "vendor/pypinyin"),
    ]
    return data


a = Analysis(
    [os.path.join(SRC, "main.py")],
    pathex=[SRC],
    binaries=require_native(),
    datas=resources(),
    # 故意不加 hiddenimports：vendor/pypinyin 是动态 import（见 ja_name._get_pinyin），
    # 只能从上面的 datas 源码目录加载（词库是内联 .py，与包版本必须一致，
    # 塞进 PYZ 反而对不上）。PyInstaller 会对找不到的 pypinyin 报一个
    # "hidden import not found" 警告，属预期，不影响运行。
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "tkinter", "unittest", "pydoc_data", "test", "lib2to3",
        "numpy", "matplotlib", "PIL",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

if ONEFILE:
    exe = EXE(
        pyz, a.scripts, a.binaries, a.datas, [],
        name=APP_NAME,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,               # 不启用 UPX：最容易触发杀软误报
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=ICON if os.path.isfile(ICON) else None,
        version=VERSION_FILE if os.path.isfile(VERSION_FILE) else None,
    )
else:
    exe = EXE(
        pyz, a.scripts, [],
        exclude_binaries=True,
        name=APP_NAME,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        icon=ICON if os.path.isfile(ICON) else None,
        version=VERSION_FILE if os.path.isfile(VERSION_FILE) else None,
    )
    coll = COLLECT(
        exe, a.binaries, a.datas,
        strip=False,
        upx=False,
        name=APP_NAME,
    )


def _require_license() -> None:
    """许可证必须真的进了包（Apache-2.0 第 4(d) 条）。"""
    for extra in ("LICENSE", "NOTICE", "THIRD-PARTY-NOTICES.md"):
        path = os.path.join(ROOT, extra)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            raise SystemExit("[x] %s is missing or empty: %s" % (extra, path))
    print("[i] LICENSE/NOTICE bundled:", os.path.getsize(os.path.join(ROOT, "LICENSE")), "bytes")
    print("[i] legacy version:", LEGACY_VERSION)


_require_license()
