<a id="top"></a>

# Third-Party Notices / 第三方软件声明 / サードパーティ通知

> **文档导航 / ドキュメント一覧**
> [中文 / English 主文档](README.md) · [日本語版（AI 生成・未审核，以英文为准）](README-ja.md)
>
> 日本語ドキュメントは著者が日本語を理解しないため AI 生成・未レビューです。
> 正式版は英語版です。/ Japanese doc is AI-generated and unreviewed; English is authoritative.

本程序（班级多用教学辅助终端 / Class Management Terminal）以 Apache License 2.0
发布。运行时依赖下列第三方组件，它们各自保留原有许可证与版权。

This project is licensed under the Apache License 2.0. It depends on the
following third-party components, each retaining its own license and copyright.

本プログラムは Apache License 2.0 で公開されています。以下のサードパーティ
コンポーネントはそれぞれ元のライセンスと著作権を保持します。

---

## 运行时依赖 / Runtime dependencies

### PySide6

- 版本 / Version: 6.12.x
- 许可证 / License: **LGPL-3.0**（GNU Lesser General Public License v3）
- 版权 / Copyright: The Qt Company Ltd. and contributors
- 主页 / Homepage: https://www.qt.io/qt-for-python
- 说明：本程序以**动态链接**方式使用 PySide6 与 Qt，安装目录下的 Qt 库
  （`_internal/Qt*.dll`、`Contents/Frameworks/Qt*.framework`）是独立文件，
  **用户可以替换**，符合 LGPL v3 第 4(d) 条。
  This application links PySide6/Qt **dynamically**; the Qt libraries are
  separate files under `_internal/` (Windows) or `Contents/Frameworks` (macOS)
  and can be replaced by the user, as required by LGPL v3 section 4(d).

### Qt 6

- 版本 / Version: 6.12.x
- 许可证 / License: **LGPL-3.0**
- 版权 / Copyright: The Qt Company Ltd. and contributors
- 主页 / Homepage: https://www.qt.io/

### shiboken6

- 版本 / Version: 6.12.x
- 许可证 / License: **LGPL-3.0**
- 版权 / Copyright: The Qt Company Ltd. and contributors
- 主页 / Homepage: https://www.qt.io/qt-for-python

### cryptography

- 版本 / Version: 50.x
- 许可证 / License: **Apache-2.0 OR BSD-3-Clause**
- 版权 / Copyright: The Python Cryptographic Authority and individual contributors
- 主页 / Homepage: https://github.com/pyca/cryptography

### cffi

- 版本 / Version: 2.x
- 许可证 / License: **MIT-0**
- 版权 / Copyright: Armin Rigo, Maciej Fijalkowski and contributors
- 主页 / Homepage: https://github.com/python-cffi/cffi

### pycparser

- 版本 / Version: 3.x
- 许可证 / License: **BSD-3-Clause**
- 版权 / Copyright: Eli Bendersky and contributors
- 主页 / Homepage: https://github.com/eliben/pycparser

### pypinyin（随源码 vendor / vendored in source tree）

- 版本 / Version: 0.55.0
- 许可证 / License: **MIT**
- 版权 / Copyright: 2016 mozillazg, 闲耘 <hotoo.cn@gmail.com>
- 主页 / Homepage: https://github.com/mozillazg/python-pinyin
- 说明：源码原样 vendor 在 `vendor/pypinyin/`，用于日语三行名的中文多音字
  语义判定。MIT 许可证全文见 `vendor/pypinyin/LICENSE.txt`。不从 pip 安装，
  教室机零联网也能运行。
  Vendored verbatim under `vendor/pypinyin/` for Chinese polyphone
  disambiguation in the Japanese name cards. Full MIT text is in
  `vendor/pypinyin/LICENSE.txt`. No pip install required at runtime.

### libsodium

- 版本 / Version: 由 native 模块静态链接 / statically linked into the native module
- 许可证 / License: **ISC**
- 版权 / Copyright: Frank Denis and contributors
- 主页 / Homepage: https://libsodium.org/
- 说明：仅存在于私有 native 模块中；该模块随程序分发，但源码不公开。
  Only present inside the proprietary native module, which is shipped in binary
  form only.

