<h2 align="center">班级多用教学辅助终端</h2>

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
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%2010%2B%20%7C%20macOS%2011%2B-blue">
  <img alt="python" src="https://img.shields.io/badge/python-3.10%2B-3776AB">
  <img alt="version" src="https://img.shields.io/badge/version-5.2.1-blue">
  <img alt="license" src="https://img.shields.io/badge/license-Apache%202.0-blue">
  <img alt="PySide6" src="https://img.shields.io/badge/PySide6-LGPLv3-orange">
</p>

> ## ⚠️ 升级到 4.0 必读：旧数据需要手动重新录入
>
> **4.0 的事件链结构与 3.x 不兼容**：3.x 把组名和分数存在全局，4.0 全部搬进了
> 「课堂预设」。为了不破坏原始数据，程序**不会改写旧链**——检测到 3.x 数据时会提示
> 「旧版本数据无法读取」，并把原文件原样留在 `Data/ledger.esc`。
>
> **你需要做的**：打开「预设」，按旧 `config.ini` 里的组名和分数**手动重新录入一次**。
> 名单（`.txt`）会正常保留，只有组名与分数需要重录。这是唯一一次性的升级成本。
> 启动时会弹出**中英双语说明**（关闭按钮 10 秒后才可用），且**只弹一次**，不会反复打扰。
>
> ⚠️ **English**: The 4.0 event-chain format is **not compatible with 3.x** (3.x stored
> group names and scores globally; 4.0 moves everything into classroom profiles). The old
> chain is **never rewritten** — the app reports "data from an older version (3.x)" and
> keeps the original file at `Data/ledger.esc`. **You must manually re-enter the group
> names and scores under Profiles** using the values from your old `config.ini`. The name
> list (`.txt`) is preserved; only names and scores need re-entering. One-time upgrade cost.
> On startup a **bilingual notice** appears (Close unlocks after 10 seconds) — **once only**.

<p align="center">
  <img src="docs/images/floating-ball.png" alt="Floating ball" width="620">
</p>

<p align="center">
  <sub>本页中英双语 · This page is bilingual — 点上方徽章切换 / use the badges above to switch · 日本語版另见 README-ja.md</sub>
</p>

---

<a id="chinese"></a>

# 中文

<p align="right"><a href="#english">English version ↓</a></p>

## 安装

**下载：[Release V5.2.1](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/V5.2.1)** —— 点进去选对应系统的文件：

