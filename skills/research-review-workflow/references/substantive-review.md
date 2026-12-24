# Substantive review procedure

Apply for Standard/Deep audits, peer reviews, and supervision alongside the entrypoint invariants.

1. Fix stage, question, central claims, audience, version, and local context (`RESEARCH_REVIEW_CONTEXT.md`, criteria, policies). If prior reviews exist, load `local-context-and-continuity.md` and do not assume old findings are resolved.
2. Map problem → gap → question → method → observation → inference → contribution. Assign claim IDs and exact locators; keep supported strengths.
3. Evaluate the ten rubric dimensions (`assessment-rubric.md`), phase expectations (`phase-expectations.md`), and 1–2 relevant probes; mark each assessed / partial / unassessed / N/A with reasons.
4. Test alternatives, counterexamples, boundary conditions, dimensions, independent units, and baselines. Compute before numerical claims and retain command/value. Missing data/runtime leaves that check unassessed, not blocked.
5. Route independent review by risk (`tools/review_routing.py`) for consequential conclusions. Keep disagreements; if unavailable, mark preliminary and keep the gate pending.
6. Format Standard/Deep with `output-template.md`; tag repeat statuses against fresh evidence. Every finding keeps claim, locator, certainty, severity, mechanism, correction, rerun scope, and acceptance condition.
7. For durable JSON, use `review-report-contract.md` (or `reo.py scaffold-review` / `reo.py render`). Executing experiments/inference still requires `research-ml-workflow` strict gates.

Keep review readiness, scientific support, faculty approval, and publication/submission permission strictly separate.
