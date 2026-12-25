# Re.O（レオ）

> **論文・修論・発表資料の根拠を実計算つきで点検し、模擬質疑まで支援する研究アドバイザー**（v0.20.1）

Re.O は `research-dev-orchestrator` の略です。**Claude Code** と **Codex** のプラグインとして動きます。

- **主張と根拠を対応付け**、根拠不足・代替の説明・必要な追加検証を整理します。
- **計算や統計を暗算せず実実行**し、表と本文の数値ずれ・データリーク・単位の不整合を検出します。
- **出力の型を固定**し、すべての指摘に「重大さ・修正案・修正できたと判断する条件」を付けます。
- **提出前の機械点検**（`/reo-check`）で、図表番号・キャプション抜け・Markdown 表・Notebook 実行順を素早く確認できます。
- **執筆バイアスを切った独立査読**（`independent-reviewer`）や、**一問一答の模擬質疑**にも対応しています。
- 工学・生物・化学・物理・材料・情報など、理系の幅広い分野と研究段階に合わせた確認基準を持ちます。

実際の出力は [出力見本](docs/EXAMPLE.md)（架空の修論の抜粋を点検した記録）を見てください。

使い方の動画（約 75 秒）です。起動・頼み方・出力の読み方をまとめています。

![Re.O の使い方](docs/video/reo-usage.gif)

