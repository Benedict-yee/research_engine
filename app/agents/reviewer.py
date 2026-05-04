from __future__ import annotations
import json
import time
from datetime import datetime, timezone

from app.database import get_db
from app.llm import get_llm_client, call_llm, compute_cost


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def run_review(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'REPORT_WRITING' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        report_output = json.loads(r["output"]) if r else {}

    report_data = report_output.get("data", {})

    client, model = get_llm_client("REVIEW")
    system = (
        "You are a critical research editor. Review the report for quality issues. "
        "Evaluate only — do NOT rewrite content. "
        "Flag every unsupported claim, logical gap, and missing citation. "
        "If issues exist, status must be REVISE and issues must be non-empty. "
        "Return ONLY a valid JSON object:\n"
        '{"status":"APPROVED|REVISE","issues":[{"type":"logic|hallucination|structure|citation",'
        '"description":"string","severity":"low|medium|high"}]}'
    )
    user = f"Report to review:\n{json.dumps(report_data, ensure_ascii=False)[:8000]}"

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
