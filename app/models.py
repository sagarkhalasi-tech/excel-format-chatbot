from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class IssueCode(str, Enum):
    MISSING_SHEET = "missing_sheet"
    EXTRA_SHEET = "extra_sheet"
    WRONG_SHEET = "wrong_sheet"
    MISSING_COLUMN = "missing_column"
    EXTRA_COLUMN = "extra_column"
    COLUMN_ORDER = "column_order"
    HEADER_MISMATCH = "header_mismatch"
    TITLE_ROW = "title_row"
    EMPTY_FILE = "empty_file"
    UNSUPPORTED_TYPE = "unsupported_type"
    MISSING_VALUE = "missing_value"
    INVALID_TYPE = "invalid_type"
    INVALID_DATE = "invalid_date"
    INVALID_EMAIL = "invalid_email"
    INVALID_ENUM = "invalid_enum"
    DUPLICATE_VALUE = "duplicate_value"
    DUPLICATE_ROW = "duplicate_row"
    EMPTY_ROW = "empty_row"
    OUT_OF_RANGE = "out_of_range"
    UNFIXABLE_ROW = "unfixable_row"


class ValidationIssue(BaseModel):
    code: IssueCode
    severity: Severity
    message: str
    column: str | None = None
    row: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    fixable: bool = False


class ColumnSchema(BaseModel):
    name: str
    type: str
    required: bool = True
    unique: bool = False
    aliases: list[str] = Field(default_factory=list)
    enum: list[str] | None = None
    min: float | None = None
    max: float | None = None
    date_formats: list[str] = Field(
        default_factory=lambda: ["%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y"]
    )


class SchemaConfig(BaseModel):
    id: str
    name: str
    description: str = ""
    sheet_name: str
    allow_extra_columns: bool = False
    columns: list[ColumnSchema]

    @property
    def column_names(self) -> list[str]:
        return [column.name for column in self.columns]


class ChatMessage(BaseModel):
    role: str
    content: str
    meta: dict[str, Any] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    schema_id: str
    valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    row_count: int = 0
    headers_found: list[str] = Field(default_factory=list)
    sheet_found: str | None = None
    records: list[dict[str, Any]] = Field(default_factory=list)
    fixable: bool = False
    fixed_records: list[dict[str, Any]] = Field(default_factory=list)
    unfixed_rows: list[int] = Field(default_factory=list)

    def issue_codes(self) -> list[str]:
        return sorted({issue.code.value for issue in self.issues})

