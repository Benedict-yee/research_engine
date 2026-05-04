from __future__ import annotations
import json
import time
from datetime import datetime, timezone

from app.database import get_db
from app.llm import get_llm_client, call_llm, compute_cost


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def run_analysis(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'DATA_PROCESSING' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        proc_output = json.loads(r["output"]) if r else {}

        files_cursor = await db.execute(
            "SELECT summary FROM session_files WHERE session_id = ? AND intent IN ('CONTENT_INCLUDE','DATA_SOURCE','BACKGROUND_CONTEXT')",
            (session_id,),
        )
        file_summaries = [json.loads(f["summary"]) if f["summary"] else {} for f in await files_cursor.fetchall()]

    processed_data = proc_output.get("data", {}).get("processed_data", {})

    client, model = get_llm_client("ANALYSIS")
    system = (
        "You are a research analyst. Analyze the processed data and generate structured insights. "
        "Every insight must reference supporting_data from the dataset. "
        "Express uncertainty via confidence (0.0-1.0). No narrative prose — structured fields only. "
        "Return ONLY a valid JSON object:\n"
        '{"insights":[{"title":"string","description":"string","supporting_data":["string"],"confidence":0.0}],'
        '"patterns":["string"],"anomalies":["string"]}'
    )
    user = (
        f"Processed data:\n{json.dumps(processed_data, ensure_ascii=False)[:6000]}\n\n"
        f"File context:\n{json.dumps(file_summaries, ensure_ascii=False)[:2000]}"
    )

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)

    cost = compute_cost(model, input_tokens, output_tokens)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return {
        "node_id": node["id"],
        "node_type": node["node_type"],
        "status": "SUCCESS",
        "timestamp": _now(),
        "data": data,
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
