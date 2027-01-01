from __future__ import annotations

import io
import json
from typing import Any

from openpyxl import Workbook

from app.models import SchemaConfig, ValidationResult


def records_to_json_bytes(records: list[dict[str, Any]]) -> bytes:
    return json.dumps(records, indent=2, ensure_ascii=False).encode("utf-8")


def report_to_json_bytes(result: ValidationResult) -> bytes:
    return result.model_dump_json(indent=2).encode("utf-8")


def records_to_xlsx_bytes(records: list[dict[str, Any]], schema: SchemaConfig) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = schema.sheet_name
    sheet.append(schema.column_names)
    for record in records:
        sheet.append([record.get(column.name) for column in schema.columns])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()

