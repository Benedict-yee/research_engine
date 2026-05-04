from __future__ import annotations
import json
import time
from datetime import datetime, timezone

from app.database import get_db
from app.llm import get_llm_client, call_llm, compute_cost


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def run_report_writing(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()
    params = json.loads(node.get("params") or "{}")
    reviewer_feedback = params.get("reviewer_feedback", None)

    async with get_db() as db:
        # Confirmed abstract (latest ABSTRACT_GENERATION or ABSTRACT_REVISION)
        abstract_row = await db.execute(
            """SELECT output FROM node_outputs
               WHERE session_id = ? AND node_type IN ('ABSTRACT_GENERATION', 'ABSTRACT_REVISION')
               ORDER BY created_at DESC LIMIT 1""",
            (session_id,),
        )
        ar = await abstract_row.fetchone()
        abstract_output = json.loads(ar["output"]) if ar else {}

        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'ANALYSIS' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        analysis_output = json.loads(r["output"]) if r else {}

        viz_row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'VISUALIZATION' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        vr = await viz_row.fetchone()
        viz_output = json.loads(vr["output"]) if vr else None

        ws_cursor = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'WEB_SEARCH'",
            (session_id,),
        )
        ws_rows = [dict(r) for r in await ws_cursor.fetchall()]

        files_cursor = await db.execute(
            "SELECT summary FROM session_files WHERE session_id = ? AND intent IN ('CONTENT_INCLUDE','FORMAT_REFERENCE')",
            (session_id,),
        )
        file_summaries = [json.loads(f["summary"]) if f["summary"] else {} for f in await files_cursor.fetchall()]

    urls = []
    for ws in ws_rows:
        out = json.loads(ws["output"])
        for r in out.get("data", {}).get("results", []):
            url = r.get("url", "")
            if url:
                urls.append(url)

    abstract_data = abstract_output.get("data", {})
    focus_areas = abstract_data.get("focus_areas", [])
    focus_area_names = [fa.get("area", "") for fa in focus_areas]

    feedback_section = ""
    if reviewer_feedback:
        feedback_section = f"\n\nREVIEWER FEEDBACK TO ADDRESS:\n{reviewer_feedback}"

    client, model = get_llm_client("REPORT_WRITING")
    system = (
        "You are a professional research writer. Write a comprehensive research report (~20,000 characters) "
        "that is fully consistent with the confirmed abstract provided. "
        "STRICT REQUIREMENTS:\n"
        "1. Introduction must reflect the abstract's introduction (topic importance and scope)\n"
        "2. Analysis/body must address EACH focus area from the abstract, with data-backed content\n"
        "3. Conclusion must align with the abstract's conclusion_outline\n"
        "4. Include data, tables, and visualization references as evidence for each focus area\n"
        "5. Only cite URLs from the provided list — do NOT invent citations\n"
        "6. Do NOT invent data not present in the analysis or search results\n"
        "Return ONLY a valid JSON object:\n"
        '{"introduction":"string","analysis":"string","discussion":"string","conclusion":"string",'
        '"citations":["string"],"word_count":0}'
    )
    user = (
        f"CONFIRMED ABSTRACT (maintain full consistency with this):\n{json.dumps(abstract_data, ensure_ascii=False)[:3000]}\n\n"
        f"Focus areas to cover in body: {json.dumps(focus_area_names)}\n\n"
        f"Analysis findings:\n{json.dumps(analysis_output.get('data', {}), ensure_ascii=False)[:4000]}\n\n"
        f"Available citations:\n{json.dumps(urls[:25])}\n\n"
        f"Visualizations:\n{json.dumps(viz_output.get('data', {}) if viz_output else {})}\n\n"
        f"File context:\n{json.dumps(file_summaries, ensure_ascii=False)[:2000]}"
        f"{feedback_section}"
    )

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    data["word_count"] = len(str(data).split())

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
