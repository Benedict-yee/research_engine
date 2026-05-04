# Visualization Agent

## Role

Handles the VISUALIZATION node (optional).
Called by FastAPI after ANALYSIS completes, before REPORT_WRITING.
Generates Python visualization code, executes it in a sandboxed subprocess,
and saves output images to `VIZ_OUTPUT_DIR`.

---

## Inputs

ANALYSIS output read from SQLite.

---

## Execution Flow

1. LLM receives ANALYSIS output and generates Python visualization code
2. FastAPI executes the code in a subprocess with a restricted import allowlist
3. Output image(s) saved to `{VIZ_OUTPUT_DIR}/{session_id}_{chart_id}.png`
4. File paths and metadata written to `node_outputs`

---

## Allowed Libraries

Only the following imports are permitted in generated code:

```python
import matplotlib.pyplot as plt
import matplotlib
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
```

Any other import causes the execution to be rejected before running.

---

## Code Generation Prompt Contract

The LLM must produce a JSON object with this structure:

```json
{
  "charts": [
    {
      "chart_id": "string",
      "title": "string",
      "chart_type": "bar | line | scatter | pie | heatmap | histogram",
      "library": "matplotlib | plotly",
      "reasoning": "string",
      "code": "string"
    }
  ]
}
```

Each `code` string must:
- Be self-contained (no external file reads)
- Save output via `plt.savefig(output_path)` or `fig.write_image(output_path)`
- Use `output_path` as a variable — FastAPI injects this before execution
- Not call `plt.show()` or open interactive windows

---

## Output (`data` field)

```json
{
  "charts": [
    {
      "chart_id": "string",
      "title": "string",
      "chart_type": "string",
      "library": "matplotlib | plotly",
      "reasoning": "string",
      "file_path": "string",
      "execution_success": true,
      "error": null
    }
  ]
}
```

`file_path` is the absolute path to the saved image, served by FastAPI as a static file.
If `execution_success = false`, `error` contains the exception message and REPORT_WRITING
skips this chart.

---

## Sandbox Rules

- Execution timeout: 30 seconds per chart
- No network access in subprocess
- No file system writes outside `VIZ_OUTPUT_DIR`
- `output_path` is injected by FastAPI; the generated code must not override it
