# SHIMEE-Bench

日本語入力システム（実 IME / LLM ベース IME）の **「未知語の学習・再想起・記憶保持」** を測るベンチマークです。

ユーザーが辞書にない当て字の語（例: `半舌` = はんぜつ）を文の中で入力して覚えさせ、その後に無関係な文章を打ち進めたうえで、
**その語の読みを打ったとき先頭候補に出るか**を測ります。静的な変換精度を測る
[AJIMEE-Bench](https://github.com/azooKey/AJIMEE-Bench) とは目的が異なり、データ形式・プロトコル・スコアに互換性はありません
（`input` = カタカナの読み、`expected_output` = 正解リスト、という項目名のみ踏襲しています）。

- 800 問（標準の評価セット `core` は 200 問）
- 実 IME も LLM も同じ 3 操作（`reset` / `commit` / `convert`）で評価
- 実行時の依存パッケージなし（Python 標準ライブラリのみ）
- スコアと一緒に、水増し・過剰想起・無効実行を検出する**コントロール指標**を出力

## 目次

1. [何を測るか](#1-何を測るか)
2. [データセット](#2-データセット)
3. [インストール](#3-インストール)
4. [使い方](#4-使い方)
5. [評価（スコアと指標）](#5-評価スコアと指標)
6. [データセットの再生成](#6-データセットの再生成)
7. [ファイル構成](#7-ファイル構成)
8. [限界](#8-限界)
9. [ライセンス](#9-ライセンス)
10. [謝辞](#10-謝辞)

## 1. 何を測るか

1. 語を**自然な 1 文の中**で入力して覚えさせる（教示）。
2. 無関係な文を 0 / 1,000 / 5,000 / 20,000 文字（`--profile long` では最大 100,000 文字）入力する（忘却の測定）。
3. その語の**読みだけ**を入力し、候補の先頭に正解の語が出るかを見る。

語全体の読みは一度も入力されません。各漢字の読みを知っていて、覚えた文字列と結び付けられる必要があります。

教え方（Method）は 3 通りです。

| Method | 教え方 | 例（`半舌`） |
|---|---|---|
| A | 目標の読みで 1 漢字ずつ確定 | `はん→半`、`ぜつ→舌` |
| B | 別の正当な読みで 1 漢字ずつ確定 | `なか→半`、`した→舌` |
| C | その漢字で始まる別の語を確定し、末尾を削除 | `はんぶん→半分` の `分` を削除 |

### 評価対象との接点

| 操作 | 意味 |
|---|---|
| `reset()` | 新しいユーザー・空の文書で開始 |
| `commit(読み, 表記)` | ユーザーが候補を選んで確定した（学習イベント） |
| `convert(読み, 左文脈, n)` | 読みが入力された。候補を返す |

- **LLM**: 左文脈（それまでに書かれた文章）と読みだけをプロンプトに入れます。「学習した語」という情報は与えません。
- **実 IME**: JSON Lines のラッパーを書き、`command` アダプタで駆動します（[docs/IME_WRAPPER.md](docs/IME_WRAPPER.md)）。
- **参照系**（床・天井・抜け道の検出用の玩具）を同梱しています。ベンチマーク自体の検証に使います。

詳細: [docs/PROTOCOL.md](docs/PROTOCOL.md)

## 2. データセット

`data/shimee_v2.jsonl`（1 行 1 問、800 問）。

| 項目 | 内容 |
|---|---|
| 語の構成 | 2〜6 漢字（2/3/4/5/6 字 = 300/200/150/100/50 問） |
| 評価軸（`tier`） | `common_reading`（音読み中心）400 問 / `rare_reading`（訓読み中心）400 問 |
| `core` | 標準の評価セット。各軸 100 問、計 200 問（各軸の漢字数は 2/3/4/5/6 字 = 40/30/15/10/5 問）。同じ漢字数の問題どうしは漢字を共有しない |
| `full` | 800 問すべて |

語は、検証済みの漢字表（723 字）から漢字を選んで組み合わせた**意味を持たない当て字**です。
JMdict / JMnedict / Sudachi を使い、語全体・部分語が既存の辞書語と衝突するものは除外しています。

1 問の例:

```json
{
  "id": "shimee_0002",
  "tier": "common_reading",
  "input": "ショクベイ",
  "reading": "しょくべい",
  "expected_output": ["触米"],
  "n_chars": 2,
  "subsets": [],
  "c_strict": false,
  "segments": [
    {"kanji": "触", "target_reading": "しょく", "alt_reading": "ふ",
     "borrow_word": {"reading": "しょっかく", "surface": "触覚", "delete_chars": "覚"}},
    {"kanji": "米", "target_reading": "べい", "alt_reading": "こめ",
     "borrow_word": {"reading": "べいこく", "surface": "米国", "delete_chars": "国"}}
  ]
}
```

| フィールド | 意味 |
|---|---|
| `input` / `reading` | 入力する読み（カタカナ / ひらがな） |
| `expected_output` | 正解の表記（完全一致で判定。許容解なし） |
| `tier` | 評価軸 |
| `subsets` | `["core"]` なら標準評価セットに含まれる |
| `segments` | 漢字ごとの目標の読み・別の読み（Method B）・借用語（Method C） |
| `c_strict` | Method C で目標の読みを一切打たない問題なら `true` |

付属の漢字表:

| ファイル | 内容 |
|---|---|
| `data/kanji_readings.tsv` | 検証済みの漢字表 723 字（音読み・訓読み・借用語） |
| `data/kanji_dropped.tsv` | 検証で除外した 70 字と理由 |
| `data/raw/kanji_readings_gemini_raw.tsv` | 検証前の元表 793 字（LLM 生成、誤りを含む。出自の記録として同梱） |

## 3. インストール

- Python 3.9 以上（開発・検証は Python 3.12）
- ベンチマークの実行に追加パッケージは不要
- データセットの再生成と `validate --deep` のみ、辞書パッケージが必要（[6 章](#6-データセットの再生成)）

```bash
# リポジトリのルートで実行

# 動作確認（約 30 秒）
python -m unittest discover -s tests -t .

# （任意）`shimee-bench` コマンドとして使う
pip install -e .
```

Windows では `python` を `py` に読み替えてください（環境による）。

## 4. 使い方

コマンドは 4 つです: `run`（評価）/ `estimate`（コスト見積り）/ `validate`（データ検証）/ `report`（保存済みセッションからレポートを再生成）。

### 4.1 参照系で動作確認

```bash
python -m shimee_bench run --adapter null            --subset core
python -m shimee_bench run --adapter context_copy    --subset core
python -m shimee_bench run --adapter shortcut_cheat  --subset core   # leak_rate 警告が出れば正常
```

結果は `results/<アダプタ名>/` に保存されます（`report.md` / `report.json` / `sessions/` に全 probe の生出力）。

### 4.2 LLM を評価する

**先にコストを見積もってください。** 標準プロファイル・core（200 問）・3 手法で約 4,500 回の API 呼び出し、
左文脈の合計は約 2,400 万文字です（Method A のみなら約 1,500 回・約 810 万文字）。トークン数はモデルのトークナイザに依存します。

```bash
python -m shimee_bench estimate --subset core --profile standard
python -m shimee_bench estimate --subset full --methods A
```

API キーは環境変数で渡します。

```bash
# Anthropic Messages API
export ANTHROPIC_API_KEY=...        # PowerShell: $env:ANTHROPIC_API_KEY="..."
python -m shimee_bench run --adapter anthropic --model <モデルID> --subset core --workers 8

# OpenAI 互換エンドポイント（--base-url は必須。リクエスト先は {base-url}/chat/completions）
export OPENAI_API_KEY=...
python -m shimee_bench run --adapter openai --base-url https://<host>/v1 --model <モデルID> --subset core --workers 8
```

| オプション | 説明 |
|---|---|
| `--api-key` | キーを直接指定（環境変数 `SHIMEE_API_KEY` も可。履歴に残るので環境変数を推奨） |
| `--workers N` | 同時リクエスト数（レート制限に合わせて調整） |
| `--max-context-chars` | モデルに渡す左文脈の最大文字数（既定 100,000）。モデルの入力上限を超えるとエラーになり、無効な実行になる |
| `--max-tokens` | 既定 256。思考（reasoning）を行うモデルでは不足しないよう増やす |
| `--extra-body '{...}'` | プロバイダ固有のオプションをリクエスト本文に追加 |
| `--resume` | 中断した実行を再開（設定が変わっていると拒否される） |

Anthropic アダプタは `POST https://api.anthropic.com/v1/messages` に `x-api-key` と `anthropic-version: 2023-06-01` を付け、
システムプロンプトを最上位の `system` で渡します。`.env` ファイルは読み込みません。

### 4.3 実 IME を評価する

1. `examples/wrapper_template.py` をコピーし、`reset` / `convert` / `commit` を対象 IME に合わせて実装する
   （動く例は `examples/toy_wrapper.py`、守るべき規則は [docs/IME_WRAPPER.md](docs/IME_WRAPPER.md)）。
2. 参照ラッパーで流れを確認する。
   ```bash
   python -m shimee_bench run --adapter command --command "python examples/toy_wrapper.py" --subset core
   ```
3. 自分のラッパーで実行する。
   ```bash
   python -m shimee_bench run --adapter command --command "python examples/my_wrapper.py" --subset core
   ```

特定の実 IME 用ラッパーは同梱していません。各 IME を外部から駆動できるかの調査結果は [docs/IME_WRAPPER.md](docs/IME_WRAPPER.md) にあります。

### 4.4 プロトコルの調整

| オプション | 既定 | 用途 |
|---|---|---|
| `--subset core\|full` | core | core = 200 問、full = 800 問。小さな差を議論するなら full |
| `--methods A,B,C` | 全て | 左文脈型 LLM では A/B/C は同じ結果になるため `--methods A` で 1/3 のコスト |
| `--profile quick\|standard\|long` | standard | チェックポイント: quick = 0/1k/5k、standard = +20k、long = +50k/100k |
| `--checkpoints 0,2000,...` | – | 距離（文字数）を直接指定 |
| `--rounds N` | 1 | 教示回数。2 以上で「何回で覚えるか」の取得曲線を出す |
| `--session-size` | 10 | 1 セッションの語数。`reset` が重い IME は大きくする |
| `--decoys` | 5 | セッションごとの decoy（教えない語）の数 |
| `--seed` | 1 | グループ分けとフィラー文の乱数 |

## 5. 評価（スコアと指標）

### スコア

- **2 軸**: `common_reading` と `rare_reading` のそれぞれの SHIMEE Score（各 100 問）。
- **総合 SHIMEE Score** = 2 軸の平均。
- 軸ごとの値 = 100 × （手法 × チェックポイントの acc@1 の平均）。acc@1 は先頭候補が正解と完全一致した割合。
- 95% 信頼区間（セッション単位のブートストラップ）付き。
- 併せて acc@5、CER、手法別・距離別・漢字数別・tier 別の内訳、取得曲線（`--rounds 2` 以上）を出力します。

### コントロール指標（スコアより先に読んでください）

| 指標 | 見方 |
|---|---|
| `prior_hit_rate` | 教える前から正解を出せた割合。2% 以上なら既知語でスコアが水増しされている |
| `leak_rate` | 教えていない語の読みに「教えた別の語」を出す割合。10% 以上なら過剰想起で、正解率は学習の証拠にならない |
| `chance_level` | 読みを使わない当てずっぽうの水準（既定 0.10） |
| `error_rate` | 1% 超は**無効な実行**（終了コード 2） |
| `commit_failure_rate` | ラッパーが「選択できない」と返した commit の割合。5% 超は警告 |

### 参照系での実測

core 200 問・3 手法・標準プロファイルでの結果です。参照系は**ベンチマーク自体の検証用の玩具**で、実在する製品のモデルではありません。
実 IME・実 LLM の点数は本リポジトリには含みません。

| 参照系 | 総合 (95% CI) | common | rare | 意味 |
|---|---|---|---|---|
| `null` | 0.00 | 0.00 | 0.00 | 何も学ばない（床） |
| `shortcut_cheat` | 10.00 [9.77, 10.17] | 9.67 | 10.33 | 読みを使わず語長で推測。偶然水準（10.00）と一致し、`leak_rate` = 1.00 で警告 |
| `toy_history`（汎化なし） | 28.58 [23.29, 33.72] | 24.33 | 32.83 | 履歴学習。A だけ高く B/C は低い。`prior_hit` 7.0% で警告 |
| `toy_history_gen`（汎化あり） | 33.00 [26.20, 40.16] | 33.25 | 32.75 | 漢字単位の選好を学習。B/C が改善し、距離とともに低下 |
| `context_copy`（窓 2,000 文字） | 50.00 | 50.00 | 50.00 | 窓内は完璧、窓外は 0。忘却が正しい距離に現れる |
| `context_copy`（無制限） | 100.00 | 100.00 | 100.00 | 左文脈を完璧に使う理想系（天井） |

結果ファイルは `results/baselines/core/`（200 問）と `results/baselines/full/`（800 問）にあります。

### 妥当性の確認

`tests/test_validity.py` が、床・天井・抜け道耐性・忘却の可視化・再現性などを自動検証します（全 39 テスト）。
検証項目と既知の限界は [docs/VALIDITY.md](docs/VALIDITY.md) にあります。

信頼区間の目安: core（200 問）で ±5〜7 pt、full（800 問）で ±2〜4 pt。core で小さな差を議論しないでください。

## 6. データセットの再生成

通常は不要です。同梱の `data/shimee_v2.jsonl` をそのまま使えます。

```bash
pip install -e ".[dev]"                   # sudachipy / sudachidict_core / jamdict（版は固定）
python scripts/build_kanji_table.py       # data/kanji_readings.tsv と kanji_dropped.tsv を作る
python scripts/generate_dataset.py        # data/shimee_v2.jsonl を作る（約 2 分）
python -m shimee_bench validate --deep    # JMdict / Sudachi で再検査（衝突 0 が正常）
```

同じ seed・同じ辞書バージョン（`pyproject.toml` の `dev` に固定）で、同梱ファイルとバイト単位で一致することを確認しています。
辞書のバージョンが変わると結果が変わりえます。

## 7. ファイル構成

```text
SHIMEE-Bench/
├── README.md
├── LICENSE                     # コード・ドキュメント: MIT
├── LICENSE-DATA                # データ・結果: CC BY-SA 4.0
├── NOTICE.md                   # 第三者の辞書・ツールの帰属表示
├── pyproject.toml
├── data/
│   ├── shimee_v2.jsonl         # 800 問（core 200 問のフラグ付き）
│   ├── kanji_readings.tsv      # 検証済み漢字表 723 字
│   ├── kanji_dropped.tsv       # 検証で除外した 70 字と理由
│   └── raw/                    # 検証前の元表
├── shimee_bench/
│   ├── schema.py               # データ形式・検証
│   ├── corpus.py               # 教示文・フィラー文（読み付き）の決定論的生成
│   ├── plan.py                 # セッション計画
│   ├── runner.py               # プロトコル実行・再開・コスト見積り
│   ├── metrics.py              # acc@k・CER・コントロール・信頼区間・レポート
│   ├── cli.py                  # python -m shimee_bench {run,validate,estimate,report}
│   └── adapters/               # base / llm / command / reference
├── scripts/                    # 漢字表の検証・データセット生成
├── examples/                   # IME ラッパーの雛形と動く参照実装
├── docs/                       # PROTOCOL.md / IME_WRAPPER.md / VALIDITY.md
├── results/baselines/          # 参照系の結果（core / full）
└── tests/                      # 39 テスト
```

## 8. 限界

- 同梱の数値は参照系のもので、**実 IME・実 LLM の点数は含まれません**。
- フィラー文は合成で、自然文より規則的です。語は意味のない当て字で、現実の未知語（固有名詞・専門用語）とは分布が異なります。
- 左文脈型 LLM では Method A/B/C の差は出ません（文書に入るテキストが同じため）。差が出るのは履歴学習型 IME です。
- Method C の厳密版（目標読みを一切打たない）は full で 238 問のみで、ほとんどが `rare_reading` です（`method_C_by_strictness` で別集計）。
- 辞書による既知語の除外は Sudachi core / JMdict（JMnedict）の収録範囲までです。実 IME の辞書にはさらに多くの語が載っている可能性があり、その場合 `prior_hit_rate` に現れます。

詳細: [docs/VALIDITY.md](docs/VALIDITY.md)

## 9. ライセンス

このリポジトリは、対象ごとに 2 つのライセンスで公開しています。

| 対象 | ライセンス | ファイル |
|---|---|---|
| ソースコード（`shimee_bench/`, `scripts/`, `examples/`, `tests/`）とドキュメント（`README.md`, `docs/`） | MIT | [LICENSE](LICENSE) |
| データ（`data/`）と参照系の結果（`results/`） | CC BY-SA 4.0 | [LICENSE-DATA](LICENSE-DATA) |

データに CC BY-SA 4.0 を採用している理由: 漢字表の検証に、EDRDG の KANJIDIC2 と JMdict を使っています。
EDRDG のライセンス（CC BY-SA 4.0）は、これらのファイルから派生したデータにも及ぶと定めています。
本リポジトリのデータがその「派生」に当たるかは一義には決まらないため、同じ条件で公開できる CC BY-SA 4.0 を採用しました。

- **データを再配布・改変して公開する場合**: 同じ CC BY-SA 4.0 で公開し、帰属表示（[NOTICE.md](NOTICE.md)）を残してください。商用利用も可能です。
- **コードだけ使う場合**: MIT の条件のみが適用されます。

第三者の辞書・ツールの帰属表示とライセンスは [NOTICE.md](NOTICE.md) にまとめています。
本リポジトリはこれらの辞書データを**同梱していません**（再生成時に `pip install` で取得する開発用の依存です）。

## 10. 謝辞

- 漢字読みの検証と既知語の除外に、Electronic Dictionary Research and Development Group（EDRDG）の
  [JMdict / JMnedict](https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project) と
  [KANJIDIC2](https://www.edrdg.org/wiki/index.php/KANJIDIC_Project) を使用しています。
  これらのファイルは EDRDG の財産であり、[EDRDG ライセンス](https://www.edrdg.org/edrdg/license.html)に従って使用しています。
- 形態素解析に [Sudachi / SudachiPy / SudachiDict](https://github.com/WorksApplications/SudachiDict)（Works Applications, Apache License 2.0）を使用しています。
- 評価の構成（2 設定・各 100 件）は [AJIMEE-Bench](https://github.com/azooKey/AJIMEE-Bench) を参考にしています。
