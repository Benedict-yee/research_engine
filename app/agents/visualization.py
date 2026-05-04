from __future__ import annotations
import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

from app.database import get_db
from app.llm import get_llm_client, call_llm, compute_cost

VIZ_OUTPUT_DIR = os.getenv("VIZ_OUTPUT_DIR", "./exports/viz")
ALLOWED_IMPORTS = {"matplotlib", "matplotlib.pyplot", "plotly", "plotly.express", "plotly.graph_objects", "pandas", "numpy"}
EXECUTION_TIMEOUT = 30


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_imports(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in {"matplotlib", "plotly", "pandas", "numpy"}:
                    return False
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.split(".")[0] not in {"matplotlib", "plotly", "pandas", "numpy"}:
                return False
    return True


def _execute_chart(code: str, output_path: str) -> tuple[bool, str | None]:
    if not _validate_imports(code):
        return False, "Disallowed import detected"

    wrapped = f"output_path = {repr(output_path)}\n{code}"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(wrapped)
        tmp_path = f.name

    try:
        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True, text=True, timeout=EXECUTION_TIMEOUT,
            env={**os.environ, "MPLBACKEND": "Agg"},
        )
        if result.returncode != 0:
            return False, result.stderr[:500]
        return True, None
    except subprocess.TimeoutExpired:
        return False, "Execution timeout"
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


async def run_visualization(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()
    os.makedirs(VIZ_OUTPUT_DIR, exist_ok=True)

    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'ANALYSIS' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        analysis_output = json.loads(r["output"]) if r else {}

    analysis_data = analysis_output.get("data", {})

    client, model = get_llm_client("VISUALIZATION")
    system = (
        "You are a data visualization expert. Generate Python visualization code based on the analysis data. "
        "Only use: matplotlib.pyplot, matplotlib, plotly.express, plotly.graph_objects, pandas, numpy. "
        "Each code snippet must save output via plt.savefig(output_path) or fig.write_image(output_path). "
        "Do NOT call plt.show(). Use 'output_path' variable — it will be injected before execution. "
        "Return ONLY a valid JSON object:\n"
        '{"charts":[{"chart_id":"string","title":"string","chart_type":"bar|line|scatter|pie|heatmap|histogram",'
        '"library":"matplotlib|plotly","reasoning":"string","code":"string"}]}'
    )
    user = f"Analysis data:\n{json.dumps(analysis_data, ensure_ascii=False)[:5000]}"

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    charts_def = json.loads(text)

    charts_result = []
    for chart in charts_def.get("charts", []):
        chart_id = chart["chart_id"]
        file_path = os.path.abspath(os.path.join(VIZ_OUTPUT_DIR, f"{session_id}_{chart_id}.png"))
        success, error = _execute_chart(chart["code"], file_path)
        charts_result.append({
            "chart_id": chart_id,
            "title": chart.get("title", ""),
            "chart_type": chart.get("chart_type", ""),
            "library": chart.get("library", ""),
            "reasoning": chart.get("reasoning", ""),
            "file_path": file_path if success else None,
            "execution_success": success,
            "error": error,
        })

    cost = compute_cost(model, input_tokens, output_tokens)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return {
        "node_id": node["id"],
        "node_type": node["node_type"],
        "status": "SUCCESS",
        "timestamp": _now(),
        "data": {"charts": charts_result},
        "meta": {
            "duration_ms": duration_ms,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": cost,
            "cache_hit": False,
            "retry_count": node.get("retry_count", 0),
        },
    }