### Python

- 版本 / Version: 3.14.x（打包时随附解释器 / bundled by PyInstaller）
- 许可证 / License: **PSF-2.0**（Python Software Foundation License）
- 版权 / Copyright: Python Software Foundation
- 主页 / Homepage: https://www.python.org/

---

## 随包依赖 / Bundled dependencies（OCR 智能分组，随程序内置）

### MNN

- 版本 / Version: 3.6.0
- 许可证 / License: **Apache-2.0**
- 版权 / Copyright: Alibaba Group and MNN contributors
- 主页 / Homepage: https://github.com/alibaba/MNN
- 说明：内置「OCR 识别分组」的轻量推理引擎（仅加载 PP-OCRv4 rec int8 识别模型，
  不加载检测模型）；随程序打包，离线运行，不上传任何数据。
  Native inference engine for built-in OCR grouping (recognition only, no detector);
  bundled and fully offline, no data is uploaded.

### PP-OCRv4 rec (int8 权重)

- 许可证 / License: **Apache-2.0**
- 版权 / Copyright: PaddleOCR Authors / Baidu, Inc.
- 主页 / Homepage: https://github.com/PaddlePaddle/PaddleOCR
- 说明：名单约束识别模型（`rec_w8a.mnn` + `ppocr_keys_v1.txt`），随程序打包离线运行。
  Roster-constrained recognition model bundled with the app, fully offline.

### libjpeg-turbo

- 版本 / Version: 3.1.0
- 许可证 / License: **BSD-3-Clause / IJG / libjpeg-turbo**
- 主页 / Homepage: https://github.com/libjpeg-turbo/libjpeg-turbo
- 说明：JPEG 缩放解码，静态链接进原生 OCR 组件 `ocr_mnn_cli`（Windows 由 Zig 本地交叉编译）。
  Statically linked into the native `ocr_mnn_cli` component for scaled JPEG decoding.

### openpyxl

- 许可证 / License: **MIT**
- 版权 / Copyright: Eric Gazoni, Charlie Clark and contributors
- 主页 / Homepage: https://openpyxl.readthedocs.io/
- 说明：一次导入 `.xlsx` 名单表格，随程序打包。

### xlrd

- 版本 / Version: 2.0.x
- 许可证 / License: **BSD-2-Clause**
- 版权 / Copyright: Stephen John Machin and contributors
- 主页 / Homepage: https://github.com/python-excel/xlrd
- 说明：一次导入旧版 `.xls` 名单表格，随程序打包。

### ocr_native / ocr_prep（本项目自有代码）

- 许可证 / License: **Apache-2.0**（与本项目主许可证一致）
- 说明：`ocr_native/` 是本项目自研的 C++17 图像前端，纯标准库实现，按
  `image`（PGM 读写）/ `integral`（积分图）/ `filters`（去横线、局部对比度、自适应二值化、
  2× 放大）/ `pipeline`（多 pass 编排）/ `main`（CLI）分层，附 C++ 单元测试；
  源码开源，随包仅发布编译产物。

---

## 随包数据 / Bundled data（非代码，但随程序分发）

### Noto Sans CJK SC / JP 字体

- 版本 / Version: Sans2.004
- 许可证 / License: **SIL Open Font License 1.1**
- 版权 / Copyright: Google Inc. and the Noto Project authors
- 主页 / Homepage: https://github.com/notofonts/noto-cjk
- 文件 / Files: `resources/fonts/NotoSansCJKsc-Regular.otf`（主 / primary）、
  `resources/fonts/NotoSansCJKjp-Regular.otf`（兜底 / fallback）
- 说明：日语三行名卡片的假名/汉字字形（SC 字形优先、JP 兜底）；许可证全文随附在
  `resources/fonts/OFL-LICENSE.txt`。字体仅随程序分发，不单独售卖；
  修改版不得使用保留字体名（见 OFL 条款）。
  Bundled for the Japanese name cards (SC primary, JP fallback). Full OFL text is in
  `resources/fonts/OFL-LICENSE.txt`.

