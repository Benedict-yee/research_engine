from __future__ import annotations
import json
import os
import time
from datetime import datetime, timezone

from app.database import get_db
from app.llm import get_llm_client, call_llm, compute_cost
from app.tools.web_search import search


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _envelope(node: dict, data: dict, model: str = "", input_tokens: int = 0, output_tokens: int = 0, duration_ms: int = 0, cache_hit: bool = False) -> dict:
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
            "cache_hit": cache_hit,
            "retry_count": node.get("retry_count", 0),
        },
    }


async def run_input_analysis(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute("SELECT query FROM sessions WHERE id = ?", (session_id,))
        session = await row.fetchone()
        query = session["query"] if session else ""

        files_cursor = await db.execute(
            "SELECT id, filename, intent, user_comment, summary FROM session_files WHERE session_id = ?",
            (session_id,),
        )
        files = [dict(r) for r in await files_cursor.fetchall()]

    file_summaries = [
        {
            "file_id": f["id"],
            "filename": f["filename"],
            "intent": f["intent"],
            "user_comment": f["user_comment"],
            "summary": json.loads(f["summary"]) if f["summary"] else None,
        }
        for f in files
    ]

    client, model = get_llm_client("INPUT_ANALYSIS")
    system = (
        "You are a research input analyzer. Analyze the user query and file summaries. "
        "Return ONLY a valid JSON object matching this schema exactly:\n"
        '{"query_summary":"string","user_intent":"string","input_data_types":["string"],'
        '"detected_topics":["string"],"data_characteristics":{"has_structured_data":true,'
        '"has_unstructured_data":true,"estimated_complexity":"low|medium|high"},'
        '"missing_information":["string"],"file_roles":[{"file_id":"string","intent":"string",'
        '"relevance":"high|medium|low","usage_note":"string"}]}'
    )
    user = f"Query: {query}\n\nFile summaries:\n{json.dumps(file_summaries, ensure_ascii=False)}"

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, model, input_tokens, output_tokens, duration_ms)


async def run_keyword_extraction(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()

    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'INPUT_ANALYSIS' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        input_analysis = json.loads(r["output"]) if r else {}

    client, model = get_llm_client("KEYWORD_EXTRACTION")
    system = (
        "You are a research keyword specialist. Extract at least 3 search queries from the input analysis, "
        "designed to find high-quality academic papers, institutional reports, and reputable news coverage. "
        "Each query must target a distinct aspect of the topic and be optimized for reputable sources: "
        "(1) academic/clinical: include terms like 'systematic review', 'meta-analysis', 'clinical trial', or relevant journal names; "
        "(2) institutional/regulatory: include 'WHO', 'NIH', 'FDA', 'government report', 'policy', or agency names; "
        "(3) recent breakthroughs: include 'latest research', 'breakthrough', 'advancement', or year-based recency terms. "
        "Return ONLY a valid JSON object: "
        '{"keywords":[{"keyword":"string","intent":"string","priority":"high|medium|low"}]}'
    )
    user = f"Input analysis:\n{json.dumps(input_analysis.get('data', {}), ensure_ascii=False)}"

    text, input_tokens, output_tokens = await call_llm(client, model, system, user)
    data = json.loads(text)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, model, input_tokens, output_tokens, duration_ms)


async def run_web_search(session_id: str, node: dict) -> dict:
    t0 = time.monotonic()
    params = json.loads(node.get("params") or "{}")
    keyword = params.get("keyword", "")
    ttl_hours = int(os.getenv("WEB_SEARCH_CACHE_TTL_HOURS", 6))

    # Cache lookup
    async with get_db() as db:
        cursor = await db.execute(
            """SELECT output FROM node_outputs
               WHERE node_type = 'WEB_SEARCH'
                 AND json_extract(output, '$.data.keyword') = ?
                 AND created_at > datetime('now', ? )
               ORDER BY created_at DESC LIMIT 1""",
            (keyword, f"-{ttl_hours} hours"),
        )
        cached = await cursor.fetchone()

    if cached:
        output = json.loads(cached["output"])
        output["node_id"] = node["id"]
        output["meta"]["cache_hit"] = True
        return output

    raw_results = await search(keyword)
    results = [
        {
            "title": r.get("title", ""),
            "summary": r.get("summary", ""),
            "url": r.get("url", ""),
            "source_type": r.get("source_type", "web"),
            "trust_level": r.get("trust_level", "low"),
            "confidence": r.get("confidence", 0.3),
        }
        for r in raw_results
    ]
    data = {"keyword": keyword, "results": results, "trusted_count": sum(1 for r in results if r["trust_level"] == "high")}
    duration_ms = int((time.monotonic() - t0) * 1000)
    return _envelope(node, data, duration_ms=duration_ms)
