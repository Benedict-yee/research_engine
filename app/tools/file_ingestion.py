from __future__ import annotations
import base64
import io
import json
import os

from app.llm import get_llm_client, call_llm, call_llm_vision, compute_cost

# Extensions that map to a vision-based pipeline instead of text extraction
IMAGE_EXTS = {"png", "jpg", "jpeg", "webp"}
IMAGE_MEDIA_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}

# Allowed extensions grouped by the button category shown in the UI
ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "document": {".pdf", ".docx", ".doc", ".txt", ".md"},
    "data": {".csv", ".xlsx", ".xls", ".json"},
    "image": {".png", ".jpg", ".jpeg", ".webp"},
}

# Flat set of all supported extensions (used for server-side validation)
ALL_ALLOWED_EXTENSIONS: set[str] = {ext for exts in ALLOWED_EXTENSIONS.values() for ext in exts}


def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _extract_text(filename: str, content: bytes) -> str:
    ext = _ext(filename)

    if ext in ("txt", "md"):
        return content.decode("utf-8", errors="replace")

    if ext == "json":
        try:
            parsed = json.loads(content.decode("utf-8", errors="replace"))
            return json.dumps(parsed, ensure_ascii=False, indent=2)
        except Exception:
            return content.decode("utf-8", errors="replace")

    if ext == "csv":
        try:
            import pandas as pd
            df = pd.read_csv(io.BytesIO(content))
            return df.to_json(orient="records", force_ascii=False)
        except Exception:
            return content.decode("utf-8", errors="replace")

    if ext in ("xlsx", "xls"):
        try:
            import pandas as pd
            engine = "openpyxl" if ext == "xlsx" else "xlrd"
            df = pd.read_excel(io.BytesIO(content), engine=engine)
            return df.to_json(orient="records", force_ascii=False)
        except Exception:
            return ""

    if ext == "pdf":
        try:
            import pdfplumber
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                return "\n".join(page.extract_text() or "" for page in pdf.pages)
        except Exception:
            return ""

    if ext in ("docx", "doc"):
        try:
            from docx import Document
            doc = Document(io.BytesIO(content))
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception:
            return ""

    return content.decode("utf-8", errors="replace")


_INTENT_PROMPTS = {
    "FORMAT_REFERENCE": (
        "Analyze this document's structure and format. "
        "Extract: section structure, heading hierarchy, style characteristics, length rules, visualization patterns. "
        "Exclude actual content/claims. "
        "Output a JSON object with key 'format_guidelines' describing how to structure a report following this document's style."
    ),
    "CONTENT_INCLUDE": (
        "Extract the key content from this document to include in a report. "
        "user_comment: {comment}\n"
        "Extract: key claims, supporting data, conclusions, quotable figures. "
        "Output a JSON object with key 'key_points' (array of strings)."
    ),
    "DATA_SOURCE": (
        "Extract all analyzable data from this document. "
        "Extract: numerical data, tables, statistics, date-value series. "
        "Output a JSON object with key 'structured_data' containing tables and numeric data."
    ),
    "BACKGROUND_CONTEXT": (
        "Compress the key background information from this document. "
        "user_comment: {comment}\n"
        "Extract: key concepts, core facts, relevant entities, important context. "
        "Output a JSON object with key 'context_summary' (string, max 20% of original length)."
    ),
}

_IMAGE_INTENT_PROMPTS = {
    "FORMAT_REFERENCE": (
        "Analyze this image's visual layout and design structure. "
        "Extract: layout patterns, visual hierarchy, style characteristics, color usage, chart/diagram types. "
        "Output a JSON object with key 'format_guidelines' describing how to replicate this visual style."
    ),
    "CONTENT_INCLUDE": (
        "Extract all readable text, data, and key information visible in this image. "
        "user_comment: {comment}\n"
        "Extract: any text, numbers, labels, chart data, table contents. "
        "Output a JSON object with key 'key_points' (array of strings)."
    ),
    "DATA_SOURCE": (
        "Extract all numerical data, chart values, table data visible in this image. "
        "Extract: axis values, data points, table cells, statistics shown. "
        "Output a JSON object with key 'structured_data' containing all extracted numeric data."
    ),
    "BACKGROUND_CONTEXT": (
        "Describe the key information and context shown in this image. "
        "user_comment: {comment}\n"
        "Include: what the image depicts, any text visible, key concepts illustrated. "
        "Output a JSON object with key 'context_summary' (string description)."
    ),
}


async def _summarize_image(
    filename: str, content_base64: str, ext: str, intent: str, comment: str | None
) -> dict:
    media_type = IMAGE_MEDIA_TYPES.get(ext, "image/jpeg")
    client, model = get_llm_client("FILE_SUMMARIZATION")
    prompt_template = _IMAGE_INTENT_PROMPTS.get(intent, _IMAGE_INTENT_PROMPTS["BACKGROUND_CONTEXT"])
    system = prompt_template.format(comment=comment or "")
    user = "Please analyze this image according to the instructions."

    try:
        text, input_tokens, output_tokens = await call_llm_vision(
            client, model, system, user, content_base64, media_type
        )
        summary_data = json.loads(text)
    except Exception:
        summary_data = {"error": "image_summarization_failed"}
        input_tokens = output_tokens = 0

    cost = compute_cost(model, input_tokens, output_tokens)
    return {
        "file_id": None,
        "intent": intent,
        "user_comment": comment,
        "summary": summary_data,
        "original_length_chars": 0,
        "summary_length_chars": len(str(summary_data)),
        "compression_ratio": 1.0,
        "_raw_content": "",
        "_model": model,
        "_input_tokens": input_tokens,
        "_output_tokens": output_tokens,
        "_cost_usd": cost,
    }


async def summarize_file(filename: str, content_base64: str, intent: str, comment: str | None) -> dict:
    ext = _ext(filename)

    if ext in IMAGE_EXTS:
        return await _summarize_image(filename, content_base64, ext, intent, comment)

    raw_bytes = base64.b64decode(content_base64)
    raw_text = _extract_text(filename, raw_bytes)

    client, model = get_llm_client("FILE_SUMMARIZATION")
    prompt_template = _INTENT_PROMPTS.get(intent, _INTENT_PROMPTS["BACKGROUND_CONTEXT"])
    system = prompt_template.format(comment=comment or "")
    user = f"Document content:\n\n{raw_text[:20000]}"

    try:
        text, input_tokens, output_tokens = await call_llm(client, model, system, user)
        summary_data = json.loads(text)
    except Exception:
        summary_data = {"error": "summarization_failed"}
        input_tokens = output_tokens = 0

    cost = compute_cost(model, input_tokens, output_tokens)
    return {
        "file_id": None,
        "intent": intent,
        "user_comment": comment,
        "summary": summary_data,
        "original_length_chars": len(raw_text),
        "summary_length_chars": len(str(summary_data)),
        "compression_ratio": len(str(summary_data)) / max(len(raw_text), 1),
        "_raw_content": raw_text,
        "_model": model,
        "_input_tokens": input_tokens,
        "_output_tokens": output_tokens,
        "_cost_usd": cost,
    }