- [ClassManageSystem-5.2.1-Setup.exe](https://github.com/CNGentole-Lee/ClassManageSystem/releases/download/V5.2.1/ClassManageSystem-5.2.1-Setup.exe) —— Windows 安装包，按用户安装，不需要管理员权限
- [ClassManageSystem-5.2.1-portable.zip](https://github.com/CNGentole-Lee/ClassManageSystem/releases/download/V5.2.1/ClassManageSystem-5.2.1-portable.zip) —— Windows 解压即用
- [ClassManageSystem-5.2.1-macos.dmg](https://github.com/CNGentole-Lee/ClassManageSystem/releases/download/V5.2.1/ClassManageSystem-5.2.1-macos.dmg) —— macOS 安装包，打开后把应用拖进「应用程序」

## 运行要求

- Windows 10 及以上 / macOS 11 及以上
- Windows 7 老机请用：[ClassManageSystem v1.0.0-win7welcome](https://github.com/CNGentole-Lee/ClassManageSystem-win7-legacy/releases/tag/v1.0.0-win7welcome) →

## 目录

- [安装](#安装)
- [截图](#截图)
- [它解决什么问题](#它解决什么问题)
- [功能特性](#功能特性)
- [快速开始](#快速开始)
- [使用说明](#使用说明)
- [界面与动效（实测数据）](#界面与动效实测数据)
- [界面语言（中文 / English / 日本語）](#zh-language)
- [数据与安全](#数据与安全)
- [核心设计：为什么不用纯随机](#核心设计为什么不用纯随机)
- [跨平台支持](#跨平台支持)
- [打包](#打包)
- [项目结构](#项目结构)
- [测试](#测试)
- [开发注意事项](#开发注意事项)
- [常见问题](#常见问题)
- [已知限制](#已知限制)
- [许可证](#许可证)

---

## 截图

> 下面的图由 `python tools/make_screenshots.py` 直接抓取真实控件生成，界面改动后重跑一次即可同步，不是手绘示意图。
> 全部按 **4K 分辨率**（`QT_SCALE_FACTOR=4`，offscreen 下亦可生成）渲染，圆角 + 柔和投影的 Apple 风输出，与教室白板的颗粒度对齐。三语（中文 / English / 日本語）各有独立截图。

### 小组积分面板

单击卡片展开操作按钮，双击组名重命名，支持撤销与快捷键。底栏「操作日志」是日志的唯一入口。

![积分面板](docs/images/points-panel.png)

### 操作日志

每次积分变动自动记录一条，加密存储、只增不减、可自动回档。只读，不可编辑。
每条记录同时保存中英两版：

| 中文                                  | English                                         |
| ----------------------------------- | ----------------------------------------------- |
| ![操作日志](docs/images/log-viewer.png) | ![Operation log](docs/images/log-viewer-en.png) |

### 悬浮球

![悬浮球](docs/images/floating-ball.png)

### 抽选结果弹窗

连抽只弹一个窗口，多个名字同时滚动、一起揭晓。揭晓后按人数停留：1~2 人 5 秒、
3~6 人 20 秒、7 人以上 60 秒，期间显示倒计时，点醒目的 `✕` 可随时手动关闭——
长名单念完再关，不用急着回面板。

![结果弹窗](docs/images/draw-popup.png)

### 关于：版本与许可证

版本号、版权、不担保声明，以及可直接滚动的 Apache-2.0 许可证全文。

![关于](docs/images/about-dialog.png)

### 彻底重置：选择清空范围

组名 / 积分 / 长期公平记录 / 抽取历史可分别勾选，点「重置」后再二次确认。

![彻底重置](docs/images/wipe-dialog.png)

### 管理面板

名单加载、冷却倒计时、抽取历史、开机自启动、托盘入口。

![管理面板](docs/images/main-window.png)

### 深色模式

界面跟随系统外观（**仅 macOS 已实测自动跟随**）。Windows 下 Qt 实际返回的调色板仍为浅色，
不会自动跟随系统深色（程序未做注册表 / `colorScheme` 主动检测）；可用下方环境变量强制开启。
无论哪一档，都不是把浅色主题硬套一遍：
卡片、按钮、表格、日志区都有各自的深色配色，文字与背景保持足够对比度。
也可用环境变量强制预览：`CLASSMANAGE_THEME=dark python main.py`。

| 积分面板                                         | 操作日志                                       |
| -------------------------------------------- | ------------------------------------------ |
| ![深色积分面板](docs/images/points-panel-dark.png) | ![深色操作日志](docs/images/log-viewer-dark.png) |

| 抽签结果弹窗                                     | 悬浮球                                          |
| ------------------------------------------ | -------------------------------------------- |
| ![深色抽签弹窗](docs/images/draw-popup-dark.png) | ![深色悬浮球](docs/images/floating-ball-dark.png) |

![深色管理面板](docs/images/main-window-dark.png)

---

## 它解决什么问题

在小组合作学习、课堂竞赛、随机点名、任务分配这类场景里，老师经常需要：

- 随机抽一个人回答问题；
- 一次抽 2~10 人做分组活动或任务分配；
- 给各学习小组加/减分，记录课堂表现；
- **在 PPT 全屏放映中完成以上操作，不退出课件、不切屏、不打断讲课**。

程序默认以一颗 50×50 的悬浮球停在屏幕右侧：双击抽人，右键连抽 / 开积分面板 / 开管理面板。所有关键窗口置顶但不抢焦点，弹窗自动关闭，关闭积分面板也不会退出程序 —— 老师可以一直留在 PPT 全屏里，像用遥控器一样完成课堂互动。

### 核心特点

| 特点         | 说明                                                                                         |
| ---------- | ------------------------------------------------------------------------------------------ |
| **不挡课件**   | 悬浮球只有 50×50，默认贴屏幕右侧边缘，可拖到任意位置                                                              |
| **无需退出课件** | 悬浮球强制置顶（Windows 用 `SetWindowPos(HWND_TOPMOST)`；macOS 设置 NSWindow 层级与 Space 行为），可覆盖在 PPT 之上 |
| **不抢焦点**   | 悬浮球与弹窗使用 `Qt.WindowDoesNotAcceptFocus`，不打断键盘输入与 PPT 操作                                     |
| **公平抽选**   | 不是 `random.choice`，而是「加权少抽优先 + 每人冷却」，长期看每人被抽次数更均衡                                          |
| **积分防篡改**  | AES-256-GCM 加密 + 三级自动回档，学生改文件改不动分数                                                         |
| **常驻托盘**   | 关闭主窗口/积分面板都不退出，只有托盘菜单「退出」才结束进程                                                             |

---

## 功能特性

> **4.0 主要变动**：① **课堂预设**——一门课一套组数/组名/分数/抽取次数，切换即整套换掉；
> ② **抽取次数按预设存进事件链**，不再写明文 `stats.ini`；③ **切语言重启改为当场强杀旧进程**，
> 杜绝托盘里中/英两个实例并存；④ **切预设时积分面板立即刷新分数**（组数相同也会刷新）。
> 详见下方「课堂预设」「界面语言」两节及顶部升级告警。

### 课堂操作（不打断讲课）

- 双击悬浮球 → 抽 1 人；右键 → 连抽 2~10 人 / 积分管理 / 打开管理面板。
- 揭晓前有滚动动画（1.8 秒），结果弹窗居中、带醒目的 `✕` 和倒计时；
  揭晓后按人数停留 5s / 20s / 60s（1~2 / 3~6 / 7+ 人），可随时手动关闭。
- 连抽只弹一个窗口，多个名字同时滚动、一起揭晓。
- 悬浮球与弹窗都不抢焦点。

### 学习小组积分

- 组数由当前预设决定（首次启动默认 6 组，可设 1~24 组）；每组一张卡片。
- 单击展开 `-1 / +1 / +2 / +3`；双击组名重命名；右键清零本组。
- 支持 `Ctrl+Z` 撤销；快捷键 `1/2/3/4` 对应 `-1/+1/+2/+3`。
- 分数以加密签名的事件链（`Data/ledger.esc`）为准，重启不丢；
  被改坏、被删掉或被换回旧文件都会自动检测并恢复。
- 每次积分变动自动写入加密操作日志，底栏「操作日志」按钮只读查看；
  日志每条同时保存中英两版，切换语言后历史记录依然可读。
- 「彻底重置」会先弹出**选择清空范围**的对话框：组名 / 积分 / 长期公平记录 /
  抽取历史可分别勾选，确认后再二次确认，避免误伤不需要清的数据。
- 4.0 起改组数**不再清空分数**：`1..N` 的槽位就地保留，新加的组从 0 开始。
  组数归 0 表示这门课不启用小组制（积分面板会说明原因并拒绝打开）。

### 公平抽选

- 「加权少抽优先」：历史累计被抽次数越少，权重越高。
- 最近被抽中的人临时降权，避免连庄。
- 长期次数按预设存进事件链（与分数同一套加密签名），重启仍生效、各门课互不干扰；
  旧版明文 `stats.ini` 只在首次运行时迁移一次，之后即删除。
- 课前「清空历史」只清历史与冷却，保留长期次数；只有「彻底重置」才清零长期次数。

### 管理面板：名单与冷却

- 名单来源：一次导入 `.txt` / `.csv` / `.xlsx` / `.xls`（自动识别「姓名」列），按名称存进 `names.ini` 持久快照；可保存多份并用字符串标签切换，原文件移动/删除也不会丢名单或静默变成 1~99。也可按数字范围生成（默认 1~99）。
- 名单列表显示冷却倒计时，冷却中的学生变灰。
- 抽取历史表、每人冷却时间（1~60 分钟，默认 10）。
- 开机自启动开关（Windows 写注册表 Run 项；macOS 写 LaunchAgent）。
- 托盘菜单：显示主窗口 / 积分管理 / 抽取名字 / 彻底重置 / 退出。

---

## 快速开始

### 环境要求

- Windows 10 及以上（主要目标平台）、macOS 11 及以上。**不提供 Linux 版本**（无 ELF 二进制，长期搁置）。
- Python 3.10+、PySide6、cryptography（仅源码运行需要）。
- **Windows 7 用户请走 legacy 分支**：主线要求 Win10+，装不上。
  Win7 专用版（`v1.0.0-win7welcome`，Python 3.8 + PySide2，无 AVX 也能跑）在这里下载：
  [ClassManageSystem v1.0.0-win7welcome（Win7）](https://github.com/CNGentole-Lee/ClassManageSystem-win7-legacy/releases/tag/v1.0.0-win7welcome) —— 相对主线砍掉了拍照 OCR 抽名、花名册表格导入与抽取历史面板，
  其余功能一致，详见该分支的 [三语 README](https://github.com/CNGentole-Lee/ClassManageSystem-win7-legacy)。
- **原生模块** `native/cmd_sign` 与 `native/cmd_verify`（Windows 加 `.exe`）：源码运行时必须存在，
  否则程序降级为「只读 + 状态栏提示」，不会崩溃。二进制随程序发布，无需自行构建。

```bash
pip install -r requirements.txt
```

### 源码运行

```bash
python main.py
```

不想留控制台窗口：

```bash
pythonw main.py          # Windows：pythonw 不弹控制台
```

macOS 直接 `python main.py` 即可；想做成双击启动的程序见 [打包](#打包)。

首次启动会在程序目录旁生成加密配置；没有历史名单时会自动生成 1~99 的数字名单。

### 下载可运行版本

> ### 🍎 macOS 用户注意事项（首次打开必读）
> **先安装**：双击 DMG，把 `ClassManageSystem.app` **拖进「应用程序」**（安装窗口右侧的 Applications 文件夹图标）。
> 不要直接在 DMG /「下载」目录里运行——那样程序会被系统挂到临时只读位置，数据目录和开机自启都会去错地方。
>
> **首次打开被拦是正常的**：macOS 版做了 ad-hoc 整包签名（没有 Apple 开发者证书、未公证，但签名完整），
> 第一次双击会弹「**Apple 无法验证“ClassManageSystem”是否包含恶意软件**」或「**无法验证开发者**」：
> 1. 在弹窗点「**完成**」（不要点「移到废纸篓」）；
> 2. 打开 **系统设置 → 隐私与安全性**，滚到「安全性」区域，点「**仍要打开**」并确认。
>    （macOS 15 起右键 → 打开已失效，必须走这里；旧版系统也可以用终端：
>    `xattr -dr com.apple.quarantine /Applications/ClassManageSystem.app`）
> 3. 批准一次后，今后双击即可正常打开。
>
> **两个注意**：
> - 如果提示的是「**无法验证** / **无法检查是否包含恶意软件**」→ 按上面 1-2 步「仍要打开」即可，**绝不要点「移到废纸篓」**；
> - 如果提示「**已损坏，你应该将它移到废纸篓**」→ 说明下载包不完整或签名被破坏，请**重新下载 DMG**，不要保留损坏的副本。
> - 每次升级到新版本后首次打开需要再批准一次（旧版本只要之前放行过就不会再拦）。

当前版本 **5.2.1**（`ui/about_dialog.py` 的 `VERSION = "5.2.1"`）。

在 **GitHub Releases** 下载（若尚未发布，见 [打包](#打包) 自行构建）。

> **版本号规则**：`X.Y.Z` —— 小修 `Z+1`；中等更新 `Y+1, Z=0`；大更新 `X+1, Y=Z=0`。
> 发版用 `V{版本号}` 当 tag；改版本时三语 README、`VERSION`、截图与发布说明要同步。

> **5.2.0 更新要点**：
> ① **OCR 识别分组换用轻量 C++ 引擎**：以 PP-OCRv4 rec（MNN int8 权重，仅识别、无检测模型）
> 替换原 Python 推理路径，自研切行 / 滑窗 / 名单约束 CTC / 版面分组全部在 `ocr_mnn/` 原生实现；
> 识别进程峰值 RSS 约 30 MiB，不 import rapidocr / onnxruntime；Windows 二进制由 Zig 本地预编译，
> CI 不再编 C++。公示弹窗与「不自动关闭、不硬塞」原则不变。
> ② **名单持久化 `names.ini`**：一次导入 `.txt/.csv/.xlsx/.xls` 并按标签保存多份快照，
> 原文件移动/删除不再丢名单或静默变成 1~99；仍支持按数字范围生成。
> ③ **修复**：预设从大名单切到小名单再切回不再截断名单/清空分组；OCR 跨页组号保持全局；
> 打包补齐 `ocr_mnn` 原生组件、PP-OCRv4 rec int8 模型与 openpyxl / xlrd，开机即用。
> ④ **维护**：`ocr_mnn` 的本地预编译资产（macOS / Windows 二进制与模型）随仓库提交，
> Windows 二进制由 Zig 本地交叉编译、SHA-256 固定在 `data/ocr_mnn_manifest.py`；
> CI 不编 C++。全套回归测试当前 24 项。

---

## 使用说明

### 悬浮球：操作方式

| 操作   | 效果                                              |
| ---- | ----------------------------------------------- |
| 左键双击 | 抽 1 个人                                          |
| 左键拖动 | 移动悬浮球                                           |
| 右键   | 菜单：连抽 2~10 人 / 积分管理 / 预设 / 日语三行名 / 打开管理面板 / 抽取名字 / 彻底重置 / 关于 / 退出 |
| 抽中时  | 短暂闪金色                                           |

### 积分面板

| 操作              | 效果                       |
| --------------- | ------------------------ |
| 单击卡片            | 展开操作按钮                   |
| 双击组名            | 重命名                      |
| 右键卡片            | 清零本组积分                   |
| `Ctrl+Z`        | 撤销最近一次加减分                |
| `1 / 2 / 3 / 4` | `-1 / +1 / +2 / +3`      |
| 「全部清零」          | 所有小组归零（不可撤销）             |
| 「操作日志」          | 打开只读日志查看器（唯一入口，中英双语逐条显示，默认只看当前预设） |

> **4.0 起组数由「预设」决定**，面板上的「小组数量...」按钮已删除：
> 一门课一个预设（化学课 4 组、语文课 0 组），组数、组名、分数、抽取次数
> 各自独立。改组数请到悬浮球 → 预设。

小组名支持任意长度的名字（外国人名可能几十个字符）：卡片和抽选弹窗会按宽度
自动省略显示「…」，完整名字放在 tooltip 里，鼠标悬停可见；抽选弹窗还会先缩小
字号、再把窗口宽度限制在屏幕内，不会把名字顶出屏幕。

![长名字与英文默认组名](docs/images/long-names-en.png)

上图同时展示了英文模式下的默认组名：只改过名字的小组显示自定义名，
没改过的显示 `Group 4/5/6`。

### 课堂预设：一门课一套数据（4.0）

悬浮球右键 → 预设，可以为每门课建一个预设：

```
化学课   4 组   组名：雄鹰组…   分数：+5…   抽取次数：各算各的
语文课   0 组   不启用小组制（积分面板打不开，会提示原因）
```

- **组数、组名、分数、抽取次数都跟着预设走**，切预设就是整套换掉，
  化学课抽过的次数不会跑到语文课去。
- 预设只活在事件链里（与分数同一套签名与加密），**不产生文件**；
  导出 / 导入会把所有预设连同组名、分数、次数一起搬走。
- 首次启动会自动建一个 6 组的默认预设，开箱即可计分；
  之后删光了也不会再长回来（那是你的选择，不是 bug）。
- 预设窗口里改完点「保存」才写链，误点不会产生事件。
- **学号模式**：预设里勾选「使用学号模式」并填人数，这个预设就用 1..N 的学号名单，
  切过去自动生效；不勾则沿用绑定的外部名单，其他分组逻辑不变。
- **OCR 识别分组**（内置功能，5.1 起内置、5.2 增强，开箱即用）：预设窗口的「OCR 识别分组」按钮可**一次
  多选手写分组照片**，按页序合并组号，与当前名单一一对应：
  - **轻量原生识别器（5.2 换用）**：`ocr_mnn/` 以 PP-OCRv4 rec（MNN int8 权重，仅识别、
    不加载检测模型）配合自研切行、去横线、三宽滑窗、名单约束 CTC 与版面行距分组，
    全部在原生 C++ 完成；实测两页手写样图 32/32 分对组、0 错组，峰值 RSS 约 30 MiB。
  - **名单约束 + 唯一分配**：只在当前名单里做受限 CTC 打分，每人只进一组；
    得分达标但落在组带外的结果留作未分组交公示，不硬塞、不跨组猜测。
  - **名单切换不截断（5.2 修复）**：从大人数预设切到小人数预设再切回，名单与已分组不会
    再被清零/变成未分组。
  - **公示不自动关**：识别后弹窗列出每组名单与未识别的人，**不会自动关闭**，
    必须老师当场核对；点「采用」只填入表格，再点「保存」才写链。
  - **失败不硬塞**：识别不出或看不清的人保留「未分组」，并在公示里单独列出。
  - **离线不上传**：PP-OCRv4 rec int8 模型与 `ocr_mnn` 原生组件随安装包离线运行，照片不上传任何服务器。
  - **无需选装**：原生识别组件（`ocr_mnn`）与 openpyxl / xlrd 随安装包内置，Python 侧无需
    rapidocr / onnxruntime。许可与归属见 `THIRD-PARTY-NOTICES.md`。

> **升级到 4.0 前请先看一眼这行**：4.0 的链结构与 3.x 不兼容
> （旧版把组名/分数存在全局，4.0 全部搬进预设）。旧链不会被改写，
> 程序会提示「检测到旧版本（3.x）的数据」，此时请按 `config.ini` 里的
> 组名与分数在「预设」里重新录入一次。原文件始终保留在 `Data/ledger.esc`。

### 管理面板：各项设置

- 「名单来源」：一次导入 `.txt/.csv/.xlsx/.xls` 并命名保存到 `names.ini`（可保存多份、按标签切换）；或按数字范围生成；「重置为学号」恢复默认 1~99。
- 「每人冷却」：1~60 分钟。
- 「开机自启动」：写入当前用户的自启动项。
- 「隐藏悬浮球」：临时隐藏/显示悬浮球。
- 「清空历史」：清空抽取历史与冷却，**保留**长期公平计数。
- 「关于」：版本、版权、不担保声明与 Apache-2.0 许可证全文，并注明原生模块为闭源交付物（All Rights Reserved）、第三方组件（Qt 等）的许可证（托盘菜单与悬浮球右键里也有）。
  版本号是**单一来源**：只改 `ui/about_dialog.py` 的 `VERSION` 一处即可：
  - Windows 打包时 spec 会把 `version_info.txt` 模板里的版本号替换掉，生成
    `version_info.generated.txt` 再交给 PyInstaller（模板不再手改）；
  - macOS 打包时 spec 直接读取 `VERSION`，填进 `CFBundleShortVersionString` / `CFBundleVersion`。
- 托盘「彻底重置...」：先弹出范围选择框，组名 / 积分 / 长期公平记录 / 抽取历史可分别勾选，
  再二次确认后才清空所选项目。
- 「关于」窗口是**非模态**的：打开许可证时仍可双击悬浮球抽人；抽选结果会盖在它上面。
  （Apache-2.0 只要求许可证可查看，不要求阻塞整个程序。）
- 重置会**校验写盘**：若磁盘写入失败（Windows 上文件被占用/只读时 `os.replace` 会失败），
  会弹出「重置没有完全生效」并给出系统原因，界面回退到磁盘上的真实数据，不再假装成功。

## 界面与动效（实测数据）

所有微交互按 Apple HIG 节奏实现，参数全部实测校准（实现：`anim.py` / `genie.py` / `glyph_cache.py`）：

| 交互 | 参数 | 实现 |
| --- | --- | --- |
| 按压缩放 | 0.95 · 按下 110ms OutCubic / 松开 180ms OutBack 回弹 | QStyle 自绘 + painter transform，静止态零开销 |
| 分数 CountUp | 350ms OutCubic，连续点击从动画当前值续走不跳变 | 自定义 Property（`shownScore`）+ QPropertyAnimation 350ms |
| 面板收起 / 打开 | Dock Genie：逐列连续变形 480ms（贝塞尔弧线甩鞭 + OutBack 过冲回落）+ 悬浮球接收脉冲 1.14→1.0 | 位图列级 warp，全局/逐列双重 smoothstep（两端零速，无突跳） |
| 抽选揭晓 | 滚动末 6 tick 间隔 60→150ms 渐增收束；卡片 220ms OutCubic 淡入 + 40ms/张 stagger | 位图缓存渲染 |
| 日语三行名 | roma 0.6x / kana 1.0x / zh 0.75x 字号层级，字形缓存命中渲染 | glyph cache |

**Genie 吸入动画要点**（`genie.py`）：真窗口立即隐藏不挡交互，覆盖窗点击穿透；
悬浮球隐藏 / 未注册时自动降级为普通关闭；首帧像素级对位（内容区矩形 + DPR 换算，
`frameGeometry` 与 `grab()` 口径差实测达 124×64px——不校准则起手必然突跳）。

**动效帧率实测**（offscreen + 真机验证）：

| 场景 | 实测 |
| --- | --- |
| 滚动渲染单帧 `_apply` | 0.0049ms（中位）——字形缓存命中率 99.5% |
| 6 卡 × 180 帧滚动 | 0.0259ms/帧（旧实现 0.3ms/帧 → **约 12×**） |
| 积分面板 100 连击（含动画 + 落盘） | 单次事件处理 ≤0.9ms，无 UI 冻结 |

### 性能实测（真实数据链，非理论值）

| 场景 | 实测 |
| --- | --- |
| 加分端到端（链 145 条 · 日志 400 条 · 3 副本 + 配置落盘） | 稳态 **5.0ms** / 首次 13.5ms（建 checkpoint） |
| 无 checkpoint 全链重放 | ~0.08ms/条 → 1000 条链 ≈80ms（这就是 checkpoint 的存在意义） |
| serve 常驻 native 进程 | 省每次 fork/exec ≈2.2ms；**看门狗超时自动降级**一次性调用——UI 线程绝不因 native 卡死 |
| 操作日志 | LG3 块追加，同步写主文件 + `.bak`（≤400 条）；hidden 副本用脏标记延迟到读取前/退出补写 |

**复杂度证明**（对应下表 O(1)/O(log n) 的依据）：加分只追加签名记录 + 读约 1KB
checkpoint（`_ck_usable` 用 `anchor.chain_size` 做 O(1) 信任判断）；MMR 追加
O(log n)；checkpoint 失效自动退回 O(n) 重放并重建——**正确性不依赖快路径**，
快路径只是性能优化。

---

<a id="zh-language"></a>

## 界面语言（中文 / English / 日本語）

界面、对话框、托盘/悬浮球菜单全部支持**三语**，切换**立即生效、无需重启**。

- **切换方式**：管理面板底栏的语言下拉框（`中文` / `English` / `日本語`）。
  选中即热切换——所有常驻窗口用 `retranslate()` 惰性求值 + 脏标记刷新，
  隐藏的窗口打标记、`showEvent` 时补刷，不做无用重绘；弹窗菜单/预设窗口
  每次现建，下次打开天然是新语言。**不弹「是否重启」询问**。
- **预设可绑定语言**：每个课堂预设可以单独设语言（跟随全局 / 中文 / English /
  日本語），切预设即切界面语言，不用每次回设置里改。
- **默认值**：首次运行跟随系统语言；之后以保存的选择为准。
- **临时覆盖**：`CLASSMANAGE_LANG=zh|en|ja` 环境变量，优先级最高，不写回设置
  （截图与自动化测试用）。
- **操作日志**：每条记录仍固定保存**中英两版**（长期留存、跨版本可比对，
  不随界面语言漂移），查看器里两行一起显示；界面是日语时日志依然可读。
- **默认组名跟随语言**：还叫默认名的小组会显示为当前语言的默认名
  （中文 `第一组…` / 英文 `Group 1…` / 日语 `第1组…`）；**老师自定义过的组名
  保持原样**，不会被切换语言改写。日志内容同样不会被改写。
- **语言存两份**：`config.dat` 的 `meta.language` 与 `QSettings` 各存一份。启动顺序为
  `CLASSMANAGE_LANG` 环境变量 > `config.dat` > `QSettings` > 系统语言。
  （缘由：Windows 上注册表可能被重定向或受权限限制，只靠 QSettings 会出现“切了没生效”。）
- **启动诊断**：配置同目录的 `startup.log` 记录每次启动的版本、是否 frozen、
  三个来源读到的语言与最终语言、单实例结果（最近 40 行，失败静默）。
- **重启机制仍保留**：`restart.py` 的立即重启/交接锁/强杀旧实例逻辑仍在
  （`main.py` 仍连接 `restart_requested`），供需要整体重启的场景使用；
  但**界面语言切换已不再走它**——热切换取代了"重启才生效"。

### 日语三行名模式

开启日语（界面选 `日本語`，或在预设里设日语）后，抽签卡片渲染成三行：
**罗马音（小） / 假名（正常） / 中文原名（略小）**，字号恒满足 罗马音 < 中文 < 假名。

- 无需输入法：老师只输中文名单，三行渲染时派生；教室机零联网。
- **多音字按语义判定**：整名交给 `pypinyin` 定中文读音，再经词源桥表选对应
  日语音读——「音乐」读 GAKU（音乐词源）、「欢乐/天乐」读 RAKU（欢乐词源）。
  同一个字在不同名字里能判出不同读音。
- 常见姓氏用定型读音表（100 姓，汉音优先）；其余字查 Unihan 音读表兜底。
- 查不到音读的字回退中文单行，不弹窗、不猜。
- 字体 `Noto Sans CJK SC`（主）与 `Noto Sans CJK JP`（兜底）（OFL-1.1）随包；数据源与许可见
  [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md) 与
  `resources/data/SOURCE.json`。

| 中文界面                                    | English UI                                               |
| --------------------------------------- | -------------------------------------------------------- |
| ![中文积分面板](docs/images/points-panel.png) | ![English points panel](docs/images/points-panel-en.png) |

![English full reset dialog](docs/images/wipe-dialog-en.png)

底栏右侧的下拉框就是语言开关：

![English main window with language selector](docs/images/main-window-en.png)

`tools/` 下的脚本统一输出英文，便于把日志贴到 issue 里。

---

## 数据与安全

数据分两套机制，**分数的权威来源是事件链，配置文件只是缓存**。

### 一、事件链（分数）

每次改分、改组名、改组数，都会先经原生模块 `cmd_sign` / `cmd_verify`：

```text
界面操作
  → 原生模块校验规则（组号 1..24、分数 ±100 万、组名长度）
  → 加密（XChaCha20-Poly1305）+ 计算链头（BLAKE2b-256）+ 签名（Ed25519）
  → 追加到 Data/ledger.esc
```

启动时读取加密的状态快照 `Data/checkpoint.bin`（派生缓存，约 1KB），直接得到每个
预设的组名与分数；快照缺失或链文件大小对不上时，自动退回整链验签重放并重建快照——
安全强度不变。`config.dat` 只存界面偏好（语言等），不再保存分数。

| 文件 / 位置                                 | 角色                  |
| --------------------------------------- | ------------------- |
| `Data/ledger.esc`                       | 事件链，base64 行，只追加不覆盖 |
| `Data/checkpoint.bin`                   | 加密状态快照（派生缓存，可删；下次自动重建） |
| `Data/anchor.json`                      | 基准：链曾经到过第几条、链头是什么   |
| `~/.cache/classmanage/<哈希>/anchor.json` | 同一基准的隐藏副本           |
| `~/.cache/classmanage/<哈希>/ledger.esc`  | 安全副本，用于自动恢复         |
| `native/cmd_sign` / `native/cmd_verify`（Windows 加 `.exe`） | 原生模块：签名 / 验签 / 加解密 / 链状态 |

**能挡住什么**（均为实测）：

| 攻击                 | 结果                      |
| ------------------ | ----------------------- |
| 改任意一条记录            | 验签失败，拒绝加载               |
| 删掉中间几条             | 序号断裂，拒绝加载               |
| 用旧文件覆盖 `Data/`     | 链比基准短 → 从安全副本自动恢复       |
| 删空 `Data/`         | 判定被删 → 从安全副本自动恢复        |
| 连 `config.dat` 一起换 | 仍然被基准发现（基准不在 `Data/` 里） |
| 把数据拷到别的电脑          | 机器指纹不同，验签失败             |
| 读源码找改分接口           | 规则在原生模块里，接口只接受“加几分” |

**挡不住什么**（边界）：

- 连 `~/.cache` 一起还原的**完整快照**（需要知道三处位置，属于蓄意伪造）；
- 在教室电脑上**循环调用合法接口**加很多分（会留下 N 条带时间戳的签名事件，
  一眼可辨，且删不掉）。

### 二、配置文件（界面偏好 + 分数/组名缓存）

界面语言等偏好按四级容灾逐级回退。组名与分数的**权威来源是第一部分的事件链**，
这里的 `config.dat` / `config.ini` 只保留一份缓存与查看副本，启动时会被链重放结果覆盖：

| 文件 / 位置          | 角色                                     | 程序行为       |
| ---------------- | -------------------------------------- | ---------- |
| `config.dat`     | 加密主文件（AES-256-GCM）                     | 读 + 写      |
| `config.dat.bak` | 同目录加密备份                                | 读（回档）+ 写   |
| `QSettings` 隐蔽备份 | Windows 注册表 / macOS plist（`QSettings` 自带跨平台后端） | 读（回档）+ 写   |
| `config.ini`     | 明文查看副本                                 | **只写，永不读** |

```text
config.dat → config.dat.bak → QSettings 隐蔽备份 → 旧版明文（一次性迁移）→ 默认值
```

任何一级读成功，都会把前面的副本重新写一遍（自动修复）。

### `config.dat` / `config.dat.bak`

- 内容为 `nonce(12B) + 密文 + GCM tag(16B)`，用记事本打开是乱码；
- **其中 `score_*` 只是缓存**：启动时会被事件链重放结果覆盖，单独改它无效；
- GCM 是认证加密：改任何一个字节，解密必然失败，程序随即回档到下一级副本。

### 密钥

**两套独立的密钥：**

| 用途                    | 位置 / 来源                              | 谁能看到       |
| --------------------- | ------------------------------------ | ---------- |
| 配置文件 `config.dat`     | `~/.classmanage_key`（32 字节，权限 `600`） | Python 侧   |
| 事件链 `Data/ledger.esc` | 机器指纹派生，只存在于原生模块进程内存           | Python 拿不到 |

事件链的密钥 = `BLAKE2b(机器 UUID ‖ 用户目录 ‖ 编译期盐)`，再由它派生加密钥与签名种子；
进程退出即清零。把数据拷到别的电脑（或换用户），派生出的密钥不同，验签必然失败。

配置文件密钥的行为：

- 首次运行自动生成 32 字节密钥到 `~/.classmanage_key`（macOS/Linux 权限 `600`）；
- 不硬编码在源码里，随用户账户隔离；
- 密钥文件写不进去时程序不会崩，会降级为「本次运行临时密钥」并把原因记在
  `crypto_utils.key_error()` 里（可用 `tools/config_crypto_check.py` 排查）。

### `config.ini`（查看副本）

每次保存重新生成，首行是 `# 仅供查看，修改无效`。**程序从不读取它**，手工改它不会影响分数，想改请用界面。

### `QSettings` 隐蔽备份

同一份密文再存一份到系统级位置，学生不易找到、也不好删：

```text
Windows : HKCU\Software\YourOrg\ClassManageSystem
macOS   : ~/Library/Preferences/com.YourOrg.ClassManageSystem.plist
```

用 `QSettings` 而非 `winreg`，一套代码在 Windows/macOS 下通用，不会 `ModuleNotFoundError`。
写入失败静默忽略，绝不影响主流程。（源码还保留了 Linux 的 `~/.config` 分支作为
防御性兼容，但项目不发布 Linux 二进制、不提供官方支持。）

### `points_log.dat`（操作日志）

- 自动记录：加/减分、撤销、清零本组、全部清零、改组数、彻底重置；
- 分数没变化时不记录；组名重命名不记录（不是积分变动）；
- **只增不减**：最多保留最近 400 条（`seq` 是历史累计条数并持续增长），因此
  「哪份副本的 `seq` 最大就用哪份」—— 拿旧密文覆盖主文件这种**回滚式篡改**也会被自动修回；
- 「彻底重置」不清空日志，只追加一条标记：审计记录不能靠一个按钮抹掉；
- 磁盘上**没有明文副本**，唯一查看入口是积分面板的「操作日志」按钮；
- 每条记录存 `(时间, 中文, English)` 三元组，旧版纯文本记录也能继续读取
  （英文侧留空，只显示原文）。

### 抽取次数（4.0 起存进事件链）

长期抽取次数是公平加权的依据，4.0 起**按预设存在事件链里**（`Data/ledger.esc`），
与分数同一套签名、加密、单调时间戳——磁盘上不再有明文 `stats.ini`。
链上按「名单下标 + 累计次数」记录，不存姓名：名单里改个错别字仍然对得上。

- **按预设独立**：化学课抽过谁与语文课无关，切预设就是整套次数换掉。
- **清空历史不碰它**：课前「清空历史」只清历史与冷却，次数保留，加权不会退化成每节课独立随机；
  只有「彻底重置」勾选「长期公平记录」才清零。
- **旧明文只迁移一次**：3.x 的 `stats.ini` 在首次运行时读入链并随即删除，
  之后程序不再读它，手改它也不会影响结果。

> 迁移期间若链写不进去（名单下标没对齐），程序会**明确报错**而不是静默丢次数——
> 宁可当场说清楚，也不让老师以为"保存成功"却一条没写。

### `crash.log`

与配置同目录，记录 Python traceback 与原生崩溃，最多 200 条。**0 字节表示没有崩溃**。

### `startup.log`

与配置同目录，**只为诊断启动/重启问题**：每次启动追加几行（版本、是否 frozen、
是否由「立即重启」拉起、环境变量/`config.dat`/`QSettings` 三种来源读到的语言、
最终生效语言、单实例是否抢到、重启是否成功），只保留最近 40 行。
不参与任何业务判断，写入失败一律静默；`.gitignore` 已忽略该文件。

### 数据放在哪

配置与日志写在**程序所在目录**旁（打包后是 EXE / `.app` 同级目录，不在 `.app` 包内部）；若该目录不可写，则整体回退到：

```text
Windows  : %APPDATA%\ClassTerminal2411\
macOS    : ~/ClassTerminal2411/
```

---

### 三、性能：链再长也不变慢

| 操作 | 复杂度 | 说明 |
| --- | --- | --- |
| 加分 / 改组名 / 改组数 | O(1) | 只追加一条签名记录；状态从加密 checkpoint 恢复，不重放整条链 |
| 验证对历史负责 | O(log n) | Merkle（MMR）承诺；**不再周期性整链重放** |
| 启动读状态 | O(log n) | 读约 1KB checkpoint；缺失/大小不符时自动退回整链重放并重建 |
| 抽取历史 | 全量保留、虚拟渲染 | 不再全表重建（全量保留、不裁剪）；几万条也不卡 |

- **旧版本写的事件链直接可读**（链格式未变；checkpoint 是自动重建的派生缓存）
- `Data/checkpoint.bin` 可随时删除，下次启动自动重建（不会丢数据）
- 安全强度不变：仍由 `cmd_sign` / `cmd_verify` 验签、加密、链头校验
- 加分请求不等待磁盘落盘（后台合并 fsync）与日志重写（后台写入）
- 实测数据与复杂度证明见上方 [界面与动效（实测数据）](#界面与动效实测数据) 一节

## 核心设计：为什么不用纯随机

`random.choice` 对「每一次」抽取是均匀的，但对「每个学生一学期」不是。40 人里出现有人被抽两次、有人一次没抽到是很常见的聚集现象，学生看到的就是「老师老抽他」。

因此 `NameEngine` 使用加权少抽优先模型（4.0 起增加了组权重）：

```text
deficit = max_count - count
weight = (deficit + 1) ** FAIRNESS_STRENGTH

# 个人 recency：最近被抽中过则打折，随间隔线性恢复到满值
ratio = gap / RECENT_GAP                       # gap = 距上次被抽的次数
weight *= RECENT_PENALTY + (1 - RECENT_PENALTY) * ratio

# 组权重（仅当前预设启用分组时）：落后越多的组权重越高
weight *= (group_deficit + 1) ** (GROUP_STRENGTH / FAIRNESS_STRENGTH)
weight *= group_penalty                        # 同组连抽重罚，间隔够远则不罚

weight = max(weight, MIN_WEIGHT)               # 保证仍有被抽机会
```

组权重与个人权重相乘，组间优先的实际倍率是 `GROUP_STRENGTH / FAIRNESS_STRENGTH = 2`：
组间差 1 次约等于组内差 2 次——避免连着几次都落在同一组、那组一口气多拿好几分。

参数位于 `core/name_engine.py` 顶部：

| 参数                       | 默认值   | 说明                                  |
| ------------------------ | -----:| ----------------------------------- |
| `FAIRNESS_STRENGTH`      | `4.0` | 向最少被抽者倾斜的强度。调到 9 会接近固定轮换。      |
| `RECENT_GAP`             | `4`   | 最近 N 次内被抽中过则降低权重。               |
| `RECENT_PENALTY`         | `0.35`| 刚被抽中者的权重下限，避免连庄。                |
| `MIN_WEIGHT`             | `0.01`| 保证每个有资格的人仍有可能被抽中。               |
| `GROUP_STRENGTH`         | `8.0` | 组权重强度，必须大于 `FAIRNESS_STRENGTH`。     |
| `GROUP_STREAK_LOOKBACK`  | `12`  | 回溯最近多少次单抽来判断「同组连抽」。            |
| `GROUP_PENALTY_ADJACENT` | `0.05`| 同组连着被抽（间隔 ≤1）的重罚系数。             |
| `GROUP_PENALTY_GAP`      | `0.35`| 间隔恰好 2 次时的罚系数；>2 不罚。             |

两个语义不同的重置：

- `clear_history()`：清空抽取历史与冷却，**保留**长期累计次数 —— 对应教师课前的「清空历史」。
- `reset_fairness()`：连同长期累计次数一起清零 —— 用于新学期、换班级或「彻底重置」。

修改公平性参数后建议重跑基准：

```bash
python tools/fairness_benchmark.py
python tools/fairness_burnin.py
```

---

## 跨平台支持

> **仅支持 Windows 和 macOS**：本项目只发布这两个平台的二进制（`.exe` / `.dmg`），
> 没有 Linux 可执行文件（ELF），Linux 长期搁置、不提供官方支持。源码里的
> `sys.platform` 分支只为防御性兼容（避免在没有 `winreg` 的环境里崩溃），
> 不代表 Linux 可用。

| 能力            | Windows                                 | macOS                                                        |
| ------------- | --------------------------------------- | ------------------------------------------------------------ |
| 抽选 / 积分 / 日志  | ✅                                       | ✅                                                            |
| 盖住全屏应用        | ✅ `SetWindowPos`                        | ✅ accessory 策略 + 浮层属性（已实测）                                   |
| 对话框显示在全屏应用之上  | ✅ `SetWindowPos(HWND_TOPMOST)`（2.0.0 起） | ✅ 对话框抬到 level 26（已实测）                                        |
| 对话框定位（主窗口隐藏时） | ✅ 按鼠标所在屏幕居中                             | ✅ 按鼠标所在屏幕居中                                                  |
| 托盘 / 菜单栏图标    | ✅ 彩色托盘图标                                | ✅ 模板图；**菜单栏自动隐藏时不显示**                                        |
| 浅色 / 深色模式     | ❌ 不自动跟随（可环境变量强制）                        | ✅ 跟随系统                                                       |
| 系统级隐蔽备份       | ✅ HKCU 注册表                              | ✅ `~/Library/Preferences` plist                              |
| 悬浮球置顶         | ✅ `SetWindowPos(HWND_TOPMOST)`          | ✅ 层级 + `CanJoinAllSpaces`/`FullScreenAuxiliary`/`Stationary` |
| Dock 图标       | —                                       | ❌ 无（accessory 策略的代价，见下）                                      |
| 开机自启动         | ✅ 注册表 Run 项                             | ✅ LaunchAgent                                                |
| 冻结后数据位置       | ✅ EXE 同级目录                              | ✅ `.app` **同级**目录（不在包内）                                      |

设计约定：**不直接 `import winreg`**（改为 `try/except ImportError`），平台专有调用全部包在 `try/except` 里并静默降级；存储层统一走 PySide6 自带的 `QSettings`；配色与字体统一由 `ui/theme.py` 提供。这些守卫是为了在 macOS 上不崩，不是 Linux 支持承诺。

---

## 打包

> **PyInstaller 不支持交叉编译**：在 macOS 上只能打出 macOS 程序，`.exe` 必须在 Windows 上打包
> （本机或 Windows runner）。测试已支持无头运行（`QT_QPA_PLATFORM=offscreen`），
> 不再依赖真实显示器。

### Windows —— 本机打包或 CI 出包

> 出包分工（5.2 起）：**Windows 走云端 CI**（`build-windows.yml`，push 到 `main`/`master`、PR、手动触发，另有每日定时）；
> **macOS 改在本地自托管 runner 构建**（`build-macos.yml` 只保留 `workflow_dispatch`，runs-on `macos-local`，
> 在 Mac 上手动触发，避开云端 macos-15 排队容量问题）；`release.yml` 在 Windows 与 macOS
> 同一提交都构建成功后自动发 GitHub Release。测试已可在无头环境运行，不需要真实显示器。

请在任意一台 Windows 上打包：

```bat
packaging\windows\build.bat
```

脚本会自动建 `.venv-build` 虚拟环境、装依赖、跑自检、打包，产物是目录 `dist\ClassManageSystem\`（含 `ClassManageSystem.exe` 与 `_internal\`），再由安装程序打成安装包。

**pip 源自动选择**（不用手动判断自己在国内还是国外）：

| 用法                   | 行为                        |
| -------------------- | ------------------------- |
| `build.bat`          | **自动测速**：探测全部候选源，选响应最快的那个 |
| `build.bat official` | 强制官方 PyPI，跳过探测            |
| `build.bat <镜像URL>`  | 强制指定源，可信主机自动从 URL 解析      |

测速原理：用 `curl.exe` 向每个候选源发一个 1 KB 的 ranged 请求，读取 `%{http_code}` 与 `%{time_total}`，把秒换算成整数毫秒后取最小值（`000` 视为不可达）。批处理没有浮点运算，换算靠字符串补位完成——`0.042` → 整数部分 `0` + 小数前三位 `042` → **42 ms**；`1!F3!-1000` 这个写法是为了避免 `042` 被当成八进制读成 34。

没有 `curl`（Windows 10 17063 以下没有自带）时跳过测速，退回内置顺序 **清华 → 阿里 → 官方 pypi.org**。

装依赖时如果当前源失败，脚本会**自动换下一个候选源重试**，而不是卡在第一次超时上退出——PySide6 基础包约 100 MB，这条比测速更保命。

镜像只作用于这条命令，**不写 `pip.ini`、不改系统全局 pip 配置**。

### macOS

```bash
packaging/macos/build.command        # 双击也可以
```

产物 `dist/ClassManageSystem.app`。打出来是**当前 CPU 架构**的原生程序（Apple Silicon 上是 arm64；要通用需 universal2 的 Python + PySide6）。

### 安装包形态

| 平台      | 产物                                    | 说明                                                                                      |
| ------- | ------------------------------------- | --------------------------------------------------------------------------------------- |
| Windows | `ClassManageSystem-<版本>-Setup.exe`    | Inno Setup 安装程序：**按用户安装**（`%LOCALAPPDATA%\Programs`），**不需要管理员权限**；带许可证页、开始菜单与桌面快捷方式、卸载器 |
| Windows | `ClassManageSystem-<版本>-portable.zip` | 便携版，解压即用                                                                                |
| macOS   | `ClassManageSystem-<版本>.dmg`          | 拖入「应用程序」即可；受限环境无法建 DMG 时退回落成 zip                                                        |

Windows 的安装包由 CI 生成（见 `.github/workflows/build-windows.yml`）：
测试 → PyInstaller 目录包 → Inno Setup → 上传安装包与便携版。
macOS 的 DMG 在本地Mac的 `macos-local` runner 上手动触发 `build-macos-app` 工作流构建。

### 产物说明

- 目录形态（`dist/ClassManageSystem/`）＋安装程序，目标机不需要装 Python；
- **原生模块随包分发**：`_internal/native/cmd_sign(.exe)` 与 `cmd_verify(.exe)`（macOS 在
  `Contents/Frameworks/native/`）。缺了它们程序只能以只读模式运行，
  因此打包配置会在缺失时**直接让构建失败**；
- **Qt 库是独立文件**（`_internal/` 下的 `Qt*.dll` / `.framework`），安装后可被替换，
  满足 LGPL v3 对「用户能替换库」的要求；单文件 EXE 做不到这一点，因此不再使用；
- 配置与日志写在 EXE / `.app` 同级目录（只读目录则回退 `%APPDATA%\ClassTerminal2411`），密钥在用户主目录；
- **签名状态**：Windows 未做代码签名，首次运行 SmartScreen 提示「未知发布者」→「更多信息 → 仍要运行」；
  macOS 做的是 **ad-hoc 整包签名**（无开发者证书、未公证），别人 Mac 上首次打开按顶部
  「[macOS 用户注意事项](#下载可运行版本)」走：**拖入「应用程序」→ 系统设置 → 隐私与安全性 → 仍要打开**。

---

## 项目结构

```text
.
├── main.py                          # 入口：组装组件、连接信号、进入事件循环
├── requirements.txt
├── names.txt                        # 示例名单
├── LICENSE                          # Apache License 2.0 全文
├── NOTICE                           # 版权与归属声明（Apache-2.0 要求）
├── THIRD-PARTY-NOTICES.md           # 全部第三方组件与随包数据的许可声明
├── vendor/                          # 源码内置的第三方 Python 包
│   └── pypinyin/                    # 中文多音消歧（MIT，LICENSE.txt 同目录）
├── resources/                       # 随包只读数据（手动放 onedir 整目录）
│   ├── data/                        # 音读表/字形归一/姓氏/词源桥 + SOURCE.json + Unicode 许可
│   │                                # 详见 resources/data/README.md（大表勿手改）
│   └── fonts/                       # Noto Sans CJK SC / JP 双字体 + OFL 许可
├── reading_tools/                   # 人工查看工具（不进测试套件）
│   └── lookup_reading.py            # 查某字/名字的日语读音及数据来源
├── native/                          # 原生模块（只发布二进制；源码不进仓库）
│   ├── LICENSE                      # 闭源 ARR：随程序使用，禁止单独分发/逆向
│   ├── cmd_sign / cmd_verify         # 签名器 / 验证器（macOS 二进制）
│   ├── cmd_sign.exe / cmd_verify.exe # 对应的 Windows 二进制
│   └── native_backup/               # 二进制的可恢复备份（gz，见 namepicker/native_backup/）
│       （模块闭源发布：仅二进制入库，源码与构建定义不在仓库中）
├── docs/images/                     # README 截图（由 tools/make_screenshots.py 生成）
│
├── data/                           # 持久化与安全链（无 Qt 控件依赖）
│   ├── ledger.py / config_store.py / log_store.py / stats_store.py
│   ├── crypto_utils.py / backup_store.py / atomic.py
│   ├── name_store.py               # names.ini 多份名单快照（按标签持久化，不依赖原路径）
│   └── native_bridge.py / native_manifest.py / integrity.py / guard.py / sntp.py
├── core/                           # 业务核心（纯逻辑）
│   ├── name_engine.py              # 抽取：公平加权 / 冷却 / 历史
│   ├── profiles.py                 # 课堂预设：组数/组名/分数/次数
│   ├── name_sources.py / profile_lang.py   # 名单绑定 / 预设语言（旁路）
│   ├── roster_import.py            # 一次导入 TXT / CSV / XLSX / XLS
│   ├── ja_mode.py / history_model.py / export_import.py / wipe_service.py
├── infra/                          # 基础设施（最底层）
│   ├── i18n.py                     # 三语 tr(zh,en,ja) / both()
│   ├── paths.py                    # 仓库根定位（拆层后不数 dirname）
│   └── crash_log.py / startup_log.py / single_instance.py / restart.py / updater.py
├── ui/                             # 界面层
│   ├── main_window.py              # 管理面板、托盘、语言切换
│   ├── points_window.py            # 积分面板 + 操作日志查看器
│   ├── profile_dialog.py           # 预设窗口（含学号模式 / OCR 按钮）
│   ├── draw_popup.py / floating_ball.py / about_dialog.py
│   ├── theme.py / widgets.py / anim.py / glyph_cache.py / ja_name.py
│   ├── dialogs.py / legacy_dialog.py / wipe_dialog.py
│   └── macos_window.py / win_window.py / genie.py
├── ocr/                            # OCR 智能分组（独立包，仅轻量胶水与公示）
│   ├── mnn_backend.py              # 调用 ocr_mnn 原生 CLI，只做进程启动与 JSON 解析
│   ├── grouping.py                 # 文本解析 + 名单约束匹配 + 组区间
│   └── review_dialog.py            # 公示弹窗（不自动关，显示每组人数缺口）
├── ocr_mnn/                         # 轻量 C++ 识别器（MNN int8 + 自研切块/滑窗/CTC/分组）
│   ├── pipeline.cpp / mnn_rec.cpp  # 切行、版面分组、名单约束 CTC、MNN 推理
│   ├── mnn_win_api.hpp / mnn_bridge.def  # Windows 端 MSVC 导出桥接（Zig 交叉编译）
│   └── build_win_zig.sh            # 本地预编译 Windows x64 二进制（CI 不编 C++）
├── ocr_native/                     # Apache-2.0 开源 C++17 图像前端（纯标准库）
│   ├── include/ocr_prep/           # image / integral / filters / geometry / pipeline 头文件
│   ├── src/                        # 分层实现 + main.cpp（仅 CLI 解析）
│   ├── tests/test_ocr_prep.cpp     # C++ 侧单元测试（build.sh / ctest 自动运行）
│   ├── CMakeLists.txt / build.sh / build.bat
│   └── bin/                        # 构建产物（CI 现场生成，不入库）
├── namepicker/                     # 兼容外观：只保留 __init__.py 把旧路径映射到新包
│   ├── __init__.py                 # sys.modules 别名，旧 import 照常工作
│   ├── _init_.md                   # 全项目模块职责说明
│   └── native_backup/              # 原生二进制可恢复副本（gz，spec 路径不变）
├── packaging/
│   ├── windows/                     # PyInstaller spec、图标、版本信息、build.bat
│   ├── macos/                       # PyInstaller spec、icns、build.command
│   └── make_icon.py                 # 生成 Windows 图标（Qt 渲染，无需 Pillow）
│
├── tools/                           # 测试与开发脚本（不随程序分发）
│   ├── run_all_tests.py             # 一键跑全套测试（自动找解释器 / 限时 / 隔离）
│   ├── make_screenshots.py          # 生成 docs/images 截图（中/英/日、深/浅、4K）
│   ├── config_check.py              # 存储往返测试（不依赖 Qt）
│   ├── config_crypto_check.py       # 加密存储 / 篡改回档 / 迁移 自检
│   ├── log_crypto_check.py          # 操作日志：自动记录 / 篡改回档 / 防回滚
│   ├── ledger_check.py              # 事件链：追加 / 重复序号修复 / 时间戳单调
│   ├── native_check.py              # 原生模块 op 编码 / 回放 / 越界丢弃
│   ├── profile_check.py             # 预设：切换 / 分数独立 / 导出导入往返
│   ├── group_check.py               # 分组权重 / 小组分配回归
│   ├── stats_check.py               # 抽取次数：按预设独立 / 名单对齐 / 旧文件迁移
│   ├── export_check.py              # 快照导出导入往返
│   ├── tamper_check.py              # 防篡改：二进制/链/清单哈希
│   ├── packaging_check.py           # 打包清单与二进制一致性
│   ├── updater_check.py             # 版本检查逻辑
│   ├── lint_check.py                # 静态检查
│   ├── windows_check.py             # Windows 平台自检（注册表 / 置顶 / 编码 / 占用）
│   ├── macos_check.py               # macOS 平台自检（菜单栏 / 浮层 / 深色 / 全屏覆盖）
│   ├── _fullscreen_helper.py         # 自检用：进入原生全屏的辅助进程
│   ├── smoke_test.py                # GUI 冒烟测试
│   ├── group_count_stress.py        # 组数（预设）功能 + 压力测试（默认 100 轮，STRESS_ROUNDS 可调）
│   ├── wipe_check.py                # 彻底重置的勾选与逐项清空测试
│   ├── i18n_check.py                # 双语切换 / 持久化 / 双语日志 / 重启交接测试
│   ├── fairness_burnin.py           # 1 万次单抽烧机 + χ² 检验
│   ├── fairness_benchmark.py        # 公平性调参基准
│   ├── reset_fairness_benchmark.py  # 教师清空历史工作流模拟
│   ├── weighting_demo.py            # 新旧算法分布对比
│   ├── repro_quit.py                # 「关闭面板导致退出」最小复现
│   ├── _v4_fixture.py               # V4 测试夹具：临时链 + 预设 + ConfigStore
│   ├── _settings_isolation.py       # 测试用的 QSettings 命名空间隔离
│   ├── _headless.py                 # 无头模式：屏蔽所有模态框，CI 不阻塞
│   ├── _version.py / _encoding.py   # 版本读取 / 终端编码辅助
│   ├── bump_version.py              # 版本号递增（major/minor/patch）
│   ├── make_build_info.py           # 生成 build-info.txt
│   ├── make_version_json.py         # 生成发布用 version.json
│   ├── make_native_manifest.py      # 重算原生模块哈希清单与备份
│   ├── normalize_bundle.py          # 打包产物规范化
│   ├── obfuscate_source.py          # 原生源码字符串混淆辅助
│   ├── preflight_check.py           # 发布前预检
│   ├── run_all_tests.command        # macOS 双击启动器
│   └── run_all_tests.bat            # Windows 双击启动器
│
└── .github/workflows/         # CI：Windows 安装包（云端）/ macOS 本地 runner 手动构建 / 自动发 Release
```

---

## 测试

**最省事的方式**：双击 `tools/run_all_tests.command`（macOS）或
`tools/run_all_tests.bat`（Windows），或运行：

```bash
python tools/run_all_tests.py            # 全套，offscreen（等价 CI）
python tools/run_all_tests.py --gui      # 真实窗口，本机调试
python tools/run_all_tests.py -k wipe    # 只跑名字含 wipe 的
python tools/run_all_tests.py -q         # 只看失败摘要（默认打印全量输出）
```

它会自动选解释器（`.conda` → `.venv-build` → 当前 Python），给需要写数据的测试
分配临时 `HOME`，并逐项限时（单项卡住不会拖垮整场）。

单独运行某一项：

```bash
python tools/config_check.py           # 最快，不依赖 Qt：存储读写/合并/清零/重置
python tools/config_crypto_check.py    # 加密存储：乱码、手改无效、篡改/删除回档、迁移
python tools/log_crypto_check.py       # 操作日志：自动记录、无明文副本、防回滚、只增不减
python tools/windows_check.py          # 平台自检（在 Windows 上才跑真实分支）
python tools/macos_check.py            # 平台自检（菜单栏 / 浮层 / 深色 / 激活策略 / 模态框层级）
python tools/macos_check.py --fullscreen   # 额外跑一次「真·原生全屏」覆盖测试
python tools/smoke_test.py             # GUI 冒烟：信号连接、布局、落盘、撤销、连抽
python tools/group_count_stress.py     # 组数（预设）功能 + 压力测试（默认 100 轮，STRESS_ROUNDS 可调）
python tools/wipe_check.py             # 彻底重置：勾选项与逐项清空行为
python tools/i18n_check.py             # 双语：默认组名、重启参数、长名字省略、双语日志(需要GUI)
python tools/native_check.py           # 原生模块：状态机、规则拒绝、篡改/重排/换机器
python tools/ledger_check.py           # 事件链：迁移、原生模块改分、回档检测、安全副本恢复
```

- `wipe_check` 现在覆盖：写盘失败必须被报告（只读目录）、失败后界面回到链上的真实数据、
  `os.replace` 遇到 Windows 占用时的重试与最终失败。
- `stats_check` 现在覆盖：抽取次数属于**当前预设**（化学课与语文课各算各的）、
  名单没对齐时宁可报错也不静默丢次数、旧 `stats.ini` 只迁移一次。
- `i18n_check` 现在覆盖：关于窗口非模态时悬浮球仍可抽人、隐藏父窗口下的对话框定位、
  语言双写、语言切换走**热切换**（不发 `restart_requested`、不弹重启询问）、
  预设可绑定语言、单实例重试（跨进程）、旧数据升级弹窗的双语/10 秒门禁/只弹一次。
- `windows_check` 现在覆盖：对话框置顶（`WS_EX_TOPMOST`）、语言写入 `config.dat`。
- `config_crypto_check` / `log_crypto_check` 会在临时 HOME 下运行，**不碰你的真实数据**；装了 PySide6 时还会验证真实的 QSettings 隐蔽备份。
- 冒烟测试构造 `MainWindow` 会读写真实注册表（Windows），脚本会先备份开机自启动项、跑完还原；macOS/Linux 自动跳过。
- 测试统一使用隔离的 QSettings 命名空间，不会污染真实注册表 / plist。

公平性专项：

```bash
python tools/fairness_burnin.py        # 冷启动长跑、偏斜追赶、χ² 检验、连庄率…
python tools/fairness_benchmark.py     # 对比 FAIRNESS_STRENGTH = 2/4/6/9 与纯随机
python tools/reset_fairness_benchmark.py   # 模拟每节课前「清空历史」的工作流
python tools/weighting_demo.py         # 新旧算法分布对比
```

重新生成 README 截图：

```bash
python tools/make_screenshots.py                          # 浅色（默认）
CLASSMANAGE_THEME=dark python tools/make_screenshots.py   # 深色，输出 *-dark.png
```

截图脚本会把窗口移到屏幕外再 `grab()`，不会在你桌面上闪；数据用临时目录，
不碰真实配置。

---

## 开发注意事项

- 改 `name_engine.py` 顶部公平性参数后，请重跑公平性基准与烧机测试。
- `clear_history()` 与 `reset_fairness()` 语义不同，改之前务必确认。
- `points_window.py` 中旧卡片销毁前必须先 `hide()`，否则会闪成独立顶层窗口。
- 积分卡片样式按 `(选中态, 颜色)` 缓存，避免连续点击时高频重刷。
- 徽标定时器只创建一次并复用，不要在每次点击时重建 `QTimer`。
- 正式运行没有控制台时，排错先看 `crash.log`。
- 单实例守护**不能只看 `QSharedMemory`**：Unix 上共享内存段不随进程消失而释放，
  被 `kill -9` 后残留的孤儿段会让下次启动永远静默退出。现在以 `QLocalServer`
  能否连通作为存活判据，共享内存仅作兜底。
- 对话框抬升器分平台：macOS `macos_window.install_dialog_raiser()`（level 26）、
  Windows `win_window.install_dialog_raiser()`（`SetWindowPos(HWND_TOPMOST)`）。
  **只在 Show 时抬，不要在 WindowActivate 时再抬** —— 对话框弹出自己的二次确认框会触发
  WindowActivate，再 `raise_()` 会把父框盖到确认框上，表现成“点了没反应”。
- 从 `QMenu` 动作里开对话框要用 `dialogs.defer()` 延后一拍；Windows 上同步打开不会被激活。
- 对话框的父窗口不可见/最小化时传 `None`，并用 `dialogs.center_on_screen()` 定位。
- 所有磁盘写入走 `atomic.replace_with_retry()`：Windows 上目标被占用时 `os.replace` 会失败，
  重试 3 次（0.12s / 0.24s 退避）能吃掉杀软与索引服务的瞬时锁。
- 「彻底重置」必须检查 `store.save()` 的返回值并读回校验；失败时先 `reload_from_disk()`
  让界面回到磁盘真实数据，再弹错误 —— **不要只刷内存**，否则界面和磁盘会长期不一致。
- Qt 绑定是 **PySide6（Qt 6）**，不是 PyQt5。迁移时的坑：
  * `QAction` 从 `QtWidgets` 移到了 **`QtGui`**；
  * `pyqtSignal`/`pyqtSlot` → `Signal`/`Slot`，`exec_()` → `exec()`；
  * `sip.isdeleted(x)` → `shiboken6.isValid(x)`；
  * `PYQT_VERSION_STR` / `QT_VERSION_STR` 不存在，用 `qVersion()`；
  * Qt6 里 `windowModality()` 返回**枚举**（`Qt.WindowModality.NonModal`），
    不要和整数 `0` 比较。
- **offscreen 下不能碰 macOS 原生窗口**：`QT_QPA_PLATFORM=offscreen` 时 `winId()`
  不是真实 NSView，对它发 objc 消息会**段错误**（实测 exit=-11）。
  `macos_window` 里所有入口都以 `QGuiApplication.platformName()` 是否 `cocoa` 为前置条件。
- **测试里不能出现阻塞式对话框**：CI/无头环境没人点「确定」，会永久卡住。
  `tools/_headless.py` 的 `install()` 会把 `QMessageBox` 的四个静态方法替换成
  立即返回；新增测试请在创建 `QApplication` 前调用它。
- **碰 `QSettings` / `profile_lang` / `ja_mode` 的调试脚本必须先隔离设置**：脚本开头
  `from _settings_isolation import isolate_settings; isolate_settings()`。
  忘掉的后果是改到用户真实设置（历史上出过「界面语言全变日语」的事故）；
  测试脚本已统一隔离，不会污染真实注册表 / plist。
- **原生模块是闭源交付物（All Rights Reserved）**：`native/` 只发布编译产物，
  不接受二次开发或 PR；它调用的第三方库许可见 `THIRD-PARTY-NOTICES.md`。
- **规则校验在原生模块，Python 侧不要重复判断**：界面与 `ConfigStore` 不再校验
  “组号是否合法 / 分数是否超限”，新增操作走 `ConfigStore._ledger_apply(op, **kwargs)`，
  被拒绝时返回 `False`，调用方必须放弃本次改动。事件记录对 Python 是不透明字节，
  不要解析；需要状态就调 `cmd_verify state`。组数上限 `MIN_GROUP_COUNT/MAX_GROUP_COUNT`
  必须与原生模块内置上限保持一致。
- 打包相关：`config_store._app_dir()` 对 `.app` 有专门处理，避免把数据写进应用包内部；
  Windows 的 `.bat` 必须是**纯 ASCII + CRLF**（`.gitattributes` 已强制 `eol=crlf`），
  且 `REM` 行里不能出现未配对的圆括号 —— cmd 的括号配对统计会因此从行中间截断命令。
- **浮层会盖住对话框（踩过的坑）**：积分面板/结果弹窗为了盖住全屏 PPT 被设成
  `NSStatusWindowLevel(25)`，而模态对话框（改名、确认框）默认是
  `NSModalPanelWindowLevel(8)` —— 对话框被面板盖住、模态循环还在等点击，
  表现就是「点改名后整个程序假死」。修复见 `macos_window.install_dialog_raiser()`：
  应用级事件过滤器把所有 `QDialog` 抬到 level 26 并置前（`tools/macos_check.py`
  有回归测试，会对比两者的 level 与前后顺序）。

---

## 常见问题

### 双击图标没反应，进程一闪就退？

旧版本的单实例实现会在共享内存残留后永久拒绝启动（见「开发注意事项」）。当前版本已改为
`QLocalServer` 判活，被强杀后能正常重启。若仍复现，先确认没有另一个实例在跑：

```bash
pgrep -fl 'main.py|ClassManageSystem'  # macOS：源码运行是 python main.py
tasklist | findstr /I "python ClassManage"  # Windows
```

### 关闭积分面板后程序消失了？

已修复，`main.py` 中设置了 `app.setQuitOnLastWindowClosed(False)`。复现脚本：`python tools/repro_quit.py`。

### 分数没有保存？

分数写在加密事件链 `Data/ledger.esc`，不在 config.dat。检查 `Data/` 目录是否可写；
只读时程序目录会自动回退到 `%APPDATA%\ClassTerminal2411\`（macOS/Linux：
`~/ClassTerminal2411/`）。`python tools/ledger_check.py` 与
`python tools/config_crypto_check.py` 可定位是链、密钥还是目录权限的问题。

### 学生改了 `config.ini` 的分数，为什么没生效？

因为程序**从不读取 `config.ini`**——它只是给人看的明文查看副本，每次保存都会被覆盖。
真正生效的是加密事件链 `Data/ledger.esc`（组名、分数、预设、抽取次数都在里面）。
改 `config.dat` 也没用：GCM 认证加密会让解密失败，程序自动从备份回档。想删数据也不行 ——
链文件会从 `.bak` 或隐藏副本恢复；`config.dat` 删了会从 `.bak` / QSettings 隐蔽备份恢复。

### 操作日志能删吗？

不能，这是设计。日志只增不减，「彻底重置」也只追加一条标记。想留档可以截图或复制
查看器里的文本。

### 「清空历史」后公平性会失效吗？

不会。它只清历史与冷却，长期次数按预设保留在事件链里；只有「彻底重置」勾选
「长期公平记录」才清零。

### 为什么连抽人数不足？

因为部分学生仍在冷却中。连抽只从当前可用名单里抽，返回实际抽到的人数并给出提示。

### 程序无提示退出怎么办？

看 `crash.log`。0 字节通常说明不是崩溃（可能被强杀或正常退出）。

### 彻底重置后数据没变，或提示「重置没有完全生效」？

2.0.0 起重置会**校验写盘**。看到这个提示说明 `store.save()` 失败：弹窗里的「原因」就是系统错误
（例如 `Permission denied: ...config.dat.tmp`），同时 `startup.log` 里有一条
`wipe ... saved=False`。常见原因：Windows 上 `config.dat` 带只读属性（多由 zip 解压保留）、
被杀软/OneDrive 短暂占用、程序目录不可写。取消只读或关掉占用程序后重试即可。

（旧版本这里不检查保存结果，界面显示“已重置”但磁盘没变 —— 这是已修复的 BUG。）

### Windows 下「关于」「彻底重置」窗口不显示？

已修（2.0.0）：Windows 新增对话框置顶器，`QDialog` 显示时设为 `HWND_TOPMOST` 并置前；
主窗口隐藏到托盘时不再拿它的几何定位（Windows 上最小化窗口在屏幕外），改为按鼠标所在屏幕居中；
从托盘/悬浮球菜单打开时延后一拍，等菜单事件循环退出再显示。

### 打开「关于」后不能双击悬浮球抽人？

已修（2.0.0）：关于窗口改为**非模态**；它停在 level 25（与积分面板同级），
抽选结果会盖在它上面。

### 打包时报 `'xxx' 不是内部或外部命令`？

`.bat` 被存成了 UTF-8/LF 或 `REM` 行里有未配对括号。本仓库的 `build.bat` 已按
纯 ASCII + CRLF 修正；自行改动时请保持同样的编码与换行，否则 cmd 解析会出错。

---

## 已知限制

- **原生模块的字符串混淆挡不住静态分析**：实测在编译产物里仍能直接找到部分字符串常量，
  混淆只抬高静态分析的成本，**不是密码学保护**；涉及的上下文标识是公开常量名，不是密钥。
  这不是安全问题——同账户能调试时，运行中的密钥本来就可被提取（见下一条同账户限制）。
  `tools/tamper_check.py` 只把这一项记为提示，不判失败。
- **未做开发者证书签名/公证**：Windows 有 SmartScreen 提示（「更多信息 → 仍要运行」）；macOS 仅 ad-hoc 整包签名（签名有效、未公证），别的机器首次打开按顶部「macOS 用户注意事项」：拖入「应用程序」→ 系统设置 → 隐私与安全性 → 仍要打开（macOS 15+ 右键打开已失效）。
- **不能交叉编译**：受限于 PyInstaller，macOS 上打不出 `.exe`，Windows 包必须在 Windows 上构建。
  （测试本身已可在无头环境运行：`tools/run_all_tests.py` 默认 offscreen。）
- **macOS 全屏覆盖靠「应用激活策略」**：窗口层级再高也没用 —— regular 应用自己占着
  一个桌面 Space，别的 App 进全屏后它压根不在那个 Space 里。本程序启动时会切到
  **accessory** 策略（`LSUIElement`，与 Alfred / Raycast 相同），窗口才能加入
  全屏 Space。代价是**没有 Dock 图标**；入口改为悬浮球 + 菜单栏图标。
  已用 `CGWindowList onScreenOnly` 对真实原生全屏做过实测：
  `python tools/macos_check.py --fullscreen` 会显示「悬浮球可以盖在原生全屏应用之上 ✅」。
- **macOS 菜单栏图标**：图标本身是模板图、状态项也确实创建了（自检会验证
  `NSStatusBarWindow`）。如果系统开启了「自动隐藏菜单栏」（`_HIHideMenuBar=1`），
  菜单栏收起时状态项按系统设计就不显示 —— 这不是程序问题。此时可用悬浮球右键菜单，
  里面已包含托盘的全部动作（抽取名字 / 积分管理 / 打开面板 / 彻底重置 / 退出）。
  想要常驻可见，请在 系统设置 → 外观（或桌面与程序坞）关闭「自动隐藏菜单栏」。
- **事件链也受同账户限制**：事件链的密钥由机器指纹派生、只存在于原生模块进程内存，
  不落盘；但若教师与学生共用同一个系统登录账户，能在这台机器上运行程序并调试的人，
  理论上仍可提取运行中的密钥。这是「单机 + 同账户」的前提决定的上限，不是实现缺陷。
- **完整快照还原不在防护范围**：同时替换 `Data/`、`config.dat` 与 `~/.cache/classmanage/`
  的整机快照可以骗过校验（需要知道三处位置，属于蓄意伪造）。
- **无 Linux 版本**：只发布 Windows/macOS 二进制；没有 ELF 可执行文件，
  Linux 长期搁置，不提供官方支持（源码里的平台守卫只保证不崩，不代表可用）。

---

## 许可证

本项目以 **Apache License 2.0** 发布。

```text
Copyright 2026 Gentole Lee

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```

- 完整条款：[`LICENSE`](LICENSE)（Apache-2.0 官方全文 + 本项目版权声明）
- 版权与归属：[`NOTICE`](NOTICE)
- 第三方组件声明：[`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)
- 在线版本：<https://www.apache.org/licenses/LICENSE-2.0>

**作为使用者你需要知道：**

- 可以自由使用、修改、再分发，**包括商用和闭源分发**；
- 再分发时须保留版权与许可声明，并提供许可证副本；如有 `NOTICE`，须一并附带；
- 修改过的文件要**显著标注已修改**；
- 附带**专利授权**：贡献者不会因你使用本程序而主张专利侵权；
- 不提供任何担保。

**原生模块是另一套许可：** `native/` 下的编译产物
（`cmd_sign` / `cmd_verify` 及其 `.exe`）为 **All Rights Reserved 的专有交付物**——
只能随本程序使用，禁止单独分发、反向工程或二次开发。
其调用的第三方库许可见 [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)。

**关于依赖：** 本项目使用 **PySide6**（LGPL v3）与 **Qt 6**（LGPL v3），
因此 Qt 部分要求**动态链接并允许用户替换 Qt 库**（安装包以目录形态分发即满足）。
其余运行时依赖：shiboken6（LGPL v3）、cryptography（Apache-2.0 OR BSD-3-Clause）、
cffi（MIT-0）、pycparser（BSD-3-Clause）、原生模块调用的第三方库（见
[`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)），
以及源码内置的 **pypinyin 0.55.0**（MIT，用于日语三行名的多音字语义判定，
`vendor/pypinyin/`，不从 pip 安装）。

**随包数据及其许可：**

- **Noto Sans CJK SC / JP 字体**（`resources/fonts/`，日语卡片字形；SC 为主、JP 兜底）——
  SIL Open Font License 1.1，全文见 `resources/fonts/OFL-LICENSE.txt`；
- **Unihan 音读/字形数据**（`resources/data/ja_on.json`、`variant.json`）——
  Unicode License v3，全文见 `resources/data/UNICODE-LICENSE.txt`；
- **自建读音表**（姓氏表 / 音读修正 / 词源桥表）——只含读音与词源对应关系
  （语言事实，不受著作权保护），来源逐条记在 `resources/data/SOURCE.json`；
  其中少数修正经 KANJIDIC2（EDRDG，CC BY-SA 4.0）交叉验证，但只取读音结论，
  原表未复制、未随包分发。

完整清单见 [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)；
随包许可证全文：`LICENSE`（Apache-2.0）、`vendor/pypinyin/LICENSE.txt`（MIT）、
`resources/fonts/OFL-LICENSE.txt`（OFL-1.1）、
`resources/data/UNICODE-LICENSE.txt`（Unicode v3）。
`ocr_mnn/` 原生识别组件使用 MNN、PP-OCRv4 rec int8 模型与 libjpeg-turbo（许可见
`THIRD-PARTY-NOTICES.md`）；自研 `ocr_native/` 图像前端与 `openpyxl`（MIT）、`xlrd`（BSD-2）
同为开源代码，后者用于一次导入表格名单。

**历史版本：** 3.0.0 之前的版本（含 2.0.0）以 GPL-3.0 发布，收到过那些版本的
人仍可继续按 GPL-3.0 使用它们（许可证不可收回）；自 **3.0.0** 起改为 Apache-2.0。

---

<p align="right"><a href="#english">English version ↓</a> · <a href="#chinese">回到顶部</a></p>

---

---

<a id="english"></a>

# English

<p align="right"><a href="#chinese">中文版 ↑</a></p>

A floating random-name picker with group scoring for classroom teaching.
**It never covers your slides, never steals focus, and never drops out of a
full-screen presentation** — you can pick students, draw several at once, and add
or subtract group points while PowerPoint stays in full screen.

## Install

**Download: [Release V5.2.1](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/V5.2.1)** — pick the file for your system:

- [ClassManageSystem-5.2.1-Setup.exe](https://github.com/CNGentole-Lee/ClassManageSystem/releases/download/V5.2.1/ClassManageSystem-5.2.1-Setup.exe) — Windows installer, per-user, no admin rights needed
- [ClassManageSystem-5.2.1-portable.zip](https://github.com/CNGentole-Lee/ClassManageSystem/releases/download/V5.2.1/ClassManageSystem-5.2.1-portable.zip) — Windows portable, unzip and run
- [ClassManageSystem-5.2.1-macos.dmg](https://github.com/CNGentole-Lee/ClassManageSystem/releases/download/V5.2.1/ClassManageSystem-5.2.1-macos.dmg) — macOS disk image, drag the app into Applications

## System requirements

- Windows 10 or later / macOS 11 or later
- Running Windows 7? Use [ClassManageSystem v1.0.0-win7welcome](https://github.com/CNGentole-Lee/ClassManageSystem-win7-legacy/releases/tag/v1.0.0-win7welcome) →

## Contents

- [Install](#install)
- [Screenshots](#en-screenshots)
- [The problem it solves](#en-problem)
- [Features](#en-features)
- [Quick start](#en-quick-start)
- [Usage](#en-usage)
- [UI & motion (measured)](#en-motion)
- [UI language (中文 / English / 日本語)](#en-language)
- [Data and security](#en-data)
- [Core design: why not plain random](#en-design)
- [Platform support](#en-platform)
- [Packaging](#en-packaging)
- [Project layout](#en-layout)
- [Tests](#en-tests)
- [Development notes](#en-dev-notes)
- [FAQ](#en-faq)
- [Known limitations](#en-limits)
- [License](#en-license)

---

<a id="en-screenshots"></a>

## Screenshots

> Every image below is captured from the real widgets by
> `python tools/make_screenshots.py`. Re-run it after UI changes instead of drawing
> mockups by hand. All are rendered at **4K resolution** (`QT_SCALE_FACTOR=4`, which
> also works headless/offscreen) to match the pixel density of a classroom whiteboard.
> Each language (Chinese / English / Japanese) has its own set of screenshots.

### Group points panel

Click a card to reveal its action buttons, double-click a group name to rename it;
undo and keyboard shortcuts are supported. The "Log" button at the bottom is the only
entry point to the operation log.

![Points panel](docs/images/points-panel-en.png)

### Operation log

One encrypted record per score change — append-only, auto-repaired, read-only.
Every entry stores both Chinese and English:

| Chinese                                                | English                                         |
| ------------------------------------------------------ | ----------------------------------------------- |
| ![Operation log (Chinese)](docs/images/log-viewer.png) | ![Operation log](docs/images/log-viewer-en.png) |

### Floating ball

![Floating ball](docs/images/floating-ball-en.png)

### Draw result popup

A multi-draw opens a single window where all names roll and are revealed together.
After the reveal it stays 5s (1–2 names), 20s (3–6) or 60s (7+) with a visible
countdown — close early with the prominent `✕` once the names have been read out.

![Result popup](docs/images/draw-popup-en.png)

### About: version and license

Version, copyright, the no-warranty notice and the scrollable Apache-2.0 text.

![About](docs/images/about-dialog.png)

### Full reset: choose what to clear

Group names, scores, lifetime fairness counts and draw history can be selected
independently; a second confirmation follows when you press "Reset".

![Full reset](docs/images/wipe-dialog-en.png)

### Management panel

Name loading, cooldown countdown, draw history, start at login and the tray entry.

![Management panel](docs/images/main-window-en.png)

### Dark mode

The UI follows the system appearance on macOS only. On Windows the palette Qt returns
stays light, so dark mode is not picked up automatically (the app does no registry /
`colorScheme` probing); use the env var below to force it. Either way it is not a light
theme forced into dark: cards, buttons, tables
and the log area each have their own
dark palette with sufficient text contrast. Force it for a preview with
`CLASSMANAGE_THEME=dark python main.py`.

| Points panel                                            | Operation log                                          |
| ------------------------------------------------------- | ------------------------------------------------------ |
| ![Dark points panel](docs/images/points-panel-dark.png) | ![Dark operation log](docs/images/log-viewer-dark.png) |

| Result popup                                          | Floating ball                                             |
| ----------------------------------------------------- | --------------------------------------------------------- |
| ![Dark result popup](docs/images/draw-popup-dark.png) | ![Dark floating ball](docs/images/floating-ball-dark.png) |

![Dark management panel](docs/images/main-window-dark.png)

---

<a id="en-problem"></a>

## The problem it solves

In group work, classroom competitions, random questioning and task assignment,
teachers constantly need to:

- pick one student at random to answer;
- pick 2–10 students at once for group activities or task assignment;
- add or subtract points for learning groups and record classroom performance;
- **do all of the above while PowerPoint is in full-screen presentation mode**,
  without leaving the slides, switching screens or interrupting the lesson.

The app lives as a 50×50 floating ball docked to the right edge of the screen:
double-click to draw one name, right-click to draw several, open the points panel or
the management panel. Every important window stays on top without stealing focus,
popups dismiss themselves, and closing the points panel does not quit the app — the
teacher stays in full-screen slides and interacts with the app like a remote control.

### Highlights

| Highlight                       | Details                                                                                                                                       |
| ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| **Never covers the slides**     | The ball is just 50×50, docked to the right edge by default and draggable anywhere                                                            |
| **No need to leave the slides** | The ball is forced on top (`SetWindowPos(HWND_TOPMOST)` on Windows; NSWindow level and Space behaviour on macOS), so it sits above PowerPoint |
| **Never steals focus**          | The ball and popups use `Qt.WindowDoesNotAcceptFocus`, so typing and slide control keep working                                               |
| **Fair drawing**                | Not `random.choice`, but weighted least-drawn-first plus a per-person cooldown, so counts even out over a term                                |
| **Tamper-resistant scores**     | AES-256-GCM encryption plus a three-level fallback; editing files does not change the scores                                                  |
| **Lives in the tray**           | Closing the main window or the points panel does not quit; only "Quit" in the tray menu does                                                  |

---

<a id="en-features"></a>

## Features

> **What's new in 4.0**: ① **Classroom profiles** — one profile per subject, each with
> its own group count, names, scores and draw counts; switching swaps the whole set.
> ② **Draw counts moved into the event chain**, per profile — no more plain-text
> `stats.ini`. ③ **Switching language now force-kills the old process** on restart, so
> two language instances never linger in the tray. ④ **The points panel refreshes scores
> immediately when switching profiles**, even when both have the same group count.
> See "Classroom profiles" and "UI language" below, plus the upgrade warning at the top.

### Classroom actions (without interrupting the lesson)

- Double-click the ball to draw one name; right-click to draw 2–10, open the points
  panel, or open the management panel.
- A 1.8-second rolling animation precedes the reveal; the result popup is centred
  with a prominent `✕` and a countdown. After the reveal it stays 5s / 20s / 60s
  by draw count (1–2 / 3–6 / 7+) and can be closed manually at any time.
- A multi-draw opens a single window where every name rolls and is revealed together.
- Neither the ball nor the popups steals focus.

### Group scoring

- The group count comes from the active profile (6 by default on first run, 1–24
  configurable); one card per group.
- Click to reveal `-1 / +1 / +2 / +3`; double-click the name to rename; right-click to
  reset that group.
- `Ctrl+Z` undoes the last change; the keys `1/2/3/4` map to `-1/+1/+2/+3`.
- Scores are signed and encrypted in the event chain (`Data/ledger.esc`) and survive
  restarts; corrupted, deleted or rolled-back files are detected and restored.
- Every change is appended to the encrypted operation log, readable through the "Log"
  button. Each entry stores both Chinese and English, so history stays readable after
  switching language.
- "Full reset" first asks **which parts to clear** — group names, scores, lifetime
  fairness counts and draw history are selectable independently — followed by a second
  confirmation, so data you want to keep is never cleared by accident.
- Since 4.0, changing the group count **keeps the scores**: slots `1..N` stay as they
  are and new groups start at 0. A count of 0 means this class does not use groups
  (the points panel explains why and refuses to open).

### Fair drawing

- "Weighted least-drawn first": the fewer times a student has been drawn overall, the
  higher their weight.
- Students drawn recently get a temporary penalty to avoid streaks.
- Lifetime counts are stored per profile in the event chain (same signing and
  encryption as scores), surviving restarts and staying independent per class; the old
  plain-text `stats.ini` is migrated once on first run and then deleted.
- "Clear history" before a lesson only clears history and cooldowns; only a full reset
  zeroes lifetime counts.

### Management panel: roster and cooldown

- Name source: import `.txt` / `.csv` / `.xlsx` / `.xls` once (the "Name" column is
  detected automatically) and save it under a readable label in `names.ini`; multiple
  labelled snapshots can be switched instantly, and moving/deleting the original file
  never loses the roster or silently falls back to 1–99. A generated numeric range is
  also available (1–99 by default).
- The name list shows cooldown countdowns; cooling-down students are greyed out.
- Draw history table and per-person cooldown (1–60 minutes, default 10).
- Start-at-login toggle (registry Run key on Windows, LaunchAgent on macOS).
- Tray menu: Show window / Points / Draw a name / Full reset / Quit.

---

<a id="en-quick-start"></a>

## Quick start

### Requirements

- Windows 10 or later (primary target), macOS 11 or later. **No Linux build is
  provided** (no ELF binary; Linux support is shelved indefinitely).
- Python 3.10+, PySide6 and cryptography (only needed when running from source).
- **Windows 7 users: use the legacy branch.** The main line needs Win10+ and will not
  install there. The Win7 build (`v1.0.0-win7welcome`, Python 3.8 + PySide2, runs without AVX)
  is here: [ClassManageSystem v1.0.0-win7welcome (Win7)](https://github.com/CNGentole-Lee/ClassManageSystem-win7-legacy/releases/tag/v1.0.0-win7welcome) — it drops photo-OCR picking,
  roster spreadsheet import and the pick-history panel; everything else matches. See
  its [trilingual README](https://github.com/CNGentole-Lee/ClassManageSystem-win7-legacy).
- The **native modules** `native/cmd_sign` and `native/cmd_verify` (`.exe` on Windows) must exist when running
  from source; without it the app degrades to read-only with a status-bar notice and does
  not crash. Binaries ship with the app; no build is needed.

```bash
pip install -r requirements.txt
```

### Run from source

```bash
python main.py
```

To avoid a console window:

```bash
pythonw main.py          # Windows: pythonw shows no console
```

On macOS plain `python main.py` is fine; see [Packaging](#en-packaging) for a
double-clickable build.

The first run creates an encrypted config next to the program; with no saved name list,
a default list of the numbers 1–99 is generated.

### Download a ready-to-run build

> ### 🍎 macOS first-launch notice (read first)
> **Install first**: open the DMG and **drag `ClassManageSystem.app` into Applications**
> (the standard installer window with the Applications alias on the right). Do **not** run it
> straight from the DMG or Downloads — macOS would then launch it from a random read-only
> location (App Translocation), so the data folder and login item would point to the wrong place.
>
> **The first-launch block is expected**: the macOS build is **ad-hoc signed** (complete bundle
> signature, but no Apple Developer certificate and not notarised). On first double-click macOS
> shows “Apple cannot verify whether ClassManageSystem contains malware” / “unidentified developer”:
> 1. Click **Done** (do **not** click “Move to Trash”);
> 2. Open **System Settings → Privacy & Security**, scroll to **Security** and click **Open Anyway**, then confirm.
>    (Since macOS 15 the right-click → Open shortcut is gone; on older macOS you may also run
>    `xattr -dr com.apple.quarantine /Applications/ClassManageSystem.app` in Terminal.)
> 3. Approve once; later double-clicks work normally.
>
> **Two notes**:
> - “Cannot verify / cannot check for malware” → follow steps 1–2 and allow it; **never** click “Move to Trash”.
> - “Is damaged and should be moved to the Trash” → the download is incomplete or the signature was broken: **download the DMG again** instead of keeping the broken copy.
> - Each new version needs one approval on first launch (versions already approved are fine afterwards).

Current version: **5.2.1** (`VERSION = "5.2.1"` in `ui/about_dialog.py`).

Grab it from **GitHub Releases** (if nothing is published yet, see
[Packaging](#en-packaging) and build it yourself).

> **Versioning**: `X.Y.Z` — patch bumps `Z`; a medium update bumps `Y` and resets
> `Z` to 0; a major update bumps `X` and resets `Y` and `Z` to 0. Releases are
> tagged `V{version}`; keep the three READMEs, `VERSION`, screenshots and release
> notes in sync when bumping.

> **What's new in 5.2.0**:
> ① **OCR grouping moves to a lightweight native engine**: replaces the Python OCR
> runtime with PP-OCRv4 rec (MNN int8 weights, recognition only, no detector) plus
> native row slicing / sliding windows / roster-constrained CTC / band layout grouping
> in `ocr_mnn/`; peak recognition RSS ~30 MiB, 32/32 correct on two handwritten sample
> pages, 0 wrong groups. The review dialog and "never auto-close, never force-assign"
> policy are unchanged.
> ② **Persistent rosters in `names.ini`**: import `.txt/.csv/.xlsx/.xls` once under a
> label (multiple snapshots), so moving/deleting the source no longer loses the roster
> or silently falls back to 1–99; numeric ranges still work.
> ③ **Fixes**: switching from a larger profile to a smaller one and back no longer
> truncates the roster or clears groups; OCR keeps group numbers global across pages;
> packaging bundles the native `ocr_mnn` component, PP-OCRv4 rec int8 model,
> openpyxl / xlrd and the layered modules (no Python OCR runtime deps).
> ④ **Maintainability**: `ocr_mnn` prebuilt assets (macOS / Windows binaries and model)
> are committed to the repo; the Windows binary is cross-compiled locally with Zig and
> pinned by SHA-256 in `data/ocr_mnn_manifest.py`; CI does not compile C++.
> Full regression suite: 24 checks.

---

<a id="en-usage"></a>

## Usage

### Floating ball: actions

| Action              | Effect                                                                  |
| ------------------- | ----------------------------------------------------------------------- |
| Double-click (left) | Draw one student                                                        |
| Drag (left)         | Move the ball                                                           |
| Right-click         | Menu: multi-draw 2–10 / points / profiles / Japanese 3-line names / open panel / draw a name / full reset / About / quit |
| On draw             | Brief golden flash                                                      |

### Points panel

| Action                | Effect                                                                       |
| --------------------- | ---------------------------------------------------------------------------- |
| Click a card          | Reveal the action buttons                                                    |
| Double-click the name | Rename the group                                                             |
| Right-click a card    | Reset this group to zero                                                     |
| `Ctrl+Z`              | Undo the last score change                                                   |
| `1 / 2 / 3 / 4`       | `-1 / +1 / +2 / +3`                                                          |
| "Clear all"           | Set every group to zero (not undoable)                                       |
| "Log"                 | Open the read-only log viewer (the only entry point; shows both languages, current profile by default) |

> **Since 4.0 the group count belongs to a classroom profile**, so the "Group count..."
> button is gone: one profile per subject (Chemistry: 4 groups, Literature: 0 groups),
> each with its own group count, names, scores and draw counts. Change the count from
> the floating ball → Profiles.

Group names may be arbitrarily long (foreign names are often dozens of characters):
cards and the draw popup elide them with "…" and put the full name in a tooltip. The
popup first shrinks the font, then clamps the window to the screen width, so a long name
never pushes the window off screen.

![Long names and English default group names](docs/images/long-names-en.png)

The image above also shows default group names in English mode: renamed groups keep
their custom name, untouched ones show `Group 4/5/6`.

### Classroom profiles: one data set per subject (4.0)

Floating ball → Profiles lets you create one profile per subject:

```
Chemistry   4 groups   names: Eagles…   scores: +5…   draw counts: tracked separately
Literature  0 groups   grouping off (the points panel refuses to open and says why)
```

- **Group count, group names, scores and draw counts all belong to the profile.**
  Switching profiles swaps the whole set; draws in Chemistry never leak into Literature.
- Profiles live only in the event chain (same signing and encryption as scores), so they
  **produce no files**; export/import carries every profile with its names, scores and counts.
- A fresh install gets one 6-group default profile, so scoring works out of the box.
  Delete them all and they stay deleted — that was your decision, not a bug.
- Edits are written only when you press Save in the profile window.
- **ID mode**: tick "Use ID mode" in the profile window and set a count; that profile
  then uses a numeric 1..N roster, applied automatically when switching to it. Without
  it, the bound external roster is used. Grouping logic is otherwise unchanged.
- **OCR grouping** (built in since 5.1, enhanced in 5.2, ready out of the box): the
  "OCR grouping" button in the profile window accepts **multiple handwritten group
  photos at once**, merges them in page order, and matches names one-to-one against
  the current roster:
  - **Lightweight native recogniser (new in 5.2)**: `ocr_mnn/` pairs PP-OCRv4 rec
    (MNN int8 weights, recognition only, no detector) with native row slicing,
    ruled-line removal, three-width sliding windows, roster-constrained CTC and
    band layout grouping; measured 32/32 correct on two handwritten sample pages
    with ~30 MiB peak RSS.
  - **Roster-constrained, unique assignment**: only names in the current roster are
    scored with CTC; each person joins at most one group, and confident matches
    outside the detected bands are left unmatched for review instead of guessed.
  - **Roster switching no longer truncates (fixed in 5.2)**: switching from a larger
    profile to a smaller one and back preserves the roster and existing groups instead
    of clearing members / turning them ungrouped.
  - **Review dialog never auto-closes**: it lists every group and anyone not recognised;
    a teacher must review it. "Adopt" only fills the form — press Save to persist.
  - **No forced assignment**: unrecognised people stay ungrouped and are listed separately.
  - **Fully offline**: the PP-OCRv4 rec int8 model and native `ocr_mnn` component run locally;
    photos are never uploaded.
  - **No extra install**: native `ocr_mnn` binaries + model and openpyxl / xlrd are bundled; no
    rapidocr / onnxruntime needed. See `THIRD-PARTY-NOTICES.md`.

> **Read this before upgrading to 4.0**: the 4.0 chain is not compatible with 3.x
> (3.x kept names and scores globally; 4.0 moves all of it into profiles). The old chain is
> never rewritten — the app reports "data from an older version (3.x)" and asks you to
> re-enter the names and scores from `config.ini` under Profiles. The original file stays
> at `Data/ledger.esc`.

### Management panel: settings

- "Name source": import `.txt/.csv/.xlsx/.xls` with a label into `names.ini` (multiple
  saved lists), or generate a numeric range; "Reset to IDs" restores 1–99.
- "Cooldown": 1–60 minutes.
- "Start at login": writes an auto-start entry for the current user.
- "Hide ball": temporarily hide or show the ball.
- "Clear history": clears draw history and cooldowns but **keeps** lifetime fairness
  counts.
- "About": version, copyright, the no-warranty notice and the full Apache-2.0 text,
  (also available from the tray menu and the ball's right-click menu).
  The version has a **single source of truth**: only edit `VERSION` in
  `ui/about_dialog.py` (currently `5.2.1`):
  - the Windows spec substitutes it into the `version_info.txt` template and writes
    `version_info.generated.txt` for PyInstaller (the template is no longer edited by hand);
  - the macOS spec reads it directly for `CFBundleShortVersionString` / `CFBundleVersion`.
- Tray → "Full reset...": choose group names, scores, lifetime fairness counts and draw
  history individually.
- The About window is **non-modal**: drawing from the floating ball still works while the
  licence is open, and the result popup appears above it (Apache-2.0 only requires the
  licence to be viewable, not that it blocks the app).
- A reset **verifies the write**: if the disk write fails (on Windows `os.replace` fails
  when the file is locked or read-only) a "Reset did not fully apply" dialog reports the
  OS reason and the UI falls back to the real on-disk data instead of pretending success.

---

<a id="en-motion"></a>

## UI & motion (measured)

All micro-interactions follow Apple HIG pacing; every constant is measured and
calibrated (`anim.py` / `genie.py` / `glyph_cache.py`):

| Interaction | Parameters | Implementation |
| --- | --- | --- |
| Press scale | 0.95 · 110ms OutCubic down / 180ms OutBack release | QStyle painting + painter transform; zero cost at rest |
| Score CountUp | 350ms OutCubic; rapid clicks continue from the animated value | custom Property (`shownScore`) + QPropertyAnimation 350ms |
| Panel close / open | Dock Genie: per-column continuous warp 480ms (bezier arc whip + OutBack overshoot) + floating-ball receive pulse 1.14→1.0 | bitmap column warp, double smoothstep (zero velocity at both ends — no jump) |
| Reveal | last 6 ticks stretch 60→150ms; cards 220ms OutCubic fade-in + 40ms stagger | glyph-cache rendering |
| Japanese 3-line names | roma 0.6x / kana 1.0x / zh 0.75x hierarchy, glyph-cache hit rendering | glyph cache |

**Genie notes** (`genie.py`): the real window hides immediately (never blocks input);
the overlay is click-through; gracefully degrades to a plain close when the ball is
hidden. First frame is pixel-aligned — measured `frameGeometry` vs `grab()` divergence
is 124×64px (title bar), which *would* cause a visible jump if uncorrected.

**Frame-rate measurements** (offscreen + on-device):

| Scenario | Measured |
| --- | --- |
| Rolling render, single `_apply` | 0.0049ms median — glyph-cache hit rate 99.5% |
| 6 cards × 180 rolling frames | 0.0259ms/frame (old implementation 0.3ms → **~12×**) |
| Points panel, 100 rapid clicks (animation + persistence) | ≤0.9ms per event, zero UI freeze |

### Performance, measured (real-chain numbers, not theory)

| Scenario | Measured |
| --- | --- |
| Score change end-to-end (145-entry chain · 400-entry log · 3 copies + config flush) | steady-state **5.0ms** / first hit 13.5ms (checkpoint build) |
| Full-chain replay without checkpoint | ~0.08ms/entry → ≈80ms at 1,000 entries (this is why the checkpoint exists) |
| Resident native server | saves ≈2.2ms fork/exec per op; **watchdog auto-degrades** to one-shot — the UI thread can never hang on a wedged native call |
| Operation log | LG3 block append; synchronous main + `.bak` writes (≤400 entries); hidden copy deferred by a dirty flag until read/exit |

**Complexity proof** backing the O(1)/O(log n) table: a score change appends one signed
record + reads ~1KB checkpoint (`_ck_usable` trusts it via an O(1) `anchor.chain_size`
check); MMR append is O(log n); on checkpoint invalidation it automatically falls back
to O(n) replay and rebuilds — **correctness never depends on the fast path**; the fast
path is pure performance.

---

<a id="en-language"></a>

## UI language (中文 / English / 日本語)

The UI, dialogs, tray and ball menus support **three languages**, switched
**live with no restart**.

- **How to switch**: the language dropdown at the bottom of the management panel
  (`中文` / `English` / `日本語`). Selecting one switches instantly — every live
  window calls `retranslate()` with lazy evaluation and dirty flags; hidden windows
  are marked and refresh on `showEvent`, so no redundant repaint happens. Popup menus
  and the profile dialog are rebuilt on open, so they pick up the new language for free.
  **No "restart now?" prompt any more.**
- **Per-profile language**: each class profile can bind its own language (follow app /
  Chinese / English / Japanese); switching profiles switches the UI language too.
- **Default**: follows the system language on first run, then the saved choice.
- **Override**: `CLASSMANAGE_LANG=zh|en|ja` has the highest priority and is never written
  back (used by screenshots and automated tests).
- **Operation log**: entries still store a fixed **Chinese + English pair** (kept for
  long-term, cross-version comparison; it does not drift with the UI language) and the
  viewer shows both lines — history stays readable even in Japanese UI.
- **Default group names follow the language**: groups still using a default name are
  shown in the current language (`第一组…` / `Group 1…` / `第1组…`); **names the teacher
  customised are left untouched**, as is the log content.
- **The language is stored twice**: in `config.dat` (`meta.language`) and in `QSettings`.
  Startup order: `CLASSMANAGE_LANG` env var > `config.dat` > `QSettings` > system language.
  (Reason: on Windows the registry can be redirected or permission-restricted, so
  `QSettings` alone made the switch look ineffective.)
- **Startup diagnostics**: `startup.log` next to the config records version, frozen
  state, the language read from all three sources, the effective language and the
  single-instance result (last 40 lines, failures silent).
- **Restart mechanism retained**: the immediate-restart / lock-handover / kill-old
  logic in `restart.py` is still wired (`main.py` connects `restart_requested`) for
  scenarios that need a full restart, but **language switching no longer uses it** —
  live retranslation replaced "restart to apply".

### Japanese three-line name mode

With Japanese enabled (UI set to `日本語`, or a profile bound to Japanese), draw cards
render three lines: **romaji (small) / kana (normal) / original Chinese name (slightly
smaller)**, with sizes always romaji < Chinese < kana.

- No IME needed: the teacher types only the Chinese list; the three lines are derived
  at render time. Works fully offline in the classroom.
- **Polyphone disambiguation by meaning**: the whole name goes through `pypinyin` to
  determine each character's Chinese reading, then an etymology bridge table maps it
  to the matching Japanese on-reading — "音乐" → GAKU (music etymon), "欢乐/天乐" →
  RAKU (joy etymon). The same character can read differently in different names.
- Common surnames use a fixed 100-surname table (kan-on first); other characters fall
  back to Unihan's on-readings.
- Characters with no on-reading fall back to a single Chinese line — no popup, no guess.
- Fonts `Noto Sans CJK SC` (primary) and `Noto Sans CJK JP` (fallback) (OFL-1.1) are bundled; data sources and licences are in
  [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md) and `resources/data/SOURCE.json`.

| Chinese UI                                            | English UI                                               |
| ----------------------------------------------------- | -------------------------------------------------------- |
| ![Chinese points panel](docs/images/points-panel.png) | ![English points panel](docs/images/points-panel-en.png) |

The dropdown at the bottom right is the language switch:

![English main window with language selector](docs/images/main-window-en.png)

Scripts under `tools/` always print English, so their output can be pasted into issues
or CI logs.

---

<a id="en-data"></a>

## Data and security

There are two mechanisms, and **the authoritative source for scores is the event chain**;
the config file only caches them.

### 1. Event chain (scores)

Every score / group-name / group-count change goes through the native modules `cmd_sign` / `cmd_verify`:

```text
UI action
  → the native module validates the rules (group 1..24, score ±1,000,000, name length)
  → encrypt (XChaCha20-Poly1305) + chain head (BLAKE2b-256) + sign (Ed25519)
  → append to Data/ledger.esc
```

At startup the whole chain is verified and replayed, yielding each profile's group
names and scores directly; `config.dat` holds only UI preferences (language etc.), no
scores.

| File / location                           | Role                                              |
| ----------------------------------------- | ------------------------------------------------- |
| `Data/ledger.esc`                         | event chain, base64 lines, append-only            |
| `Data/anchor.json`                        | anchor: how long the chain ever got, and its head |
| `~/.cache/classmanage/<hash>/anchor.json` | hidden copy of the same anchor                    |
| `~/.cache/classmanage/<hash>/ledger.esc`  | shadow copy used for automatic restore            |
| `native/cmd_sign` / `native/cmd_verify` (`.exe` on Windows) | native: sign / verify / crypto / chain |

**What it stops** (all measured):

| Attack                                    | Result                                                 |
| ----------------------------------------- | ------------------------------------------------------ |
| Edit any record                           | signature fails, chain rejected                        |
| Delete records in the middle              | sequence gap, chain rejected                           |
| Replace `Data/` with an old copy          | chain shorter than anchor → restored from shadow       |
| Delete `Data/` entirely                   | detected as deleted → restored from shadow             |
| Replace `config.dat` too                  | still caught, because the anchor is not inside `Data/` |
| Copy the data to another machine          | different machine fingerprint, signature fails         |
| Read the source to find a "set score" API | rules live in the native module; the API only accepts deltas |

**What it does not stop** (the boundary):

- a **full snapshot** restore that also replaces `~/.cache` (requires knowing all three
  locations — that is deliberate forgery);
- **looping the legitimate API** on the teacher's machine to add many points (it leaves N
  signed, timestamped events that are obvious and cannot be deleted).

### 2. Config file (UI preferences + score/name cache)

UI language and similar preferences use the four-level fallback. Group names and scores
are **authoritative in the event chain (part 1 above)**; `config.dat` / `config.ini` here
only keep a cache and view-only copy, overwritten by the chain replay on startup:

| File / location           | Role                                        | Program behaviour          |
| ------------------------- | ------------------------------------------- | -------------------------- |
| `config.dat`              | primary encrypted file (AES-256-GCM)        | read + write               |
| `config.dat.bak`          | encrypted backup next to it                 | read (restore) + write     |
| `QSettings` hidden backup | Windows registry / macOS plist (`QSettings` cross-platform backend) | read (restore) + write     |
| `config.ini`              | plain-text view copy                        | **write only, never read** |

```text
config.dat → config.dat.bak → QSettings hidden backup → legacy plaintext (one-time migration) → defaults
```

Whenever a lower level succeeds, the levels above it are rewritten (automatic repair).

### `config.dat` / `config.dat.bak`

- Contents are `nonce(12B) + ciphertext + GCM tag(16B)`; opening it in a text editor
  shows nothing but garbage.
- **The `score_*` entries are only a cache**: at startup they are overwritten by the
  event-chain replay, so editing them alone has no effect.
- GCM is authenticated encryption: changing a single byte makes decryption fail and the
  program falls back to the next copy.

### Key

- A 32-byte key is generated on first run at `~/.classmanage_key` (mode `600` on
  macOS).
- It is not hard-coded in the source and is isolated per user account.
- If the key file cannot be written the app does not crash; it degrades to a per-run key
  and records the reason in `crypto_utils.key_error()` (inspect with
  `tools/config_crypto_check.py`).

### `config.ini` (view copy)

Regenerated on every save, starting with `# 仅供查看，修改无效` ("view only, edits have
no effect"). **The program never reads it**; manual edits do not affect scores — use the
UI instead.

### `QSettings` hidden backup

A second copy of the same ciphertext in a system-level location that is hard for
students to find or delete:

```text
Windows : HKCU\Software\YourOrg\ClassManageSystem
macOS   : ~/Library/Preferences/com.YourOrg.ClassManageSystem.plist
```

Using `QSettings` instead of `winreg` keeps one code path across Windows/macOS and
avoids `ModuleNotFoundError`. Write failures are ignored silently and never
affect the main flow.

### `points_log.dat` (operation log)

- Automatically records: add/subtract, undo, reset one group, clear all, group-count
  change and full reset.
- Nothing is recorded when the score does not change; renaming a group is not a score
  change and is not recorded.
- **Append-only**: the last 400 entries are kept (`seq` counts all historical entries and
  keeps growing), so "the copy with the highest `seq` wins" — even a **rollback attack**
  that overwrites the main file with old ciphertext is repaired automatically.
- A full reset never clears the log, it only appends a marker: an audit trail must not be
  erasable with one button.
- There is **no plaintext copy on disk**; the only entry point is the "Log" button in the
  points panel.
- Each entry stores a `(timestamp, Chinese, English)` triple; legacy plain-text entries
  remain readable (the English side is empty and the original text is shown).

### Draw counts (in the event chain since 4.0)

Lifetime draw counts drive fair weighting. Since 4.0 they live **per profile in the
event chain** (`Data/ledger.esc`), with the same signing, encryption and monotonic
timestamps as scores — there is no plain-text `stats.ini` on disk anymore. On the chain
they are stored as `(roster index, cumulative count)`, never names, so fixing a typo in
the roster still matches up.

- **Per profile**: draws in Chemistry have no effect on Literature; switching profiles
  swaps the whole set of counts.
- **"Clear history" leaves them alone**: it only clears history and cooldowns, so
  weighting does not degrade into "independent randomness per lesson". Only a full reset
  with "Lifetime fairness counts" ticked zeroes them.
- **Legacy plain text is migrated once**: a 3.x `stats.ini` is read into the chain on
  first run and then deleted; the app never reads it again, so editing it by hand has no
  effect.

> If the chain cannot be written during migration (roster not aligned), the app reports
> an **explicit error** rather than silently dropping counts — better to say so in class
> than to show "saved" while nothing was written.

### `crash.log`

In the same directory as the config; records Python tracebacks and native crashes, up to
200 entries. **0 bytes means there was no crash.**

### `startup.log`

In the same directory as the config, **purely for diagnosing startup/restart problems**:
each start appends a few lines (version, frozen/restarted, the language read from the env
var / `config.dat` / `QSettings`, the effective language, whether the single-instance lock
was acquired, whether a restart was started). The last 40 lines are kept, write failures
are silent, and the file is git-ignored.

### Where data lives

Config and logs are written next to the program (for builds: the directory containing the
EXE / `.app`, never inside the `.app` bundle). If that directory is not writable,
everything falls back to:

```text
Windows  : %APPDATA%\ClassTerminal2411\
macOS    : ~/ClassTerminal2411/
```

---

<a id="en-design"></a>

### 3. Performance: the chain never slows down

Complexity and measured numbers: see [UI & motion (measured)](#en-motion) — O(1) score
changes, O(log n) MMR verification, and the real-chain numbers behind them.

## Core design: why not plain random

`random.choice` is uniform for *each draw* but not for *each student over a term*. With
40 students, someone being drawn twice while someone else is never drawn is a common
clustering effect — students perceive it as "the teacher always picks them".

`NameEngine` therefore uses a weighted least-drawn-first model (group weighting was
added in 4.0):

```text
deficit = max_count - count
weight = (deficit + 1) ** FAIRNESS_STRENGTH

# personal recency: recently drawn students are discounted, recovering linearly
ratio = gap / RECENT_GAP                       # gap = draws since last pick
weight *= RECENT_PENALTY + (1 - RECENT_PENALTY) * ratio

# group weight (only when the active profile uses groups): behind groups rank higher
weight *= (group_deficit + 1) ** (GROUP_STRENGTH / FAIRNESS_STRENGTH)
weight *= group_penalty                        # heavy penalty for back-to-back same group

weight = max(weight, MIN_WEIGHT)               # everyone eligible keeps a chance
```

Group and personal weights multiply, so the effective between-groups bias is
`GROUP_STRENGTH / FAIRNESS_STRENGTH = 2`: a one-draw group deficit counts about twice a
one-draw personal deficit — this prevents several draws in a row landing in the same
group and piling up points there.

The parameters live at the top of `core/name_engine.py`:

| Parameter                | Default | Meaning                                                                          |
| ------------------------ | -------:| -------------------------------------------------------------------------------- |
| `FAIRNESS_STRENGTH`      | `4.0`   | How strongly to favour the least-drawn student. At 9 it approaches fixed rotation.|
| `RECENT_GAP`             | `4`     | Being drawn within the last N draws lowers the weight.                           |
| `RECENT_PENALTY`         | `0.35`  | Weight floor for the most recently drawn student, to avoid streaks.              |
| `MIN_WEIGHT`             | `0.01`  | Every eligible student always keeps a chance.                                    |
| `GROUP_STRENGTH`         | `8.0`   | Group bias strength; must exceed `FAIRNESS_STRENGTH`.                            |
| `GROUP_STREAK_LOOKBACK`  | `12`    | How many recent draws to scan for a same-group streak.                           |
| `GROUP_PENALTY_ADJACENT` | `0.05`  | Penalty for back-to-back draws from the same group (gap ≤ 1).                    |
| `GROUP_PENALTY_GAP`      | `0.35`  | Penalty when exactly 2 draws apart; no penalty beyond that.                      |

Two resets with different semantics:

- `clear_history()`: clears draw history and cooldowns, **keeps** lifetime counts — this
  is the teacher's pre-lesson "Clear history".
- `reset_fairness()`: also zeroes lifetime counts — for a new term, a different class, or
  a full reset.

After changing fairness parameters, re-run the benchmarks:

```bash
python tools/fairness_benchmark.py
python tools/fairness_burnin.py
```

---

<a id="en-platform"></a>

## Platform support

> **Windows and macOS only**: this project ships binaries for those two platforms
> (`.exe` / `.dmg`) only. There is no Linux executable (ELF); Linux support has been
> shelved indefinitely. The `sys.platform` branches in the source are defensive
> compatibility guards (so the app does not crash where `winreg` is absent), not a
> promise of Linux support.

| Capability                                 | Windows                                      | macOS                                                               |
| ------------------------------------------ | -------------------------------------------- | ------------------------------------------------------------------- |
| Drawing / scoring / log                    | ✅                                            | ✅                                                                   |
| Sits above full-screen apps                | ✅ `SetWindowPos`                             | ✅ accessory policy + overlay attributes (verified)                  |
| Dialogs above full-screen apps             | ✅ `SetWindowPos(HWND_TOPMOST)` (since 2.0.0) | ✅ dialogs raised to level 26 (verified)                             |
| Dialog placement with a hidden main window | ✅ centred on the cursor's screen             | ✅ centred on the cursor's screen                                    |
| Tray / menu bar icon                       | ✅ colour tray icon                           | ✅ template image; **hidden when the menu bar auto-hides**           |
| Light / dark mode                          | ❌ no auto-follow (env var override)          | ✅ follows system                                                    |
| System-level hidden backup                 | ✅ HKCU registry                              | ✅ `~/Library/Preferences` plist                                     |
| Ball always on top                         | ✅ `SetWindowPos(HWND_TOPMOST)`               | ✅ level + `CanJoinAllSpaces` / `FullScreenAuxiliary` / `Stationary` |
| Dock icon                                  | —                                            | ❌ none (the cost of the accessory policy, see below)                |
| Start at login                             | ✅ registry Run key                           | ✅ LaunchAgent                                                       |
| Data location when frozen                  | ✅ next to the EXE                            | ✅ **next to** the `.app` (not inside)                               |

Conventions: **never `import winreg` directly** (use `try/except ImportError`), wrap all
platform-specific calls in `try/except` with silent degradation, use PySide6's built-in
`QSettings` for storage, and keep colours and fonts in `ui/theme.py`.

---

<a id="en-packaging"></a>

## Packaging

> **PyInstaller cannot cross-compile**: on macOS you only get a macOS build; the `.exe`
> must be built on Windows (locally or on a Windows runner). The test suite is
> headless-safe now (`QT_QPA_PLATFORM=offscreen`), so it no longer needs a display.

### Windows — build locally or let CI do it

> Release split (since 5.2): **Windows is built in cloud CI** (`build-windows.yml` on pushes
> to `main`/`master`, pull requests, manual dispatch and a daily schedule);
> **macOS is built locally on the self-hosted `macos-local` runner** (`build-macos.yml` is
> `workflow_dispatch` only, avoiding the cloud macos-15 queue); `release.yml` publishes a
> GitHub Release automatically once both platforms succeed for the same commit. The test
> suite is headless-safe, so no display is required.

On any Windows machine, build with:

```bat
packaging\windows\build.bat
```

The script creates a `.venv-build` virtualenv, installs dependencies, runs the self-check
and packages a directory `dist\ClassManageSystem\` (containing `ClassManageSystem.exe`
and `_internal\`), which the installer then turns into a setup program.

**The pip index is auto-selected** — you do not have to figure out which country you are in:

| Usage                    | Behaviour                                                                       |
| ------------------------ | ------------------------------------------------------------------------------- |
| `build.bat`              | **Auto-select**: probes every candidate index and uses the fastest that answers |
| `build.bat official`     | Force the official PyPI; skip probing                                           |
| `build.bat <mirror URL>` | Force one index; the trusted host is parsed from the URL                        |

How auto-select works: `curl.exe` sends a 1 KB ranged request to each candidate and returns
`%{http_code}` plus `%{time_total}`; the seconds are converted to whole milliseconds and the
smallest wins (`000` counts as unreachable). Batch has no floating point, so the conversion is
string padding — `0.042` becomes integer part `0` plus the first three fraction digits `042`
= **42 ms**. The `1!F3!-1000` trick stops `042` from being read as octal 34.

Without `curl` (not bundled before Windows 10 17063) probing is skipped and the built-in order
is used instead: **Tsinghua → Aliyun → pypi.org**.

If the chosen index dies mid-install, the script **automatically retries the next candidate**
instead of aborting on the first timeout — the PySide6 base wheel is about 100 MB, so this
matters more than the probe does.

The index only applies to that one command — **no `pip.ini`, no global pip changes**.

### macOS

```bash
packaging/macos/build.command        # double-clicking also works
```

Produces `dist/ClassManageSystem.app` for the **current CPU architecture** (arm64 on
Apple Silicon; a universal build needs universal2 Python + PySide6).

### Installer artifacts

| Platform | Artifact                                   | Notes                                                                                                                                            |
| -------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| Windows  | `ClassManageSystem-<version>-Setup.exe`    | Inno Setup installer: **per-user** (`%LOCALAPPDATA%\Programs`), **no admin rights**; license page, Start-menu and desktop shortcuts, uninstaller |
| Windows  | `ClassManageSystem-<version>-portable.zip` | portable, unzip and run                                                                                                                          |
| macOS    | `ClassManageSystem-<version>.dmg`          | drag to Applications; falls back to a zip when DMG creation is not permitted                                                                     |

The Windows installer is produced by CI (`.github/workflows/build-windows.yml`):
tests → PyInstaller onedir → Inno Setup → upload installer and portable zip.
The macOS DMG is built by manually dispatching `build-macos-app` on the local
`macos-local` runner.

### About the artifacts

- Directory layout (`dist/ClassManageSystem/`) plus an installer; the target machine
  needs no Python.
- **The native modules ship inside the package**: `_internal/native/cmd_sign(.exe)` and
  `cmd_verify(.exe)` (macOS: `Contents/Frameworks/native/`). Without them the app can only run
  read-only, so the packaging config **fails the build** when it is missing.
- **Qt ships as separate files** (`Qt*.dll` / `.framework` under `_internal/`) and can be
  replaced after installation, which satisfies LGPL v3's "user can replace the library".
  A single-file EXE cannot do that, so it is no longer used.
- Config and logs are written next to the EXE / `.app` (falling back to
  `%APPDATA%\ClassTerminal2411` for read-only directories); the key lives in the home
  directory.
- **Signing status**: Windows is not code-signed (SmartScreen → "More info → Run anyway").
  macOS carries a complete **ad-hoc bundle signature** (no Developer ID, not notarised);
  on another Mac follow the [macOS first-launch notice](#download-a-ready-to-run-build):
  drag into Applications → System Settings → Privacy & Security → **Open Anyway**.

---

<a id="en-layout"></a>

## Project layout

```text
├── main.py                          # entry point: wire components, connect signals, run
├── requirements.txt
├── names.txt                        # sample name list
├── LICENSE                          # Apache License 2.0
├── NOTICE                           # attribution notice (Apache-2.0)
├── THIRD-PARTY-NOTICES.md           # all third-party components and bundled data licences
├── vendor/                          # vendored third-party Python packages
│   └── pypinyin/                    # Chinese polyphone disambiguation (MIT, LICENSE.txt)
├── resources/                       # bundled read-only data (manual copy into onedir)
│   ├── data/                        # on-reading/variant/surname/bridge tables + SOURCE.json
│   │                                # see resources/data/README.md (large tables: generated)
│   └── fonts/                       # Noto Sans CJK SC / JP fonts + OFL licence
├── reading_tools/                   # human-facing inspect tools (not in the test suite)
│   └── lookup_reading.py            # look up a character's Japanese reading + its source table
├── native/                          # native modules (closed-source release: binaries only, no sources or build definitions in the repo)
│   ├── LICENSE                      # proprietary licence: use with the app, no redistribution
│   ├── cmd_sign / cmd_verify         # signer / verifier (macOS binaries)
│   ├── cmd_sign.exe / cmd_verify.exe # Windows binaries
│   └── native_backup/               # recoverable gz copies (see namepicker/native_backup/)
│       (closed-source release: binaries only, no sources or build definitions in the repo)
├── docs/images/                     # README screenshots (generated by tools/make_screenshots.py)
│
├── data/                           # persistence + security chain (no Qt widgets)
│   ├── ledger.py / config_store.py / log_store.py / stats_store.py
│   ├── crypto_utils.py / backup_store.py / atomic.py
│   ├── name_store.py               # names.ini labelled roster snapshots (path-independent)
│   └── native_bridge.py / native_manifest.py / integrity.py / guard.py / sntp.py
├── core/                           # business core (pure logic)
│   ├── name_engine.py              # drawing: fair weighting / cooldowns / history
│   ├── profiles.py                 # classroom profiles: counts/names/scores
│   ├── name_sources.py / profile_lang.py   # roster binding / per-profile language (sidecar)
│   ├── roster_import.py            # one-shot TXT / CSV / XLSX / XLS import
│   ├── ja_mode.py / history_model.py / export_import.py / wipe_service.py
├── infra/                          # infrastructure (lowest layer)
│   ├── i18n.py                     # trilingual tr(zh,en,ja) / both()
│   ├── paths.py                    # repo root lookup (no hardcoded dirname levels)
│   └── crash_log.py / startup_log.py / single_instance.py / restart.py / updater.py
├── ui/                             # presentation layer
│   ├── main_window.py              # management panel, tray, language switching
│   ├── points_window.py            # points panel + log viewer
│   ├── profile_dialog.py           # profiles (ID mode / OCR button)
│   ├── draw_popup.py / floating_ball.py / about_dialog.py
│   ├── theme.py / widgets.py / anim.py / glyph_cache.py / ja_name.py
│   ├── dialogs.py / legacy_dialog.py / wipe_dialog.py
│   └── macos_window.py / win_window.py / genie.py
├── ocr/                            # OCR grouping (thin glue + review dialog)
│   ├── mnn_backend.py              # launches native ocr_mnn CLI, parses JSON
│   ├── grouping.py                 # text parsing + roster-constrained matching + group bands
│   └── review_dialog.py            # review dialog (never auto-closes, shows headcount gap)
├── ocr_mnn/                         # native lightweight recognizer (MNN int8 + slicing/CTC)
│   ├── pipeline.cpp / mnn_rec.cpp  # row/band detection, roster CTC, MNN inference
│   ├── mnn_win_api.hpp / mnn_bridge.def  # Windows MSVC export bridge for Zig cross-build
│   └── build_win_zig.sh            # local prebuilt Windows x64 binary (CI does not compile C++)
├── ocr_native/                     # Apache-2.0 open-source C++17 image front end
│   ├── include/ocr_prep/           # image / integral / filters / geometry / pipeline headers
│   ├── src/                        # layered implementation + CLI-only main.cpp
│   ├── tests/test_ocr_prep.cpp     # C++ unit tests (run by build.sh / ctest)
│   ├── CMakeLists.txt / build.sh / build.bat
│   └── bin/                        # build output (generated in CI, not committed)
├── namepicker/                     # compatibility shim: old paths mapped to the new packages
│   ├── __init__.py                 # sys.modules aliases, old imports keep working
│   ├── _init_.md                   # full module responsibility guide
│   └── native_backup/              # recoverable native binary copies (gz, spec path unchanged)
├── packaging/
│   ├── windows/                     # PyInstaller spec, icon, version info, build.bat
│   ├── macos/                       # PyInstaller spec, icns, build.command
│   └── make_icon.py                 # generates the Windows icon (Qt, no Pillow)
│
├── tools/                           # test and dev scripts (not shipped)
│   ├── run_all_tests.py             # one-shot full suite (interpreter / timeout / isolation)
│   ├── make_screenshots.py          # generate docs/images screenshots (zh/en/ja, light/dark, 4K)
│   ├── config_check.py              # storage round-trip (no Qt)
│   ├── config_crypto_check.py       # encryption / tamper recovery / migration
│   ├── log_crypto_check.py          # operation log: auto record / tamper recovery / anti-rollback
│   ├── ledger_check.py              # event chain: append / duplicate-seq repair / timestamp monotonicity
│   ├── native_check.py              # native module: op encoding / replay / out-of-range drop
│   ├── profile_check.py             # profiles: switching / score independence / export-import round trip
│   ├── group_check.py               # group weighting / assignment regression
│   ├── stats_check.py               # draw counts: per-profile / roster alignment / legacy migration
│   ├── export_check.py              # snapshot export/import round trip
│   ├── tamper_check.py              # tamper: binary / chain / manifest hashes
│   ├── packaging_check.py           # packaging manifest and binary consistency
│   ├── updater_check.py             # version-check logic
│   ├── lint_check.py                # static checks
│   ├── windows_check.py             # Windows checks (registry / topmost / encoding / locks)
│   ├── macos_check.py               # macOS checks (menu bar / overlay / dark / fullscreen)
│   ├── _fullscreen_helper.py         # helper process that enters native fullscreen
│   ├── smoke_test.py                # GUI smoke test
│   ├── group_count_stress.py        # group count (profiles) + stress (100 rounds default, STRESS_ROUNDS override)
│   ├── wipe_check.py                # full reset: selection and per-part clearing
│   ├── i18n_check.py                # bilingual / persistence / log / restart handover
│   ├── fairness_burnin.py           # 10k single draws + chi-square test
│   ├── fairness_benchmark.py        # fairness tuning benchmark
│   ├── reset_fairness_benchmark.py  # teacher clear-history workflow simulation
│   ├── weighting_demo.py            # old vs new algorithm distribution
│   ├── repro_quit.py                # minimal repro of "closing panel quits app"
│   ├── _v4_fixture.py               # V4 fixture: temp chain + profile + ConfigStore
│   ├── _settings_isolation.py       # QSettings namespace isolation for tests
│   ├── _headless.py                 # headless mode: suppress all modals for CI
│   ├── _version.py / _encoding.py   # version read / terminal encoding helpers
│   ├── bump_version.py              # bump version (major/minor/patch)
│   ├── make_build_info.py           # generate build-info.txt
│   ├── make_version_json.py         # generate release version.json
│   ├── make_native_manifest.py      # recompute native hashes and backups
│   ├── normalize_bundle.py          # normalise packaged bundle
│   ├── obfuscate_source.py          # native source string obfuscation helper
│   ├── preflight_check.py           # pre-release checks
│   ├── run_all_tests.command        # macOS double-click launcher
│   └── run_all_tests.bat            # Windows double-click launcher
│
└── .github/workflows/         # CI: Windows installer (cloud) / macOS local runner dispatch / auto Release
```

---

<a id="en-tests"></a>

## Tests

**Easiest way**: double-click `tools/run_all_tests.command` (macOS) or
`tools/run_all_tests.bat` (Windows), or run:

```bash
python tools/run_all_tests.py            # everything, offscreen (CI-equivalent)
python tools/run_all_tests.py --gui      # real windows, for local debugging
python tools/run_all_tests.py -k wipe    # only tests whose name contains "wipe"
python tools/run_all_tests.py -q         # failures only (default prints everything)
```

It picks the interpreter (`.conda` → `.venv-build` → current Python), gives
data-writing tests a temporary `HOME`, and applies a per-test timeout so one stuck test
cannot block the run.

Run a single test:

```bash
python tools/config_check.py           # fastest, no Qt: storage read/write/merge/reset
python tools/config_crypto_check.py    # encryption: garbage, edits ignored, tamper/delete recovery
python tools/log_crypto_check.py       # log: auto-record, no plaintext copy, anti-rollback
python tools/windows_check.py          # platform self-check (real branches on Windows)
python tools/macos_check.py            # platform self-check (tray/overlay/dark/activation/dialogs)
python tools/macos_check.py --fullscreen   # additionally verify a real native full screen
python tools/smoke_test.py             # GUI smoke: signals, layout, persistence, undo, multi-draw
python tools/group_count_stress.py     # group count + stress test (100 rounds)
python tools/wipe_check.py             # full reset: selection and per-part clearing
python tools/i18n_check.py             # trilingual: default group names, live language switch, long-name elision, bilingual log (GUI required)
python tools/native_check.py           # native module: state machine, rule rejections, tamper/reorder/other-machine
python tools/ledger_check.py           # event chain: migration, native-module scoring, rollback detection, shadow restore
```

- `wipe_check` now also covers: a failed write must be reported (read-only directory),
  the UI falls back to the on-disk data, and `os.replace` retries transient Windows locks
  before failing.
- `i18n_check` now also covers: drawing works while About is open, dialog placement with a
  hidden parent, language dual persistence, **live language switching** (no
  `restart_requested`, no restart prompt), per-profile language binding, cross-process
  single-instance retries, and the legacy-data notice (bilingual, 10-second gate, shown
  once only).
- `windows_check` now also covers: dialogs pinned topmost (`WS_EX_TOPMOST`) and the language
  persisted in `config.dat`.
- `config_crypto_check` / `log_crypto_check` run under a temporary HOME, so your **real
  data is never touched**; with PySide6 installed they also verify the real QSettings
  hidden backup.
- The smoke test builds `MainWindow`, which touches the real registry on Windows; the
  script backs up the autostart entry and restores it afterwards, and skips on macOS/Linux.
- All tests use an isolated QSettings namespace and never pollute the real registry / plist.

Fairness-specific:

```bash
python tools/fairness_burnin.py        # cold start, skewed catch-up, chi-square, streak rate…
python tools/fairness_benchmark.py     # FAIRNESS_STRENGTH = 2/4/6/9 vs plain random
python tools/reset_fairness_benchmark.py   # simulate the pre-lesson "clear history" workflow
python tools/weighting_demo.py         # old vs new distribution
```

Regenerate the README screenshots:

```bash
python tools/make_screenshots.py                          # light (default), 4K (QT_SCALE_FACTOR=4)
CLASSMANAGE_THEME=dark python tools/make_screenshots.py   # dark, outputs *-dark.png
CLASSMANAGE_LANG=en python tools/make_screenshots.py      # English, outputs *-en.png
CLASSMANAGE_LANG=ja python tools/make_screenshots.py      # Japanese, outputs *-ja.png
# 组合：CLASSMANAGE_LANG=ja CLASSMANAGE_THEME=dark → *-dark-ja.png
# 调分辨率：SHOT_SCALE=2（默认 4）；offscreen 下同样生效、不报错
```

The script moves windows off screen before calling `grab()`, so nothing flashes on your
desktop, and it uses a temporary directory instead of your real config.

---

<a id="en-dev-notes"></a>

## Development notes

- After changing the fairness parameters at the top of `name_engine.py`, re-run the
  fairness benchmark and the burn-in test.
- `clear_history()` and `reset_fairness()` have different semantics — double-check before
  touching them.
- In `points_window.py`, old cards must be `hide()`n before being destroyed, otherwise
  they flash as standalone top-level windows.
- Card styles are cached by `(selected, colour)` to avoid heavy repaints on rapid clicks.
- The badge timer is created once and reused; never rebuild a `QTimer` on each click.
- Without a console in release builds, start debugging with `crash.log`.
- The single-instance guard **cannot rely on `QSharedMemory` alone**: on Unix the shared
  memory segment is not released when a process dies, so an orphan left by `kill -9`
  makes every later start exit silently. Liveness is now determined by whether a
  `QLocalServer` accepts a connection, with shared memory as a fallback only.
- The Qt binding is **PySide6 (Qt 6)**, not PyQt5. Migration traps:
  * `QAction` moved from `QtWidgets` to **`QtGui`**;
  * `pyqtSignal`/`pyqtSlot` → `Signal`/`Slot`, `exec_()` → `exec()`;
  * `sip.isdeleted(x)` → `shiboken6.isValid(x)`;
  * `PYQT_VERSION_STR` / `QT_VERSION_STR` do not exist — use `qVersion()`;
  * `windowModality()` returns an **enum** (`Qt.WindowModality.NonModal`) in Qt 6;
    do not compare it with the integer `0`.
- **Never touch native macOS windows under offscreen**: with
  `QT_QPA_PLATFORM=offscreen`, `winId()` is not a real NSView and sending it an objc
  message segfaults (measured: exit=-11). Every entry point in `macos_window` is guarded
  by `QGuiApplication.platformName()` starting with `cocoa`.
- **No blocking dialogs in tests**: CI/headless has nobody to click OK, so `exec()` hangs
  forever. `tools/_headless.py`'s `install()` replaces the four `QMessageBox` statics with
  immediate returns; call it before creating `QApplication` in new tests.
- **Debug scripts that touch `QSettings` / `profile_lang` / `ja_mode` must isolate settings
  first**: put `from _settings_isolation import isolate_settings; isolate_settings()` at the
  top. Forgetting it writes the user's real settings (there was an incident where the UI
  language all turned Japanese); test scripts already isolate, so the real registry / plist
  stay clean.
- **The native modules are closed-source deliverables (All Rights Reserved)**: `native/`
  ships compiled binaries only — no secondary development, no PRs. Third-party library
  licenses used by them are listed in `THIRD-PARTY-NOTICES.md`.
- **Rule validation happens in the native modules; do not duplicate it in Python**: the
  UI and `ConfigStore` never re-check "group in range / score limit". New operations go
  through `ConfigStore._ledger_apply(op, **kwargs)`; a rejection returns `False` and the
  caller must drop the change. Event records are opaque bytes to Python — do not parse
  them; ask `cmd_verify state` for the state. The group-count limits
  `MIN_GROUP_COUNT`/`MAX_GROUP_COUNT` must stay in sync with the built-in native limits.
- Packaging: `config_store._app_dir()` special-cases `.app` so data never ends up inside
  the bundle. Windows `.bat` files must be **pure ASCII + CRLF** (`.gitattributes` forces
  `eol=crlf`) and `REM` lines must not contain unbalanced parentheses — cmd's parenthesis
  counting would otherwise truncate the command mid-line.
- Dialog raising is per platform: macOS `macos_window.install_dialog_raiser()` (level 26),
  Windows `win_window.install_dialog_raiser()` (`SetWindowPos(HWND_TOPMOST)`).
  **Raise on Show only, never on WindowActivate** — a dialog that opens its own confirmation
  box gets WindowActivate, and raising again would cover that box with the parent, which
  looks like "the button does nothing".
- Opening a dialog from a `QMenu` action must go through `dialogs.defer()`; on Windows a
  synchronous modal opened inside the menu loop is not activated.
- Pass `None` as the parent when the parent window is hidden/minimised, and position the
  dialog with `dialogs.center_on_screen()`.
- All disk writes go through `atomic.replace_with_retry()`: `os.replace` fails on Windows
  while the target is locked, and retrying 3 times (0.12s / 0.24s backoff) absorbs the
  short locks taken by antivirus and indexers.
- A full reset must check `store.save()` and verify by re-reading from disk. On failure call
  `reload_from_disk()` so the UI shows the real on-disk data, then report the error —
  **never just refresh from memory**, or the UI and the disk drift apart.
- **Overlays can hide dialogs**: the points panel and the result popup use
  `NSStatusWindowLevel(25)` so they sit above full-screen slides, while modal dialogs
  (rename, confirmations) default to `NSModalPanelWindowLevel(8)` and were covered by the
  panel while still waiting for input — which looked like a frozen app. Fixed by
  `macos_window.install_dialog_raiser()`, an application-wide event filter that raises
  every `QDialog` to level 26; `tools/macos_check.py` has a regression test for it.

---

<a id="en-faq"></a>

## FAQ

### Double-clicking the icon does nothing / the process exits immediately?

Older versions permanently refused to start after leftover shared memory (see the
development notes above). The current version uses `QLocalServer` liveness detection and
restarts fine after being killed. If it still happens, check for another running instance:

```bash
pgrep -fl 'main.py|ClassManageSystem'  # macOS：源码运行是 python main.py
tasklist | findstr /I "python ClassManage"  # Windows
```

### The app disappears after closing the points panel?

Fixed: `main.py` calls `app.setQuitOnLastWindowClosed(False)`. Repro:
`python tools/repro_quit.py`.

### Scores are not saved?

Scores live in the encrypted event chain `Data/ledger.esc`, not in config.dat. Check that
the `Data/` directory is writable; for a read-only program directory it falls back to
`%APPDATA%\ClassTerminal2411\` (macOS/Linux: `~/ClassTerminal2411/`).
`python tools/ledger_check.py` and `python tools/config_crypto_check.py` help pinpoint
whether the chain, the key or the directory permissions are at fault.

### A student edited the scores in `config.ini` — why has nothing changed?

Because the program **never reads `config.ini`** — it is a plain-text view-only copy,
overwritten on every save. What actually counts is the encrypted event chain
`Data/ledger.esc`, which holds all group names, scores, profiles and draw counts. Editing
`config.dat` does not help either: GCM authenticated encryption makes decryption fail and
the app restores from a backup. Deleting does not help either — the chain is restored from
`.bak` or the hidden copy, and config.dat from `.bak` / the QSettings hidden backup.

### Can the operation log be deleted?

No, by design. It is append-only and even a full reset only adds a marker. To archive it,
screenshot it or copy the text from the viewer.

### Does "Clear history" break fairness?

No. It only clears history and cooldowns; lifetime counts stay per profile in the
event chain. Only a full reset with "Lifetime fairness counts" ticked zeroes them.

### Why does a multi-draw return fewer names than requested?

Some students are still cooling down. A multi-draw only draws from currently available
names, returns the actual count and shows a notice.

### The app exits without a message?

Check `crash.log`. 0 bytes usually means it was not a crash (killed or exited normally).

### After a full reset the data is unchanged, or I get "Reset did not fully apply"?

Since 2.0.0 a reset **verifies the write**. That message means `store.save()` failed: the
"Reason" in the dialog is the OS error (for example
`Permission denied: ...config.dat.tmp`), and `startup.log` has a `wipe ... saved=False` line.
Typical causes on Windows: `config.dat` carries the read-only attribute (often preserved by
zip extraction), antivirus/OneDrive holds it briefly, or the program directory is not
writable. Clear the attribute or close the locking program and retry.

(Old versions ignored the save result: the UI said "Reset" while the disk kept the old data.
That was a bug and is fixed.)

### The About / Full reset window does not appear on Windows?

Fixed in 2.0.0: Windows now has a dialog raiser that sets `HWND_TOPMOST` and brings the
dialog to the foreground; when the main window is hidden to the tray its geometry is no
longer used (a minimised window sits off-screen on Windows) and dialogs are centred on the
cursor's screen; dialogs opened from the tray/ball menu are deferred until the menu loop exits.

### Drawing from the ball stops working while About is open?

Fixed in 2.0.0: the About window is **non-modal** and sits at level 25 (same as the points
panel), so the draw result appears above it.

### Packaging fails with `'xxx' is not recognized as an internal or external command`?

The `.bat` was saved as UTF-8/LF, or a `REM` line contains unbalanced parentheses. The
`build.bat` in this repository is fixed and `.gitattributes` is in place; keep edits pure
ASCII + CRLF.

---

<a id="en-limits"></a>

## Known limitations

- **String obfuscation in the native module does not stop static analysis**: measurements
  found some string constants still directly visible in the compiled artifacts. Obfuscation
  only **raises the cost of static analysis, not cryptography**; the context identifiers
  involved are public constants, not keys. This is not a security hole — anyone who can
  debug under the same account can extract the running key anyway (see the same-account
  limitation below). `tools/tamper_check.py` reports this as a note, not a failure.
- **No Developer ID signing / notarisation**: Windows shows SmartScreen ("More info → Run
  anyway"); macOS is ad-hoc bundle-signed only (valid signature, not notarised), so on
  another Mac follow the top-of-README macOS notice: drag to Applications → System Settings
  → Privacy & Security → Open Anyway (right-click → Open no longer works on macOS 15+).
- **No cross-compilation**: PyInstaller does not support it — on macOS you cannot produce
  a `.exe`, and the Windows build must run on Windows (locally or on a Windows runner).
  The test suite itself is headless-safe (`QT_QPA_PLATFORM=offscreen`), and CI builds for
  both platforms are enabled and running.
- **Full-screen overlay on macOS depends on the activation policy**: a higher window level
  alone is useless — a regular app occupies its own desktop Space, so once another app
  goes full screen it is simply not in that Space. The app switches to the **accessory**
  policy (`LSUIElement`, like Alfred / Raycast) so its windows can join the full-screen
  Space. The cost is **no Dock icon**; the floating ball and the menu bar icon are the
  entry points. Verified against a real native full screen with
  `CGWindowList onScreenOnly`: `python tools/macos_check.py --fullscreen` reports that the
  ball sits above it.
- **Menu bar icon on macOS**: the icon is a template image and the status item is created
  (the self-check verifies the `NSStatusBarWindow`). If "automatically hide the menu bar"
  is enabled (`_HIHideMenuBar=1`), status items are not shown while the bar is hidden —
  that is system behaviour, not a bug. In that case use the ball's right-click menu, which
  contains every tray action (draw / points / open panel / full reset / quit). To keep it
  always visible, disable "Automatically hide the menu bar" in System Settings →
  Appearance (or Desktop & Dock).
- **The event chain is limited by the same account too**: its key is derived from the
  machine fingerprint and only ever exists in the native module's process memory (never on disk). If a
  teacher and students share one system login, someone who can run and debug programs on
  that machine could in principle extract the key while it is in use. That is the ceiling
  imposed by "single machine + shared account", not an implementation flaw.
- **Full snapshot restores are out of scope**: replacing `Data/`, `config.dat` *and*
  `~/.cache/classmanage/` together can defeat verification (it requires knowing all three
  locations — deliberate forgery).
- **No Linux build**: only Windows/macOS binaries are shipped; there is no ELF
  executable and Linux support is shelved indefinitely (source-level platform guards
  only prevent crashes, they do not imply a supported Linux product).

---

<a id="en-license"></a>

## License

This project is released under the **Apache License 2.0**.

```text
Copyright 2026 Gentole Lee

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```

- Full terms: [`LICENSE`](LICENSE) — the official Apache-2.0 text plus this project's
  copyright notice
- Attribution: [`NOTICE`](NOTICE)
- Third-party components: [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)
- Online: <https://www.apache.org/licenses/LICENSE-2.0>

**What this means for you:**

- You may use, modify and redistribute it, **including commercially and in
  closed-source form**;
- When redistributing you must keep the copyright and license notices, include a copy of
  the License, and pass along the `NOTICE` file if present;
- **Mark modified files as changed**;
- An **express patent grant** is included: contributors will not assert patent claims
  against your use of this work;
- There is no warranty.

**The native module uses a different license:** the compiled artifacts under `native/`
(`cmd_sign` / `cmd_verify` and their `.exe` builds) are **proprietary, All Rights
Reserved** — they may only be used together with this application; standalone
distribution, reverse engineering and secondary development are prohibited.
Third-party library licenses used by them are listed in
[`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).

**About the dependencies:** this project uses **PySide6** (LGPL v3) and **Qt 6**
(LGPL v3). The Qt part therefore requires **dynamic linking and replaceable Qt
libraries**, which the directory-style installer satisfies. The other runtime
dependencies are shiboken6 (LGPL v3), cryptography (Apache-2.0 OR BSD-3-Clause),
cffi (MIT-0), pycparser (BSD-3-Clause), third-party libraries used by the native module
(see [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)), and vendored
**pypinyin 0.55.0** (MIT, under
`vendor/pypinyin/`, no pip install) for Japanese polyphone disambiguation.

**Bundled data and their licences:**

- **Noto Sans CJK SC / JP fonts** (`resources/fonts/`, Japanese card glyphs; SC primary,
  JP fallback) — SIL Open Font License 1.1, full text in `resources/fonts/OFL-LICENSE.txt`;
- **Unihan on-reading / variant data** (`resources/data/ja_on.json`, `variant.json`) —
  Unicode License v3, full text in `resources/data/UNICODE-LICENSE.txt`;
- **Self-compiled reading tables** (surnames / reading fixes / etymology bridge) —
  only readings and etymology (linguistic facts, not copyrightable), provenance in
  `resources/data/SOURCE.json`. A few entries were cross-checked against KANJIDIC2
  (EDRDG, CC BY-SA 4.0) but only the reading facts were taken — no SA data was copied
  or bundled.

See [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md) for the full list; bundled
licence texts: `LICENSE` (Apache-2.0), `vendor/pypinyin/LICENSE.txt` (MIT),
`resources/fonts/OFL-LICENSE.txt` (OFL-1.1),
`resources/data/UNICODE-LICENSE.txt` (Unicode v3).
The `ocr_native/` C++ image front end is open source under Apache-2.0; `openpyxl` (MIT)
and `xlrd` (BSD-2) handle one-shot spreadsheet roster import.

**Historical versions:** versions before 3.0.0 (including 2.0.0) were released under
GPL-3.0; anyone who received those versions may keep using them under GPL-3.0 (licenses
are irrevocable). Starting with **3.0.0** the license is Apache-2.0.

---

<p align="right"><a href="#chinese">中文版 ↑</a> · <a href="#english">Back to top of English</a></p>
