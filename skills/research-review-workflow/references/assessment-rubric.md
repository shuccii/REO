# Assessment rubric

Ten coverage axes (not an official grading rule). Claim statuses: `supported`, `limited`, `unsupported` (insufficient inspected evidence), `invalidated` (demonstrated defect), `not assessed`. Scores require explicit anchors and never determine degree eligibility.

| Dimension ID | Core questions | Changing evidence |
|---|---|---|
| question_significance | Concrete, testable problem with success/failure condition and feasible scope? | Target definition, criterion, timeline |
| novelty_literature | Closest prior art, gap, and bounded novelty claim (avoid unsupported “first”)? | Primary prior-art search, strongest baseline |
| logic_claims | Warranted chain from premises/figures to conclusions; no circularity/cherry-picking? | Exact locators, counterexample, alternatives |
| design_identifiability | Controls, independence, and ablations distinguish competing explanations? | Protocol, control, causal assumptions |
| data_measurement | Provenance, units, calibration, missingness, duplicates, true vs technical replicates? | Raw data, measurement/QC log |
| statistics_uncertainty | Effect size, CI, independent unit, multiplicity, tuning, dependence, calibration? | Recomputed metrics, residual/sensitivity checks |
| domain_validity | Physical/chemical/math assumptions, limits, applicability domain, mechanism vs correlation? | Constraints, independent test/theory, domain check |
| reproducibility | Versions, seeds, configs, raw outputs enough for independent reconstruction? | Commands, hashes, raw arrays, metric defs |
| communication_defense | Cross-field clarity; text/tables/figures/oral answers consistent? | Versioned slides/thesis, reconciled counts |
| ethics_governance | Citations, permissions, privacy, contributions, approval boundaries accurate? | Attribution, license/consent, policy approvals |

## Cross-cutting checks

- Separate observation, inference, hypothesis, proposal; label descriptive / predictive / causal / mechanistic claims.
- Prediction, correlation, convergence, or citation alone never proves mechanism or universal validity.
- Check only plausible alternatives (artifact, batch, confounding, selection, metric choice) and propose a discriminating test or narrow the claim.
- Preserve valid contributions under narrower scope (including negative results or reproducible benchmarks).
- Validity axes: construct, internal, statistical conclusion, and external validity.
- For consequential arguments expose claim, evidence, warrant, qualifier, and rebuttal. For supervision, use Heilmeier checks (goal, current limits, what changes, beneficiaries, risks, cost/time, measurable milestones).

NAIST criteria map broadly to background/objective, method scrutiny, analysis, logical conclusion, scholarly writing, and ethics; venue/institution rules govern actual thresholds.
