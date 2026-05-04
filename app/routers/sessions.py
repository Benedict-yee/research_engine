from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel

from app.database import get_db
from app.dag.executor import run_dag
from app.dag.validator import validate_dag
from app.models import (
    CreateSessionRequest, SessionResponse,
    DAGSubmitRequest, DAGSubmitResponse,
    NodeDefinition,
)
from app.tools.file_ingestion import summarize_file, ALL_ALLOWED_EXTENSIONS

router = APIRouter()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_dag(keywords: list[str] | None = None) -> list[NodeDefinition]:
    r1_kws = keywords or ["keyword_1", "keyword_2", "keyword_3"]

    nodes: list[NodeDefinition] = [
        NodeDefinition(id="input_analysis", node_type="INPUT_ANALYSIS"),
        NodeDefinition(id="keyword_extraction", node_type="KEYWORD_EXTRACTION", depends_on=["input_analysis"]),
    ]

    # Round-1 searches (reputable source targeting, parallel)
    r1_ids = []
    for i, kw in enumerate(r1_kws):
        sid = f"web_search_{i + 1}"
        nodes.append(NodeDefinition(id=sid, node_type="WEB_SEARCH", depends_on=["keyword_extraction"], params={"keyword": kw}))
        r1_ids.append(sid)

    # Abstract generation pauses for user confirmation (post-execution HITL)
    nodes.append(NodeDefinition(id="abstract_generation", node_type="ABSTRACT_GENERATION", depends_on=r1_ids))

    # Abstract-based second-round keyword extraction and searches
    nodes.append(NodeDefinition(id="abstract_search_keywords", node_type="ABSTRACT_SEARCH_KEYWORDS", depends_on=["abstract_generation"]))

    r2_ids = ["web_search_r2_1", "web_search_r2_2"]
    nodes.append(NodeDefinition(id="web_search_r2_1", node_type="WEB_SEARCH", depends_on=["abstract_search_keywords"], params={"keyword": "r2_placeholder_1"}))
    nodes.append(NodeDefinition(id="web_search_r2_2", node_type="WEB_SEARCH", depends_on=["abstract_search_keywords"], params={"keyword": "r2_placeholder_2"}))

    # Final pipeline uses all collected data (round 1 + round 2)
    all_search_ids = r1_ids + r2_ids
    nodes += [
        NodeDefinition(id="data_aggregation", node_type="DATA_AGGREGATION", depends_on=all_search_ids),
        NodeDefinition(id="data_processing", node_type="DATA_PROCESSING", depends_on=["data_aggregation"]),
        NodeDefinition(id="analysis", node_type="ANALYSIS", depends_on=["data_processing"]),
        NodeDefinition(id="visualization", node_type="VISUALIZATION", depends_on=["analysis"]),
        NodeDefinition(id="report_writing", node_type="REPORT_WRITING", depends_on=["visualization"]),
        NodeDefinition(id="review", node_type="REVIEW", depends_on=["report_writing"]),
    ]
    return nodes


# ── Session CRUD ──────────────────────────────────────────────────────────────

