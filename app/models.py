from __future__ import annotations
from typing import Any, Optional
from pydantic import BaseModel, Field
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


# ── Session ───────────────────────────────────────────────────────────────────

class FileUpload(BaseModel):
    filename: str
    content_base64: str
    intent: str  # FORMAT_REFERENCE | CONTENT_INCLUDE | DATA_SOURCE | BACKGROUND_CONTEXT
    comment: Optional[str] = None


class CreateSessionRequest(BaseModel):
    query: str
    files: list[FileUpload] = []


class SessionResponse(BaseModel):
    session_id: str
    files_processed: int = 0


# ── DAG ───────────────────────────────────────────────────────────────────────

class NodeDefinition(BaseModel):
    id: str
    node_type: str
    depends_on: list[str] = []
    requires_approval: bool = False
    model: Optional[str] = None
    params: dict[str, Any] = {}


class DAGSubmitRequest(BaseModel):
    nodes: list[NodeDefinition]


class DAGSubmitResponse(BaseModel):
    valid: bool
    node_count: int
    errors: list[str] = []


# ── Approval / Rerun ──────────────────────────────────────────────────────────

class ApproveRequest(BaseModel):
    params: dict[str, Any] = {}


class RerunRequest(BaseModel):
    params: dict[str, Any] = {}


class RerunResponse(BaseModel):
    new_node_id: str


# ── Token Usage ───────────────────────────────────────────────────────────────

class TokenUsageResponse(BaseModel):
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float


# ── Template ──────────────────────────────────────────────────────────────────

class CreateTemplateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    session_id: str


class TemplateResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    dag_definition: list[dict]
    created_at: str
    updated_at: str


class TemplateListItem(BaseModel):
    id: str
    name: str
    description: Optional[str]
    created_at: str


# ── Node Output Envelope ──────────────────────────────────────────────────────

class NodeMeta(BaseModel):
    duration_ms: int = 0
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    cache_hit: bool = False
    retry_count: int = 0


class NodeOutput(BaseModel):
    node_id: str
    node_type: str
    status: str  # SUCCESS | FAILED
    timestamp: str
    data: dict[str, Any]
    meta: NodeMeta = Field(default_factory=NodeMeta)
