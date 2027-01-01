from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from app.models import (
    IssueCode,
    SchemaConfig,
    Severity,
    ValidationIssue,
    ValidationResult,
)
from app.parser import ParsedWorkbook, detect_header_row

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _alias_map(schema: SchemaConfig) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for column in schema.columns:
        mapping[column.name.lower()] = column.name
        for alias in column.aliases:
            mapping[alias.lower()] = column.name
    return mapping


def _header_cells(row: list[Any]) -> list[str]:
    headers: list[str] = []
    for cell in row:
        if cell is None:
            headers.append("")
        else:
            headers.append(str(cell).strip())
    while headers and headers[-1] == "":
        headers.pop()
    return headers


def _is_empty_row(row: list[Any]) -> bool:
    return all(cell is None or str(cell).strip() == "" for cell in row)


def _parse_date(value: Any, formats: list[str]) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _parse_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    cleaned = text.replace(",", "").replace("$", "").replace("€", "").replace("£", "")
    cleaned = cleaned.replace("USD", "").replace("EUR", "").replace("GBP", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _coerce_value(
    value: Any,
    column_type: str,
    date_formats: list[str],
) -> tuple[Any, ValidationIssue | None]:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None, None

    if column_type == "string":
        return str(value).strip(), None

    if column_type == "email":
        text = str(value).strip()
        if not EMAIL_RE.match(text):
            return text, ValidationIssue(
                code=IssueCode.INVALID_EMAIL,
                severity=Severity.ERROR,
                message=f"Invalid email '{text}'",
                fixable=False,
            )
        return text.lower(), None

    if column_type == "date":
        parsed = _parse_date(value, date_formats)
        if parsed is None:
            return value, ValidationIssue(
                code=IssueCode.INVALID_DATE,
                severity=Severity.ERROR,
                message=f"Invalid date '{value}'",
                fixable=False,
            )
        return parsed.isoformat(), None

    if column_type == "number":
        parsed = _parse_number(value)
        if parsed is None:
            return value, ValidationIssue(
                code=IssueCode.INVALID_TYPE,
                severity=Severity.ERROR,
                message=f"Invalid number '{value}'",
                fixable=False,
            )
        return parsed, None

    return value, ValidationIssue(
        code=IssueCode.INVALID_TYPE,
        severity=Severity.ERROR,
        message=f"Unsupported column type '{column_type}'",
        fixable=False,
    )


def validate_workbook(workbook: ParsedWorkbook, schema: SchemaConfig) -> ValidationResult:
    issues: list[ValidationIssue] = []
    result = ValidationResult(schema_id=schema.id, valid=True)

    if not workbook.sheets:
        issues.append(
            ValidationIssue(
                code=IssueCode.EMPTY_FILE,
                severity=Severity.ERROR,
                message="Workbook has no sheets or data.",
                fixable=False,
            )
        )
        result.issues = issues
        result.valid = False
        return result

    sheet_name = schema.sheet_name
    if sheet_name not in workbook.sheets:
        if len(workbook.sheets) == 1 and workbook.extension == ".csv":
            sheet_name = next(iter(workbook.sheets))
            issues.append(
                ValidationIssue(
                    code=IssueCode.WRONG_SHEET,
                    severity=Severity.WARNING,
                    message=(
                        f"CSV has no sheet name; using '{sheet_name}' instead of "
                        f"expected '{schema.sheet_name}'."
                    ),
                    fixable=True,
                )
            )
        else:
            issues.append(
                ValidationIssue(
                    code=IssueCode.MISSING_SHEET,
                    severity=Severity.ERROR,
                    message=f"Expected sheet '{schema.sheet_name}' not found. "
                    f"Found: {', '.join(workbook.sheet_names) or '(none)'}.",
                    fixable=False,
                    details={"found_sheets": workbook.sheet_names},
                )
            )
            for extra in workbook.sheet_names:
                issues.append(
                    ValidationIssue(
                        code=IssueCode.EXTRA_SHEET,
                        severity=Severity.WARNING,
                        message=f"Unexpected sheet '{extra}'.",
                        fixable=False,
                    )
                )
            result.issues = issues
            result.valid = False
            return result

    for extra in workbook.sheet_names:
        if extra != schema.sheet_name and workbook.extension != ".csv":
            issues.append(
                ValidationIssue(
                    code=IssueCode.EXTRA_SHEET,
                    severity=Severity.WARNING,
                    message=f"Unexpected sheet '{extra}'. Data is read from '{schema.sheet_name}'.",
                    fixable=True,
                )
            )

    rows = workbook.sheets[sheet_name]
    result.sheet_found = sheet_name

    if not rows:
        issues.append(
            ValidationIssue(
                code=IssueCode.EMPTY_FILE,
                severity=Severity.ERROR,
                message=f"Sheet '{sheet_name}' is empty.",
                fixable=False,
            )
        )
        result.issues = issues
        result.valid = False
        return result

    header_index = detect_header_row(rows, schema.column_names)
    if header_index > 0:
        issues.append(
            ValidationIssue(
                code=IssueCode.TITLE_ROW,
                severity=Severity.WARNING,
                message=(
                    f"Found {header_index} row(s) above the header. "
                    "Title/merged header rows should be removed."
                ),
                row=1,
                fixable=True,
                details={"header_row": header_index + 1},
            )
        )

    raw_headers = _header_cells(rows[header_index])
    result.headers_found = [header for header in raw_headers if header]
    alias_map = _alias_map(schema)

    mapped_headers: list[str | None] = []
    for header in raw_headers:
        key = header.lower()
        mapped_headers.append(alias_map.get(key))

    canonical_present: list[str] = []
    for header, mapped in zip(raw_headers, mapped_headers):
        if mapped is None and header:
            if not schema.allow_extra_columns:
                issues.append(
                    ValidationIssue(
                        code=IssueCode.EXTRA_COLUMN,
                        severity=Severity.ERROR,
                        message=f"Unexpected column '{header}'.",
                        column=header,
                        fixable=False,
                    )
                )
            continue
        if mapped is not None:
            if mapped not in canonical_present:
                canonical_present.append(mapped)
            if header.lower() != mapped.lower() and header.lower() in alias_map:
                issues.append(
                    ValidationIssue(
                        code=IssueCode.HEADER_MISMATCH,
                        severity=Severity.WARNING,
                        message=f"Header '{header}' maps to expected column '{mapped}'.",
                        column=mapped,
                        fixable=True,
                        details={"found": header, "expected": mapped},
                    )
                )

    for expected in schema.column_names:
        if expected not in canonical_present:
            issues.append(
                ValidationIssue(
                    code=IssueCode.MISSING_COLUMN,
                    severity=Severity.ERROR,
                    message=f"Missing required column '{expected}'.",
                    column=expected,
                    fixable=False,
                )
            )

    expected_order = [name for name in schema.column_names if name in canonical_present]
    if canonical_present != expected_order and set(canonical_present) == set(expected_order):
        issues.append(
            ValidationIssue(
                code=IssueCode.COLUMN_ORDER,
                severity=Severity.WARNING,
                message="Columns are present but not in the expected order.",
                fixable=True,
                details={"found": canonical_present, "expected": expected_order},
            )
        )

    column_index: dict[str, int] = {}
    for index, mapped in enumerate(mapped_headers):
        if mapped and mapped not in column_index:
            column_index[mapped] = index

    records: list[dict[str, Any]] = []
    seen_unique: dict[str, dict[Any, int]] = {
        column.name: {} for column in schema.columns if column.unique
    }
    seen_row_signatures: dict[tuple[Any, ...], int] = {}

    data_rows = rows[header_index + 1 :]
    for offset, row in enumerate(data_rows):
        excel_row = header_index + 2 + offset
        if _is_empty_row(row):
            issues.append(
                ValidationIssue(
                    code=IssueCode.EMPTY_ROW,
                    severity=Severity.WARNING,
                    message=f"Row {excel_row} is empty.",
                    row=excel_row,
                    fixable=True,
                )
            )
            continue

        record: dict[str, Any] = {}
        row_has_error = False
        for column in schema.columns:
            index = column_index.get(column.name)
            raw_value = row[index] if index is not None and index < len(row) else None
            value, type_issue = _coerce_value(raw_value, column.type, column.date_formats)
            if type_issue is not None:
                type_issue.column = column.name
                type_issue.row = excel_row
                issues.append(type_issue)
                row_has_error = True
                record[column.name] = raw_value
                continue

            if value is None and column.required:
                issues.append(
                    ValidationIssue(
                        code=IssueCode.MISSING_VALUE,
                        severity=Severity.ERROR,
                        message=f"Missing required value for '{column.name}'.",
                        column=column.name,
                        row=excel_row,
                        fixable=False,
                    )
                )
                row_has_error = True
                record[column.name] = None
                continue

            if column.enum and value is not None and str(value) not in column.enum:
                issues.append(
                    ValidationIssue(
                        code=IssueCode.INVALID_ENUM,
                        severity=Severity.ERROR,
                        message=(
                            f"Value '{value}' for '{column.name}' is not one of "
                            f"{', '.join(column.enum)}."
                        ),
                        column=column.name,
                        row=excel_row,
                        fixable=False,
                    )
                )
                row_has_error = True

            if column.type == "number" and isinstance(value, (int, float)):
                if column.min is not None and value < column.min:
                    issues.append(
                        ValidationIssue(
                            code=IssueCode.OUT_OF_RANGE,
                            severity=Severity.ERROR,
                            message=f"Value {value} for '{column.name}' is below minimum {column.min}.",
                            column=column.name,
                            row=excel_row,
                            fixable=False,
                        )
                    )
                    row_has_error = True
                if column.max is not None and value > column.max:
                    issues.append(
                        ValidationIssue(
                            code=IssueCode.OUT_OF_RANGE,
                            severity=Severity.ERROR,
                            message=f"Value {value} for '{column.name}' is above maximum {column.max}.",
                            column=column.name,
                            row=excel_row,
                            fixable=False,
                        )
                    )
                    row_has_error = True

            if column.unique and value is not None:
                previous = seen_unique[column.name].get(value)
                if previous is not None:
                    issues.append(
                        ValidationIssue(
                            code=IssueCode.DUPLICATE_VALUE,
                            severity=Severity.ERROR,
                            message=(
                                f"Duplicate value '{value}' for '{column.name}' "
                                f"(also on row {previous})."
                            ),
                            column=column.name,
                            row=excel_row,
                            fixable=False,
                        )
                    )
                    row_has_error = True
                else:
                    seen_unique[column.name][value] = excel_row

            record[column.name] = value

        signature = tuple(record.get(column.name) for column in schema.columns)
        if signature in seen_row_signatures:
            issues.append(
                ValidationIssue(
                    code=IssueCode.DUPLICATE_ROW,
                    severity=Severity.WARNING,
                    message=(
                        f"Row {excel_row} duplicates row {seen_row_signatures[signature]}."
                    ),
                    row=excel_row,
                    fixable=True,
                )
            )
        else:
            seen_row_signatures[signature] = excel_row

        if not row_has_error or any(value is not None for value in record.values()):
            records.append(record)

    result.records = records
    result.row_count = len(records)
    result.issues = issues
    result.valid = not any(issue.severity == Severity.ERROR for issue in issues)
    hard_blockers = [
        issue
        for issue in issues
        if issue.severity == Severity.ERROR and not issue.fixable
    ]
    result.fixable = (
        not result.valid
        and len(hard_blockers) == 0
        and any(issue.fixable for issue in issues)
    )
    return result


def format_issues_for_chat(result: ValidationResult) -> str:
    if result.valid:
        return (
            f"Looks good. Validated {result.row_count} row(s) against the "
            f"'{result.schema_id}' schema with no blocking issues."
        )

    lines = [
        f"Validation failed for schema '{result.schema_id}'. "
        f"Found {len(result.issues)} issue(s):"
    ]
    for index, issue in enumerate(result.issues, start=1):
        location = []
        if issue.row is not None:
            location.append(f"row {issue.row}")
        if issue.column:
            location.append(f"column '{issue.column}'")
        suffix = f" ({', '.join(location)})" if location else ""
        fix_hint = " [fixable]" if issue.fixable else ""
        lines.append(f"{index}. [{issue.severity.value}] {issue.message}{suffix}{fix_hint}")
    return "\n".join(lines)
