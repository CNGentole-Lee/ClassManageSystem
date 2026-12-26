<h2 align="center">クラス多用 教学補助ターミナル — Windows 7 専用版</h2>

<p align="center">
  授業向けのフローティング・ランダム抽選 + グループポイント機能<br>
  <b>スライドを隠さず、フォーカスを奪わず、全画面表示も抜けずに</b> 抽選・連続抽選・加点ができます。
</p>

<p align="center">
  <a href="README.md#chinese"><img alt="中文版" src="https://img.shields.io/badge/README-中文-red?style=flat-square"></a>
  <a href="README.md#english"><img alt="English" src="https://img.shields.io/badge/README-English-blue?style=flat-square"></a>
  <a href="#japanese"><img alt="日本語" src="https://img.shields.io/badge/README-日本語-green?style=flat-square"></a>
</p>

<p align="center">
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%207%20SP1%20x64-blue">
  <img alt="python" src="https://img.shields.io/badge/python-3.8-3776AB">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.0--legacy-blue">
  <img alt="license" src="https://img.shields.io/badge/license-Apache%202.0-blue">
  <img alt="PySide2" src="https://img.shields.io/badge/PySide2-LGPLv3-orange">
</p>

> **このブランチは Windows 7 の旧機向けです。**
> メイン（`main`）は Windows 10 / macOS 11 以降が必要です。
> Win7 版は [Release v1.0.0-legacy](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/v1.0.0-legacy) から入手してください。

---

<a id="japanese"></a>

# 日本語

## 概要

授業中に画面の横に置くフローティングボール。スライドを隠さずに操作でき、
クリックで抽選、右クリックで 2〜10 名の連続抽選ができます。
グループのポイントパネルがあり、点数は暗号化和署名の上、イベントチェーンへ追記されます。

## メイン（`main`）から削ったもの

Windows 7 で動かすために、以下を**削除**しています（それ以外はメインと同じです）：

- **写真 OCR による抽選**（PP-OCRv4 + MNN ネイティブ推論） — AVX 命令が必要で、
  多くの Windows 7 機にはありません
- **名簿の表ファイル取り込み**（TXT / CSV / XLSX / XLS） — openpyxl / xlrd の新版は
  Windows 7 非対応になりました
- **抽選履歴パネル**（Model/View 化による新機能） — 新しめの機能です
- **簡体字中国語フォント**（NotoSansCJKsc） — 容量が大きいため。
  日本語三行表示用フォントは残しています
- **読み仮名照合の CLI ツール**（`reading_tools/lookup_reading.py`） — 開発用補助ツール
- **macOS 版** — このブランチは Windows のみ

技術スタックも降格しています：**Python 3.8 + PySide2 5.15**（メインは Python 3.10+ + PySide6）。
Windows 10 / macOS を使うなら機能齊备の `main` をどうぞ。

## インストール

[Release v1.0.0-legacy](https://github.com/CNGentole-Lee/ClassManageSystem/releases/tag/v1.0.0-legacy) から：

- `ClassManageSystem-1.0.0-legacy-Setup.exe` — インストーラ、**ユーザー単位・管理者権限不要**
- `ClassManageSystem-1.0.0-legacy-portable.zip` — 解凍して実行

インストーラは事前に古いランタイムディレクトリを削除するため、完全置換になります。
`Data/`、名簿、ポイント履歴は削除されません。

## 動作条件

- Windows 7 SP1 x64
- **KB2999226**（Universal C Runtime。Win7 では必須）
- ディスク約 400 MB（Qt ランタイムがやや大きい）

## 既知の制限

- Windows のみ。macOS 版はありません
- 写真 OCR 抽選は不可（氏名はテキストで入力）
- 表ファイルの取り込みは不可

## ライセンス

本体は Apache-2.0。同梱のネイティブモジュール（`cmd_sign.exe` / `cmd_verify.exe`）は
独自の proprietary ライセンスが適用されます（インストール先の `native\LICENSE` を参照）。
サードパーティコンポーネントは `THIRD-PARTY-NOTICES.md` に記載しています。

---

<p align="center">
  <a href="README.md"><img alt="中文 / English" src="https://img.shields.io/badge/README-中文%20%2F%20English-lightgrey?style=flat-square"></a>
</p>
