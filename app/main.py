from __future__ import annotations
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.dag.websocket import manager
from app.routers import sessions, nodes, export, templates

VIZ_OUTPUT_DIR = os.getenv("VIZ_OUTPUT_DIR", "./exports/viz")
EXPORT_OUTPUT_DIR = os.getenv("EXPORT_OUTPUT_DIR", "./exports")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    os.makedirs(VIZ_OUTPUT_DIR, exist_ok=True)
    os.makedirs(EXPORT_OUTPUT_DIR, exist_ok=True)
    yield


app = FastAPI(
    title="Research Engine",
    description="FastAPI DAG-based research orchestration engine",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for visualizations
os.makedirs(VIZ_OUTPUT_DIR, exist_ok=True)
app.mount("/static/viz", StaticFiles(directory=VIZ_OUTPUT_DIR), name="viz")

app.include_router(sessions.router, tags=["sessions"])
app.include_router(nodes.router, tags=["nodes"])
app.include_router(export.router, tags=["export"])
app.include_router(templates.router, tags=["templates"])


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.websocket("/sessions/{session_id}/stream")
async def websocket_stream(websocket: WebSocket, session_id: str):
    await manager.connect(session_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(session_id, websocket)
