from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.models import ChatMessage, IssueCode, Severity, ValidationIssue, ValidationResult
from app.parser import parse_upload
from app.schema_loader import list_schemas, load_schema
from app.validator import format_issues_for_chat, validate_workbook

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Excel Format Chatbot",
    description="Validate Excel uploads against a schema, report issues, and return JSON.",
    version="0.1.0",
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


@app.post("/api/chat")
async def chat(
    message: str = Form(default=""),
    schema_id: str = Form(default="employees"),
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
            + "."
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

    try:
        workbook = parse_upload(file.filename, content)
    except ValueError as exc:
        issue = ValidationIssue(
            code=IssueCode.UNSUPPORTED_TYPE
            if "Unsupported" in str(exc)
            else IssueCode.EMPTY_FILE,
            severity=Severity.ERROR,
            message=str(exc),
            fixable=False,
        )
        result = ValidationResult(
            schema_id=schema_id,
            valid=False,
            issues=[issue],
        )
        messages.append(
            ChatMessage(
                role="assistant",
                content=format_issues_for_chat(result),
                meta={"validation": result.model_dump()},
            )
        )
        return JSONResponse(
            {
                "messages": [item.model_dump() for item in messages],
                "validation": result.model_dump(),
                "json_preview": None,
            }
        )

    result = validate_workbook(workbook, schema)
    assistant_text = format_issues_for_chat(result)
    if result.valid and result.records:
        preview = json.dumps(result.records[:5], indent=2)
        assistant_text += (
            f"\n\nJSON preview ({min(5, len(result.records))} of {len(result.records)} rows):\n"
            f"```json\n{preview}\n```"
        )

    messages.append(
        ChatMessage(
            role="assistant",
            content=assistant_text,
            meta={
                "validation": result.model_dump(mode="json"),
                "download_json": bool(result.records),
            },
        )
    )

    return JSONResponse(
        {
            "messages": [item.model_dump(mode="json") for item in messages],
            "validation": result.model_dump(mode="json"),
            "json_preview": result.records,
        }
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

