---
name: research-review-workflow
description: Audit scientific research, constructively review theses or papers, evaluate research plans, and rehearse interim or thesis defenses with source-grounded validity checks and adaptive follow-up questions. 日本語での依頼例は、研究の点検・監査、論文や修論の査読、主張と根拠の確認、研究計画の評価、中間発表・修論発表の模擬質疑。
---

# Research Review Workflow

研究の主張と根拠を点検し、修正案と確認条件を示します。研究成果の妥当性と、実行・書式の成功は別に判断します。

## User profile

If no profile exists, infer the field, methods and phase from the material, state that inference and do not block the task.

## Start and route

`<plugin root>` is two levels above this file. Run bundled Python tools by absolute path with the user's workspace as cwd; never `cd` into the plugin.

1. **One-step start (recommended):** Run `python3 <plugin root>/tools/reo.py start [draft] --mode standard --task peer_review --slim --compact` (replace mode/task; add `--long` for >8,000 words or >5 chapters, `--previous` when earlier reviews exist, `--data ...` for CSV, `--available-reviewer` identities, and `--budget-json` when known). This combines profile lookup (`tools/reo_profile.py`), reading plan, risk-based review routing, and triage summary in one call. Missing profiles never block work; suggest setup at most once. The current request overrides the profile.
2. Read only the returned references under this skill directory. `mode_summary` is inline when `--slim` is passed; `model_routing` separates mechanical extraction (Tier 0/1) from substantive/independent review (Tier 2). A time limit alone does not authorize reducing required scope, and review gates take precedence over mode convenience.
3. Auxiliary workflows: `references/evidence-acquisition.md` before searching; `../lab-policy-workflow/SKILL.md` for lab policies/authorship/presentations; `references/review-report-contract.md` only for formal JSON (or `reo.py scaffold-review --lite` for compact ledgers and `reo.py render` for Markdown output); `../research-ml-workflow/SKILL.md` for experiments, statistics, or strict integration; `../thesis-defense-workflow/SKILL.md` for full thesis schedule/slides/rehearsal. Stage criteria live in `references/phase-expectations.md`. Use `tools/reo.py state` for dependency-aware continuation (`reo.py scaffold-graph` builds the starter graph).

## Invariants in every mode

- State target/version, actual reading coverage, unassessed evidence and independent-review status. A skeleton or excerpt is not full reading.
- Trace the central claim to exact evidence; distinguish missing support, demonstrated error, and plausible alternative explanation.
- Compute before any numerical finding (`tools/` or Python); keep command and value, or state **未計算**. Never invent execution or raw data. Use `../research-ml-workflow/references/statistical-comparison.md` for comparisons.
- Every finding carries severity, mechanism, correction and acceptance condition; preserve supported strengths; prioritize conclusion impact.
- For large local manuscripts (`.md/.txt/.docx/.pptx/.tex/.ipynb/.pdf`), triage with `reo.py check <file> --summary --compact` and inspect `--ledger number_ledger --compact` or saved `--save` evidence; summary counts alone never establish coverage.
- For PDF manuscripts, `reo.py` text extraction is for triage only and cannot inspect figures or math fonts reliably; open the PDF visually (in Claude Code, if `Read` with `pages=` fails due to missing `pdftoppm`, call `Read(file_path=...)` **without `pages=`** to inspect all pages and figures directly).
- For Standard/Deep reviews (non-defense), use the exact seven Japanese headings in `plan.required_headings` / `references/output-template.md` without renaming or omitting sections, and include 修正案 and 修正できたと判断する条件 in every finding.
- Check implications for abstract/conclusion and dependent claims; central-claim risk or contradiction expands scope.
- Never self-certify scientific validity from unit tests or schema checks. Consequential conclusions require independent semantic review; if unavailable, mark preliminary and keep the gate pending.
- For defense, ask one question at a time, wait through silence/self-correction, and give feedback afterwards unless asked.
- Save reviews only when requested (`.reo/reviews/`, keeping prior finding IDs). No publication/submission without authorization; advice never replaces faculty approval.
