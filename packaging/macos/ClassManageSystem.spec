# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置 —— macOS .app。

只能在 macOS 上执行（PyInstaller 不支持交叉编译）。用法：

    packaging/macos/build.command          # 双击即可
    # 或
    .conda/bin/python -m PyInstaller packaging/macos/ClassManageSystem.spec --noconfirm --clean

产物：dist/ClassManageSystem.app

说明：
- 打出来是**当前 CPU 架构**的原生程序（Apple Silicon 上是 arm64）。
  想同时兼容 Intel 需要 universal2 的 Python + PyQt5，本环境没有，故不做。
- PyInstaller 在 arm64 上会自动做 **ad-hoc 整包签名**（identity=None → `-`，不带
  hardened runtime）；没有 Apple 开发者证书、未公证。别人 Mac 首次打开：拖入
  「应用程序」→ 系统设置 → 隐私与安全性 → 仍要打开（macOS 15+ 右键打开已失效），
  或执行 xattr -dr com.apple.quarantine <app>。若提示「已损坏」说明签名/下载损坏。
- 程序是常驻托盘的工具，BUNDLE 里声明 LSUIElement=True：不占 Dock，
  只留菜单栏图标（与 Windows 版"悬浮球 + 托盘"的形态一致）。
"""

import os

APP_NAME = "ClassManageSystem"
DISPLAY_NAME = "班级多用教学辅助终端"


ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir, os.pardir))
ICON = os.path.join(SPECPATH, "app.icns")


def app_version() -> str:
    """版本号从 ui/about_dialog.py 读取，避免两处手工同步。"""
    import re
    source = os.path.join(ROOT, "ui", "about_dialog.py")
    try:
        with open(source, encoding="utf-8") as fh:
            match = re.search(r'^VERSION\s*=\s*"([^"]+)"', fh.read(), re.M)
        return match.group(1) if match else "0.0.0"
    except OSError:
        return "0.0.0"


VERSION = app_version()

_NATIVE_BINS = ("cmd_sign", "cmd_verify")
NATIVE_PAIRS = []
for _name in _NATIVE_BINS:
    _path = os.path.join(ROOT, "native", _name)
    if not os.path.isfile(_path):
        raise SystemExit(
            f"[x] native/{_name} is missing.\n    Build both: native/build_macos.sh")
    NATIVE_PAIRS.append((_path, "native"))

# 一键还原用的原始副本：BUNDLE 的 resources 不复制目录，
# 必须作为 data 文件逐个加入（落在 Resources/native，与二进制同名的 .gz）。
_BACKUP_DIR = os.path.join(ROOT, "namepicker", "native_backup")
_BACKUP_DATAS = []
if os.path.isdir(_BACKUP_DIR):
    for _name in sorted(os.listdir(_BACKUP_DIR)):
        if _name.endswith(".gz"):
            _BACKUP_DATAS.append((os.path.join(_BACKUP_DIR, _name), "native"))

# OCR 智能分组为内置功能：RapidOCR 模型 + onnxruntime 原生推理库通过动态导入加载，
# PyInstaller 静态分析看不到，必须 collect_all 显式收集 datas/binaries/hiddenimports。
from PyInstaller.utils.hooks import collect_all as _collect_all
_OCR_DATAS, _OCR_BINS, _OCR_HIDDEN = [], [], []
for _pkg in ("rapidocr", "onnxruntime", "openpyxl", "xlrd"):
    try:
        _d, _b, _h = _collect_all(_pkg)
    except Exception as _exc:
        raise SystemExit(
            f"[x] OCR dependency {_pkg} is missing: {_exc}\n"
            "    Install requirements first: pip install -r requirements.txt")
    _OCR_DATAS += _d; _OCR_BINS += _b; _OCR_HIDDEN += _h

# Apache-2.0 C++ 图像前端（ocr_native/bin/ocr_prep），随包分发；缺失时 Python 侧降级
_OCR_PREP = os.path.join(ROOT, "ocr_native", "bin", "ocr_prep")
_OCR_PREP_BINS = [(_OCR_PREP, "ocr_native/bin")] if os.path.isfile(_OCR_PREP) else []


a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=NATIVE_PAIRS + _OCR_BINS + _OCR_PREP_BINS,
    # 运行时不读取包内资源：名单由老师自选；配置/日志写在程序旁边，
    # 只读目录则回退到 ~/ClassTerminal2411。
    # 随包资源：LICENSE（Apache-2.0 全文）、NOTICE、第三方声明。
    # Apache-2.0 第 4(d) 条要求再分发时附带许可证与 NOTICE。
    datas=[
        # 构建信息：更新检查用它判断“本机是哪个构建”
        *([(os.path.join(ROOT, "build-info.txt"), ".")]
          if os.path.isfile(os.path.join(ROOT, "build-info.txt")) else []),
        (os.path.join(ROOT, "LICENSE"), "."),
        (os.path.join(ROOT, "NOTICE"), "."),
        (os.path.join(ROOT, "THIRD-PARTY-NOTICES.md"), "."),
        # 随包数据的许可证全文（合规底线：resources 即使漏放，声明也在包里）
        (os.path.join(ROOT, "resources", "fonts", "OFL-LICENSE.txt"), "."),
        (os.path.join(ROOT, "resources", "data", "UNICODE-LICENSE.txt"), "."),
        # 日语三行名读音数据与 CJK 字体：ja_name._data_dir() 从 .app 内的
        # resources/data 读；运行期按文件名加载，静态分析看不到，必须显式随包。
        (os.path.join(ROOT, "resources", "data"), "resources/data"),
        (os.path.join(ROOT, "resources", "fonts"), "resources/fonts"),
        # vendor 的 pypinyin 是动态 import（见 ja_name._get_pinyin），
        # PyInstaller 静态分析看不到，必须显式随包；含词库 JSON 与 MIT 许可证。
        (os.path.join(ROOT, "vendor", "pypinyin"), "vendor/pypinyin"),
    ] + _BACKUP_DATAS + _OCR_DATAS,
    # 拆包后 43 个模块在 data/core/infra/ui 四个顶层包里，而源码统一写
    # `from namepicker.xxx import`；namepicker/__init__.py 的 sys.modules 别名是
    # 运行期动态构造的，PyInstaller 静态分析看不到，必须显式列进 hiddenimports，
    # 否则冻结后的 app 启动即 ImportError（V5.1.0 冒烟测试真实踩到）。
    hiddenimports=[
        "data.atomic",
        "data.backup_store",
        "data.config_store",
        "data.crypto_utils",
        "data.guard",
        "data.integrity",
        "data.ledger",
        "data.log_store",
        "data.name_store",
        "data.native_bridge",
        "data.native_manifest",
        "data.sntp",
        "data.stats_store",
        "core.export_import",
        "core.history_model",
        "core.ja_mode",
        "core.name_engine",
        "core.name_sources",
        "core.profile_lang",
        "core.profiles",
        "core.roster_import",
        "core.wipe_service",
        "ocr.fusion",
        "ocr.grouping",
        "ocr.preprocess",
        "ocr.recognizer",
        "ocr.review_dialog",
        "infra.crash_log",
        "infra.i18n",
        "infra.paths",
        "infra.restart",
        "infra.single_instance",
        "infra.startup_log",
        "infra.updater",
        "ui.about_dialog",
        "ui.anim",
        "ui.dialogs",
        "ui.draw_popup",
        "ui.floating_ball",
        "ui.genie",
        "ui.glyph_cache",
        "ui.ja_name",
        "ui.legacy_dialog",
        "ui.macos_window",
        "ui.main_window",
        "ui.points_window",
        "ui.profile_dialog",
        "ui.theme",
        "ui.widgets",
        "ui.win_window",
        "ui.wipe_dialog",
    ] + _OCR_HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "unittest", "pydoc_data", "test", "lib2to3",
        "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore",
        "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
        "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
        "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning",
        "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort",
        "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
        "PySide6.QtXml", "PySide6.QtXmlPatterns", "PySide6.QtDBus",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,              # 窗口程序；出错看 crash.log
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,           # 跟随当前解释器架构
    codesign_identity=None,     # 不做签名（本机自用/课堂内分发足够）
    entitlements_file=None,
    icon=ICON if os.path.isfile(ICON) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)

# GPL-3.0 要求分发时附带许可证全文。
# 放两个位置：
#   1) Resources/LICENSE —— .app 包内部，「关于」窗口通过
#      sys._MEIPASS / Contents/Resources 都能找到，单拷贝 .app 也不缺；
#   2) .app 同级的 LICENSE —— 用户不打开包也能直接看到。
_BUNDLED_DOCS = ("LICENSE", "NOTICE", "THIRD-PARTY-NOTICES.md")
LICENSE_LIST = [
    (f"Resources/{name}", os.path.join(ROOT, name), "DATA")
    for name in _BUNDLED_DOCS
    if os.path.isfile(os.path.join(ROOT, name))
]
# 原生模块的专有许可（关于窗口的「原生模块」分页读取）
_NATIVE_LICENSE = os.path.join(ROOT, "native", "LICENSE")
if os.path.isfile(_NATIVE_LICENSE):
    LICENSE_LIST.append(("Resources/native/LICENSE", _NATIVE_LICENSE, "DATA"))

app = BUNDLE(
    coll,
    name=f"{APP_NAME}.app",
    resources=LICENSE_LIST,
    icon=ICON if os.path.isfile(ICON) else None,
    bundle_identifier="com.yourorg.classmanagesystem",
    info_plist={
        "CFBundleName": DISPLAY_NAME,
        "CFBundleDisplayName": DISPLAY_NAME,
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "NSHighResolutionCapable": True,
        # 常驻托盘工具：不占 Dock，只留菜单栏图标
        "LSUIElement": True,
        # 首次启动时 macOS 会弹这几类权限询问，这里给出用途说明
        "NSAppleEventsUsageDescription": "用于在课堂中切换到本程序窗口。",
    },
)
