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


async def run_abstract_generation(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute("SELECT query FROM sessions WHERE id = ?", (session_id,))
        session = await row.fetchone()
        query = session["query"] if session else ""

        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'INPUT_ANALYSIS' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        input_analysis = json.loads(r["output"]) if r else {}

        cursor = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'WEB_SEARCH'",
            (session_id,),
        )
        ws_rows = [dict(r) for r in await cursor.fetchall()]

        files_cursor = await db.execute(
            "SELECT filename, intent, summary FROM session_files WHERE session_id = ?",
            (session_id,),
        )
        files = [dict(f) for f in await files_cursor.fetchall()]

    search_findings = []
    for ws in ws_rows:
        out = json.loads(ws["output"])
        data = out.get("data", {})
        keyword = data.get("keyword", "")
        for r in data.get("results", []):
            search_findings.append(f"[{keyword}] {r.get('title', '')}: {r.get('summary', '')}")

    file_summaries = [
        {"filename": f["filename"], "intent": f["intent"], "summary": json.loads(f["summary"]) if f["summary"] else {}}
        for f in files
    ]

    client, model = get_llm_client("REPORT_WRITING")
    system = (
        "You are a research abstract specialist. Based on the initial search findings and user query, "
        "draft a structured research abstract that will guide the complete report. "
        "The abstract must include:\n"
        "- introduction: why this topic matters and the scope of this review\n"
        "- focus_areas: specific key areas to cover in the body (each with area name, rationale, and 2-3 key questions)\n"
        "- conclusion_outline: anticipated conclusions and future perspectives based on findings so far\n"
        "Base content ONLY on the provided search findings and user data — no hallucination. "
        "Return ONLY a valid JSON object:\n"
        '{"title":"string","introduction":"string",'
        '"focus_areas":[{"area":"string","rationale":"string","key_questions":["string"]}],'
        '"conclusion_outline":"string","revision_count":0}'
    )
    user = (
        f"User query: {query}\n\n"
        f"Input analysis:\n{json.dumps(input_analysis.get('data', {}), ensure_ascii=False)[:2000]}\n\n"
        f"Search findings (round 1):\n{chr(10).join(search_findings[:60])}\n\n"
        f"User files:\n{json.dumps(file_summaries, ensure_ascii=False)[:1500]}"
    )

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, model, input_tokens, output_tokens, duration_ms)


async def run_abstract_revision(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()
    params = json.loads(node.get("params") or "{}")
    revision_notes = params.get("revision_notes", "")

    async with get_db() as db:
        row = await db.execute(
            """SELECT output FROM node_outputs
               WHERE session_id = ? AND node_type IN ('ABSTRACT_GENERATION', 'ABSTRACT_REVISION')
               ORDER BY created_at DESC LIMIT 1""",
            (session_id,),
        )
        r = await row.fetchone()
        prev_abstract = json.loads(r["output"]) if r else {}

    client, model = get_llm_client("REPORT_WRITING")
    system = (
        "You are a research abstract specialist. Revise the abstract based on the user's feedback. "
        "Keep the same JSON structure. Increment revision_count by 1. "
        "Apply ALL user revision requests precisely. "
        "Return ONLY a valid JSON object:\n"
        '{"title":"string","introduction":"string",'
        '"focus_areas":[{"area":"string","rationale":"string","key_questions":["string"]}],'
        '"conclusion_outline":"string","revision_count":0}'
    )
    user = (
        f"Current abstract:\n{json.dumps(prev_abstract.get('data', {}), ensure_ascii=False)}\n\n"
        f"User revision request:\n{revision_notes}"
    )

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, model, input_tokens, output_tokens, duration_ms)


async def run_abstract_search_keywords(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute(
            """SELECT output FROM node_outputs
               WHERE session_id = ? AND node_type IN ('ABSTRACT_GENERATION', 'ABSTRACT_REVISION')
               ORDER BY created_at DESC LIMIT 1""",
            (session_id,),
        )
        r = await row.fetchone()
        abstract_output = json.loads(r["output"]) if r else {}

        row2 = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'KEYWORD_EXTRACTION' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r2 = await row2.fetchone()
        round1_kws = json.loads(r2["output"]).get("data", {}).get("keywords", []) if r2 else []

    abstract_data = abstract_output.get("data", {})
    focus_areas = abstract_data.get("focus_areas", [])
    round1_kw_list = [kw.get("keyword", "") for kw in round1_kws]

    client, model = get_llm_client("KEYWORD_EXTRACTION")
    system = (
        "You are a research search specialist. Generate targeted search queries for the confirmed abstract's focus areas. "
        "Each query should find academic papers, institutional reports, or authoritative data relevant to the focus area. "
        "Generate 1-2 queries per focus area. Avoid duplicating provided round-1 keywords. "
        "Return ONLY a valid JSON object:\n"
        '{"keywords":[{"keyword":"string","focus_area":"string","intent":"string","priority":"high|medium|low"}]}'
    )
    user = (
        f"Abstract focus areas:\n{json.dumps(focus_areas, ensure_ascii=False)}\n\n"
        f"Already searched (avoid duplication):\n{json.dumps(round1_kw_list)}"
    )

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, model, input_tokens, output_tokens, duration_ms)
