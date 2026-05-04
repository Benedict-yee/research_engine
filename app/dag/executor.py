from __future__ import annotations
import asyncio
import json
import os
import time
from datetime import datetime, timezone

from app.database import get_db
from app.dag.websocket import manager

MAX_PARALLEL_SEARCHES = int(os.getenv("MAX_PARALLEL_SEARCHES", 5))
MAX_REVIEW_RETRIES = int(os.getenv("MAX_REVIEW_RETRIES", 3))
SESSION_TIMEOUT_MINUTES = int(os.getenv("SESSION_TIMEOUT_MINUTES", 30))
MAX_COST_USD = float(os.getenv("MAX_COST_USD", 1.0))
NODE_MAX_RETRIES = int(os.getenv("NODE_MAX_RETRIES", 2))
NODE_RETRY_BACKOFF_BASE = float(os.getenv("NODE_RETRY_BACKOFF_BASE", 1))

_search_semaphore = asyncio.Semaphore(MAX_PARALLEL_SEARCHES)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TransientError(Exception):
    pass


async def _check_budget(session_id: str) -> bool:
    async with get_db() as db:
        row = await db.execute(
            "SELECT SUM(cost_usd) FROM token_usage WHERE session_id = ?", (session_id,)
        )
        result = await row.fetchone()
        total = result[0] or 0.0
    return total <= MAX_COST_USD


async def _get_node(session_id: str, node_id: str) -> dict | None:
    async with get_db() as db:
        row = await db.execute(
            "SELECT * FROM dag_nodes WHERE session_id = ? AND id = ?",
            (session_id, node_id),
        )
        r = await row.fetchone()
        return dict(r) if r else None


async def _update_node_status(session_id: str, node_id: str, status: str):
    async with get_db() as db:
        await db.execute(
            "UPDATE dag_nodes SET status = ?, updated_at = ? WHERE session_id = ? AND id = ?",
            (status, _now(), session_id, node_id),
        )
        await db.commit()


async def _write_node_output(session_id: str, node_id: str, node_type: str, output: dict):
    async with get_db() as db:
        await db.execute(
            "INSERT OR REPLACE INTO node_outputs (node_id, session_id, node_type, output, created_at) VALUES (?,?,?,?,?)",
            (node_id, session_id, node_type, json.dumps(output), _now()),
        )
        await db.commit()


async def _write_token_usage(session_id: str, node_id: str, model: str, input_tokens: int, output_tokens: int, cost_usd: float):
    async with get_db() as db:
        await db.execute(
            "INSERT INTO token_usage (session_id, node_id, model, input_tokens, output_tokens, cost_usd, created_at) VALUES (?,?,?,?,?,?,?)",
            (session_id, node_id, model, input_tokens, output_tokens, cost_usd, _now()),
        )
        await db.commit()


async def _get_ready_nodes(session_id: str) -> list[dict]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM dag_nodes WHERE session_id = ? AND status = 'PENDING'",
            (session_id,),
        )
        rows = await cursor.fetchall()
        nodes = [dict(r) for r in rows]

        completed_cursor = await db.execute(
            "SELECT id FROM dag_nodes WHERE session_id = ? AND status = 'COMPLETED'",
            (session_id,),
        )
        completed_rows = await completed_cursor.fetchall()
        completed_ids = {r["id"] for r in completed_rows}

    ready = []
    for node in nodes:
        deps = json.loads(node["depends_on"] or "[]")
        if all(dep in completed_ids for dep in deps):
            ready.append(node)
    return ready


async def _sync_web_search_keywords(session_id: str):
    """Update PENDING round-1 WEB_SEARCH node params with real keywords from KEYWORD_EXTRACTION."""
    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'KEYWORD_EXTRACTION' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        if not r:
            return
        kw_data = json.loads(r["output"]).get("data", {})
        keywords = kw_data.get("keywords", [])
        if not keywords:
            return

        _priority = {"high": 0, "medium": 1, "low": 2}
        sorted_kws = sorted(keywords, key=lambda k: _priority.get(k.get("priority", "low"), 2))

        cursor = await db.execute(
            "SELECT id, depends_on FROM dag_nodes WHERE session_id = ? AND node_type = 'WEB_SEARCH' AND status = 'PENDING' ORDER BY id",
            (session_id,),
        )
        ws_rows = [dict(r) for r in await cursor.fetchall()]

        # Only update round-1 searches — those NOT depending on any abstract node
        r1_nodes = [
            ws for ws in ws_rows
            if not any("abstract" in dep.lower() for dep in json.loads(ws.get("depends_on") or "[]"))
        ]

        for i, ws_row in enumerate(r1_nodes):
            kw = sorted_kws[min(i, len(sorted_kws) - 1)]["keyword"]
            await db.execute(
                "UPDATE dag_nodes SET params = ? WHERE id = ?",
                (json.dumps({"keyword": kw}), ws_row["id"]),
            )
        await db.commit()


