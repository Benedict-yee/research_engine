from __future__ import annotations
import json
import time
from datetime import datetime, timezone

from app.database import get_db
from app.llm import get_llm_client, call_llm, compute_cost


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _envelope(node: dict, data: dict, model: str = "", input_tokens: int = 0, output_tokens: int = 0, duration_ms: int = 0) -> dict:
    cost = compute_cost(model, input_tokens, output_tokens) if model else 0.0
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


async def run_data_aggregation(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        cursor = await db.execute(
            "SELECT node_id, output FROM node_outputs WHERE session_id = ? AND node_type = 'WEB_SEARCH'",
            (session_id,),
        )
        rows = [dict(r) for r in await cursor.fetchall()]

    sources = []
    merged_parts = []
    for row in rows:
        out = json.loads(row["output"])
        data = out.get("data", {})
        keyword = data.get("keyword", "")
        results = data.get("results", [])
        sources.append({"node_id": row["node_id"], "keyword": keyword, "result_count": len(results)})
        for r in results:
            merged_parts.append(f"[{keyword}] {r.get('title', '')}: {r.get('summary', '')}")

    data = {
        "sources": sources,
        "merged_text": "\n".join(merged_parts),
        "merged_tables": [],
    }
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, duration_ms=duration_ms)


async def run_data_processing(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'DATA_AGGREGATION' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        agg_output = json.loads(r["output"]) if r else {}

        files_cursor = await db.execute(
            "SELECT summary FROM session_files WHERE session_id = ? AND intent = 'DATA_SOURCE'",
            (session_id,),
        )
        data_files = [dict(f) for f in await files_cursor.fetchall()]

    merged_text = agg_output.get("data", {}).get("merged_text", "")
    data_source_summaries = [json.loads(f["summary"]) if f["summary"] else {} for f in data_files]

    client, model = get_llm_client("DATA_PROCESSING")
    system = (
        "You are a data processing agent. Clean, normalize, and filter the aggregated research data. "
        "Return ONLY a valid JSON object:\n"
        '{"transformations":[{"type":"cleaning|normalization|filtering|enrichment",'
        '"description":"string","reasoning":"string","before":"string","after":"string"}],'
        '"processed_data":{"text":"string","tables":[{"name":"string","columns":["string"],"rows":[["any"]]}]}}'
    )
    user = (
        f"Aggregated text:\n{merged_text[:8000]}\n\n"
        f"Data source files:\n{json.dumps(data_source_summaries, ensure_ascii=False)}"
    )

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, model, input_tokens, output_tokens, duration_ms)
