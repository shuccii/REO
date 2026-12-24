# Changelog

## 0.20.1

- `scripts/thesis_skeleton.py`: PDF 抽出で `pymupdf` (`fitz`) を `pypdf` より優先し、`pypdf` 利用時の警告出力を抑制。空行なしで並ぶ複数図キャプション（1 ページ 2 図など）を独立ブロックとして分離し、図参照の誤検出を解消。
- `tools/reo.py`: PDF 点検時に `visual_inspection_required: true` と `pdf_visual_hint`（`pages=` なしでの視覚確認案内）を付与。
- `tools/review_plan.py` / `skills/research-review-workflow/SKILL.md`: Standard/Deep（非 defense）の返却に `required_headings` と `finding_format` を埋め込み、PDF 視覚確認フォールバック（`Read` で `pages=` なし）と 7 見出し遵守を明記。

## 0.20.0

- `reo.py start` でプロファイル読込・読込計画・レビュー経路・初期トリアージを 1 コマンドに統合。`review_plan.py` に `--methods`・`--slim`・`mode_summary`・`model_routing` を追加し、主要スキル・参照ファイルの重複説明を圧縮。
- 全 CLI（`reo.py`, `reo_profile.py`, `review_plan.py`, `auto_test.py`, `compare_models.py`, `choose_evaluation.py`, 検証ツール群）に `--compact` を追加。
- 汎用 ML/データ解析プローブ `data-ml-general.md` を追加し、`reo_profile.py` で英語キーワード・手法ベースの選択に対応。
- `thesis_skeleton.py` / `reo.py check` を `.pptx` / `.tex` / `.ipynb`（実行順・未実行・エラー・非有限出力監査）および任意依存での `.pdf` に対応。桁区切りカンマ数値、`section`/`context` 付与、図表参照チェック、Markdown 表の列数/合計行検算、`compare_cells` の丸め許容・単位換算（`tolerance`, `scale`）を追加。
- 未統合だった保存済み分割の検証ツール（`split_audit.py`, `baseline_compare.py`）を取り込み、適用領域チェック `domain_check.py` を新規実装。
- 軽量レビュースキーマ `assets/review-lite.schema.json` (v0.1.0)、`reo.py scaffold-graph` / `scaffold-review` / `render` を追加。
- `tools/adapters/claude_receipt.py` / `codex_receipt.py`（Claude `stream-json` / Codex JSONL → `execution.py` receipt 変換）、`agents/independent-reviewer.md`、`commands/reo-check.md` / `reo-review.md` を追加。
- `README.md` の見出し順序を整理。

## 0.19.0

- atomic checkpointと同時実行lock。入力/context/実行エンジン/祖先証跡/出力hashを検査して再開。
- 再利用は成功した機械的証跡だけ。変更の子孫を失効し、独立レビューと全体整合確認は毎回実行。
- 失敗・再試行の消費も引継ぎ、中断中の使用量不明や未許可の再試行は停止。通常の子プロセス群もtimeoutで打切り。

## 0.18.0

- モデルを起動しない機構別比較計画と記述的集計。固定model/input/settings/graderで1因子だけが異なる対応比較。
- 反復順のarm回転、計画run数上限、失敗を含む資源合計、欠測null、不適合/未対応件数を追加。
- 品質の一般的な非劣性や実モデルの削減効果は未検証。

## 0.17.0

- 明示されたDAG・argv・成果物・予算だけを実行するローカルexecutorとreceipt契約を追加。
- 追加実験は明示許可と回数上限が必要。必須レビューと全体整合確認の余力を事前予約し、実測超過/不明なら次へ進まない。
- 研究/実装工程のレビューは別actorと現在の成果物hashへ結合。actorの本人性/独立性はhostが確認。
- 時間はプロセス打切り、token/USDは見積りと工程後の実測で制御。opaqueな提供元の厳密な費用上限ではない。

## 0.16.0

- リスク・実際の確認役の利用可否・観測可能な予算による分担計画。機械的点検は単独、重大な判断と研究strictの独立レビューは維持。計画と実行証跡を区別。
- reo.py plan/routeで読込計画とレビュー経路を統合。予算不明/不足や確認役不在を明示し、Quickで必須ゲートを迂回しない。
- 正常原稿・情報不足・部分対応・章間矛盾・一問目の模擬質疑の5課題を追加。モデルによる実行評価は未実施。
- 独立レビューにより入力保護、キャッシュ/採点証跡、比較条件の整合を補強。

## 0.15.0

- 原稿/データ/主張/計算出力の依存グラフとhashによる差分再点検計画。欠落・削除・context変更を失効し、要旨/結論の整合確認は毎回必須。科学的判断の承認は再利用しない。
- reo.pyのdoctor/profile/check/stateを追加。文書台帳・CSV点検・明示列による評価方法推薦をまとめ、標準出力は短く、保存証拠は完全に保持。
- プロジェクトprofile優先、入力資料の上書き防止、厳密なJSON/CSVと非有限値の扱いを検証。

## 0.14.0

- Quick / Standard / Deepと用途別の参照計画を追加。必須の科学的検証条件を保ち、入口の重複指示を整理。
- 固定モデル・入力/実装/設定hash・実測usageに基づく比較評価を整備。base / format-only / current / reo、保存証跡の照合、失敗再利用の禁止、集計を追加。
- オフラインの実行・採点・キャッシュ検査を追加。実モデルでの精度向上・費用削減は未計測。

## 0.13.1

- 同一モデルのfold差ゼロでt=0,p=1を返し、等価性とは区別。
- 部分対応は自動検定を停止し、デザイン確認を要求。連続・二値、7/8/9割対応、3条件の重なりを回帰テスト。

