# 差分再レビューとローカルCLI

実行工程のcheckpointと再開は[実行と再開](EXECUTION.md)を参照してください。
以下のstate CLIは文書依存関係の差分計画で、実行checkpointとは別形式です。

実行は利用者のプロジェクトディレクトリから行います。`<plugin root>` はインストールされたRe.Oのルートです。Python 3.12以上を使ってください。CLIは標準ライブラリで動き、依存パッケージのある検査だけが追加機能を使います。

```bash
python3 <plugin root>/tools/reo.py doctor
python3 <plugin root>/tools/reo.py profile --workspace .
python3 <plugin root>/tools/reo.py check draft.md --data data.csv --unit sample --split split
python3 <plugin root>/tools/reo.py check draft.docx --save .reo/check.json
```

`check`は文書の見出し・図表・主張候補・数値台帳と、CSVの重複・欠測・非有限値・指定した独立単位のsplit間の重なりをまとめてJSONと短いsummaryで返します。`--target y`を指定したときだけ既存の評価方法推薦を呼びます。列の役割は推測で決定しません。split列のラベルは利用者が定めます。foldごとに同じ試料を再利用するOOF予測表は、この単純なsplit点検の対象ではありません。

標準出力の台帳は各20件までと総件数です。`--full`で全件、`--save`で省略前の完全なJSONを保存できます。保存先は原稿・CSV・graph・前回state・context・選択profileを上書きできません。

終了コード: 0=機械的検査を完了、1=確認対象あり(科学的誤りとは未確定)、2=入力/実行エラー。`doctor`の1はPythonが未対応です。依存パッケージの自動導入はしません。原稿とCSVの数値の意味上の対応や研究結論を自動認定しません。文書位置はparser block番号でありページ/行番号ではありません。

設定の優先順位: 明示`--path` > `REO_PROFILE` > `--workspace`直下の`.reo/profile.md` > `~/.config/reo/profile.md`。別の研究へグローバル設定を混用しないため、プロジェクト設定が優先されます。子ディレクトリから実行する場合はプロジェクトルートを`--workspace`で指定します。

## 依存関係を宣言する

`graph.json`例:

```json
{"nodes":[
  {"id":"data:v1","path":"data.csv"},
  {"id":"methods","path":"methods.md","depends_on":["data:v1"]},
  {"id":"claim:C1","path":"results.md","depends_on":["methods","data:v1"]},
  {"id":"abstract","path":"abstract.md","depends_on":["claim:C1"],"always_review":true}
]}
```

ノードは安定ID、ファイルへの相対path、任意のdepends_on/always_reviewを持ちます。章、表、主張、保存した計算出力を登録できます。同じファイル内の複数主張も登録できますが、既定のhashはファイル単位のため、変更時はそのファイル全体を再確認します。宣言漏れは自動発見できません。原稿を読んで依存関係を確認してください。

```bash
python3 <plugin root>/tools/reo.py state graph.json --context context.json --save .reo/state-1.json
# 改訂後。前版を残すため新しい保存先を使う。
python3 <plugin root>/tools/reo.py state graph.json --context context.json --previous .reo/state-1.json --save .reo/state-2.json
```

context.jsonには比較条件(モデル、reasoning設定、データ分割、前処理、確認ツールの版等)をJSONで宣言します。Re.O版、実際の同梱ツールのhash、選択プロファイルのhashはCLIが加えます。原稿に関連する外部コード・分割・前処理もgraphに登録してください。

出力の`delta.invalidated`を再点検し、`always_recheck`と要旨/結論/主張の整合を毎回確認します。データや方法の変更は依存する主張まで伝播します。消えたノードの旧依存も再確認対象に含みます。missingは再利用できません。context変更では全ノードを失効します。循環、未知依存、重複ID、workspace外への参照は拒否します。

`reusable_evidence`は変更のない機械的証拠の再利用候補で、前回の科学的判断の承認ではありません。元の出力と実行証跡を確認してから再利用し、数値の正当性・意味の変化を点検します。グラフ自体が不十分なら全体を読み直します。状態を保存しただけではレビュー完了になりません。

## JSONの絞り込みと照合

```bash
python3 <plugin root>/tools/reo.py check draft.md --summary --save .reo/check.json
python3 <plugin root>/tools/reo.py check draft.md --ledger number_ledger --compact
python3 <plugin root>/tools/reo.py check draft.md --data data.csv --compare map.json
```

`--compact` は空白を省きます。`--summary` は件数、警告、入力のハッシュ等を返します。`--ledger` は指定した文書台帳（headings、captions、claim_candidates、number_ledger）だけを全件表示します。どの表示でも `--save` には全件を保存します。分担時は保存先と入力ハッシュ、該当ブロックを共有し、元の記述も確認してください。unitとsplitを両方指定すると、前後に空白のある識別子を警告します。unit_variantsで表記揺れを確認し、同一試料か判断してください。

map.json の例は `[{"block":1,"text":"95.2%","row":1,"column":"accuracy"}]` です。blockは台帳の番号、textは台帳の表記、rowはヘッダーを除く1始まりのデータ行です。CSVは同じ単位の数値（この例では95.2）を使います。十進数で完全一致を調べ、不一致は終了コード1、参照不備は2です。丸めや単位換算、実験条件の確認は別途必要です。

## 行単位の差分

graph.jsonのノードに `{"id":"claim:C1","path":"results.md","lines":[8,12],"depends_on":["methods"]}` のように開始行と終了行（1始まり、両端を含む）を指定すると、Markdownとテキストではその範囲だけをハッシュ化します。行の挿入や移動時には範囲と依存関係を更新してください。指定範囲外の変更はそのノードで検出できないため、範囲が不確かな場合はファイル全体を使います。`state --summary` は差分だけを表示し、`--save` には次回用の状態全体を保存します。
