# Data analysis & machine learning (general) probe

概要(日本語): 分野を問わず機械学習・統計モデリング・データ解析を用いる研究の確認項目です。データ分割と漏洩、ベースライン比較、特徴量・ハイパーパラメータ選定、統計的比較、不確かさ校正、適用領域外への外挿を点検します。なお、この確認項目は各分野の専門家の確認前です。

Apply when the study trains predictive models, runs statistical inference on tabular/scientific datasets, or compares algorithms across any discipline. Skip items that do not match the stated design.

1. **Split & independence unit**
   - Are repeated measurements, groups, compositions, patients, sites, or time blocks kept on one side of every split?
   - Are exact/near duplicates or pretrained-data overlaps checked across train, validation, and test?
   - Check with `tools/split_audit.py` when saved split assignments are available.
2. **Preprocessing & selection leakage**
   - Are imputation, scaling, feature selection, dimensionality reduction, clustering, and resampling fitted inside each training fold only?
   - Is the final test set kept untouched during model, threshold, hyperparameter, or feature choice?
3. **Fair baselines & compute parity**
   - Are simple baselines (mean/median, regularized linear, kNN, majority class) evaluated on the exact same splits and metrics?
   - Check with `tools/baseline_compare.py` for regression tasks on audited splits.
   - Do candidate and baseline models receive comparable tuning effort, or is any disparity disclosed?
4. **Statistical comparison & uncertainty**
   - Are model-comparison claims tested on independent units (not row-level copies or correlated CV folds without correction)?
   - Report effect size, confidence interval, test name, `n`, and multiplicity adjustment (`tools/choose_evaluation.py`, `tools/compare_models.py`, `tools/auto_test.py`, `tools/multiplicity.py`).
   - Are uncertainty intervals checked for empirical coverage and calibration against stated nominal levels?
5. **Applicability domain & extrapolation**
   - Are claims restricted to the sampled domain, or is distance/feature-range extrapolation checked (`tools/domain_check.py`)?
   - Is predictive correlation kept separate from causal or mechanistic claims?
6. **Reproducibility & error audit**
   - Are seeds, software versions, raw predictions, and excluded/missing row counts retained so metrics can be recomputed?
   - Are class imbalance, metric choice (e.g., PR-AUC vs accuracy), and replicate measurement error addressed?

Status note: these items have not yet been reviewed by domain specialists. Mark unclear conventions as "not assessed."
