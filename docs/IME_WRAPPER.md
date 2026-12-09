# 実IMEの評価: ラッパーの書き方

実IMEは `command` アダプタ経由で評価します。IME をラップする常駐プログラムを書き、
標準入出力で **1行1JSON** をやり取りします（`examples/wrapper_template.py` が雛形、
`examples/toy_wrapper.py` が動く参照実装）。

```bash
python -m shimee_bench run --adapter command --command "python examples/my_wrapper.py" --subset core
```

## メッセージ

| 要求 | 応答 |
|---|---|
| `{"op":"hello"}` | `{"ok":true,"name":"MyIME 1.2","uses_left_context":false,"learns_from_commit":true}` |
| `{"op":"reset"}` | `{"ok":true}` |
| `{"op":"commit","reading":"はん","surface":"半"}` | `{"ok":true}`（候補に無く選べないなら `false`） |
| `{"op":"convert","reading":"はんぜつ","reading_katakana":"ハンゼツ","left_context":"…","n_best":5}` | `{"candidates":["半舌","反舌"]}` |
| `{"op":"bye"}` | `{"ok":true}` を返して終了 |

エラーは `{"error":"..."}` を返す（その probe は error として記録される）。標準出力には JSON 以外を出さない（ログは stderr）。

## 守ること（結果の妥当性に直結）

1. `reset` は**本当に**学習履歴・ユーザー辞書を空にする。セッションは 1 手法あたり 20 個（core）/ 80 個（full）あるので、
   リセットが重い IME は `--session-size 50` で回数を減らせる（左文脈が長くなる点に注意）。
2. `convert` は学習状態を変えない。変えてよいのは `commit` のみ。
3. `commit(reading, surface)` は「ユーザーが候補一覧から `surface` を選んで確定した」操作に相当させる。
   候補に `surface` が無い場合は `false`（無理に文字列を挿入しない）。`commit_failure_rate` で報告される。
4. 左文脈を使わない IME は hello で `uses_left_context:false` とする（巨大な文字列を送らなくなる）。
5. 学習機能をオフにした状態も測っておくと、学習の寄与が分かる（ベースライン）。
6. 手法 C の「末尾を削除」は文書側のテキスト編集で、IME には commit(借用語) として届く。
   削除操作そのものを IME に伝える必要はない（実IMEも通常は削除を学習に使わない）。

## 個別 IME について

本リポジトリは特定の実IME用ラッパーを同梱していません。以下は各IMEの公式ドキュメント等で確認した、
外部から `commit`（学習イベント）と `convert`（候補取得）を駆動できるかの調査結果です（2026-12-09 時点）。
製品の版によって変わりえるため、使用する版のドキュメント・ソースで再確認してください。

| IME | 外部から駆動できるか | 学習イベント（commit）の入れ方 | 根拠 |
|---|---|---|---|
| azooKey（AzooKeyKanaKanjiConverter） | できる（Swift ライブラリ。ラッパーは Swift で書く） | 確認済み（下記） | 公式 README・`Docs/learning_data.md` |
| Mozc | できる（`mozc_emacs_helper` の標準入出力） | キー送信で候補を選んで確定する（下記） | Mozc ソース・`commands.proto` |
| Google 日本語入力 | 公式の評価用手段は確認できず。第三者製ヘルパーの連携例あり | 未確認 | 第三者リポジトリ |
| Microsoft IME | 公式ドキュメントでは `commit` を外部から注入する手段は確認できず | 確認できず | Microsoft Learn・第三者の実機検証 |
| ATOK | 公式の開発者向け情報は ATOKダイレクト API（外部情報を候補として供給するプラグイン用）。評価用の手段は確認できず | 確認できず | atok.com |

### azooKey（確認済み）

公式ドキュメント（`Docs/learning_data.md`）に次の記載があります。

