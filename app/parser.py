from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

SUPPORTED_EXTENSIONS = {".xlsx", ".xls", ".csv"}


@dataclass
class ParsedWorkbook:
    sheets: dict[str, list[list[Any]]] = field(default_factory=dict)
    source_name: str = ""
    extension: str = ""

    @property
    def sheet_names(self) -> list[str]:
        return list(self.sheets.keys())


def _normalize_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped != "" else None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _rows_from_matrix(matrix: list[list[Any]]) -> list[list[Any]]:
    normalized: list[list[Any]] = []
    for row in matrix:
        normalized.append([_normalize_cell(cell) for cell in row])
    while normalized and all(cell is None for cell in normalized[-1]):
        normalized.pop()
    return normalized


def parse_upload(filename: str, content: bytes) -> ParsedWorkbook:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{extension}'. Upload .xlsx, .xls, or .csv."
        )
    if not content:
        raise ValueError("Uploaded file is empty.")

    if extension == ".csv":
        text = content.decode("utf-8-sig", errors="replace")
        reader = csv.reader(io.StringIO(text))
        rows = _rows_from_matrix([list(row) for row in reader])
        return ParsedWorkbook(
            sheets={"Sheet1": rows},
            source_name=filename,
            extension=extension,
        )

    if extension == ".xls":
        frame = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=object)
        sheets: dict[str, list[list[Any]]] = {}
        for name, sheet in frame.items():
            matrix = sheet.where(pd.notnull(sheet), None).values.tolist()
            sheets[str(name)] = _rows_from_matrix(matrix)
        return ParsedWorkbook(sheets=sheets, source_name=filename, extension=extension)

    workbook = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    sheets = {}
    for name in workbook.sheetnames:
        worksheet = workbook[name]
        matrix = [
            [_normalize_cell(cell) for cell in row]
            for row in worksheet.iter_rows(values_only=True)
        ]
        sheets[name] = _rows_from_matrix(matrix)
    return ParsedWorkbook(sheets=sheets, source_name=filename, extension=extension)


def detect_header_row(rows: list[list[Any]], expected_headers: list[str]) -> int:
    """Return the likeliest header row index, preferring exact matches."""
    expected_lower = {header.lower() for header in expected_headers}
    best_index = 0
    best_score = -1
    scan_limit = min(len(rows), 10)
    for index in range(scan_limit):
        values = [str(cell).strip().lower() for cell in rows[index] if cell is not None]
        if not values:
            continue
        score = len(expected_lower.intersection(values))
        if score > best_score:
            best_score = score
            best_index = index
    return best_index
