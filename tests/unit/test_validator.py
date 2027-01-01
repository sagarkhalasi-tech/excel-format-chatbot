from __future__ import annotations

from datetime import date

from app.models import IssueCode
from app.parser import ParsedWorkbook
from app.schema_loader import load_schema
from app.validator import validate_workbook


def _employees_rows(headers, rows):
    return ParsedWorkbook(
        sheets={"Employees": [headers, *rows]},
        source_name="sample.xlsx",
        extension=".xlsx",
    )


def test_valid_employee_file_passes():
    schema = load_schema("employees")
    workbook = _employees_rows(
        ["employee_id", "full_name", "email", "hire_date", "salary", "department"],
        [
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )
    result = validate_workbook(workbook, schema)
    assert result.valid is True
    assert result.row_count == 2
    assert result.records[0]["hire_date"] == "2020-01-15"


def test_missing_required_column_is_detected():
    schema = load_schema("employees")
    workbook = _employees_rows(
        ["employee_id", "full_name", "email", "hire_date", "department"],
        [["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", "Engineering"]],
    )
    result = validate_workbook(workbook, schema)
    assert result.valid is False
    assert IssueCode.MISSING_COLUMN in {issue.code for issue in result.issues}


def test_wrong_header_alias_is_flagged_as_mismatch():
    schema = load_schema("employees")
    workbook = _employees_rows(
        ["emp_id", "name", "email", "start_date", "pay", "dept"],
        [["E001", "Ada Lovelace", "ada@example.com", "01/15/2020", "$120,000", "Engineering"]],
    )
    result = validate_workbook(workbook, schema)
    codes = {issue.code for issue in result.issues}
    assert IssueCode.HEADER_MISMATCH in codes
    assert result.row_count == 1
    assert result.records[0]["salary"] == 120000.0
    assert result.records[0]["hire_date"] == "2020-01-15"


def test_shuffled_column_order_is_reported():
    schema = load_schema("employees")
    workbook = _employees_rows(
        ["department", "salary", "hire_date", "email", "full_name", "employee_id"],
        [["Engineering", 120000, "2020-01-15", "ada@example.com", "Ada Lovelace", "E001"]],
    )
    result = validate_workbook(workbook, schema)
    assert IssueCode.COLUMN_ORDER in {issue.code for issue in result.issues}
    assert result.valid is True


def test_duplicate_employee_id_fails():
    schema = load_schema("employees")
    workbook = _employees_rows(
        ["employee_id", "full_name", "email", "hire_date", "salary", "department"],
        [
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
            ["E001", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )
    result = validate_workbook(workbook, schema)
    assert result.valid is False
    assert IssueCode.DUPLICATE_VALUE in {issue.code for issue in result.issues}


def test_missing_sheet_fails():
    schema = load_schema("employees")
    workbook = ParsedWorkbook(
        sheets={"Sheet1": [["employee_id", "full_name"], ["E001", "Ada"]]},
        source_name="bad.xlsx",
        extension=".xlsx",
    )
    result = validate_workbook(workbook, schema)
    assert result.valid is False
    assert IssueCode.MISSING_SHEET in {issue.code for issue in result.issues}


def test_title_row_above_headers_is_detected():
    schema = load_schema("employees")
    workbook = ParsedWorkbook(
        sheets={
            "Employees": [
                ["Q1 Employee Export"],
                ["employee_id", "full_name", "email", "hire_date", "salary", "department"],
                ["E001", "Ada Lovelace", "ada@example.com", date(2020, 1, 15), 120000, "Engineering"],
            ]
        },
        source_name="title.xlsx",
        extension=".xlsx",
    )
    result = validate_workbook(workbook, schema)
    assert IssueCode.TITLE_ROW in {issue.code for issue in result.issues}
    assert result.row_count == 1
