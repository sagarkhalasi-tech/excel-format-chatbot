from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.exporters import records_to_json_bytes, records_to_xlsx_bytes
from app.fixer import fix_workbook
from app.llm import get_responder
from app.models import (
    ChatMessage,
    IssueCode,
    Severity,
    ValidationIssue,
    ValidationResult,
)
from app.parser import parse_upload
from app.schema_loader import list_schemas, load_schema
from app.session_store import artifact_store
from app.validator import format_issues_for_chat, validate_workbook

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Excel Format Chatbot",
    description=(
        "Validate Excel uploads against a schema, auto-fix when possible, "
        "and return JSON plus downloadable artifacts."
    ),
    version="0.2.0",
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/schemas")
def get_schemas() -> list[dict[str, Any]]:
    return [
        {
            "id": schema.id,
            "name": schema.name,
            "description": schema.description,
            "columns": schema.column_names,
            "sheet_name": schema.sheet_name,
        }
        for schema in list_schemas()
    ]


def _parse_or_error(
    filename: str, content: bytes, schema_id: str
) -> tuple[ValidationResult | None, Any | None]:
    try:
        workbook = parse_upload(filename, content)
        return None, workbook
    except ValueError as exc:
        issue = ValidationIssue(
            code=IssueCode.UNSUPPORTED_TYPE
            if "Unsupported" in str(exc)
            else IssueCode.EMPTY_FILE,
            severity=Severity.ERROR,
            message=str(exc),
            fixable=False,
        )
        result = ValidationResult(schema_id=schema_id, valid=False, issues=[issue])
        return result, None


@app.post("/api/chat")
async def chat(
    message: str = Form(default=""),
    schema_id: str = Form(default="employees"),
    autofix: str = Form(default="true"),
    file: UploadFile | None = File(default=None),
) -> JSONResponse:
    try:
        schema = load_schema(schema_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    messages: list[ChatMessage] = []
    if message.strip():
        messages.append(ChatMessage(role="user", content=message.strip()))

    if file is None or not file.filename:
        reply = (
            "Upload an Excel (.xlsx/.xls) or CSV file and I will validate it against "
            f"the '{schema.name}' schema. Required columns: "
            + ", ".join(schema.column_names)
            + ". If the format is wrong but recoverable, I will auto-fix it and "
            "offer Excel + JSON downloads."
        )
        messages.append(ChatMessage(role="assistant", content=reply))
        return JSONResponse(
            {
                "messages": [item.model_dump() for item in messages],
                "validation": None,
            }
        )

    content = await file.read()
    messages.append(
        ChatMessage(
            role="user",
            content=f"Uploaded `{file.filename}` for schema `{schema_id}`.",
            meta={"filename": file.filename},
        )
    )

    parse_error, workbook = _parse_or_error(file.filename, content, schema_id)
    if parse_error is not None:
        messages.append(
            ChatMessage(
                role="assistant",
                content=format_issues_for_chat(parse_error),
                meta={"validation": parse_error.model_dump(mode="json")},
            )
        )
        return JSONResponse(
            {
                "messages": [item.model_dump(mode="json") for item in messages],
                "validation": parse_error.model_dump(mode="json"),
                "json_preview": None,
                "artifact_id": None,
            }
        )

    should_fix = autofix.lower() in {"1", "true", "yes", "on"}
    validation = validate_workbook(workbook, schema)
    fixed_result: ValidationResult | None = None

    if should_fix and not validation.valid:
        fixed_result = fix_workbook(workbook, schema)
        result_for_reply = fixed_result
        fixed = True
    else:
        result_for_reply = validation
        fixed = False

    responder = get_responder()
    assistant_text = responder.explain(schema, result_for_reply, fixed=fixed)

    if fixed_result is not None and fixed_result.fixed_records:
        records = fixed_result.fixed_records
    elif validation.valid:
        records = validation.records
    else:
        records = []

    artifact_id = None
    if records:
        report_payload = (fixed_result or validation).model_dump(mode="json")
        stem = Path(file.filename).stem + ("-fixed" if fixed_result else "-validated")
        artifact_id = artifact_store.put(
            schema_id=schema_id,
            records=records,
            report=report_payload,
            filename_stem=stem,
        )
        preview = json.dumps(records[:5], indent=2)
        assistant_text += (
            f"\n\nJSON preview ({min(5, len(records))} of {len(records)} rows):\n"
            f"```json\n{preview}\n```"
        )

    messages.append(
        ChatMessage(
            role="assistant",
            content=assistant_text,
            meta={
                "validation": result_for_reply.model_dump(mode="json"),
                "artifact_id": artifact_id,
                "download_json": bool(records),
                "download_xlsx": bool(records),
            },
        )
    )

    return JSONResponse(
        {
            "messages": [item.model_dump(mode="json") for item in messages],
            "validation": result_for_reply.model_dump(mode="json"),
            "original_validation": validation.model_dump(mode="json"),
            "json_preview": records,
            "artifact_id": artifact_id,
        }
    )


@app.get("/api/download/{artifact_id}.report.json")
def download_report(artifact_id: str) -> Response:
    artifact = artifact_store.get(artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact expired or not found.")
    return Response(
        content=json.dumps(artifact.report, indent=2).encode("utf-8"),
        media_type="application/json",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{artifact.filename_stem}.report.json"'
            )
        },
    )


@app.get("/api/download/{artifact_id}.json")
def download_json(artifact_id: str) -> Response:
    artifact = artifact_store.get(artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact expired or not found.")
    return Response(
        content=records_to_json_bytes(artifact.records),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{artifact.filename_stem}.json"'
        },
    )


@app.get("/api/download/{artifact_id}.xlsx")
def download_xlsx(artifact_id: str) -> Response:
    artifact = artifact_store.get(artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact expired or not found.")
    schema = load_schema(artifact.schema_id)
    return Response(
        content=records_to_xlsx_bytes(artifact.records, schema),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{artifact.filename_stem}.xlsx"'
        },
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
