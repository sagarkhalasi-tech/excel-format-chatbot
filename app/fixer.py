from __future__ import annotations

from typing import Any

from app.models import (
    IssueCode,
    SchemaConfig,
    Severity,
    ValidationIssue,
    ValidationResult,
)
from app.parser import ParsedWorkbook, detect_header_row
from app.validator import _alias_map, _coerce_value, _header_cells, _is_empty_row


def _row_values(row: list[Any], width: int) -> list[Any]:
    padded = list(row) + [None] * max(0, width - len(row))
    return padded[:width]


def fix_workbook(workbook: ParsedWorkbook, schema: SchemaConfig) -> ValidationResult:
    """
    Attempt to normalise a workbook into the schema shape.

    Fixable transforms:
    - skip title rows above the header
    - map alias headers to canonical names
    - reorder columns
    - drop empty rows
    - trim strings, normalise dates/numbers/emails
    - drop exact duplicate rows (keeps first)
    - ignore unexpected extra sheets when the expected sheet exists

    Rows with hard data errors are kept in unfixed_rows and omitted from
    fixed_records when they cannot be coerced.
    """
    issues: list[ValidationIssue] = []
    result = ValidationResult(schema_id=schema.id, valid=False)

    if not workbook.sheets:
        result.issues = [
            ValidationIssue(
                code=IssueCode.EMPTY_FILE,
                severity=Severity.ERROR,
                message="Workbook has no sheets or data.",
                fixable=False,
            )
        ]
        return result

    sheet_name = schema.sheet_name
    if sheet_name not in workbook.sheets:
        if len(workbook.sheets) == 1:
            sheet_name = next(iter(workbook.sheets))
            issues.append(
                ValidationIssue(
                    code=IssueCode.WRONG_SHEET,
                    severity=Severity.WARNING,
                    message=(
                        f"Using sheet '{sheet_name}' in place of expected "
                        f"'{schema.sheet_name}'."
                    ),
                    fixable=True,
                )
            )
        else:
            result.issues = [
                ValidationIssue(
                    code=IssueCode.MISSING_SHEET,
                    severity=Severity.ERROR,
                    message=f"Expected sheet '{schema.sheet_name}' not found.",
                    fixable=False,
                    details={"found_sheets": workbook.sheet_names},
                )
            ]
            return result

    rows = workbook.sheets[sheet_name]
    result.sheet_found = sheet_name
    if not rows:
        result.issues = [
            ValidationIssue(
                code=IssueCode.EMPTY_FILE,
                severity=Severity.ERROR,
                message=f"Sheet '{sheet_name}' is empty.",
                fixable=False,
            )
        ]
        return result

    header_index = detect_header_row(rows, schema.column_names)
    if header_index > 0:
        issues.append(
            ValidationIssue(
                code=IssueCode.TITLE_ROW,
                severity=Severity.INFO,
                message=f"Skipped {header_index} title/preamble row(s) above the header.",
                fixable=True,
            )
        )

    raw_headers = _header_cells(rows[header_index])
    result.headers_found = [header for header in raw_headers if header]
    alias_map = _alias_map(schema)

    column_index: dict[str, int] = {}
    for index, header in enumerate(raw_headers):
        mapped = alias_map.get(header.lower()) if header else None
        if mapped and mapped not in column_index:
            column_index[mapped] = index
            if header.lower() != mapped.lower():
                issues.append(
                    ValidationIssue(
                        code=IssueCode.HEADER_MISMATCH,
                        severity=Severity.INFO,
                        message=f"Renamed header '{header}' → '{mapped}'.",
                        column=mapped,
                        fixable=True,
                    )
                )

    missing = [name for name in schema.column_names if name not in column_index]
    for name in missing:
        issues.append(
            ValidationIssue(
                code=IssueCode.MISSING_COLUMN,
                severity=Severity.ERROR,
                message=f"Cannot fix missing column '{name}'.",
                column=name,
                fixable=False,
            )
        )
    if missing:
        result.issues = issues
        result.fixable = False
        return result

    found_order = sorted(column_index.keys(), key=lambda name: column_index[name])
    if found_order != schema.column_names:
        issues.append(
            ValidationIssue(
                code=IssueCode.COLUMN_ORDER,
                severity=Severity.INFO,
                message="Reordered columns to match schema.",
                fixable=True,
            )
        )

    for header in raw_headers:
        mapped = alias_map.get(header.lower()) if header else None
        if header and mapped is None:
            issues.append(
                ValidationIssue(
                    code=IssueCode.EXTRA_COLUMN,
                    severity=Severity.INFO,
                    message=f"Dropped unexpected column '{header}'.",
                    column=header,
                    fixable=True,
                )
            )

    fixed_records: list[dict[str, Any]] = []
    unfixed_rows: list[int] = []
    seen_signatures: set[tuple[Any, ...]] = set()
    seen_unique: dict[str, Any] = {
        column.name: set() for column in schema.columns if column.unique
    }

    for offset, row in enumerate(rows[header_index + 1 :]):
        excel_row = header_index + 2 + offset
        width = max(len(raw_headers), max(column_index.values(), default=0) + 1)
        cells = _row_values(row, width)
        if _is_empty_row(cells):
            issues.append(
                ValidationIssue(
                    code=IssueCode.EMPTY_ROW,
                    severity=Severity.INFO,
                    message=f"Dropped empty row {excel_row}.",
                    row=excel_row,
                    fixable=True,
                )
            )
            continue

        record: dict[str, Any] = {}
        row_failed = False
        for column in schema.columns:
            raw_value = cells[column_index[column.name]]
            value, type_issue = _coerce_value(raw_value, column.type, column.date_formats)
            if type_issue is not None:
                type_issue.column = column.name
                type_issue.row = excel_row
                type_issue.code = IssueCode.UNFIXABLE_ROW
                type_issue.message = (
                    f"Could not fix row {excel_row} column '{column.name}': {type_issue.message}"
                )
                issues.append(type_issue)
                row_failed = True
                break

            if value is None and column.required:
                issues.append(
                    ValidationIssue(
                        code=IssueCode.UNFIXABLE_ROW,
                        severity=Severity.ERROR,
                        message=f"Could not fix row {excel_row}: missing '{column.name}'.",
                        column=column.name,
                        row=excel_row,
                        fixable=False,
                    )
                )
                row_failed = True
                break

            if column.enum and value is not None and str(value) not in column.enum:
                # Try case-insensitive enum repair
                match = next(
                    (item for item in column.enum if item.lower() == str(value).lower()),
                    None,
                )
                if match is None:
                    issues.append(
                        ValidationIssue(
                            code=IssueCode.UNFIXABLE_ROW,
                            severity=Severity.ERROR,
                            message=(
                                f"Could not fix row {excel_row}: '{value}' is not a valid "
                                f"{column.name}."
                            ),
                            column=column.name,
                            row=excel_row,
                            fixable=False,
                        )
                    )
                    row_failed = True
                    break
                value = match

            if column.type == "number" and isinstance(value, (int, float)):
                if column.min is not None and value < column.min:
                    issues.append(
                        ValidationIssue(
                            code=IssueCode.UNFIXABLE_ROW,
                            severity=Severity.ERROR,
                            message=f"Could not fix row {excel_row}: {column.name} below minimum.",
                            column=column.name,
                            row=excel_row,
                            fixable=False,
                        )
                    )
                    row_failed = True
                    break

            if column.unique and value is not None:
                if value in seen_unique[column.name]:
                    issues.append(
                        ValidationIssue(
                            code=IssueCode.DUPLICATE_VALUE,
                            severity=Severity.WARNING,
                            message=(
                                f"Dropped duplicate '{column.name}' value '{value}' "
                                f"on row {excel_row}."
                            ),
                            column=column.name,
                            row=excel_row,
                            fixable=True,
                        )
                    )
                    row_failed = True
                    break

            record[column.name] = value

        if row_failed:
            unfixed_rows.append(excel_row)
            continue

        signature = tuple(record[column.name] for column in schema.columns)
        if signature in seen_signatures:
            issues.append(
                ValidationIssue(
                    code=IssueCode.DUPLICATE_ROW,
                    severity=Severity.INFO,
                    message=f"Dropped duplicate row {excel_row}.",
                    row=excel_row,
                    fixable=True,
                )
            )
            continue

        seen_signatures.add(signature)
        for column in schema.columns:
            if column.unique and record[column.name] is not None:
                seen_unique[column.name].add(record[column.name])
        fixed_records.append(record)

    result.issues = issues
    result.fixed_records = fixed_records
    result.records = fixed_records
    result.row_count = len(fixed_records)
    result.unfixed_rows = unfixed_rows
    result.fixable = len(fixed_records) > 0
    result.valid = len(unfixed_rows) == 0 and not any(
        issue.severity == Severity.ERROR for issue in issues
    )
    return result

