# NOTICE — 第三者の辞書・ツールについて

SHIMEE-Bench は、データセットの作成・検証の過程で、以下の第三者の辞書・ツールを使用しています。
いずれも本リポジトリには**同梱していません**（再生成時に `pip install -e ".[dev]"` で取得する開発用の依存です）。

## 1. EDRDG の辞書ファイル（JMdict / JMnedict / KANJIDIC2）

本リポジトリのデータ（`data/`）は、以下の EDRDG のファイルを使って検証・選別して作成しました。
Python パッケージ `jamdict` / `jamdict-data` 経由で参照しています。

| ファイル | 用途 | 配布元 |
|---|---|---|
| KANJIDIC2 | 漢字表の音読み・訓読みの正当性の検証（音訓の読みのみを参照） | <https://www.edrdg.org/wiki/index.php/KANJIDIC_Project> |
| JMdict | 借用語の読みの検証、既知語（辞書語）との衝突の除外 | <https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project> |
| JMnedict | 既知の固有名詞との衝突の除外 | <https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project> |

These files are the property of the Electronic Dictionary Research and Development Group, and are used in conformance with the Group's licence.

- 著作権: James William BREEN and The Electronic Dictionary Research and Development Group
- ライセンス: Creative Commons Attribution-ShareAlike 4.0 International（EDRDG の現行表記）
- ライセンス文書: <https://www.edrdg.org/edrdg/license.html>

補足:

- 本リポジトリが使っているのは、KANJIDIC2 の音読み・訓読みと、JMdict / JMnedict の見出し語・読みのみです。
  KANJIDIC2 に含まれる SKIP コード・ピンイン・四角号碼などの第三者の権利が別にある情報、
  および JMdict の他言語の訳語は使用していません。
- 漢字表（`data/kanji_readings.tsv`）の値そのものは、LLM が生成した元表（`data/raw/`）から来ており、
  EDRDG のファイルを検証にかけて通過したものを残しています。そのため、EDRDG のライセンスが定める
  「派生データ」に当たる可能性を考慮し、`data/` と `results/` を CC BY-SA 4.0（`LICENSE-DATA`）で公開しています。

## 2. Sudachi / SudachiPy / SudachiDict

| パッケージ | 用途 | ライセンス |
|---|---|---|
| SudachiPy 0.7.0 | 借用語の読みの検証、既知語の除外 | Apache License 2.0 |
| sudachidict_core 20261015 | 同上（辞書） | Apache License 2.0（UniDic の一部と NEologd の一部を含む） |

- Copyright (c) Works Applications Co., Ltd.
- <https://github.com/WorksApplications/SudachiDict>
- SudachiDict には UniDic（Copyright (c) 2011-2013, The UniDic Consortium、BSD 系ライセンス）と
  NEologd（Copyright (C) 2015-2019 Toshinori Sato、Apache License 2.0）の一部が含まれます。
  詳細は上記リポジトリの `LEGAL` ファイルを参照してください。

## 3. jamdict

| パッケージ | 用途 | ライセンス |
|---|---|---|
| jamdict 0.1a11.post2 | JMdict / JMnedict / KANJIDIC2 を Python から検索するライブラリ | MIT License |
| jamdict-data 1.5 | 上記辞書を収めた事前構築データベース | 収録の辞書は EDRDG のライセンス（CC BY-SA）に従う |

- <https://github.com/neocl/jamdict>

## 4. AJIMEE-Bench（参照のみ）

評価の構成（2 設定・各 100 件）を参考にしましたが、AJIMEE-Bench のデータ・コードは**使用・同梱していません**。

- <https://github.com/azooKey/AJIMEE-Bench>

## 5. LLM による元表の生成

`data/raw/kanji_readings_gemini_raw.tsv` は、Google の Gemini で生成した元表（未検証、誤りを含む）です。
生成物の権利について、Gemini API の利用規約は「Google は生成されたコンテンツの所有権を主張しない」としています
（<https://ai.google.dev/gemini-api/terms>）。