## 0.13.0

- README のスキル一覧を、内部の用語を使わない説明に書き直し、中心のスキル(研究の点検、修論の準備、機械学習の検証)と補助のスキル(初回設定、作業の分担、原因調査、研究室ルール)に分けた。どのスキルにも共通する約束を1節にまとめた。
- 出力の型で、軽い指摘も含めてすべての指摘に「修正案」と「修正できたと判断する条件」を書くように明記(評価課題で、末尾の軽い指摘からこの2行が抜けていたため)。
- GitHub Actions でテストを自動実行(`.github/workflows/tests.yml`、Python 3.12 / 3.13、全依存パッケージあり)。
- 確認ツールの必要な Python を 3.12 以上に訂正(pint 0.26 が 3.12 以上を必要とするため、3.11 では導入できなかった)。
- 品質の確認状況を `docs/EVALUATION.md` と README に追加(評価課題の結果と、確かめていないこと)。

## 0.12.1

- 公開に向けて、README・`docs/FEEDBACK.md`・Issue フォームの「非公開・招待された試用者だけが読める」という記述を、公開リポジトリの前提に書き換え。
- 同梱ツールの呼び出し方を統一。全スキルに「Plugin paths」の節を追加し、`tools/`・`scripts/`・`assets/` は `<plugin root>/...`(Claude Code では `${CLAUDE_PLUGIN_ROOT}`)の絶対パスで呼び、作業ディレクトリは利用者の作業領域のままにするように変更(プラグインへ `cd` しない)。
- 各スキルの description に日本語の依頼例を追加し、日本語の依頼でも呼び出されやすくした。
- Codex の既定のプロンプトを、原稿の点検を頼む文に変更。

## 0.12.0

- 検定と評価方法の自動選択を追加。
  - `tools/auto_test.py`: 条件の比較で、デザイン(対応の有無、群の数、連続か2値か、独立な単位)と分布(標準化した残差の正規性、等分散、標本の大きさ)から検定を選んで実行し、選んだ理由・効果量・Holm 補正の事後検定を返す。
  - `tools/choose_evaluation.py`: データから分割の仕方、繰り返し回数、調整の規則、指標、比較の基準を勧める(標準ライブラリのみ)。
  - `tools/compare_models.py`: 回帰か分類かを自動で判定。分類では正解率・balanced accuracy・MCC の差の信頼区間と McNemar 検定。
- 手順書に「自動選択」の節を追加(p 値を見て検定を変えない、分野の理由で変える場合は併記する、対象外のデザイン)。

## 0.11.0

- 結果を統計的に示すための手順書 `skills/research-ml-workflow/references/statistical-comparison.md` を追加(検定の選び方、交差検証の結果の比べ方、ばらつきと測定誤差、報告の書き方)。
- `tools/compare_models.py` を追加。2つの回帰モデルを独立な単位で対にして比べ、差のブートストラップ信頼区間、Wilcoxon 検定、効果量、交差検証用の補正つき t 検定、測定の繰り返し誤差との比較を返す。
- 研究ML・研究レビューのスキルから、比較の主張にはこの手順と道具を使うように変更。

## 0.10.0

- 出力の型(`output-template.md`)を追加し、研究レビューの節の順番と名前を固定。前回のレビューとの比較表を含む。
- 読み込む参照ファイルを、採点基準・段階の基準・分野の確認項目1〜2枚に限定(費用の削減)。
- 数値に関わる指摘は、Python か `tools/` で計算してから書くように変更。
- 長い原稿の読み方(`long-manuscripts.md`)を追加。
- 評価用の課題 `evals/` を追加(Claude Code の `claude plugin eval` 用と、ファイルを使う比較用の `evals/bench/`)。
- 分野の確認項目に、専門家の確認前であることを明記。

## 0.9.0

- 研究アドバイザーに範囲を絞り、就活(`job-search-workflow`)とソフトウェア開発(`software-delivery-workflow`)のスキルを削除。基準の記録が必要で動かなくなっていた評価ハーネス(`benchmarks/`)も削除。
- Claude Code 用の `.claude-plugin/`(plugin.json, marketplace.json)を追加。Claude Code と Codex で導入から初回実行までを確認し、README に手順を記載。
- プロファイルがない場合は、原稿の内容から分野・手法・段階を推定して確認項目を選び、推定したことを明記するように変更。
- 段階ごとの期待水準(`phase-expectations.md`)を追加。
- 出力見本(`docs/EXAMPLE.md`)を追加。架空の修論の抜粋を実際に点検した記録。
- フィードバックの受付先と、誰が読めるかを明記。

## 0.8.0

- 名称を Re.O(レオ)に変更。リポジトリ名は `REO`、プラグイン名は `reo`、設定の保存先は `~/.config/reo/`。
- 研究関係の5つのスキルが、作業の最初にプロファイルを自動で読むように変更。`tools/reo_profile.py` で分野から確認項目を選ぶ。

## 0.7.0

- 分野別の確認項目(工学・物理、生物、化学、シミュレーション・理論、フィールド調査)と初回設定スキル `setup-profile` を追加。
- 確認ツールを追加: 次元の検査、誤差伝播、検出力、多重検定補正、SMILES の検査、配列の類似度による漏れ検査。

## 0.6.3

- 独立リポジトリとして初版を整理。開発用の評価記録と外部プロジェクトへの参照は配布版から除外。
- `thesis-defense-workflow`: 任意の AI 下書きモード(opt-in)を追加。
- MIT License を追加。
- 利用者フィードバックの仕組み(`docs/FEEDBACK.md`、Issue テンプレート)を追加。
