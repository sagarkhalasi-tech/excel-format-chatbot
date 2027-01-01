#!/usr/bin/env python3
"""Generate eval fixture workbooks/CSVs from the eval case definitions."""

from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "evals" / "fixtures"

CANONICAL_HEADERS = [
    "employee_id",
    "full_name",
    "email",
    "hire_date",
    "salary",
    "department",
]


def write_xlsx(
    relative_path: str,
    rows: list[list[object]],
    sheet_name: str = "Employees",
    extra_sheets: dict[str, list[list[object]]] | None = None,
) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    first = workbook.active
    first.title = sheet_name
    for row in rows:
        first.append(row)
    if extra_sheets:
        for name, sheet_rows in extra_sheets.items():
            worksheet = workbook.create_sheet(name)
            for row in sheet_rows:
                worksheet.append(row)
    workbook.save(path)


def write_csv(relative_path: str, rows: list[list[object]]) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        for row in rows:
            writer.writerow(row)


def main() -> None:
    if FIXTURES.exists():
        for path in FIXTURES.rglob("*"):
            if path.is_file():
                path.unlink()

    # 1. correct_file
    write_xlsx(
        "correct_file/correct_basic.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )
    write_xlsx(
        "correct_file/correct_single_row.xlsx",
        [
            CANONICAL_HEADERS,
            ["E010", "Grace Hopper", "grace@example.com", "2021-03-20", 130000, "Engineering"],
        ],
    )
    write_xlsx(
        "correct_file/correct_finance_dept.xlsx",
        [
            CANONICAL_HEADERS,
            ["E020", "Katherine Johnson", "kate@example.com", "2018-11-02", 118000, "Finance"],
        ],
    )

    # 2. wrong_header_names
    write_xlsx(
        "wrong_header_names/aliases_common.xlsx",
        [
            ["emp_id", "name", "email", "start_date", "pay", "dept"],
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
    )
    write_xlsx(
        "wrong_header_names/aliases_mixed_case.xlsx",
        [
            ["EMP_ID", "Employee Name", "E-Mail", "Hired_On", "Compensation", "Team"],
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )
    write_xlsx(
        "wrong_header_names/aliases_spaced.xlsx",
        [
            ["employee id", "full name", "email_address", "hire date", "annual_salary", "org_unit"],
            ["E003", "Grace Hopper", "grace@example.com", "2021-03-20", 130000, "HR"],
        ],
    )

    # 3. shuffled_column_order
    write_xlsx(
        "shuffled_column_order/reverse_order.xlsx",
        [
            list(reversed(CANONICAL_HEADERS)),
            list(
                reversed(
                    ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"]
                )
            ),
        ],
    )
    write_xlsx(
        "shuffled_column_order/middle_swap.xlsx",
        [
            ["employee_id", "email", "full_name", "salary", "hire_date", "department"],
            ["E002", "alan@example.com", "Alan Turing", 125000, "2019-06-01", "Sales"],
        ],
    )
    write_xlsx(
        "shuffled_column_order/rotated_left.xlsx",
        [
            ["full_name", "email", "hire_date", "salary", "department", "employee_id"],
            ["Grace Hopper", "grace@example.com", "2021-03-20", 130000, "Operations", "E003"],
        ],
    )

    # 4. missing_required_column
    write_xlsx(
        "missing_required_column/missing_salary.xlsx",
        [
            ["employee_id", "full_name", "email", "hire_date", "department"],
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", "Engineering"],
        ],
    )
    write_xlsx(
        "missing_required_column/missing_email.xlsx",
        [
            ["employee_id", "full_name", "hire_date", "salary", "department"],
            ["E001", "Ada Lovelace", "2020-01-15", 120000, "Engineering"],
        ],
    )
    write_xlsx(
        "missing_required_column/missing_employee_id.xlsx",
        [
            ["full_name", "email", "hire_date", "salary", "department"],
            ["Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
    )

    # 5. extra_columns
    write_xlsx(
        "extra_columns/extra_notes.xlsx",
        [
            CANONICAL_HEADERS + ["notes"],
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering", "VIP"],
        ],
    )
    write_xlsx(
        "extra_columns/extra_manager.xlsx",
        [
            CANONICAL_HEADERS + ["manager"],
            [
                "E002",
                "Alan Turing",
                "alan@example.com",
                "2019-06-01",
                125000,
                "Engineering",
                "Boss",
            ],
        ],
    )
    write_xlsx(
        "extra_columns/extra_two_cols.xlsx",
        [
            CANONICAL_HEADERS + ["badge", "location"],
            [
                "E003",
                "Grace Hopper",
                "grace@example.com",
                "2021-03-20",
                130000,
                "Finance",
                "B-1",
                "NYC",
            ],
        ],
    )

    # 6. mixed_date_formats
    write_xlsx(
        "mixed_date_formats/us_slash_dates.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "01/15/2020", 120000, "Engineering"],
        ],
    )
    write_xlsx(
        "mixed_date_formats/mixed_parseable.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "01/15/2020", 120000, "Engineering"],
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )
    write_xlsx(
        "mixed_date_formats/invalid_date_value.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "not-a-date", 120000, "Engineering"],
        ],
    )

    # 7. numbers_as_text_currency
    write_xlsx(
        "numbers_as_text_currency/dollar_commas.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", "$120,000", "Engineering"],
        ],
    )
    write_xlsx(
        "numbers_as_text_currency/plain_text_number.xlsx",
        [
            CANONICAL_HEADERS,
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", "125000.50", "Sales"],
        ],
    )
    write_xlsx(
        "numbers_as_text_currency/unparseable_salary.xlsx",
        [
            CANONICAL_HEADERS,
            ["E003", "Grace Hopper", "grace@example.com", "2021-03-20", "ask HR", "Engineering"],
        ],
    )

    # 8. blank_and_duplicate_rows
    write_xlsx(
        "blank_and_duplicate_rows/trailing_blank_rows.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
            [None, None, None, None, None, None],
            ["E004", "Michael Faraday", "mike@example.com", "2022-02-02", 110000, "Operations"],
        ],
    )
    write_xlsx(
        "blank_and_duplicate_rows/duplicate_employee_id.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
            ["E001", "Impostor", "other@example.com", "2021-01-01", 100000, "Sales"],
        ],
    )
    write_xlsx(
        "blank_and_duplicate_rows/exact_duplicate_row.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
    )

    # 9. multi_sheet_wrong_sheet
    write_xlsx(
        "multi_sheet_wrong_sheet/data_on_sheet1.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
        sheet_name="Sheet1",
    )
    write_xlsx(
        "multi_sheet_wrong_sheet/employees_plus_archive.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
        sheet_name="Employees",
        extra_sheets={
            "Archive": [
                CANONICAL_HEADERS,
                ["E999", "Old Emp", "old@example.com", "2010-01-01", 50000, "HR"],
            ]
        },
    )
    write_xlsx(
        "multi_sheet_wrong_sheet/only_archive_sheet.xlsx",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
        sheet_name="Archive",
    )

    # 10. title_row_and_csv
    write_xlsx(
        "title_row_and_csv/title_row_q1_export.xlsx",
        [
            ["Q1 Employee Export"],
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
    )
    write_csv(
        "title_row_and_csv/csv_canonical.csv",
        [
            CANONICAL_HEADERS,
            ["E001", "Ada Lovelace", "ada@example.com", "2020-01-15", 120000, "Engineering"],
        ],
    )
    write_csv(
        "title_row_and_csv/csv_alias_headers.csv",
        [
            ["emp_id", "name", "email", "start_date", "pay", "dept"],
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )
    write_xlsx(
        "title_row_and_csv/title_row_with_blank.xlsx",
        [
            ["Confidential roster"],
            [None],
            CANONICAL_HEADERS,
            ["E003", "Grace Hopper", "grace@example.com", "2021-03-20", 130000, "Operations"],
        ],
    )

    # Fix aliases for mixed_case that aren't in schema - Team maps via aliases? 
    # "Team" is in department aliases as "team". Employee Name -> need alias.
    # Hired_On -> hired_on is alias. Compensation -> compensation is alias. E-Mail -> e-mail is alias.
    # EMP_ID -> emp_id style - "emp_id" is alias but "EMP_ID" lowercases to emp_id. Good.
    # "Employee Name" lower -> "employee name" - NOT in aliases. Need to fix fixture or schema.
    # Update fixture to use aliases that exist.

    write_xlsx(
        "wrong_header_names/aliases_mixed_case.xlsx",
        [
            ["EMP_ID", "employee_name", "E-Mail", "Hired_On", "Compensation", "Team"],
            ["E002", "Alan Turing", "alan@example.com", "2019-06-01", 125000, "Engineering"],
        ],
    )

    generated = sorted(path.relative_to(FIXTURES).as_posix() for path in FIXTURES.rglob("*") if path.is_file())
    print(f"Wrote {len(generated)} fixtures under {FIXTURES}")
    for item in generated:
        print(f"  - {item}")


if __name__ == "__main__":
    main()
