from __future__ import annotations
import io
import json
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from app.database import get_db

EXPORT_OUTPUT_DIR = os.getenv("EXPORT_OUTPUT_DIR", "./exports")
router = APIRouter()


async def _get_completed_report(session_id: str) -> dict:
    async with get_db() as db:
        row = await db.execute("SELECT status FROM sessions WHERE id = ?", (session_id,))
        s = await row.fetchone()
    if not s:
        raise HTTPException(404, detail="Session not found")
    if dict(s)["status"] != "COMPLETED":
        raise HTTPException(409, detail="Session is not completed yet")

    async with get_db() as db:
        row = await db.execute(
            "SELECT output FROM node_outputs WHERE session_id = ? AND node_type = 'REPORT_WRITING' ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        )
        r = await row.fetchone()
    if not r:
        raise HTTPException(404, detail="Report not found")
    return json.loads(r["output"]).get("data", {})


@router.get("/sessions/{session_id}/export")
async def export_report(session_id: str, format: str = "markdown"):
    report = await _get_completed_report(session_id)
    os.makedirs(EXPORT_OUTPUT_DIR, exist_ok=True)

    if format == "markdown":
        return await _export_markdown(session_id, report)
    elif format == "docx":
        return await _export_docx(session_id, report)
    elif format == "pdf":
        return await _export_pdf(session_id, report)
    else:
        raise HTTPException(400, detail=f"Unsupported format: {format}")


async def _export_markdown(session_id: str, report: dict) -> StreamingResponse:
    path = Path(EXPORT_OUTPUT_DIR) / f"{session_id}_report.md"
    if not path.exists():
        md = f"# Research Report\n\n## Introduction\n\n{report.get('introduction','')}\n\n## Analysis\n\n{report.get('analysis','')}\n\n## Discussion\n\n{report.get('discussion','')}\n\n## Conclusion\n\n{report.get('conclusion','')}\n\n## Citations\n\n"
        for c in report.get("citations", []):
            md += f"- {c}\n"
        path.write_text(md, encoding="utf-8")
    return FileResponse(path, media_type="text/markdown", filename=f"report_{session_id}.md")


async def _export_docx(session_id: str, report: dict) -> FileResponse:
    path = Path(EXPORT_OUTPUT_DIR) / f"{session_id}_report.docx"
    if not path.exists():
        try:
            from docx import Document
            doc = Document()
            doc.add_heading("Research Report", 0)
            for section, key in [("Introduction", "introduction"), ("Analysis", "analysis"), ("Discussion", "discussion"), ("Conclusion", "conclusion")]:
                doc.add_heading(section, level=1)
                doc.add_paragraph(report.get(key, ""))
            doc.add_heading("Citations", level=1)
            for c in report.get("citations", []):
                doc.add_paragraph(c, style="List Bullet")
            doc.save(str(path))
        except ImportError:
            raise HTTPException(500, detail="python-docx not installed")
    return FileResponse(path, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", filename=f"report_{session_id}.docx")


async def _export_pdf(session_id: str, report: dict) -> FileResponse:
    path = Path(EXPORT_OUTPUT_DIR) / f"{session_id}_report.pdf"
    if not path.exists():
        html = f"""<html><body>
<h1>Research Report</h1>
<h2>Introduction</h2><p>{report.get('introduction','')}</p>
<h2>Analysis</h2><p>{report.get('analysis','')}</p>
<h2>Discussion</h2><p>{report.get('discussion','')}</p>
<h2>Conclusion</h2><p>{report.get('conclusion','')}</p>
<h2>Citations</h2><ul>{''.join(f'<li>{c}</li>' for c in report.get('citations',[]))}</ul>
</body></html>"""
        try:
            import weasyprint
            weasyprint.HTML(string=html).write_pdf(str(path))
        except ImportError:
            raise HTTPException(500, detail="weasyprint not installed")
    return FileResponse(path, media_type="application/pdf", filename=f"report_{session_id}.pdf")