### Unicode Unihan 音读数据

- 版本 / Version: Unihan 12.1.0
- 许可证 / License: **Unicode License v3**
- 版权 / Copyright: 1991-2019 Unicode, Inc.
- 主页 / Homepage: https://www.unicode.org/
- 文件 / Files: `resources/data/ja_on.json`、`variant.json`
- 说明：汉字音读与字形归一表的来源，由 `tools/pull_ja_data.py` 生成；
  许可证全文在 `resources/data/UNICODE-LICENSE.txt`。
  Source of the kanji on-readings and variant tables; full text in
  `resources/data/UNICODE-LICENSE.txt`.

### 自建读音数据 / Self-compiled reading tables

以下三份表只含**读音与词源对应关系**（语言事实，不受著作权保护），
未复制任何第三方数据表；来源与依据逐条记录在 `resources/data/SOURCE.json`：

- `surname_readings.json` —— 100 常见姓氏的日语定型读音（汉音优先），
  参考公开姓氏读音对照表整理；
- `name_reading_fixes.json` —— 少数人名用字读音，经 KANJIDIC2（EDRDG，
  CC BY-SA 4.0）交叉验证，只取读音结论本身，原表未随包分发；
- `reading_bridge.json` —— 多音字"中文读音→日语音读"的词源桥表，
  由 Unihan 音读与中古切韵反切交叉核对得出。

These tables contain only linguistic facts (readings / etymology), not
copyrightable data; provenance is recorded per-entry in
`resources/data/SOURCE.json`.

---

## 构建期工具 / Build-time tools（不随程序分发 / not distributed）

### PyInstaller

- 许可证 / License: GPL-2.0 **with a special exception** that permits building and
  distributing proprietary/commercial applications
- 主页 / Homepage: https://pyinstaller.org/
- 说明：仅用于打包，其代码不进入最终产物（bootloader 例外条款允许分发）。
  Used only to package; its code is not part of the application, and the
  bootloader exception explicitly permits redistribution of bundled apps.

---

## 商标 / Trademarks

"Qt" and the Qt logo are trademarks of The Qt Company Ltd.
"Python" is a trademark of the Python Software Foundation.
本程序与上述公司无隶属关系，也未获其背书。
This project is not affiliated with, or endorsed by, those companies.

---

## 许可证全文 / Full license texts

- Apache License 2.0: https://www.apache.org/licenses/LICENSE-2.0
- LGPL v3: https://www.gnu.org/licenses/lgpl-3.0.html
- MIT: https://opensource.org/license/mit
- MIT-0: https://opensource.org/license/mit-0
- BSD-3-Clause: https://opensource.org/license/bsd-3-clause
- ISC: https://opensource.org/license/isc-license-txt
- PSF-2.0: https://docs.python.org/3/license.html
- SIL Open Font License 1.1: https://openfontlicense.org/open-font-license-official-text/
- Unicode License v3: https://www.unicode.org/license.txt

随程序分发的许可证全文文件：
  `LICENSE`（Apache-2.0）、`vendor/pypinyin/LICENSE.txt`（MIT）、
  `resources/fonts/OFL-LICENSE.txt`（SIL OFL 1.1）、
  `resources/data/UNICODE-LICENSE.txt`（Unicode License v3）。
其余许可证文本可从上述链接获取。
Full license texts bundled with the app: `LICENSE` (Apache-2.0),
`vendor/pypinyin/LICENSE.txt` (MIT), `resources/fonts/OFL-LICENSE.txt`
(SIL OFL 1.1), `resources/data/UNICODE-LICENSE.txt` (Unicode License v3).
The remaining license texts are available at the links above.

---

<p align="right">
  <a href="README.md">中文 / English 主文档</a> ·
  <a href="README-ja.md">日本語版（AI 生成・未审核，以英文为准）</a> ·
  <a href="#top">回到顶部 ↑</a>
</p>
