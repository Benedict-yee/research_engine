from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.models import CreateTemplateRequest, TemplateListItem, TemplateResponse

router = APIRouter()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/templates")
async def create_template(body: CreateTemplateRequest):
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, node_type, depends_on, requires_approval, model, params FROM dag_nodes WHERE session_id = ?",
            (body.session_id,),
        )
        nodes = [dict(r) for r in await cursor.fetchall()]

    if not nodes:
        raise HTTPException(404, detail="No DAG nodes found for this session")

    dag_definition = [
        {
            "id": n["id"],
            "node_type": n["node_type"],
            "depends_on": json.loads(n["depends_on"] or "[]"),
            "requires_approval": bool(n["requires_approval"]),
            "model": n["model"],
            "params": json.loads(n["params"] or "{}"),
        }
        for n in nodes
    ]

    template_id = str(uuid.uuid4())
    now = _now()
    async with get_db() as db:
        await db.execute(
            "INSERT INTO session_templates (id, name, description, dag_definition, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (template_id, body.name, body.description, json.dumps(dag_definition), now, now),
        )
        await db.commit()

    return {"template_id": template_id}


@router.get("/templates")
async def list_templates():
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, name, description, created_at FROM session_templates ORDER BY created_at DESC"
        )
        rows = [dict(r) for r in await cursor.fetchall()]
    return rows


@router.get("/templates/{template_id}")
async def get_template(template_id: str):
    async with get_db() as db:
        row = await db.execute("SELECT * FROM session_templates WHERE id = ?", (template_id,))
        r = await row.fetchone()
    if not r:
        raise HTTPException(404, detail="Template not found")
    t = dict(r)
    t["dag_definition"] = json.loads(t["dag_definition"])
    return t


@router.delete("/templates/{template_id}", status_code=204)
async def delete_template(template_id: str):
    async with get_db() as db:
        await db.execute("DELETE FROM session_templates WHERE id = ?", (template_id,))
        await db.commit()