GitHub 上では mp4 を再生できないためアニメーション画像で表示しています。mp4 は [ダウンロード](https://github.com/shuccii/REO/raw/main/docs/video/reo-usage.mp4) して再生できます。

> **試用版です。** 出力は助言であり、指導教員の判断・承認・提出可否の代わりにはなりません。

## 目次

- [どんなときに効くか（素のチャットとの使い分け）](#どんなときに効くか素のチャットとの使い分け)
- [最短 3 ステップで始める](#最短-3-ステップで始める)
- [やりたいこと逆引き](#やりたいこと逆引き)
- [対応ファイル形式・点検の深さ・段階・分野](#対応ファイル形式点検の深さ段階分野)
- [スキル・エージェント一覧と共通の約束](#スキルエージェント一覧と共通の約束)
- [分野別の確認ツール（任意）](#分野別の確認ツール任意)
- [CLI・差分再レビュー・JSON 出力（上級者・自動化向け）](#cli差分再レビューjson-出力上級者自動化向け)
- [実行範囲・予算を守り、証跡から再開する](#実行範囲予算を守り証跡から再開する)
- [品質の確認状況](#品質の確認状況)
- [フィードバック](#フィードバック)
- [開発者向け](#開発者向け)
- [ライセンス](#ライセンス)
- [バージョン](#バージョン)
- [謝辞](#謝辞)

## どんなときに効くか（素のチャットとの使い分け）

Claude Sonnet/Opus や GPT-5/Codex などの最上位モデルでも、「読む力・文章の推敲力」は素の状態で高い水準にあります。Re.O の役割は賢さを足すことではなく、**実計算の強制・見落とし防止・形式と証跡の固定・コンテキスト分離**です。

| 状況 | おすすめ | 理由 |
|---|---|---|
| **論文本文 ＋ 生データ（CSV）＋ コード/Notebook の突き合わせ**（投稿前・提出前・リバイス前） | **Re.O** | 「読んで納得する」を防ぎ、Python を実実行して数値・統計・リーク・ベースライン差を確定値で検証するため |
| **提出直前の機械的一括点検**（`.pdf` / `.tex` / `.docx` / `.pptx` / `.ipynb`） | **Re.O**（`/reo-check`） | 図表番号・キャプション抜け・表の列数/合計行・Notebook 未実行/エラーを機械的に洗い出すため |
| **執筆バイアスを切った辛口の独立査読** | **Re.O**（`independent-reviewer`） | 執筆を手伝った会話の前提を引き継がず、別コンテキストで成果物とハッシュだけを査読するため |
| **改訂サイクル（v1 → v2 → v3）の差分再点検** | **Re.O**（`state`） | 変更したファイルと依存する主張・出力だけを追って再点検できるため |
| **分野特有の落とし穴の網羅チェック** | **Re.O** | 聞かれれば分かるが素では毎回は点検しない観点（データリーク、多重比較、再現性、単位整合など）を必ず回すため |
| **指導教員・共著者への共有、CI 連携** | **Re.O** | 固定 7 セクション（修正案・受入条件つき）＋ `review.json` / `verify-receipt.json` で再現可能な証跡が残るため |
| **短い原稿の文章推敲、構成相談、先行研究の要約、軽い感想** | **素のチャット** | 手順のオーバーヘッドがなく、速く安価に済むため |

## 最短 3 ステップで始める

### 1. 導入する

GitHub から直接プラグインとして導入できます。

**Claude Code**（動作確認: Claude Code 2.1.333 / macOS）

```bash
claude plugin marketplace add shuccii/REO
claude plugin install reo@reo
```

Claude Code の対話画面では `/plugin marketplace add shuccii/REO` と `/plugin install reo@reo` でも同じです。導入後に Claude Code を起動し直してください。

**Codex**（動作確認: codex-cli 0.163.0 / macOS）

```bash
codex plugin marketplace add shuccii/REO
codex plugin add reo@reo
```

#### 更新方法

```bash
# Claude Code
claude plugin marketplace update reo
claude plugin update reo@reo

# Codex（取り込み直したあと、もう一度 add します。版が上がる場合の動作は未確認です）
codex plugin marketplace upgrade reo
codex plugin add reo@reo
```

グローバル設定（`~/.config/reo/`）はプラグインの外にあるため、更新しても消えません。プロジェクトごとの設定（`.reo/profile.md`）がある場合はそちらが優先されます。

### 2. 初回設定（任意・約 1 分）

Claude Code か Codex で次のように話しかけてください。

> 「Re.O の初回設定をして」

`setup-profile` スキルが分野・手法・研究段階・大学について数問だけ質問し、`~/.config/reo/profile.md` に保存します（学籍番号・住所などは保存しません）。

設定しなくても使えます。その場合は原稿の内容から分野と段階を推定し、推定したことを出力の冒頭に明記します。

### 3. 原稿のあるフォルダで頼む

まずはこの一言から試せます。

> 「`draft.md` を指導教員の立場で点検して。主張と根拠の対応、代替の説明、必要な追加検証を、重大な順に」

Claude Code ではショートカットコマンド（`/reo-review`, `/reo-check`）も使えます。

## やりたいこと逆引き

| やりたいこと | 頼み方・コマンド例 |
|---|---|
| **論文・修論をまるごと点検したい** | `/reo-review draft.pdf` または「`draft.pdf` を指導教員の立場で点検して」 |
| **提出前に図表・表・Notebook の不備だけ素早く見たい** | `/reo-check draft.pdf --data data.csv --unit sample --split split` |
| **特定の節だけ軽く確認したい（Quick）** | 「この 3.2 節だけ短く点検して」 |
| **生データやコードの計算まで徹底的に検証したい（Deep）** | 「`draft.md` と `data.csv`・`analysis.ipynb` の計算と根拠まで詳しく点検して」 |
| **執筆を手伝った会話とは別に独立査読させたい** | 「`independent-reviewer` を使って、`draft.md` と `results.csv` を独立査読して」 |
| **発表前の模擬質疑を練習したい** | 「この中間発表スライドで、一問ずつ質問して」 |
| **修論の執筆〜口頭試問の工程表を作りたい** | 「修論発表まで 10 週間。工程表を作って」 |
| **エラー・NaN・良すぎる精度の原因を調べたい** | 「この学習結果の精度が高すぎる原因を、仮説を一つずつ検証して調べて」 |
| **前回の改訂から変わった部分だけ再点検したい** | 「前回の点検から変わった箇所と、影響を受ける結論だけ再点検して」（詳細は [差分再レビュー](docs/INCREMENTAL_REVIEW.md)） |

## 対応ファイル形式・点検の深さ・段階・分野

### 対応ファイル形式

| 形式 | 機械点検（`/reo-check` / `reo.py check`） | 備考 |
|---|---|---|
| `.md` / `.txt` | 標準対応 | 図表参照、見出し構造、Markdown 表の列数・合計行 |
| `.docx` | 標準対応 | 段落・見出し・表の抽出と参照チェック |
| `.pptx` | 標準対応 | スライドテキスト・見出し・参照チェック |
| `.tex` | 標準対応 | セクション・`\ref` / `\label`・キャプション抽出 |
| `.ipynb` | 標準対応 | 実行順の乱れ・未実行セル・エラー・非有限出力の監査 |
| `.pdf` | 任意依存導入時に対応 | `pymupdf`（`fitz`、推奨）を優先し、未導入時は `pypdf` にフォールバック |

> **PDF を点検するときの注意（20 MB 上限）**
>
> - 機械抽出には `uv pip install pymupdf`（推奨）または `pypdf` を入れておくと安定します。
> - グラフの軸や凡例・数値の視覚確認は、AI 側の PDF 読み取り機能（Claude Code では `Read`）に依存します。**Claude Code の `Read` は 20 MB を超える PDF を読めない**ため、大きい PDF の図まで点検したい場合は、事前に圧縮するか章ごとに分割してください。

### 点検の深さ（Quick / Standard / Deep）

頼み方の表現に応じて自動で切り替わります（既定は **Standard**）。どのモードでも未計算の数値を断定せず、実際に読んだ範囲を明示します。詳しくは [モードの基準](skills/research-review-workflow/references/modes.md) を参照してください。

| モード | きっかけの例 | 範囲と特徴 |
|---|---|---|
| **Quick** | 「この節だけ短く」 | 対象箇所を絞って素早く確認（全体点検の代わりにはなりません）。重大な検証要件は省略しません |
| **Standard**（既定） | 「原稿全体を点検」 | 固定 7 セクション（前提・主張と根拠・重大順の指摘・10 観点・次の一手など）で全体を点検 |
| **Deep** | 「計算や根拠ファイルまで詳しく」 | 原稿に加え、CSV・コード・Notebook の再実行と独立確認まで深掘り |

### 段階に合わせた点検

学生実験レポート、輪講、卒論、修論・学会発表、論文執筆、研究の立ち上げで求める水準を変えます。たとえば卒論に論文並みの新規性は求めません。ただし、**計算の誤り・データリーク・根拠のない主張はどの段階でも指摘します**。基準は `skills/research-review-workflow/references/phase-expectations.md` にあります。

### 対応する分野

分野ごとの確認項目は `skills/research-review-workflow/references/probes/` にあり、初回設定（または自動推定）で自分の分野に合うものだけを読みます。

| 分野・手法 | 確認項目ファイル |
|---|---|
| 材料物性、データ同化、ベイズ最適化 | `materials-ml.md` |
| 生物・医学・ウェット実験 | `bio-experimental.md` |
| 化学合成・分析 | `chemistry-synthesis.md` |
| 物理・機械・電気・土木などの工学測定 | `physics-engineering.md` |
| 数値シミュレーション・理論 | `simulation-theory.md` |
| フィールド調査・疫学・社会調査 | `field-observational.md` |
| 汎用的な機械学習・統計モデリング・データ解析 | `data-ml-general.md` |

## スキル・エージェント一覧と共通の約束

ふだんはやりたいことを日本語で頼むだけで合うスキルが選ばれます。名前を覚える必要はありません。

### 中心のスキル

- **`research-review-workflow`（研究の点検と模擬質疑）**: 論文・修論・発表資料・研究計画を指導教員や査読者の立場で点検。主張と根拠の対応、10 観点（意義・新規性・論理・設計・データ・統計・専門性・再現性・書き方・倫理）、数値の再計算、固定 7 見出しの出力、前回の指摘の解消追跡、一問一答の模擬質疑を行います。
- **`thesis-defense-workflow`（修論の執筆から口頭試問まで）**: 提出・発表日から逆算した工程表、課題ログ、執筆・スライド点検、想定質問の練習を支援。NAIST の公開審査基準・日程に対応（他大学は基準を登録して利用可能）。長い論文はまず見出しと各段落の先頭文から点検し、問題箇所だけを深掘りします。
- **`research-ml-workflow`（機械学習・データ解析の検証）**: データ分割（グループ・時系列など）と前処理のリーク防止、乱数シードと結果の記録、統計的なモデル比較（`tools/compare_models.py` 等）、予測性能と因果説明の切り分けを徹底します。

### 補助のスキル

- **`setup-profile`（初回設定）**: 分野・手法・段階・大学を数問で聞き、`~/.config/reo/profile.md` に保存します。
- **`orchestrate-work`（作業の分担）**: 独立した大きな作業（複数論文の並行点検など）だけ分担し、別担当が確認してから統合します。
- **`root-cause-debugging`（原因調査）**: エラー、NaN、不安定なフィット、良すぎる精度を「再現 → 正常例との比較 → 仮説を 1 つずつ検証」で追い込みます。症状を隠すデータ除外やシード選別はしません。
- **`lab-policy-workflow`（研究室ルールの適用）**: 著者順や学会準備など、本人がローカルに置いた研究室ルールを適用します（本文はプラグインに含めません）。

### 独立査読エージェント・コマンド

- **`agents/independent-reviewer.md`**: リード側の要約や思い込みを引き継がず、渡された成果物・SHA-256 ハッシュ・差分・生ログだけを独立に査読するサブエージェント定義。
- **`commands/reo-check.md`（`/reo-check`）**: 機械点検を一発で実行するショートカット。
- **`commands/reo-review.md`（`/reo-review`）**: `reo.py start` を起点にレビューを開始するショートカット。

### 共通の約束

どのスキル・エージェントも次を守ります。

- 実行していない計算、手に入らないデータ、確かめていない値を結果として書きません（**未確認**・**未計算**と明記）。
- 根拠の範囲を超える主張（因果、一般化、性能の高さ）をしません。
- 提出、送信、投稿、教員への連絡は行いません。

## 分野別の確認ツール（任意）

`tools/` に、結果を JSON で返す確認スクリプトがあります。使う分野のものだけ導入してください（**Python 3.12 以上**）。

```bash
uv venv .venv
uv pip install -r requirements/base.txt      # 共通
uv pip install -r requirements/chem.txt      # 化学（RDKit）
uv pip install -r requirements/bio.txt       # 生物（Biopython）
uv pip install pymupdf                       # PDF 機械抽出（推奨。未導入時は pypdf でも可）
```

| ツール | 確認すること | 必要なもの |
|---|---|---|
| `tools/dimcheck.py "F = m*a" --units "F:N,m:kg,a:m/s**2"` | 式の両辺の次元（単位）がそろっているか | base |
| `tools/uncertainty.py "m / V" --var "m=12.31:0.02,V=4.52:0.05"` | 誤差の伝播と報告する桁 | base |
| `tools/power.py --effect 0.5 --power 0.8` | 必要なサンプルサイズ・検出力 | base |
| `tools/multiplicity.py --p 0.01 0.04 0.03` | 多重検定の補正（FDR など） | base |
| `tools/compare_models.py pred.csv --truth y --a pred_rf --b pred_gp --fold fold --group sample` | 2 モデルの差を独立な単位で対比較（回帰・分類を自動判定し、信頼区間・Wilcoxon / 補正つき t / McNemar 検定等を算出） | base |
| `tools/auto_test.py data.csv --value y --condition cond --unit sample` | デザインと分布から検定を自動選択して実行（理由・効果量・Holm 補正の事後検定を返す） | base |
| `tools/choose_evaluation.py data.csv --target y --group sample` | データから適切な分割方法・繰り返し回数・指標・比較基準を推薦 | なし |
| `tools/smiles_check.py data.csv --split-column split` | SMILES の誤り、重複、学習・評価データ間の分子と骨格の重なり | chem |
| `tools/sequence_identity.py train.fasta test.fasta` | 学習・評価データ間の配列類似度によるリーク検査 | bio |
| `tools/split_audit.py data.csv --splits splits.csv --id id --features x1 x2` | 保存済み分割のグループ重複・特徴量重複・時系列リークの監査 | なし |
| `tools/baseline_compare.py data.csv --splits splits.csv --audit audit.json --target y --predictions pred.csv` | 監査済み分割で固定回帰ベースライン（mean / ridge / knn）を評価 | base |
| `tools/domain_check.py data.csv --splits splits.csv --audit audit.json` | 学習データの距離・特徴量範囲外への外挿点を検出 | base |

終了コードは `0` = 問題なし、`1` = 問題あり、`2` = 入力の誤りまたはパッケージ未導入です。各ツールは `--compact` で簡潔な JSON 出力に切り替えられます。結果は入力に対する計算であり、測定や主張そのものの正しさを保証するものではありません。

## CLI・差分再レビュー・JSON 出力（上級者・自動化向け）

利用者の作業フォルダから `<plugin root>`（インストール先）を指定して呼び出せます。プラグインフォルダへ `cd` しないでください。

```bash
# 環境・任意パッケージ・プロファイル確認
python3 <plugin root>/tools/reo.py doctor --compact

# プロファイル読込・読込計画・レビュー経路・初期トリアージを 1 回で起動
python3 <plugin root>/tools/reo.py start draft.md --mode standard --slim --compact

# 機械点検（事実を短く表示し、--save に全証拠を保存）
python3 <plugin root>/tools/reo.py check draft.md --data data.csv --unit sample --split split --save .reo/check.json --compact

# 差分再レビュー用の依存グラフ雛形を生成
python3 <plugin root>/tools/reo.py scaffold-graph --out .reo/graph.json

# スキーマ準拠のレビュー JSON 下書き（--lite で軽量版 v0.1.0）を生成
python3 <plugin root>/tools/reo.py scaffold-review --lite --out .reo/review.json

# レビュー JSON を output-template.md 準拠の Markdown に変換
python3 <plugin root>/tools/reo.py render .reo/review.json --out .reo/review.md
```

- `reo.py check` の `compare_cells` は丸め許容（`tolerance`）や単位換算（`scale`）に対応し、桁区切りカンマ数値も扱います。
- 関連ドキュメント:
  - [差分再レビュー](docs/INCREMENTAL_REVIEW.md): 原稿改訂時の依存グラフとキャッシュ失効
  - [分担と予算の基準](docs/REVIEW_ROUTING.md): 定型点検と独立確認の切り分け、`reo.py plan` / `route`
  - [ベンチマーク手順](docs/BENCHMARK.md): 比較評価の再現手順と使用量記録
  - [追加評価課題](docs/EVALUATION_CASES.md): 正常原稿・情報不足・部分対応・章間矛盾・模擬質疑の課題群

## 実行範囲・予算を守り、証跡から再開する

最小実装と効果検証を分け、承認済みの工程・追加実験上限・レビュー予算を実行前に固定できます。使用量が不明なら次の工程へ進まず、中断後も過去の消費を引き継ぎます。再利用は hash が一致する機械的証跡に限り、独立レビューと全体整合確認は毎回行います。

```bash
python3 <plugin root>/tools/reo.py execute plan.json --workspace . --save .reo/run.json
python3 <plugin root>/tools/reo.py execute plan.json --workspace . --save .reo/run.json --resume
```

POSIX 用のローカル executor です。Claude Code / Codex の JSONL 出力を receipt に変換する adapter（`tools/adapters/claude_receipt.py`, `tools/adapters/codex_receipt.py`）を同梱しています。費用・token は事前見積りと工程終了後の実測による制御で、提供元側の厳密な上限ではありません。コマンドは信頼するものだけを指定してください。詳しくは [実行と再開](docs/EXECUTION.md) を参照してください。

[機構別評価](docs/MEASUREMENT.md) では、固定条件の比較計画とオフライン集計を作れます。失敗・再試行分も費用へ含め、未計測を `0` とせず、1 因子だけが異なる組合せを比較します。

## 品質の確認状況

自動テスト（266 件）に加えて、合成原稿と実論文 PDF の両方で検証しています。

- **合成原稿での比較（2026-10-30 / `0.13.0`、[docs/EVALUATION.md](docs/EVALUATION.md)）**: 問題を仕込んだ短い単一テキスト原稿では、最上位モデルは Re.O なしでも欠陥を検出できました（検出数に差なし）。一方、Re.O を使うと 4 回中 4 回、決まった型（前提・主張と根拠の表・重大順の指摘・受入条件・10 観点・次の一手）に沿いました。
- **実論文 PDF での検証（2026-12-24 / `claude-sonnet-5-5`）**:
  - **学位論文 PDF（35 ページ / 12 MB）**: `v0.16.0` → `v0.20.1` で、`pymupdf` 抽出＋視覚確認フォールバックにより 1 発でテキストと図表を両方確認でき、必須見出し遵守 `0/7 → 7/7`、ツール呼び出し `9 → 5` 回、トークン消費 約 **-34%**（441k → 292k）に改善しました。なお Re.O なしのベースライン環境では PDF 読み取りツール不足により本文確認に失敗しました。
  - **公開バイオ系プレプリント `arXiv:2612.30660v1`（17 ページ / 27 MB）**: `v0.16.0` → `v0.20.1` で、必須見出しはいずれも `7/7` を維持しつつ、処理時間 約 **-31%**（294.5 秒 → 203.8 秒）、費用 約 **-27%**（$0.85 → $0.62）に短縮しました。ただし **27 MB は Claude Code `Read` の 20 MB 上限を超える**ため、両版とも図の視覚確認はできませんでした。
- **まだ確認できていないこと**: 模擬質疑の質、分野プローブ内容の専門家レビュー、他モデル（Codex / Haiku / 軽量モデル等）横断での定量比較。

## フィードバック

このリポジトリの Issue（フォーム「スキルへのフィードバック」）で受け付けます。**Issue は公開され、誰でも読めます。** 会話の全文、研究データ、個人名、所属などは書かないでください。詳しくは [docs/FEEDBACK.md](docs/FEEDBACK.md) を参照してください。

## 開発者向け

```bash
git clone https://github.com/shuccii/REO.git
cd REO
python3 scripts/run_checks.py
```

テストは、スキルの構成・出力 JSON 形式・確認ツールの計算を点検します（任意パッケージ未導入の確認ツールテストはスキップ）。GitHub Actions（`.github/workflows/tests.yml`）でも Python 3.12 / 3.13 で push・PR のたびに自動実行されます。テスト合格は研究支援の質そのものを保証するものではありません（「品質の確認状況」を参照）。

点検結果の JSON は、次のコマンドで形式を検証できます（内容の科学的な正しさを保証するものではありません）。

```bash
python3 -B scripts/validate_research_review.py --json review-report.json
```

```text
.
├── .claude-plugin/   # Claude Code 用（plugin.json, marketplace.json）
├── .codex-plugin/    # Codex 用（plugin.json）
├── skills/           # スキル本体（7 スキル）
├── agents/           # 独立レビュー用サブエージェント定義（independent-reviewer.md）
├── commands/         # ショートカットコマンド（/reo-check, /reo-review）
├── tools/            # 分野別の確認ツール・CLI（reo.py）・adapter（任意）
├── requirements/     # 確認ツールの依存パッケージ
├── assets/           # 検証用の JSON スキーマ（review-lite.schema.json 等）
├── scripts/          # 検証スクリプト・PDF/文書抽出（thesis_skeleton.py）
├── docs/             # 出力見本・評価記録・各種ガイド
└── tests/            # 自動テスト
```

## ライセンス

MIT License（[LICENSE](LICENSE) を参照）。

## バージョン

現在の版は **0.20.1** です。変更の要点は [CHANGELOG.md](CHANGELOG.md) を参照してください。

## 謝辞

`systematic-debugging` などの作業手順は、[Superpowers](https://github.com/obra/superpowers) の考え方を参考にしています。
