from __future__ import annotations

import io

from openpyxl import Workbook
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def _xlsx_bytes(headers, rows, sheet="Employees") -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet
    worksheet.append(headers)
    for row in rows:
        worksheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_chat_autofix_returns_artifact_downloads():
    content = _xlsx_bytes(
        ["emp_id", "name", "email", "start_date", "pay", "dept"],
        [["E001", "Ada Lovelace", "ada@example.com", "01/15/2020", "$120,000", "Engineering"]],
    )
    response = client.post(
        "/api/chat",
        data={"schema_id": "employees", "autofix": "true", "message": "please check"},
        files={
            "file": (
                "messy.xlsx",
                content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["artifact_id"]
    assert payload["json_preview"][0]["employee_id"] == "E001"

    artifact_id = payload["artifact_id"]
    json_resp = client.get(f"/api/download/{artifact_id}.json")
    assert json_resp.status_code == 200
    assert json_resp.json()[0]["full_name"] == "Ada Lovelace"

    xlsx_resp = client.get(f"/api/download/{artifact_id}.xlsx")
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    report_resp = client.get(f"/api/download/{artifact_id}.report.json")
    assert report_resp.status_code == 200
    assert "issues" in report_resp.json()


def test_unsupported_file_type_is_reported():
    response = client.post(
        "/api/chat",
        data={"schema_id": "employees"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["validation"]["valid"] is False
    assert "Unsupported file type" in payload["messages"][-1]["content"]

