---
description: Start a Re.O research review in one step (profile, reading plan, risk-based routing, and optional triage check).
---

Run from the user's workspace (never `cd` into the plugin):

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/tools/reo.py start $ARGUMENTS --slim --compact
```

Read only the references returned in `plan.references`, apply the `research-review-workflow` invariants, recompute any numerical claims before stating them, and use `output-template.md` for Standard/Deep reviews.
