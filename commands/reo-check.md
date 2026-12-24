---
description: Run deterministic Re.O triage checks on a manuscript (.md/.txt/.docx/.pptx/.tex/.ipynb/.pdf) and optional CSV data.
---

Run from the user's workspace (never `cd` into the plugin):

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/tools/reo.py check $ARGUMENTS --summary --compact
```

Report the returned counts, warnings (`summary`), document/CSV SHA-256, and any figure/table/markdown-table/notebook anomalies. Do not claim scientific validity from deterministic checks alone.
