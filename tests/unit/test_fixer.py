from __future__ import annotations

from app.fixer import fix_workbook
from app.models import IssueCode
from app.parser import ParsedWorkbook
from app.schema_loader import load_schema


def test_renames_alias_headers_and_normalises_values():
    schema = load_schema("employees")
    workbook = ParsedWorkbook(
        sheets={
            "Employees": [
                ["emp_id", "name", "email", "start_date", "pay", "dept"],
                ["E001", " Ada Lovelace ", "Ada@Example.com", "01/15/2020", "$120,000", "engineering"],
            ]
        },
        source_name="aliases.xlsx",
        extension=".xlsx",
    )
    result = fix_workbook(workbook, schema)
    assert result.fixable is True
    assert len(result.fixed_records) == 1
    record = result.fixed_records[0]
    assert record["employee_id"] == "E001"
    assert record["full_name"] == "Ada Lovelace"
    assert record["email"] == "ada@example.com"
    assert record["hire_date"] == "2020-01-15"
    assert record["salary"] == 120000.0
    assert record["department"] == "Engineering"


def test_reorders_columns_and_drops_empty_rows():
    schema = load_schema("employees")
    workbook = ParsedWorkbook(
        sheets={
            "Employees": [
                ["department", "salary", "hire_date", "email", "full_name", "employee_id"],
                ["Engineering", 120000, "2020-01-15", "ada@example.com", "Ada Lovelace", "E001"],
                [None, None, None, None, None, None],
            ]
        },
        source_name="order.xlsx",
        extension=".xlsx",
    )
    result = fix_workbook(workbook, schema)
    assert list(result.fixed_records[0].keys()) == schema.column_names
    assert IssueCode.EMPTY_ROW in {issue.code for issue in result.issues}
    assert len(result.fixed_records) == 1


def test_skips_title_row_above_headers():
    schema = load_schema("invoices")
    workbook = ParsedWorkbook(
        sheets={
            "Invoices": [
                ["January invoice export"],
                ["invoice_id", "vendor", "invoice_date", "amount", "currency", "due_date"],
                ["INV-1", "Acme", "2024-01-02", 250.5, "USD", "2024-01-31"],
            ]
        },
        source_name="title.xlsx",
        extension=".xlsx",
    )
    result = fix_workbook(workbook, schema)
    assert IssueCode.TITLE_ROW in {issue.code for issue in result.issues}
    assert result.fixed_records[0]["invoice_id"] == "INV-1"


def test_missing_column_is_not_silently_invented():
    schema = load_schema("employees")
    workbook = ParsedWorkbook(
        sheets={
            "Employees": [
                ["employee_id", "full_name", "email", "hire_date", "department"],
                ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", "Engineering"],
            ]
        },
        source_name="missing.xlsx",
        extension=".xlsx",
    )
    result = fix_workbook(workbook, schema)
    assert result.fixed_records == []
    assert IssueCode.MISSING_COLUMN in {issue.code for issue in result.issues}


def test_duplicate_rows_are_dropped():
    schema = load_schema("employees")
    row = ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"]
    workbook = ParsedWorkbook(
        sheets={
            "Employees": [
                ["employee_id", "full_name", "email", "hire_date", "salary", "department"],
                row,
                list(row),
            ]
        },
        source_name="dupes.xlsx",
        extension=".xlsx",
    )
    result = fix_workbook(workbook, schema)
    assert len(result.fixed_records) == 1
    codes = {issue.code for issue in result.issues}
    assert IssueCode.DUPLICATE_VALUE in codes or IssueCode.DUPLICATE_ROW in codes

