<h2 align="center">班级多用教学辅助终端 — Windows 7 专用版</h2>

<p align="center">
  面向课堂教学的悬浮式随机点名 + 小组积分工具<br>
  <b>不遮挡课件、不抢焦点、不退出 PPT 全屏放映</b>，就能完成抽人、连抽和小组加减分。
</p>

<p align="center">
  <a href="#chinese"><img alt="中文版" src="https://img.shields.io/badge/README-中文-red?style=flat-square"></a>
  <a href="#english"><img alt="English" src="https://img.shields.io/badge/README-English-blue?style=flat-square"></a>
  <a href="README-ja.md"><img alt="日本語" src="https://img.shields.io/badge/README-日本語-green?style=flat-square"></a>
</p>

<p align="center">
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%207%20SP1%20x64-blue">
  <img alt="python" src="https://img.shields.io/badge/python-3.8-3776AB">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.0--legacy-blue">
  <img alt="license" src="https://img.shields.io/badge/license-Apache%202.0-blue">
  <img alt="PySide2" src="https://img.shields.io/badge/PySide2-LGPLv3-orange">
</p>

> **这条分支是给 Windows 7 老机准备的。**
> 主线（`main`）要求 Windows 10 / macOS 11 以上，装不了就别用主线。
> 需要 Win7 版请看本分支的 [Release 页面](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/v1.0.0-legacy)。

---

<a id="chinese"></a>

# 中文

<p align="right"><a href="#english">English version ↓</a></p>

## 这是什么

课堂用的悬浮点名工具：右侧一个不挡课件的小球，点一下抽人，弹窗揭晓；
右键可以连抽 2–10 人；还有一个小组积分面板，分数由原生模块加密签名后写入事件链。

## 相对主线砍了什么

为了在 Windows 7 上跑得动，这版**砍掉了下面这些**（其余功能一致）：

| 砍掉的 | 原因 |
| --- | --- |
| **拍照 OCR 抽名**（PP-OCRv4 + MNN 原生推理） | 需要 AVX 指令集，Win7 老机普遍没有 |
| **花名册表格导入**（TXT / CSV / XLSX / XLS） | openpyxl / xlrd 在 Win7 上的新版本已不再支持 |
| **抽取历史记录**（Model/View 重构后的历史面板） | 纯新功能，老机不需要 |
| **简体中文 CJK 字体**（NotoSansCJKsc） | 体积大；日文名三行卡仍需要，保留 |
| **读音查询命令行工具**（`reading_tools/lookup_reading.py`） | 开发辅助工具，不是课堂功能 |
| **macOS 安装包** | 这条分支只发 Windows |

技术栈随之降级：**Python 3.8 + PySide2 5.15**（主线是 Python 3.10+ + PySide6）。
主线的 Windows 10 / macOS 版本功能更全，新机器请用主线。

## 安装

下载 [Release v1.0.0-legacy](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/v1.0.0-legacy)：

- `ClassManageSystem-1.0.0-legacy-Setup.exe` —— 安装包，**按用户安装，不需要管理员权限**（适合被管控的教室机）
- `ClassManageSystem-1.0.0-legacy-portable.zip` —— 解压即用

安装包在安装前会先删掉旧的运行时目录，保证全量替换；
你的 `Data/`、名单、积分记录都不会被动。

## 运行要求

- Windows 7 SP1 x64
- 需安装 **KB2999226**（Universal C Runtime，Win7 必需）
- 磁盘约 400 MB（Qt 运行时较肥）；内存占用与主线同量级

## 已知限制

- 只有 Windows 版，没有 macOS 包
- 不支持拍照抽名；名单请用文本方式录入
- 不支持表格导入

## 许可

程序本体 Apache-2.0；随包分发的原生模块（`cmd_sign.exe` / `cmd_verify.exe`）
适用其自带的专有许可，见安装目录下的 `native\LICENSE`。
第三方组件见 `THIRD-PARTY-NOTICES.md`。

---

<a id="english"></a>

# English

<p align="right"><a href="#chinese">中文版 ↑</a></p>

## What this is

A floating random-picker for classrooms: a small ball that never covers your slides,
click to pick a name, right-click to draw 2–10 at once, plus a group points panel.
Scores are encrypted and signed by the native module before being appended to an event chain.

## What was cut compared to `main`

To run on Windows 7, this build **drops the following** (everything else matches `main`):

- **Photo OCR name picking** (PP-OCRv4 + MNN native inference) — needs AVX, which most
  Windows 7 machines do not have
- **Roster spreadsheet import** (TXT / CSV / XLSX / XLS) — current openpyxl / xlrd releases
  no longer support Windows 7
- **Pick history panel** (the Model/View rewrite) — a newer feature
- **Simplified-Chinese CJK font** (NotoSansCJKsc) — large; the Japanese font is kept
- **The reading-lookup CLI** (`reading_tools/lookup_reading.py`) — a developer tool
- **The macOS build** — this branch ships Windows only

The stack is downgraded accordingly: **Python 3.8 + PySide2 5.15** (main uses Python 3.10+ / PySide6).
For Windows 10 / macOS, use `main` — it has the full feature set.

## Install

Grab it from [Release v1.0.0-legacy](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/v1.0.0-legacy):

- `ClassManageSystem-1.0.0-legacy-Setup.exe` — installer, **per-user, no admin rights required**
- `ClassManageSystem-1.0.0-legacy-portable.zip` — unzip and run

The installer removes the old runtime directory first so the upgrade is complete;
your `Data/`, name lists and score history are never touched.

## Requirements

- Windows 7 SP1 x64
- **KB2999226** (Universal C Runtime — mandatory on Windows 7)
- ~400 MB disk; memory footprint is comparable to `main`

## Known limitations

- Windows only — no macOS build
- No photo/OCR picking; enter names as text
- No spreadsheet import

## Licence

The application is Apache-2.0. The bundled native modules (`cmd_sign.exe` / `cmd_verify.exe`)
are covered by their own proprietary licence — see `native\LICENSE` in the install directory.
Third-party components are listed in `THIRD-PARTY-NOTICES.md`.

---

<p align="center">
  <sub>本页中英双语 · This page is bilingual — 点上方徽章切换 / use the badges above to switch · 日本語版另见 README-ja.md</sub>
</p>
