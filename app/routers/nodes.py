from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.database import get_db
from app.dag.executor import run_dag, _execute_node
from app.models import ApproveRequest, RerunRequest, RerunResponse

router = APIRouter()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/sessions/{session_id}/nodes/{node_id}/approve")
async def approve_node(session_id: str, node_id: str, body: ApproveRequest, background_tasks: BackgroundTasks):
    async with get_db() as db:
        row = await db.execute(
            "SELECT * FROM dag_nodes WHERE session_id = ? AND id = ?", (session_id, node_id)
        )
        node = await row.fetchone()
    if not node:
        raise HTTPException(404, detail="Node not found")
    if dict(node)["status"] != "AWAITING_APPROVAL":
        raise HTTPException(409, detail="Node is not awaiting approval")

    node_dict = dict(node)
    revision_notes = body.params.get("revision_notes", "")

    # Abstract revision: insert ABSTRACT_REVISION node and update downstream dependency
    if node_dict["node_type"] in ("ABSTRACT_GENERATION", "ABSTRACT_REVISION") and revision_notes:
        now = _now()
        async with get_db() as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM dag_nodes WHERE session_id = ? AND node_type = 'ABSTRACT_REVISION'",
                (session_id,),
            )
            row = await cursor.fetchone()
            revision_count = row[0]

        new_revision_id = f"abstract_revision_{revision_count + 1}"

        async with get_db() as db:
            await db.execute(
                """INSERT INTO dag_nodes
                   (id, session_id, node_type, status, depends_on, requires_approval, model, params, version, retry_count, max_retries, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    new_revision_id, session_id, "ABSTRACT_REVISION", "PENDING",
                    json.dumps([node_id]), 0, None,
                    json.dumps({"revision_notes": revision_notes}),
                    revision_count + 1, 0, 2, now, now,
                ),
            )
            # Update ABSTRACT_SEARCH_KEYWORDS to wait for the new revision
            await db.execute(
                "UPDATE dag_nodes SET depends_on = ?, updated_at = ? WHERE session_id = ? AND node_type = 'ABSTRACT_SEARCH_KEYWORDS' AND status = 'PENDING'",
                (json.dumps([new_revision_id]), now, session_id),
            )
            # Mark current abstract node COMPLETED so the revision node becomes ready
            await db.execute(
                "UPDATE dag_nodes SET status = 'COMPLETED', updated_at = ? WHERE session_id = ? AND id = ?",
                (now, session_id, node_id),
            )
            await db.commit()

        background_tasks.add_task(run_dag, session_id)
        return {"approved": False, "revision_requested": True, "revision_node_id": new_revision_id}

    # Normal approval: apply any non-revision param overrides and mark completed
    existing_params = json.loads(node_dict["params"] or "{}")
    existing_params.update({k: v for k, v in body.params.items() if k != "revision_notes"})

    async with get_db() as db:
        await db.execute(
            "UPDATE dag_nodes SET status = 'COMPLETED', params = ?, updated_at = ? WHERE session_id = ? AND id = ?",
            (json.dumps(existing_params), _now(), session_id, node_id),
        )
        await db.commit()

    background_tasks.add_task(run_dag, session_id)
    return {"approved": True, "node_id": node_id}


@router.post("/sessions/{session_id}/nodes/{node_id}/rerun", response_model=RerunResponse)
async def rerun_node(session_id: str, node_id: str, body: RerunRequest, background_tasks: BackgroundTasks):
    async with get_db() as db:
        row = await db.execute(
            "SELECT * FROM dag_nodes WHERE session_id = ? AND id = ?", (session_id, node_id)
        )
        node = await row.fetchone()
    if not node:
        raise HTTPException(404, detail="Node not found")

    node_dict = dict(node)
    version = (node_dict.get("version") or 1) + 1
    new_node_id = f"{node_id}_{version}"
    existing_params = json.loads(node_dict.get("params") or "{}")
    existing_params.update(body.params)
    now = _now()

    async with get_db() as db:
        await db.execute(
            """INSERT INTO dag_nodes
               (id, session_id, node_type, status, depends_on, requires_approval, model, params, version, retry_count, max_retries, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                new_node_id, session_id, node_dict["node_type"], "PENDING",
                node_dict["depends_on"], node_dict["requires_approval"],
                node_dict["model"], json.dumps(existing_params),
                version, 0, node_dict["max_retries"], now, now,
            ),
        )
        await db.commit()

    # Re-queue downstream nodes
    background_tasks.add_task(run_dag, session_id)
    return RerunResponse(new_node_id=new_node_id)
