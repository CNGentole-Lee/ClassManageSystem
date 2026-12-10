# 读音数据说明

本目录存放日语三行名用到的读音数据。**个大文件是机器生成的，不要手工编辑。**

## 查看某个字怎么念

不要 `grep` 那两个单行大文件。用根目录的查看工具：

```bash
python reading_tools/lookup_reading.py 覃              # 单字结论
python reading_tools/lookup_reading.py --source 覃     # 显示每张表的原始条目
python reading_tools/lookup_reading.py --name 音乐     # 整名（含多音字语义判定）
```

工具只读，会告诉你最终读音来自哪张表、优先级如何。

## 文件清单

| 文件 | 规模 | 维护方式 | 作用 |
| --- | --- | --- | --- |
| `ja_on.json` | 单行，13175 条 | 生成物，**勿手改** | 汉字 → 日语读音候选（Unihan kJapaneseOn） |
| `variant.json` | 单行 | 生成物，**勿手改** | 异体字/俗字映射（Unihan kTraditionalVariant / kZVariant） |
| `surname_readings.json` | 101 行 | 人工维护 | 100 个常见姓氏的定型日语读音，优先级最高 |
| `name_reading_fixes.json` | 5 行 | 人工维护 | 少数人名用字的读音修正（须在候选里才生效） |
| `reading_bridge.json` | 10 行 | 人工维护 | 多音字语义桥：中文读音 → 日语音读 |
| `SOURCE.json` | 46 行 | 人工维护 | 各文件的来源、许可与说明 |

## 为什么 ja_on.json / variant.json 是单行

它们由 `tools/pull_ja_data.py` 从 Unihan 拉取后用 `separators=(",", ":")` 压缩写出。
原因：

- 13175 条推导数据，不是给人读的配置，没人会手改其中一行；
- 缩进后文件从 ~220KB 涨到 ~430KB，而 git/包压缩后只差几 KB，
  换成缩进只会让 `git diff` 在每次上游更新时变成整块噪音。

要核对条目请用上面的 `lookup_reading.py`，不要格式化这两个文件。

## 读音优先级（`ja_name._on_of`）

1. `surname_readings.json` — 姓氏定型读音，独立权威源（如賈=KA）
2. `name_reading_fixes.json` — 修正值，但必须出现在 `ja_on` 候选里才生效
3. `ja_on.json` 的首个候选 — 兜底，覆盖一万多字

多音字按整名覆盖走 `reading_bridge.json`（见 `ja_name._semantic_on`），
工具 `--name` 参数可查看这个过程。

## 怎么重新生成

```bash
python tools/pull_ja_data.py
```

会重新拉取 Unihan 并覆盖 `ja_on.json` / `variant.json` / `SOURCE.json` 里的来源校验信息。
上游数据变化后跑一次，然后用 `lookup_reading.py` 抽查几个字，跑全量测试确认。