- 学習の有効化: `ConvertRequestOptions` の `learningType`（`.inputAndOutput` など）と `memoryDirectoryURL`（書き込み可能なディレクトリ）を指定する。
  `converter.updateLearningConfig(LearningConfig(...))` で明示的に更新することもできる。
- 学習の反映: `converter.updateLearningData(candidate)` を呼ぶ。
- 永続化: `converter.commitUpdateLearningData()`（ディスクへ保存）。
- 初期化: `converter.resetMemory()`。

ラッパーでの対応方針（上記 API からの設計であり、同梱の実装はありません）:

- `reset` → `resetMemory()`（または空の `memoryDirectoryURL` で変換器を作り直す）
- `convert` → `requestCandidates(...)` の結果を返す
- `commit(reading, surface)` → 直前の候補一覧から `surface` に一致する `Candidate` を探して `updateLearningData(_:)` と `commitUpdateLearningData()` を呼ぶ。
  `updateLearningData` は `Candidate` を引数に取るため、候補にない表記は選べない。その場合は規則 3 のとおり `false` を返す。

注意: 版によって API が異なる場合があります（第三者の報告では、古い版には `commitUpdateLearningData` / `resetMemory` が無い）。使用する版のソースで確認してください。

- <https://github.com/azooKey/AzooKeyKanaKanjiConverter>
- <https://github.com/azooKey/AzooKeyKanaKanjiConverter/blob/main/Docs/learning_data.md>

### Mozc（確認済み）

- Mozc には外部プログラム `mozc_emacs_helper` があり、標準入出力で S 式をやり取りして変換器を駆動できる。
  受け付けるコマンドは `(EVENT_ID CreateSession)` / `(EVENT_ID SendKey SESSION_ID KEY ...)` / `(EVENT_ID DeleteSession SESSION_ID)`。
  応答には候補一覧が含まれる。
- セッションのプロトコル（`commands.proto`）には `SUBMIT_CANDIDATE`・`SELECT_CANDIDATE` などのコマンドがあるが、
  `mozc_emacs_helper` のソース上のコメントでは `SendTestKey` / `SendCommand` はヘルパーの対象外とされている。
  このためヘルパー経由で確定するには、キー送信（スペース・Enter・候補番号など）で候補を選ぶ必要がある。
- 学習データの初期化（`reset`）の手順は本調査では確認していない。ユーザープロファイル（`~/.config/mozc`）ごと分離する方法などを各自で検証すること。

- <https://github.com/google/mozc/blob/master/src/unix/emacs/mozc.el>
- <https://github.com/emacsmirror/mozc/blob/master/mozc_emacs_helper_lib.cc>
- <https://chromium.googlesource.com/external/mozc/src/session/+/refs/heads/master/commands.proto>

### Google 日本語入力・Microsoft IME・ATOK（確認できなかった）

いずれも、`commit` を外部から注入して学習させ、`convert` で候補を取得する公式の手段は、調べた範囲では確認できませんでした
（「存在しない」と断定するものではありません）。GUI 自動操作で駆動する場合は、1 probe あたりの時間と `reset` の確実性を必ず検証してください。

- Google 日本語入力: Windows 版と連携できる `mozc_emacs_helper.exe` を公開している第三者リポジトリがある（公式の評価用 API ではない）。
  <https://github.com/smzht/mozc_emacs_helper>
- Microsoft IME: Windows は IME 対応アプリ向けに候補一覧の取得 API（`ImmGetCandidateList` など）を公開しているが、学習イベントを注入する API は見つからなかった。
  なお第三者による Windows 11 での実機検証では、`IFELanguage` から得られるのは最良候補 1 件のみで、次候補は取得できなかったと報告されている。
  <https://learn.microsoft.com/ja-jp/windows/win32/intl/candidate-lists>
- ATOK: 開発者向けに公開されているのは ATOKダイレクト API（外部のアプリケーションや Web の情報を変換候補として使うための拡張）で、学習の評価用ではない。
  <https://atok.com/useful/developer/api/>