async def _sync_abstract_search_keywords(session_id: str):
    """Update PENDING round-2 WEB_SEARCH node params with keywords from ABSTRACT_SEARCH_KEYWORDS."""
    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'ABSTRACT_SEARCH_KEYWORDS' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
        if not r:
            return
        kw_data = json.loads(r["output"]).get("data", {})
        keywords = kw_data.get("keywords", [])
        if not keywords:
            return

        _priority = {"high": 0, "medium": 1, "low": 2}
        sorted_kws = sorted(keywords, key=lambda k: _priority.get(k.get("priority", "low"), 2))

        cursor = await db.execute(
            "SELECT id, depends_on FROM dag_nodes WHERE session_id = ? AND node_type = 'WEB_SEARCH' AND status = 'PENDING' ORDER BY id",
            (session_id,),
        )
        ws_rows = [dict(r) for r in await cursor.fetchall()]

        # Only update round-2 searches — those depending on abstract-related nodes
        r2_nodes = [
            ws for ws in ws_rows
            if any("abstract" in dep.lower() for dep in json.loads(ws.get("depends_on") or "[]"))
        ]

        for i, ws_row in enumerate(r2_nodes):
            kw = sorted_kws[min(i, len(sorted_kws) - 1)]["keyword"]
            await db.execute(
                "UPDATE dag_nodes SET params = ? WHERE id = ?",
                (json.dumps({"keyword": kw}), ws_row["id"]),
            )
        await db.commit()


async def _dispatch_node(session_id: str, node: dict) -> dict:
    from app.agents import researcher, processor, analyst, visualization, writer, reviewer, abstract_agent

    node_type = node["node_type"]
    dispatch = {
        "INPUT_ANALYSIS": researcher.run_input_analysis,
        "KEYWORD_EXTRACTION": researcher.run_keyword_extraction,
        "WEB_SEARCH": researcher.run_web_search,
        "ABSTRACT_GENERATION": abstract_agent.run_abstract_generation,
        "ABSTRACT_REVISION": abstract_agent.run_abstract_revision,
        "ABSTRACT_SEARCH_KEYWORDS": abstract_agent.run_abstract_search_keywords,
        "DATA_AGGREGATION": processor.run_data_aggregation,
        "DATA_PROCESSING": processor.run_data_processing,
        "ANALYSIS": analyst.run_analysis,
        "VISUALIZATION": visualization.run_visualization,
        "REPORT_WRITING": writer.run_report_writing,
        "REVIEW": reviewer.run_review,
    }
    fn = dispatch.get(node_type)
    if fn is None:
        raise ValueError(f"Unknown node_type: {node_type}")
    return await fn(session_id, node)


async def _execute_node(session_id: str, node: dict):
    node_id = node["id"]
    node_type = node["node_type"]
    max_retries = node.get("max_retries") or NODE_MAX_RETRIES

    if not await _check_budget(session_id):
        await _update_node_status(session_id, node_id, "FAILED")
        await _set_session_failed(session_id, "BUDGET_EXCEEDED")
        await manager.broadcast(session_id, {"event": "node_failed", "node_id": node_id, "error": "Budget exceeded"})
        return

    await _update_node_status(session_id, node_id, "RUNNING")
    await manager.broadcast(session_id, {"event": "node_started", "node_id": node_id, "node_type": node_type})

    # Awaiting approval check
    if node.get("requires_approval"):
        await _update_node_status(session_id, node_id, "AWAITING_APPROVAL")
        await manager.broadcast(session_id, {"event": "node_awaiting_approval", "node_id": node_id})
        return

    for attempt in range(max_retries + 1):
        try:
            output = await _dispatch_node(session_id, node)
            await _write_node_output(session_id, node_id, node_type, output)

            meta = output.get("meta", {})
            if meta.get("input_tokens", 0) > 0:
                await _write_token_usage(
                    session_id, node_id,
                    meta.get("model", ""),
                    meta.get("input_tokens", 0),
                    meta.get("output_tokens", 0),
                    meta.get("cost_usd", 0.0),
                )

            # Abstract nodes pause after execution for user review
            if node_type in ("ABSTRACT_GENERATION", "ABSTRACT_REVISION"):
                await _update_node_status(session_id, node_id, "AWAITING_APPROVAL")
                await manager.broadcast(session_id, {"event": "node_awaiting_approval", "node_id": node_id, "node_type": node_type})
                return

            if node_type == "KEYWORD_EXTRACTION":
                await _sync_web_search_keywords(session_id)
            elif node_type == "ABSTRACT_SEARCH_KEYWORDS":
                await _sync_abstract_search_keywords(session_id)

            await _update_node_status(session_id, node_id, "COMPLETED")
            await manager.broadcast(session_id, {"event": "node_completed", "node_id": node_id, "node_type": node_type})
            return

        except TransientError as e:
            if attempt == max_retries:
                await _update_node_status(session_id, node_id, "FAILED")
                await _set_session_failed(session_id, "NODE_FAILED")
                await manager.broadcast(session_id, {"event": "node_failed", "node_id": node_id, "error": str(e)})
                return
            await asyncio.sleep(NODE_RETRY_BACKOFF_BASE * (2 ** attempt))

        except Exception as e:
            await _update_node_status(session_id, node_id, "FAILED")
            await _set_session_failed(session_id, "NODE_FAILED")
            await manager.broadcast(session_id, {"event": "node_failed", "node_id": node_id, "error": str(e)})
            return


