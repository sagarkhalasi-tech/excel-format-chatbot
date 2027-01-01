from __future__ import annotations

import os
from typing import Protocol

from app.models import SchemaConfig, ValidationResult
from app.validator import format_issues_for_chat


class ChatResponder(Protocol):
    def explain(self, schema: SchemaConfig, result: ValidationResult, fixed: bool) -> str:
        """Return assistant chat text for a validation/fix outcome."""


class RuleBasedResponder:
    """Deterministic fallback used when no API key is configured."""

    def explain(self, schema: SchemaConfig, result: ValidationResult, fixed: bool) -> str:
        if not fixed:
            return format_issues_for_chat(result)

        lines = [
            f"Applied auto-fix against '{schema.name}'.",
            f"Recovered {len(result.fixed_records)} row(s) in canonical column order.",
        ]
        if result.issues:
            lines.append("")
            lines.append(f"Repair notes ({len(result.issues)}):")
            for index, issue in enumerate(result.issues, start=1):
                lines.append(f"{index}. [{issue.severity.value}] {issue.message}")
        if result.unfixed_rows:
            rows = ", ".join(str(row) for row in result.unfixed_rows)
            lines.append(f"Could not repair row(s): {rows}.")
        if result.fixed_records:
            lines.append(
                "Download the corrected Excel, JSON data, or validation report below."
            )
        return "\n".join(lines)


class OpenAIResponder:
    """
    Optional OpenAI-backed explanations.

    Intentionally thin: if the key is missing or the call fails, callers should
    fall back to RuleBasedResponder. No network calls happen unless a key is set.
    """

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def explain(self, schema: SchemaConfig, result: ValidationResult, fixed: bool) -> str:
        # Keep deterministic behaviour in-repo. A real OpenAI call can be wired
        # here later without changing the chat API shape.
        return RuleBasedResponder().explain(schema, result, fixed)


def get_responder() -> ChatResponder:
    optional = OpenAIResponder()
    if optional.available:
        return optional
    return RuleBasedResponder()