@router.post("/sessions", response_model=SessionResponse)
async def create_session(
    body: CreateSessionRequest,
    template_id: Optional[str] = Query(None),
):
    session_id = str(uuid.uuid4())
    now = _now()
    name = body.query[:60] if body.query else "Untitled"

    async with get_db() as db:
        await db.execute(
            "INSERT INTO sessions (id, status, created_at, updated_at, query, name, meta) VALUES (?,?,?,?,?,?,?)",
            (session_id, "PENDING", now, now, body.query, name, "{}"),
        )
        await db.commit()

    for file in body.files:
        ext = f".{file.filename.rsplit('.', 1)[-1].lower()}" if "." in file.filename else ""
        if ext and ext not in ALL_ALLOWED_EXTENSIONS:
            raise HTTPException(400, detail=f"Unsupported file type: {ext}")

    files_processed = 0
    for file in body.files:
        result = await summarize_file(file.filename, file.content_base64, file.intent, file.comment)
        file_id = str(uuid.uuid4())
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else "txt"
        async with get_db() as db:
            await db.execute(
                """INSERT INTO session_files
                   (id, session_id, filename, format, intent, user_comment, raw_content, summary, original_length, summary_length, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    file_id, session_id, file.filename, ext, file.intent, file.comment,
                    result.get("_raw_content", ""),
                    json.dumps(result.get("summary")),
                    result.get("original_length_chars", 0),
                    result.get("summary_length_chars", 0),
                    now,
                ),
            )
            await db.commit()
        files_processed += 1

    if template_id:
        async with get_db() as db:
            row = await db.execute("SELECT dag_definition FROM session_templates WHERE id = ?", (template_id,))
            tmpl = await row.fetchone()
        if tmpl:
            dag_nodes = [NodeDefinition(**n) for n in json.loads(tmpl["dag_definition"])]
            if not validate_dag(dag_nodes):
                await _insert_dag_nodes(session_id, dag_nodes)

    return SessionResponse(session_id=session_id, files_processed=files_processed)


class PatchSessionBody(BaseModel):
    name: Optional[str] = None


@router.patch("/sessions/{session_id}")
async def patch_session(session_id: str, body: PatchSessionBody):
    await _assert_session_exists(session_id)
    if body.name is not None:
        async with get_db() as db:
            await db.execute(
                "UPDATE sessions SET name = ?, updated_at = ? WHERE id = ?",
                (body.name, _now(), session_id),
            )
            await db.commit()
    return {"ok": True}


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str):
    await _assert_session_exists(session_id)
    async with get_db() as db:
        await db.execute("DELETE FROM node_outputs WHERE session_id = ?", (session_id,))
        await db.execute("DELETE FROM dag_nodes WHERE session_id = ?", (session_id,))
        await db.execute("DELETE FROM token_usage WHERE session_id = ?", (session_id,))
        await db.execute("DELETE FROM session_files WHERE session_id = ?", (session_id,))
        await db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        await db.commit()


# ── DAG ───────────────────────────────────────────────────────────────────────

@router.post("/sessions/{session_id}/dag", response_model=DAGSubmitResponse)
async def submit_dag(session_id: str, body: DAGSubmitRequest):
    await _assert_session_exists(session_id)
    errors = validate_dag(body.nodes)
    if errors:
        return DAGSubmitResponse(valid=False, node_count=len(body.nodes), errors=errors)
    await _insert_dag_nodes(session_id, body.nodes)
    return DAGSubmitResponse(valid=True, node_count=len(body.nodes))


@router.post("/sessions/{session_id}/run", status_code=202)
async def run_session(session_id: str, background_tasks: BackgroundTasks):
    await _assert_session_exists(session_id)

    async with get_db() as db:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM dag_nodes WHERE session_id = ?", (session_id,)
        )
        row = await cursor.fetchone()
        count = row[0]

    if count == 0:
        dag_nodes = _default_dag()
        errors = validate_dag(dag_nodes)
        if errors:
            raise HTTPException(400, detail=errors)
        await _insert_dag_nodes(session_id, dag_nodes)

    background_tasks.add_task(run_dag, session_id)
    return {"session_id": session_id, "status": "RUNNING"}


# ── Status / Outputs ──────────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/status")
async def get_session_status(session_id: str):
    await _assert_session_exists(session_id)
    async with get_db() as db:
        row = await db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
        session = dict(await row.fetchone())
        cursor = await db.execute(
            "SELECT id, node_type, status, depends_on, version, retry_count FROM dag_nodes WHERE session_id = ?",
            (session_id,),
        )
        nodes = [dict(r) for r in await cursor.fetchall()]
    return {"session": session, "nodes": nodes}


@router.get("/sessions/{session_id}/nodes/{node_id}")
async def get_node_output(session_id: str, node_id: str):
    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_id = ?",
            (session_id, node_id),
        )
        r = await row.fetchone()
    if not r:
        raise HTTPException(404, detail="Node output not found")
    return json.loads(r["output"])


@router.get("/sessions/{session_id}/token_usage")
async def get_token_usage(session_id: str):
    async with get_db() as db:
        row = await db.execute(
            "SELECT SUM(input_tokens), SUM(output_tokens), SUM(cost_usd) FROM token_usage WHERE session_id = ?",
            (session_id,),
        )
        r = await row.fetchone()
    return {
        "total_input_tokens": r[0] or 0,
        "total_output_tokens": r[1] or 0,
        "total_cost_usd": r[2] or 0.0,
    }


@router.get("/sessions/{session_id}/files")
async def get_session_files(session_id: str):
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, filename, format, intent, user_comment, original_length, summary_length, created_at FROM session_files WHERE session_id = ?",
            (session_id,),
        )
        rows = [dict(r) for r in await cursor.fetchall()]
    return rows


@router.get("/sessions")
async def list_sessions(q: Optional[str] = Query(None)):
    async with get_db() as db:
        if q:
            cursor = await db.execute(
                "SELECT id, status, query, name, created_at, updated_at FROM sessions WHERE name LIKE ? OR query LIKE ? ORDER BY created_at DESC",
                (f"%{q}%", f"%{q}%"),
            )
        else:
            cursor = await db.execute(
                "SELECT id, status, query, name, created_at, updated_at FROM sessions ORDER BY created_at DESC"
            )
        rows = [dict(r) for r in await cursor.fetchall()]
    return rows


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _assert_session_exists(session_id: str):
    async with get_db() as db:
        row = await db.execute("SELECT id FROM sessions WHERE id = ?", (session_id,))
        r = await row.fetchone()
    if not r:
        raise HTTPException(404, detail="Session not found")


async def _insert_dag_nodes(session_id: str, nodes: list[NodeDefinition]):
    now = _now()
    async with get_db() as db:
        for node in nodes:
            await db.execute(
                """INSERT OR REPLACE INTO dag_nodes
                   (id, session_id, node_type, status, depends_on, requires_approval, model, params, version, retry_count, max_retries, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    node.id, session_id, node.node_type, "PENDING",
                    json.dumps(node.depends_on),
                    1 if node.requires_approval else 0,
                    node.model, json.dumps(node.params),
                    1, 0, 2, now, now,
                ),
            )
        await db.commit()