async def _set_session_failed(session_id: str, reason: str):
    async with get_db() as db:
        await db.execute(
            "UPDATE sessions SET status = 'FAILED', failure_reason = ?, updated_at = ? WHERE id = ?",
            (reason, _now(), session_id),
        )
        await db.commit()


async def _handle_review_loop(session_id: str) -> bool:
    """Returns True if new nodes were added for REVISE, False if APPROVED or limit exceeded."""
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM dag_nodes WHERE session_id = ? AND node_type = 'REVIEW' ORDER BY version DESC LIMIT 1",
            (session_id,),
        )
        review_node = await cursor.fetchone()
        if not review_node:
            return False
        review_node = dict(review_node)

        output_cursor = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_id = ?",
            (session_id, review_node["id"]),
        )
        output_row = await output_cursor.fetchone()
        if not output_row:
            return False

    output = json.loads(output_row["output"])
    review_status = output.get("data", {}).get("status", "APPROVED")

    if review_status == "APPROVED":
        return False

    # Count existing review cycles
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM dag_nodes WHERE session_id = ? AND node_type = 'REVIEW'",
            (session_id,),
        )
        count_row = await cursor.fetchone()
        review_count = count_row[0]

    if review_count >= MAX_REVIEW_RETRIES:
        await _set_session_failed(session_id, "NODE_FAILED")
        return False

    # Create new report_writing and review nodes
    version = review_count + 1
    new_writer_id = f"report_writing_{version + 1}"
    new_review_id = f"review_{version + 1}"
    issues = output.get("data", {}).get("issues", [])
    reviewer_feedback = json.dumps(issues)

    async with get_db() as db:
        await db.execute(
            """INSERT INTO dag_nodes
               (id, session_id, node_type, status, depends_on, requires_approval, model, params, version, retry_count, max_retries, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                new_writer_id, session_id, "REPORT_WRITING", "PENDING",
                json.dumps([review_node["id"]]), 0, None,
                json.dumps({"reviewer_feedback": reviewer_feedback}),
                version + 1, 0, NODE_MAX_RETRIES, _now(), _now(),
            ),
        )
        await db.execute(
            """INSERT INTO dag_nodes
               (id, session_id, node_type, status, depends_on, requires_approval, model, params, version, retry_count, max_retries, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                new_review_id, session_id, "REVIEW", "PENDING",
                json.dumps([new_writer_id]), 0, None, "{}",
                version + 1, 0, NODE_MAX_RETRIES, _now(), _now(),
            ),
        )
        await db.commit()

    return True


async def run_dag(session_id: str):
    start_time = time.time()
    timeout = SESSION_TIMEOUT_MINUTES * 60

    async with get_db() as db:
        await db.execute(
            "UPDATE sessions SET status = 'RUNNING', updated_at = ? WHERE id = ?",
            (_now(), session_id),
        )
        await db.commit()

    while True:
        if time.time() - start_time > timeout:
            await _set_session_failed(session_id, "TIMEOUT")
            await manager.broadcast(session_id, {"event": "session_failed", "session_id": session_id, "reason": "TIMEOUT"})
            return

        ready = await _get_ready_nodes(session_id)
        if not ready:
            # Check if any nodes are still running or awaiting approval
            async with get_db() as db:
                cursor = await db.execute(
                    "SELECT COUNT(*) FROM dag_nodes WHERE session_id = ? AND status IN ('RUNNING', 'AWAITING_APPROVAL', 'PENDING')",
                    (session_id,),
                )
                row = await cursor.fetchone()
                pending_count = row[0]

            if pending_count == 0:
                # All done — check for review loop
                added = await _handle_review_loop(session_id)
                if added:
                    continue

                async with get_db() as db:
                    cursor = await db.execute(
                        "SELECT COUNT(*) FROM dag_nodes WHERE session_id = ? AND status = 'FAILED'",
                        (session_id,),
                    )
                    row = await cursor.fetchone()
                    failed_count = row[0]

                if failed_count == 0:
                    async with get_db() as db:
                        await db.execute(
                            "UPDATE sessions SET status = 'COMPLETED', updated_at = ? WHERE id = ?",
                            (_now(), session_id),
                        )
                        await db.commit()
                    await manager.broadcast(session_id, {"event": "session_completed", "session_id": session_id})
                return
            else:
                await asyncio.sleep(0.5)
                continue

        # Separate WEB_SEARCH for semaphore-bounded parallel execution
        search_nodes = [n for n in ready if n["node_type"] == "WEB_SEARCH"]
        other_nodes = [n for n in ready if n["node_type"] != "WEB_SEARCH"]

        async def bounded_search(node):
            async with _search_semaphore:
                await _execute_node(session_id, node)

        tasks = [_execute_node(session_id, n) for n in other_nodes]
        tasks += [bounded_search(n) for n in search_nodes]
        await asyncio.gather(*tasks)
